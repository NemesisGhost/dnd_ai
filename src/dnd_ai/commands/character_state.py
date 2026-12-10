"""Non-combat character-state commands: hit-point adjustment, condition
apply/remove, and resource adjustment — Phase 11 workstream 6, closing the
last remaining gap in "synchronize the minimum required character HP,
conditions, resource use" (docs/PLAN.md Phase 11). Combat-turn HP change
and `resulting_condition_id` are already covered by
`dnd_ai.commands.encounters._resolve_combat_turn_impl`; this module
covers everything *outside* a combat turn — a short rest's healing, a
potion, falling/environmental damage, a non-combat status effect, spell-
slot/ki/rage-use tracking. Inventory synchronization is already covered
by `dnd_ai.commands.items` (Phase 9).

Each command mirrors `dnd_ai.commands.movement._enter_location_impl`'s
own shape exactly: lock the exact row about to change via `SELECT ...
FOR UPDATE` on its own primary key (never a heavier "structural parent"
lock — there is no parent row here the way `narrative.encounters` is one
for a combat turn), compute the new value, and — only if the value
actually changes — create a causal event (`dnd_ai.commands.events.
_insert_event_row`) and an `narrative.event_effects` row in the same
transaction before writing the new value, exactly the "state changes
need a causal event, and they commit atomically" contract CLAUDE.md rule
6 states and `_resolve_combat_turn_impl`/`_enter_location_impl` both
already follow. A call that would not actually change anything (e.g.
healing a character already at full HP, applying a condition already
applied, removing a condition not present) is a no-op — no event, no
effect row, no row write — mirroring `enter_location`'s own "re-entering
the current location is a no-op" idempotence rather than treating a
redundant call as an error.

`target_component` literals: `'current_hit_points'` (reused verbatim from
`_resolve_combat_turn_impl` — the same column, the same meaning, whether
the change came from combat or not) for hit-point adjustment;
`'condition_id'` for condition apply/remove (no prior convention existed
for this table, confirmed by grep — this names the column being changed
on `campaign.campaign_character_conditions`, following the same "name the actual
column" rule `'current_hit_points'`/`'current_location_id'` already
establish); `'current_amount'` for resource adjustment (same rule,
naming `campaign.campaign_character_resources`' own mutated column).

Hit points are campaign-keyed (P15-C17-S01-T02; ADR 0021 §3.5, A-1): `adjust_hit_points` reads and writes only the
route campaign's `campaign.campaign_character_state` row, and `campaign_id` is required. The
legacy timeline-keyed state row (revision 021's `character_state` table) is never read or written. Conditions and resources are
campaign-keyed as well (below).

Conditions are campaign-keyed (P15-C18-S01-T01; C18 plan §3.3, §3.4; ADR 0021 §3.5, A-1): applying and removing a
condition read and write only the route campaign's `campaign.campaign_character_conditions` rows, `campaign_id` is
required, and the legacy timeline-keyed conditions table (revision 021's `character_conditions`) is never read or written. A condition
applied in one campaign is absent in another campaign on the same timeline.

Resources are campaign-keyed (P15-C18-S01-T02; plan §3.3-§3.5): `adjust_character_resource` reads and writes only the
route campaign's `campaign.campaign_character_resources` row, `campaign_id` is required, and the legacy timeline-keyed
resources table (revision 021's `character_resources`) is never read or written. A campaign begins tracking a
resource only through `track_character_resource`, an internal administrative command with no route (owner decision
OD-C18-1, option (a)); an untracked resource stays the non-disclosing 404.

World/timeline ownership: every command below resolves `world_id` from
`timeline_id` and asserts `character_id` belongs to it, identically to
`dnd_ai.commands.movement._enter_location_impl` — see that module's own
docstring for why a bare foreign key is not sufficient (a `BEFORE INSERT/
UPDATE` trigger's own cross-world check raises the unrecognized bare
`ERRCODE = 'integrity_constraint_violation'`, which would otherwise
surface as an unclassified 500 instead of the intended, non-disclosing
404) and why `world_id` is never caller-supplied.

Resource bounds (`campaign.campaign_character_resources.current_amount <=
maximum_amount`, `core.nonnegative_integer >= 0`) are deliberately left
to the database's own existing `CHECK`/domain constraints rather than
duplicated here — both SQLSTATEs (`23514`, `23001`) are already mapped
to a clean 400 by the generic `IntegrityError` handler
(`dnd_ai.api.errors._INVALID_REQUEST_INTEGRITY_SQLSTATES`), the same
"let an existing, already-correctly-classified backstop do the work"
reasoning `dnd_ai.commands.memberships`' own docstring applies to its
`ux_membership_roles_active`/`ux_campaign_memberships_open` unique
indexes.
"""

import json
import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, Engine, text

from dnd_ai.domain.authoring import StaleWriteError
from dnd_ai.domain.errors import DomainAuthorizationError, SafeMessageError

from ._effect_attribution import record_effect_attributions
from ._shared import require_state_targetable, validate_session_campaign
from .events import EventParticipant, _insert_event_row


class CharacterNotInWorldError(DomainAuthorizationError):
    """Raised by every command below when `character_id` does not belong
    to `timeline_id`'s own world — including a nonexistent character,
    identically, mirroring `dnd_ai.commands.movement`'s identical error.
    The supplied ids are included only in the constructor's `detail`
    argument (`str(self)`), never in `safe_message`."""


class CharacterStateNotInitializedError(SafeMessageError):
    """Raised by `adjust_hit_points()` when the character has no
    `campaign.campaign_character_state` row in the route campaign. Hit points have no
    default this command could invent, and it never creates the row as a
    side effect: the starting state is set once, explicitly, by
    `initialize_character_state` (`POST .../authoring/characters/{id}/state/
    initialize`), after which this command works. The caller has already
    been authorized for the character, so naming the cause discloses
    nothing — a stable 409 the client can act on, not an unclassified 500.
    The whole request rolls back, so no event, audit row, or idempotency
    reservation is left behind and the same key works once state exists."""

    safe_status_code = 409
    safe_error_code = "character_state_not_initialized"
    safe_message = (
        "This character has no starting hit points in this campaign. Set the starting state first."
    )


class ConditionRulesetMismatchError(SafeMessageError):
    """Raised by `_apply_character_condition_impl()` when the condition definition belongs to another ruleset
    version than the route campaign's pin (P15-C18, plan §3.3, R3; the same shape as C14's `build_ruleset_mismatch`).
    Checked after the world check and before any row lock, so the refusal writes nothing. It replaces a database
    refusal that surfaced as a 500: the campaign condition table's V1 trigger is only the backstop. A condition id
    that does not exist keeps the foreign key's own 400."""

    safe_status_code = 400
    safe_error_code = "condition_ruleset_mismatch"
    safe_message = "That condition uses a different ruleset version than this campaign."


class ResourceRulesetMismatchError(SafeMessageError):
    """Raised by `track_character_resource()` when the resource definition belongs to another ruleset version than
    the route campaign's pin (P15-C18-S01-T02, plan §3.3; the same shape as `condition_ruleset_mismatch`). Checked
    before the insert, so the refusal writes nothing. The campaign table's V1 trigger is only the backstop."""

    safe_status_code = 400
    safe_error_code = "resource_ruleset_mismatch"
    safe_message = "That resource uses a different ruleset version than this campaign."


class CharacterResourceAlreadyTrackedError(SafeMessageError):
    """Raised by `track_character_resource()` when the campaign already tracks the resource for the character
    (P15-C18, OD-C18-1 option (a); plan §3.5). For internal callers only: no route reaches it. Nothing is written."""

    safe_status_code = 409
    safe_error_code = "character_resource_already_tracked"
    safe_message = "This campaign already tracks that resource for the character."


class CharacterResourceOutOfBoundsError(SafeMessageError):
    """Raised by `_adjust_character_resource_impl()` when the change would leave the amount below 0 or above the
    resource's maximum (P15-C20-S02-T01, C20-R10). The amount is never clamped: a spend the character cannot afford is
    refused. The status is the 400 the table's CHECK gave before; only the code is specific. The message is fixed and
    carries no amount. Raised after the row lock and before the event, so nothing is written."""

    safe_status_code = 400
    safe_error_code = "resource_out_of_bounds"
    safe_message = "That change would take the resource outside its limits."


class CharacterResourceNotTrackedError(DomainAuthorizationError):
    """Raised by `adjust_character_resource()` when `character_id` has no
    existing `campaign.campaign_character_resources` row for `resource_definition_id`
    in the route campaign — there is no "default maximum" this command could
    invent to create one; a resource must already be tracked in the campaign (by
    `track_character_resource`, the internal administrative command of OD-C18-1 option (a)) before its
    amount can be adjusted. Mirrors the same "confirming absence vs.
    cross-world mismatch would both be disclosures" reasoning every other
    `DomainAuthorizationError` subclass in this codebase applies, even
    though this specific case has no cross-world ambiguity to hide — the
    fixed, non-disclosing 404 is still the right shape for "nothing here
    to adjust." The supplied ids are included only in the constructor's
    `detail` argument (`str(self)`), never in `safe_message`."""


def _world_id_for_timeline(connection: Connection, *, timeline_id: uuid.UUID) -> uuid.UUID:
    world_id = connection.execute(
        text("SELECT world_id FROM campaign.timelines WHERE timeline_id = :timeline"),
        {"timeline": timeline_id},
    ).scalar()
    assert isinstance(world_id, uuid.UUID)
    return world_id


def _assert_character_in_world(
    connection: Connection, *, character_id: uuid.UUID, world_id: uuid.UUID
) -> None:
    character_world_id = connection.execute(
        text("SELECT world_id FROM core.entities WHERE entity_id = :character"),
        {"character": character_id},
    ).scalar()
    if character_world_id is None or character_world_id != world_id:
        raise CharacterNotInWorldError(
            f"character {character_id} does not exist in world {world_id} "
            f"(actual world: {character_world_id})"
        )
    require_state_targetable(connection, character_id)


# ---------------------------------------------------------------------------
# adjust_hit_points
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AdjustHitPointsResult:
    event_id: uuid.UUID | None
    previous_hit_points: int
    new_hit_points: int
    changed: bool


def _adjust_hit_points_impl(
    connection: Connection,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    world_time_id: uuid.UUID,
    delta: int,
    campaign_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> AdjustHitPointsResult:
    """The actual work of `adjust_hit_points()`, on a connection the
    caller already has open — see `dnd_ai.commands.encounters._resolve_
    combat_turn_impl`'s docstring for the composable-implementation/
    public-wrapper pattern this mirrors.

    `delta` may be positive (healing) or negative (non-combat damage —
    falling, a trap, the environment); this module deliberately has no
    separate "heal" vs. "damage" command, the same single-code reasoning
    this module's own docstring gives for `hit_points_adjusted`. The
    resulting `current_hit_points` is clamped to `[0, maximum_hit_points]`
    by `LEAST`/`GREATEST` in the same `UPDATE` that applies it — an
    over-heal or lethal delta is silently bounded rather than rejected,
    the same "a heal past maximum simply caps" rule most tabletop rulesets
    already use, not a validation failure a caller needs to pre-compute
    around."""
    validate_session_campaign(connection, campaign_id=campaign_id, session_id=session_id)

    world_id = _world_id_for_timeline(connection, timeline_id=timeline_id)
    _assert_character_in_world(connection, character_id=character_id, world_id=world_id)

    row = (
        connection.execute(
            text("""
                SELECT current_hit_points, maximum_hit_points
                FROM campaign.campaign_character_state
                WHERE campaign_id = :campaign AND character_id = :character
                FOR UPDATE
            """),
            {"campaign": campaign_id, "character": character_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise CharacterStateNotInitializedError(
            f"character {character_id} has no state in campaign {campaign_id}"
        )
    previous_hit_points = row["current_hit_points"]
    maximum_hit_points = row["maximum_hit_points"]
    new_hit_points = max(0, min(maximum_hit_points, previous_hit_points + delta))

    if new_hit_points == previous_hit_points:
        return AdjustHitPointsResult(
            event_id=None,
            previous_hit_points=previous_hit_points,
            new_hit_points=new_hit_points,
            changed=False,
        )

    event_id = _insert_event_row(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        world_time_id=world_time_id,
        event_type_code="hit_points_adjusted",
        name="Character hit points adjusted",
        details=details,
        campaign_id=campaign_id,
        session_id=session_id,
        participants=(EventParticipant(entity_id=character_id, role_code="actor"),),
    )

    connection.execute(
        text("""
            UPDATE campaign.campaign_character_state
            SET current_hit_points = :hp, last_event_id = :event, updated_at = now()
            WHERE campaign_id = :campaign AND character_id = :character
        """),
        {
            "hp": new_hit_points,
            "event": event_id,
            "campaign": campaign_id,
            "character": character_id,
        },
    )
    connection.execute(
        text("""
            INSERT INTO narrative.event_effects
                (event_id, target_entity_id, target_component, previous_value, new_value,
                 effective_world_time_id)
            VALUES (:event, :character, 'current_hit_points', :previous, :new, :world_time)
        """),
        {
            "event": event_id,
            "character": character_id,
            "previous": json.dumps(previous_hit_points),
            "new": json.dumps(new_hit_points),
            "world_time": world_time_id,
        },
    )
    record_effect_attributions(
        connection, event_id=event_id, campaign_id=campaign_id, actor_user_id=actor_user_id
    )

    return AdjustHitPointsResult(
        event_id=event_id,
        previous_hit_points=previous_hit_points,
        new_hit_points=new_hit_points,
        changed=True,
    )


def adjust_hit_points(
    engine: Engine,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    world_time_id: uuid.UUID,
    delta: int,
    campaign_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> AdjustHitPointsResult:
    """Applies `delta` (positive for healing, negative for non-combat
    damage) to `character_id`'s current hit points, clamped to
    `[0, maximum_hit_points]`, and records the change as a narrative
    event. Public convenience API: opens and commits its own transaction.
    See `_adjust_hit_points_impl()` for the composable form a caller with
    its own transaction (e.g. an API command endpoint) uses instead."""
    with engine.begin() as connection:
        return _adjust_hit_points_impl(
            connection,
            timeline_id=timeline_id,
            character_id=character_id,
            world_time_id=world_time_id,
            delta=delta,
            campaign_id=campaign_id,
            session_id=session_id,
            details=details,
            actor_user_id=actor_user_id,
        )


# ---------------------------------------------------------------------------
# set_temporary_hit_points
# ---------------------------------------------------------------------------

#: The inclusive upper bound of a temporary-hit-points value (plan P15-C20-S01 §3.3; the same bound as a delta).
MAX_TEMPORARY_HIT_POINTS = 10000


@dataclass(frozen=True)
class SetTemporaryHitPointsResult:
    event_id: uuid.UUID | None
    previous_temporary_hit_points: int
    new_temporary_hit_points: int
    changed: bool


def _set_temporary_hit_points_impl(
    connection: Connection,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    world_time_id: uuid.UUID,
    temporary_hit_points: int,
    expected_temporary_hit_points: int,
    campaign_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> SetTemporaryHitPointsResult:
    """Sets the route campaign's temporary hit points for `character_id` to exactly `temporary_hit_points`
    (0..`MAX_TEMPORARY_HIT_POINTS`; 0 clears) — P15-C20-S01-T01, plan §3.3, §3.5, R4. The same implementation serves
    the canonical GM route and, in a later task, the controller intent (ADR 0021 §2.8).

    An absolute set, never a delta, and no server rule stacks or keeps the higher value. The caller must say what it
    last read (`expected_temporary_hit_points`): the compare is on the temporary value alone, under the state row's
    `FOR UPDATE` lock, so two sets from the same read cannot both apply while a concurrent current-HP change never
    makes a set stale. A mismatch raises `StaleWriteError` (409 `stale_write`) and writes nothing; it carries no
    current value. The comparison runs before the no-op test, so a stale caller is always told.

    A missing state row is `CharacterStateNotInitializedError` after the lock; nothing is created. A set to the value
    already held is a no-op: no event, no effect, no row write. Current and maximum hit points and every other column
    are untouched. `last_event_id` moves to the new event, which is what makes a later correction reversible only
    while nothing else has changed the row."""
    if not 0 <= temporary_hit_points <= MAX_TEMPORARY_HIT_POINTS:
        raise SafeMessageError(f"temporary hit points {temporary_hit_points} out of range")
    validate_session_campaign(connection, campaign_id=campaign_id, session_id=session_id)

    world_id = _world_id_for_timeline(connection, timeline_id=timeline_id)
    _assert_character_in_world(connection, character_id=character_id, world_id=world_id)

    previous = connection.execute(
        text("""
            SELECT temporary_hit_points
            FROM campaign.campaign_character_state
            WHERE campaign_id = :campaign AND character_id = :character
            FOR UPDATE
        """),
        {"campaign": campaign_id, "character": character_id},
    ).scalar()
    if previous is None:
        raise CharacterStateNotInitializedError(
            f"character {character_id} has no state in campaign {campaign_id}"
        )
    previous_temporary_hit_points = int(previous)
    if previous_temporary_hit_points != expected_temporary_hit_points:
        raise StaleWriteError(
            f"character {character_id} temporary hit points are {previous_temporary_hit_points}, "
            f"not the expected {expected_temporary_hit_points}"
        )

    if temporary_hit_points == previous_temporary_hit_points:
        return SetTemporaryHitPointsResult(
            event_id=None,
            previous_temporary_hit_points=previous_temporary_hit_points,
            new_temporary_hit_points=temporary_hit_points,
            changed=False,
        )

    event_id = _insert_event_row(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        world_time_id=world_time_id,
        event_type_code="temporary_hit_points_set",
        name="Character temporary hit points set",
        details=details,
        campaign_id=campaign_id,
        session_id=session_id,
        participants=(EventParticipant(entity_id=character_id, role_code="actor"),),
    )

    connection.execute(
        text("""
            UPDATE campaign.campaign_character_state
            SET temporary_hit_points = :temporary, last_event_id = :event, updated_at = now()
            WHERE campaign_id = :campaign AND character_id = :character
        """),
        {
            "temporary": temporary_hit_points,
            "event": event_id,
            "campaign": campaign_id,
            "character": character_id,
        },
    )
    connection.execute(
        text("""
            INSERT INTO narrative.event_effects
                (event_id, target_entity_id, target_component, previous_value, new_value,
                 effective_world_time_id)
            VALUES (:event, :character, 'temporary_hit_points', :previous, :new, :world_time)
        """),
        {
            "event": event_id,
            "character": character_id,
            "previous": json.dumps(previous_temporary_hit_points),
            "new": json.dumps(temporary_hit_points),
            "world_time": world_time_id,
        },
    )
    record_effect_attributions(
        connection, event_id=event_id, campaign_id=campaign_id, actor_user_id=actor_user_id
    )

    return SetTemporaryHitPointsResult(
        event_id=event_id,
        previous_temporary_hit_points=previous_temporary_hit_points,
        new_temporary_hit_points=temporary_hit_points,
        changed=True,
    )


def set_temporary_hit_points(
    engine: Engine,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    world_time_id: uuid.UUID,
    temporary_hit_points: int,
    expected_temporary_hit_points: int,
    campaign_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> SetTemporaryHitPointsResult:
    """Sets `character_id`'s temporary hit points in the route campaign and records the change as a narrative event.
    Public convenience API: opens and commits its own transaction. See `_set_temporary_hit_points_impl()`."""
    with engine.begin() as connection:
        return _set_temporary_hit_points_impl(
            connection,
            timeline_id=timeline_id,
            character_id=character_id,
            world_time_id=world_time_id,
            temporary_hit_points=temporary_hit_points,
            expected_temporary_hit_points=expected_temporary_hit_points,
            campaign_id=campaign_id,
            session_id=session_id,
            details=details,
            actor_user_id=actor_user_id,
        )


# ---------------------------------------------------------------------------
# apply_character_condition / remove_character_condition
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ApplyCharacterConditionResult:
    event_id: uuid.UUID | None
    changed: bool


def _apply_character_condition_impl(
    connection: Connection,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    condition_id: uuid.UUID,
    world_time_id: uuid.UUID,
    campaign_id: uuid.UUID,
    source_description: str | None = None,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> ApplyCharacterConditionResult:
    """The actual work of `apply_character_condition()`, on a connection
    the caller already has open — see `_adjust_hit_points_impl`'s
    docstring for the composable-implementation/public-wrapper pattern
    this mirrors.

    `condition_id` (a real `rules.conditions` row), never a bare code:
    `rules.conditions.code` is unique only *per `ruleset_version_id`*
    (`ux_conditions_ruleset_version_code`), not globally, so a bare-code
    lookup with no ruleset scoping could resolve an arbitrary row from an
    unrelated ruleset — the same reasoning `dnd_ai.api.encounters.
    ResolveCombatTurnRequest.resulting_condition_id`/`.damage_type_id`
    already take a UUID rather than a code for this exact class of
    ruleset-scoped table. A nonexistent `condition_id` is rejected as a
    400 `validation_failed` (here, before the row lock, because the campaign table's V1 trigger
    would otherwise pre-empt the foreign key with a 500). One that exists but belongs to another ruleset version than the
    route campaign's pin is refused here with 400 `condition_ruleset_mismatch`
    (R3), after the world check and before the row lock; the campaign table's
    V1 trigger remains the database backstop.

    `campaign.campaign_character_conditions`' primary key is `(campaign_id,
    character_id, condition_id)` — at most one row per distinct condition in a campaign
    (no stacking; exhaustion stacking is represented on `character_state.
    exhaustion_level` instead, a different table this command does not
    touch). Applying a condition already applied is therefore a no-op —
    mirroring `enter_location`'s own "already there" idempotence — rather
    than an upsert that would silently overwrite `source_description`,
    or a hard rejection — neither fits "the caller asked for a state
    that's already true."""
    validate_session_campaign(connection, campaign_id=campaign_id, session_id=session_id)

    world_id = _world_id_for_timeline(connection, timeline_id=timeline_id)
    _assert_character_in_world(connection, character_id=character_id, world_id=world_id)

    definition_version = connection.execute(
        text("SELECT ruleset_version_id FROM rules.conditions WHERE condition_id = :condition"),
        {"condition": condition_id},
    ).scalar()
    if definition_version is None:
        # Today's answer for an unknown id (400 `validation_failed`, the body the foreign key's refusal maps to). The
        # campaign table's V1 trigger runs before that foreign key and would otherwise surface it as a 500.
        raise SafeMessageError(f"condition {condition_id} does not exist")
    pinned_version = connection.execute(
        text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :campaign"),
        {"campaign": campaign_id},
    ).scalar()
    if definition_version != pinned_version:
        raise ConditionRulesetMismatchError(
            f"condition {condition_id} is not of campaign {campaign_id}'s ruleset version"
        )

    existing = connection.execute(
        text("""
            SELECT 1 FROM campaign.campaign_character_conditions
            WHERE campaign_id = :campaign AND character_id = :character
              AND condition_id = :condition
            FOR UPDATE
        """),
        {"campaign": campaign_id, "character": character_id, "condition": condition_id},
    ).scalar()
    if existing is not None:
        return ApplyCharacterConditionResult(event_id=None, changed=False)

    event_id = _insert_event_row(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        world_time_id=world_time_id,
        event_type_code="condition_applied",
        name="Condition applied",
        details=details,
        campaign_id=campaign_id,
        session_id=session_id,
        participants=(EventParticipant(entity_id=character_id, role_code="actor"),),
    )

    connection.execute(
        text("""
            INSERT INTO campaign.campaign_character_conditions
                (campaign_id, timeline_id, character_id, condition_id, source_description,
                 last_event_id)
            VALUES (:campaign, :timeline, :character, :condition, :source, :event)
        """),
        {
            "campaign": campaign_id,
            "timeline": timeline_id,
            "character": character_id,
            "condition": condition_id,
            "source": source_description,
            "event": event_id,
        },
    )
    connection.execute(
        text("""
            INSERT INTO narrative.event_effects
                (event_id, target_entity_id, target_component, previous_value, new_value,
                 effective_world_time_id)
            VALUES (:event, :character, 'condition_id', NULL, :new, :world_time)
        """),
        {
            "event": event_id,
            "character": character_id,
            "new": json.dumps(str(condition_id)),
            "world_time": world_time_id,
        },
    )
    record_effect_attributions(
        connection, event_id=event_id, campaign_id=campaign_id, actor_user_id=actor_user_id
    )

    return ApplyCharacterConditionResult(event_id=event_id, changed=True)


def apply_character_condition(
    engine: Engine,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    condition_id: uuid.UUID,
    world_time_id: uuid.UUID,
    campaign_id: uuid.UUID,
    source_description: str | None = None,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> ApplyCharacterConditionResult:
    """Applies `condition_id` to `character_id`, recording the change as
    a narrative event. A no-op (see `_apply_character_condition_impl`'s
    docstring) if already applied. Public convenience API: opens and
    commits its own transaction. See `_apply_character_condition_impl()`
    for the composable form a caller with its own transaction uses
    instead."""
    with engine.begin() as connection:
        return _apply_character_condition_impl(
            connection,
            timeline_id=timeline_id,
            character_id=character_id,
            condition_id=condition_id,
            world_time_id=world_time_id,
            source_description=source_description,
            campaign_id=campaign_id,
            session_id=session_id,
            details=details,
            actor_user_id=actor_user_id,
        )


@dataclass(frozen=True)
class RemoveCharacterConditionResult:
    event_id: uuid.UUID | None
    changed: bool


def _remove_character_condition_impl(
    connection: Connection,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    condition_id: uuid.UUID,
    world_time_id: uuid.UUID,
    campaign_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> RemoveCharacterConditionResult:
    """The actual work of `remove_character_condition()`, on a connection
    the caller already has open. `condition_id`, not a bare code — see
    `_apply_character_condition_impl`'s own docstring for why. Removing a
    condition not currently applied is a no-op — the same "retry is a
    harmless no-op" idempotence `dnd_ai.commands.memberships.
    revoke_membership_role`'s own docstring establishes for its identical
    shape."""
    validate_session_campaign(connection, campaign_id=campaign_id, session_id=session_id)

    world_id = _world_id_for_timeline(connection, timeline_id=timeline_id)
    _assert_character_in_world(connection, character_id=character_id, world_id=world_id)

    existing = connection.execute(
        text("""
            SELECT 1 FROM campaign.campaign_character_conditions
            WHERE campaign_id = :campaign AND character_id = :character
              AND condition_id = :condition
            FOR UPDATE
        """),
        {"campaign": campaign_id, "character": character_id, "condition": condition_id},
    ).scalar()
    if existing is None:
        return RemoveCharacterConditionResult(event_id=None, changed=False)

    event_id = _insert_event_row(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        world_time_id=world_time_id,
        event_type_code="condition_removed",
        name="Condition removed",
        details=details,
        campaign_id=campaign_id,
        session_id=session_id,
        participants=(EventParticipant(entity_id=character_id, role_code="actor"),),
    )

    connection.execute(
        text("""
            DELETE FROM campaign.campaign_character_conditions
            WHERE campaign_id = :campaign AND character_id = :character
              AND condition_id = :condition
        """),
        {"campaign": campaign_id, "character": character_id, "condition": condition_id},
    )
    connection.execute(
        text("""
            INSERT INTO narrative.event_effects
                (event_id, target_entity_id, target_component, previous_value, new_value,
                 effective_world_time_id)
            VALUES (:event, :character, 'condition_id', :previous, NULL, :world_time)
        """),
        {
            "event": event_id,
            "character": character_id,
            "previous": json.dumps(str(condition_id)),
            "world_time": world_time_id,
        },
    )
    record_effect_attributions(
        connection, event_id=event_id, campaign_id=campaign_id, actor_user_id=actor_user_id
    )

    return RemoveCharacterConditionResult(event_id=event_id, changed=True)


def remove_character_condition(
    engine: Engine,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    condition_id: uuid.UUID,
    world_time_id: uuid.UUID,
    campaign_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> RemoveCharacterConditionResult:
    """Removes `condition_id` from `character_id`, recording the change
    as a narrative event. A no-op if not currently applied. Public
    convenience API: opens and commits its own transaction. See
    `_remove_character_condition_impl()` for the composable form a caller
    with its own transaction uses instead."""
    with engine.begin() as connection:
        return _remove_character_condition_impl(
            connection,
            timeline_id=timeline_id,
            character_id=character_id,
            condition_id=condition_id,
            world_time_id=world_time_id,
            campaign_id=campaign_id,
            session_id=session_id,
            details=details,
            actor_user_id=actor_user_id,
        )


# ---------------------------------------------------------------------------
# adjust_character_resource
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AdjustCharacterResourceResult:
    event_id: uuid.UUID | None
    previous_amount: int
    new_amount: int
    changed: bool


def _adjust_character_resource_impl(
    connection: Connection,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    resource_definition_id: uuid.UUID,
    delta: int,
    world_time_id: uuid.UUID,
    campaign_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> AdjustCharacterResourceResult:
    """The actual work of `adjust_character_resource()`, on a connection
    the caller already has open.

    `resource_definition_id`, never a bare code: `rules.
    resource_definitions.code` is unique only *per `ruleset_version_id`*
    (`ux_resource_definitions_ruleset_version_code`), not globally, the
    same reasoning `_apply_character_condition_impl`'s own docstring gives
    for `condition_id`.

    Raises `CharacterResourceNotTrackedError` when `character_id` has no
    existing `campaign.campaign_character_resources` row in `campaign_id`, the
    route campaign (P15-C18-S01-T02; the legacy timeline-keyed resources table (revision 021's `character_resources`) is never read or written), for
    `resource_definition_id` — see that error's own docstring for why
    there is no default this command could fall back to creating.

    `delta` may be positive (a resource restored — a long rest, a
    recharge) or negative (a resource spent); this module has no separate
    "use"/"restore" command, the same single-code reasoning as
    `adjust_hit_points`. The resulting `current_amount` is *not* clamped:
    a result below 0 or above the maximum is `CharacterResourceOutOfBoundsError`
    (400 `resource_out_of_bounds`, P15-C20-S02-T01), raised under the row lock
    before anything is written; the table's CHECK stays the backstop. A
    silently-clamping command would hide a caller's own arithmetic mistake (e.g.
    spending more of a resource than was actually available) instead of
    surfacing it."""
    validate_session_campaign(connection, campaign_id=campaign_id, session_id=session_id)

    world_id = _world_id_for_timeline(connection, timeline_id=timeline_id)
    _assert_character_in_world(connection, character_id=character_id, world_id=world_id)

    row = (
        connection.execute(
            text("""
                SELECT current_amount, maximum_amount FROM campaign.campaign_character_resources
                WHERE campaign_id = :campaign AND character_id = :character
                  AND resource_definition_id = :resource
                FOR UPDATE
            """),
            {
                "campaign": campaign_id,
                "character": character_id,
                "resource": resource_definition_id,
            },
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise CharacterResourceNotTrackedError(
            f"character {character_id} has no tracked resource {resource_definition_id} "
            f"in campaign {campaign_id}"
        )
    previous_amount = row["current_amount"]
    new_amount = previous_amount + delta
    if new_amount < 0 or new_amount > row["maximum_amount"]:
        # Refused, never clamped (C20-R10); nothing has been written and the message carries no amount.
        raise CharacterResourceOutOfBoundsError(
            f"resource {resource_definition_id} of {character_id}: {previous_amount} + {delta} "
            f"is outside 0..{row['maximum_amount']}"
        )

    if new_amount == previous_amount:
        return AdjustCharacterResourceResult(
            event_id=None,
            previous_amount=previous_amount,
            new_amount=new_amount,
            changed=False,
        )

    event_id = _insert_event_row(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        world_time_id=world_time_id,
        event_type_code="resource_adjusted",
        name="Character resource adjusted",
        details=details,
        campaign_id=campaign_id,
        session_id=session_id,
        participants=(EventParticipant(entity_id=character_id, role_code="actor"),),
    )

    connection.execute(
        text("""
            UPDATE campaign.campaign_character_resources
            SET current_amount = :amount, last_event_id = :event, updated_at = now()
            WHERE campaign_id = :campaign AND character_id = :character
              AND resource_definition_id = :resource
        """),
        {
            "amount": new_amount,
            "event": event_id,
            "campaign": campaign_id,
            "character": character_id,
            "resource": resource_definition_id,
        },
    )
    connection.execute(
        text("""
            INSERT INTO narrative.event_effects
                (event_id, target_entity_id, target_component, previous_value, new_value,
                 effective_world_time_id)
            VALUES (:event, :character, 'current_amount', :previous, :new, :world_time)
        """),
        {
            "event": event_id,
            "character": character_id,
            "previous": json.dumps(previous_amount),
            "new": json.dumps(new_amount),
            "world_time": world_time_id,
        },
    )
    record_effect_attributions(
        connection, event_id=event_id, campaign_id=campaign_id, actor_user_id=actor_user_id
    )

    return AdjustCharacterResourceResult(
        event_id=event_id,
        previous_amount=previous_amount,
        new_amount=new_amount,
        changed=True,
    )


def track_character_resource(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    resource_definition_id: uuid.UUID,
    maximum_amount: int,
    current_amount: int | None = None,
) -> None:
    """Begins tracking `resource_definition_id` for `character_id` in `campaign_id` (P15-C18-S01-T02; owner decision
    OD-C18-1, option (a); plan §3.5).

    **Internal and administrative.** There is no route. Its callers are the development-data script and tests, and
    they are responsible for authorization, as with any `_impl`. It records no event and leaves `last_event_id` NULL,
    like `initialize_character_state`: the row is a starting state, not a change. `current_amount` defaults to
    `maximum_amount`; the bounds (`current <= maximum`, both non-negative) come from the table's CHECK and domain.

    Checks the world (the character belongs to the campaign's world) and the version (the definition belongs to the
    campaign's pin, else `ResourceRulesetMismatchError`, 400 `resource_ruleset_mismatch`; an unknown definition id is
    a plain 400 `validation_failed`, which the campaign table's V1 trigger would otherwise make a 500). An existing
    row is `CharacterResourceAlreadyTrackedError` (409) and nothing is written; it never overwrites. It takes no
    campaign row lock beyond the insert's own key: two concurrent trackers of one resource serialize on that key."""
    timeline_id = connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :campaign"),
        {"campaign": campaign_id},
    ).scalar_one()
    world_id = _world_id_for_timeline(connection, timeline_id=timeline_id)
    _assert_character_in_world(connection, character_id=character_id, world_id=world_id)

    definition_version = connection.execute(
        text(
            "SELECT ruleset_version_id FROM rules.resource_definitions "
            "WHERE resource_definition_id = :resource"
        ),
        {"resource": resource_definition_id},
    ).scalar()
    if definition_version is None:
        raise SafeMessageError(f"resource definition {resource_definition_id} does not exist")
    pinned_version = connection.execute(
        text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :campaign"),
        {"campaign": campaign_id},
    ).scalar()
    if definition_version != pinned_version:
        raise ResourceRulesetMismatchError(
            f"resource {resource_definition_id} is not of campaign {campaign_id}'s ruleset version"
        )

    inserted = connection.execute(
        text("""
            INSERT INTO campaign.campaign_character_resources
                (campaign_id, timeline_id, character_id, resource_definition_id, current_amount,
                 maximum_amount)
            VALUES (:campaign, :timeline, :character, :resource, :current, :maximum)
            ON CONFLICT (campaign_id, character_id, resource_definition_id) DO NOTHING
            RETURNING character_id
        """),
        {
            "campaign": campaign_id,
            "timeline": timeline_id,
            "character": character_id,
            "resource": resource_definition_id,
            "current": maximum_amount if current_amount is None else current_amount,
            "maximum": maximum_amount,
        },
    ).scalar()
    if inserted is None:
        raise CharacterResourceAlreadyTrackedError(
            f"campaign {campaign_id} already tracks {resource_definition_id} for {character_id}"
        )


def adjust_character_resource(
    engine: Engine,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    resource_definition_id: uuid.UUID,
    delta: int,
    world_time_id: uuid.UUID,
    campaign_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
    details: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> AdjustCharacterResourceResult:
    """Applies `delta` (positive to restore, negative to spend) to
    `character_id`'s `resource_definition_id` amount, recording the
    change as a narrative event. Public convenience API: opens and
    commits its own transaction. See `_adjust_character_resource_impl()`
    for the composable form a caller with its own transaction uses
    instead."""
    with engine.begin() as connection:
        return _adjust_character_resource_impl(
            connection,
            timeline_id=timeline_id,
            character_id=character_id,
            resource_definition_id=resource_definition_id,
            delta=delta,
            world_time_id=world_time_id,
            campaign_id=campaign_id,
            session_id=session_id,
            details=details,
            actor_user_id=actor_user_id,
        )
