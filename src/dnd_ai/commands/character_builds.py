"""Character builds, build activation, and starting state (Phase 15 checkpoint 15.2B-2).

Decision D-9 (option a): a build is an immutable mechanical snapshot, so there is
no edit command. `create_character_build` writes one build and all its children in
one transaction, validated against the campaign's pinned ruleset version.
`initialize_character_state` creates the character's `campaign.campaign_character_state` row
in the route campaign (administrative: no event, `last_event_id` NULL, origin `initialized`), once.
`activate_character_build` selects the active build in that campaign's row only:

- the *first* activation, when the state row has no build and no event has touched
  it, is administrative (`last_event_id` stays NULL);
- every later activation records a `character_build_activated` event and a
  `narrative.event_effects` row (`character_build_id`, previous -> new) and sets
  `last_event_id`, atomically with the state write.

Activation refuses a build of another ruleset version than the campaign's pin (X4, 400
`build_ruleset_mismatch`), after the build is found to be the character's and before the state
row lock, so the refusal writes nothing (P15-C14-S01-T01).

Campaign-keyed (P15-C17-S01-T02; ADR 0021 §3.5 and §3.7, A-1). Both commands write only the route campaign's
`campaign.campaign_character_state` row, keyed `(campaign_id, character_id)`; the
legacy timeline-keyed state row (revision 021's `character_state` table) is never read or written. A character initialized in another campaign on the same
timeline is uninitialized here. The lock order is unchanged: the campaign row lock replaces the legacy row lock.

Scope and authority (P15-C14-S01-T02; ADR 0021 §5 under A-1; OD-C14-1; plan §3.2). A build is `world_shared` or
`campaign` (only its origin campaign lists, reads and activates it), with its creator; all immutable. Any active
character entity of the world takes builds and state, whatever its kind. Creating a build is the C13 per-character rule
for a player character (`create_build_world_shared` / `create_build_campaign`: stewardship, a live
`build_create_campaign_scoped` delegation for a `campaign` build, or the origin campaign before first publication) and
stewardship (`world.canon.edit`) for any other character. Activation and starting state need the player character to be
visible through the route campaign. A refused character gets the answer of an unknown id: 403 `world_authority_required`
on create to a caller without the world capability (which an unknown id needs there too), otherwise 400
`build_character_invalid`. A `campaign` build is refused activation (409 `campaign_build_activation_requires_isolation`)
until campaign-keyed state exists (P15-C15 G1): its timeline state row would make it active for every campaign there.

Optimistic token for an activation: `expected_active_build_id` (the build the
caller saw as active, or NULL), compared under the state row's `FOR UPDATE` lock,
so two concurrent activations from the same view cannot both succeed.

Lock order: operation scope (world, membership rows, account, campaign `FOR
SHARE`), the character's entity row `FOR SHARE`, then the character's state row
`FOR UPDATE` (activation and initialization only).
"""

import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, replace

from sqlalchemy import Connection, text

from dnd_ai.domain.authoring import StaleWriteError, WorldAuthorityRequiredError
from dnd_ai.domain.authoring_responsibility import (
    CREATE_BUILD_CAMPAIGN,
    CREATE_BUILD_WORLD_SHARED,
)
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.character_builds import (
    BUILD_COMPONENT,
    BUILD_ELIGIBLE_TYPE_CODES,
    BUILD_EVENT_ACTIVATED,
    BUILD_SCOPE_CAMPAIGN,
    BUILD_SCOPE_WORLD_SHARED,
    TARGET_KIND_FIELD,
    BuildAlreadyActiveError,
    BuildInput,
    BuildNotFoundError,
    BuildOptionNotAvailableError,
    BuildRulesetMismatchError,
    BuildScope,
    CampaignBuildActivationRequiresIsolationError,
    CharacterNotPublishedError,
    CharacterStateExistsError,
    CharacterStateMissingError,
    ClockRequiredError,
    normalize_build,
    normalize_hit_points,
    unknown_character,
)
from dnd_ai.domain.data_classification import audit_change, audit_initial
from dnd_ai.domain.world_authority import WORLD_CANON_EDIT
from dnd_ai.queries.campaign_clock import resolve_effective_clock
from dnd_ai.queries.character_authoring import PLAYER_CHARACTER, player_character_facts
from dnd_ai.queries.world_authority import resolve_world_authority

from ._content import LockedContent, lock_entities, register_authoring_requirements
from ._effect_attribution import record_effect_attributions
from ._operations import OperationScope, lock_operation_scope
from .character_authoring import REFERENCE_VISIBLE, require_character_action
from .events import EventParticipant, _insert_event_row


@dataclass(frozen=True)
class BuildResult:
    character_id: uuid.UUID
    world_id: uuid.UUID
    character_build_id: uuid.UUID
    changed_fields: Mapping[str, object]
    event_id: uuid.UUID | None = None


def _lock_character(
    connection: Connection, scope: OperationScope, character_id: uuid.UUID
) -> LockedContent | None:
    """The character's entity row `FOR SHARE` (which every lifecycle transition and delegation grant or revoke waits
    on), or `None` when the id is not a character entity of the world."""
    locked = lock_entities(connection, world_id=scope.world_id, share_ids=[character_id])
    character = locked.get(character_id)
    if character is None or character.entity_type_code not in BUILD_ELIGIBLE_TYPE_CODES:
        return None
    return character


def _require_active(character: LockedContent | None, character_id: uuid.UUID) -> LockedContent:
    if character is None or character.lifecycle_status != "active":
        raise unknown_character(character_id)
    return character


def _require_player_character_action(
    connection: Connection,
    plan: AuthorizationPlan,
    *,
    action: str,
    scope: OperationScope,
    actor_user_id: uuid.UUID,
    character: LockedContent,
) -> None:
    """The C13 per-character decision for a player character, at the status locked above; nothing for another kind."""
    if character.entity_type_code != PLAYER_CHARACTER:
        return
    facts = player_character_facts(
        connection, world_id=scope.world_id, character_id=character.entity_id
    )
    assert facts is not None  # the type never changes and the row is locked
    require_character_action(
        connection,
        plan,
        action=action,
        campaign_id=scope.campaign_id,
        world_id=scope.world_id,
        actor_user_id=actor_user_id,
        facts=replace(facts, canon_status=character.canon_status),
        unknown=unknown_character,
    )


def _lock_visible_character(
    connection: Connection,
    plan: AuthorizationPlan,
    *,
    scope: OperationScope,
    actor_user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> LockedContent:
    """Activation and starting state: an active character entity, visible through the route campaign."""
    character = _lock_character(connection, scope, character_id)
    if character is not None:
        _require_player_character_action(
            connection,
            plan,
            action=REFERENCE_VISIBLE,
            scope=scope,
            actor_user_id=actor_user_id,
            character=character,
        )
    return _require_active(character, character_id)


def _lock_creatable_character(
    connection: Connection,
    plan: AuthorizationPlan,
    *,
    scope: OperationScope,
    actor_user_id: uuid.UUID,
    character_id: uuid.UUID,
    build_scope: BuildScope,
) -> LockedContent:
    """Creation: the C13 rule for a player character; stewardship (`world.canon.edit`) for any other id, asked
    before the id is judged, so an unknown id and a hidden player character answer a caller alike."""
    character = _lock_character(connection, scope, character_id)
    if character is not None and character.entity_type_code == PLAYER_CHARACTER:
        _require_player_character_action(
            connection,
            plan,
            action=(
                CREATE_BUILD_CAMPAIGN
                if build_scope == BUILD_SCOPE_CAMPAIGN
                else CREATE_BUILD_WORLD_SHARED
            ),
            scope=scope,
            actor_user_id=actor_user_id,
            character=character,
        )
    else:
        register_authoring_requirements(
            connection,
            plan,
            actor_user_id=actor_user_id,
            campaign_id=scope.campaign_id,
            world_id=scope.world_id,
            world_capability=WORLD_CANON_EDIT,
        )
        authority = resolve_world_authority(
            connection, user_id=actor_user_id, world_id=scope.world_id
        )
        if authority is None or not authority.has_capability(WORLD_CANON_EDIT):
            raise WorldAuthorityRequiredError(
                f"user {actor_user_id} lacks {WORLD_CANON_EDIT} on world {scope.world_id}"
            )
    return _require_active(character, character_id)


def _campaign_ruleset_version(connection: Connection, campaign_id: uuid.UUID) -> uuid.UUID:
    value = connection.execute(
        text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
        {"c": campaign_id},
    ).scalar()
    assert isinstance(value, uuid.UUID)
    return value


def _require_in_ruleset(
    connection: Connection,
    *,
    table: str,
    column: str,
    ids: list[uuid.UUID],
    ruleset_version_id: uuid.UUID,
) -> dict[uuid.UUID, uuid.UUID | None]:
    """Every id exists in `rules.<table>`, is canon, and belongs to the version.
    Returns `{id: class_id-or-None}` for tables that have a class link (subclasses,
    features) so callers can check consistency; one non-disclosing error."""
    wanted = set(ids)
    if not wanted:
        return {}
    extra = ", t.class_id" if table in {"subclasses", "features"} else ", NULL AS class_id"
    rows = connection.execute(
        text(f"""
            SELECT t.{column} AS id{extra}
            FROM rules.{table} t
            JOIN core.canon_statuses cs ON cs.canon_status_id = t.canon_status_id
            WHERE t.{column} = ANY(CAST(:ids AS uuid[]))
              AND t.ruleset_version_id = :rv
              AND cs.code = 'canon'
        """),  # noqa: S608 -- table and column are closed literals from this module
        {"ids": list(wanted), "rv": ruleset_version_id},
    ).all()
    found = {row.id: row.class_id for row in rows}
    if set(found) != wanted:
        raise BuildOptionNotAvailableError(f"{table}: {len(wanted - set(found))} unavailable")
    return found


def _validate_rules(
    connection: Connection, build: BuildInput, ruleset_version_id: uuid.UUID
) -> None:
    abilities = [a for a, _ in build.ability_scores]
    abilities += [
        p.saving_throw_ability_id for p in build.proficiencies if p.saving_throw_ability_id
    ]
    abilities += [s.spellcasting_ability_id for s in build.spellcasting]
    _require_in_ruleset(
        connection,
        table="abilities",
        column="ability_id",
        ids=abilities,
        ruleset_version_id=ruleset_version_id,
    )
    classes = [c.class_id for c in build.class_levels]
    classes += [s.class_id for s in build.spellcasting if s.class_id is not None]
    _require_in_ruleset(
        connection,
        table="classes",
        column="class_id",
        ids=classes,
        ruleset_version_id=ruleset_version_id,
    )
    subclass_owner = _require_in_ruleset(
        connection,
        table="subclasses",
        column="subclass_id",
        ids=[c.subclass_id for c in build.class_levels if c.subclass_id is not None],
        ruleset_version_id=ruleset_version_id,
    )
    for c in build.class_levels:
        if c.subclass_id is not None and subclass_owner[c.subclass_id] != c.class_id:
            raise BuildOptionNotAvailableError("subclass does not belong to the class")
    _require_in_ruleset(
        connection,
        table="skills",
        column="skill_id",
        ids=[p.skill_id for p in build.proficiencies if p.skill_id is not None],
        ruleset_version_id=ruleset_version_id,
    )
    _require_in_ruleset(
        connection,
        table="spells",
        column="spell_id",
        ids=[
            spell
            for s in build.spellcasting
            for spell in (*s.known_spell_ids, *s.prepared_spell_ids)
        ],
        ruleset_version_id=ruleset_version_id,
    )
    _require_in_ruleset(
        connection,
        table="features",
        column="feature_id",
        ids=list(build.feature_ids),
        ruleset_version_id=ruleset_version_id,
    )
    type_ids = [p.proficiency_type_id for p in build.proficiencies]
    _require_in_ruleset(
        connection,
        table="proficiency_types",
        column="proficiency_type_id",
        ids=type_ids,
        ruleset_version_id=ruleset_version_id,
    )
    if type_ids:
        kind_rows = connection.execute(
            text(
                "SELECT proficiency_type_id, target_kind FROM rules.proficiency_types "
                "WHERE proficiency_type_id = ANY(CAST(:ids AS uuid[]))"
            ),
            {"ids": type_ids},
        ).all()
        kinds: dict[uuid.UUID, str] = {row[0]: str(row[1]) for row in kind_rows}
        for p in build.proficiencies:
            field_name = TARGET_KIND_FIELD[kinds[p.proficiency_type_id]]
            if getattr(p, field_name) is None:
                raise BuildOptionNotAvailableError("proficiency target does not match its type")


def create_character_build(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    character_id: uuid.UUID,
    build: BuildInput,
    build_scope: BuildScope,
    plan: AuthorizationPlan,
) -> BuildResult:
    """`build_scope` is the scope the route resolved (an explicit request value, or its default); it is honored or
    refused, never substituted."""
    normalized = normalize_build(build)
    scope = lock_operation_scope(
        connection, campaign_id=campaign_id, actor_user_id=actor_user_id, plan=plan
    )
    _lock_creatable_character(
        connection,
        plan,
        scope=scope,
        actor_user_id=actor_user_id,
        character_id=character_id,
        build_scope=build_scope,
    )
    ruleset_version_id = _campaign_ruleset_version(connection, campaign_id)
    _validate_rules(connection, normalized, ruleset_version_id)

    origin_campaign_id = campaign_id if build_scope == BUILD_SCOPE_CAMPAIGN else None
    build_id = connection.execute(
        text("""
            INSERT INTO character.character_builds
                (character_id, ruleset_version_id, label, build_scope_id, origin_campaign_id,
                 created_by_user_id)
            VALUES (:c, :rv, :label,
                    (SELECT build_scope_id FROM character.build_scopes WHERE code = :scope),
                    :origin, :creator)
            RETURNING character_build_id
        """),
        {
            "c": character_id,
            "rv": ruleset_version_id,
            "label": normalized.label,
            "scope": build_scope,
            "origin": origin_campaign_id,
            "creator": actor_user_id,
        },
    ).scalar()
    assert isinstance(build_id, uuid.UUID)
    for ability_id, score in normalized.ability_scores:
        connection.execute(
            text(
                "INSERT INTO character.character_ability_scores "
                "(character_build_id, ability_id, score) VALUES (:b, :a, :s)"
            ),
            {"b": build_id, "a": ability_id, "s": score},
        )
    for cl in normalized.class_levels:
        connection.execute(
            text(
                "INSERT INTO character.character_class_levels "
                "(character_build_id, class_id, subclass_id, level) VALUES (:b, :c, :s, :l)"
            ),
            {"b": build_id, "c": cl.class_id, "s": cl.subclass_id, "l": cl.level},
        )
    for p in normalized.proficiencies:
        connection.execute(
            text("""
                INSERT INTO character.character_proficiencies
                    (character_build_id, proficiency_type_id, skill_id,
                     saving_throw_ability_id, target_label, is_expertise)
                VALUES (:b, :t, :sk, :st, :tl, :ex)
            """),
            {
                "b": build_id,
                "t": p.proficiency_type_id,
                "sk": p.skill_id,
                "st": p.saving_throw_ability_id,
                "tl": p.target_label,
                "ex": p.is_expertise,
            },
        )
    for feature_id in normalized.feature_ids:
        connection.execute(
            text(
                "INSERT INTO character.character_features (character_build_id, feature_id) "
                "VALUES (:b, :f)"
            ),
            {"b": build_id, "f": feature_id},
        )
    for s in normalized.spellcasting:
        profile_id = connection.execute(
            text(
                "INSERT INTO character.character_spellcasting_profiles "
                "(character_build_id, class_id, spellcasting_ability_id) VALUES (:b, :c, :a) "
                "RETURNING character_spellcasting_profile_id"
            ),
            {"b": build_id, "c": s.class_id, "a": s.spellcasting_ability_id},
        ).scalar()
        for table, spells in (
            ("character_known_spells", s.known_spell_ids),
            ("character_prepared_spells", s.prepared_spell_ids),
        ):
            for spell_id in spells:
                connection.execute(
                    text(
                        f"INSERT INTO character.{table} "  # noqa: S608 -- closed literals
                        "(character_spellcasting_profile_id, spell_id) VALUES (:p, :s)"
                    ),
                    {"p": profile_id, "s": spell_id},
                )
    return BuildResult(
        character_id=character_id,
        world_id=scope.world_id,
        character_build_id=build_id,
        changed_fields=audit_initial(
            {
                "ruleset_version_id": str(ruleset_version_id),
                "build_scope": build_scope,
                "origin_campaign_id": None
                if origin_campaign_id is None
                else str(origin_campaign_id),
                "label": normalized.label,
                "ability_count": len(normalized.ability_scores),
                "class_level_count": len(normalized.class_levels),
                "proficiency_count": len(normalized.proficiencies),
                "feature_count": len(normalized.feature_ids),
                "spellcasting_count": len(normalized.spellcasting),
                "spell_count": sum(
                    len(p.known_spell_ids) + len(p.prepared_spell_ids)
                    for p in normalized.spellcasting
                ),
            }
        ),
    )


def _lock_state(
    connection: Connection, campaign_id: uuid.UUID, character_id: uuid.UUID
) -> tuple[uuid.UUID | None, uuid.UUID | None] | None:
    """`(active build id, last_event_id)` of the character's state row in the campaign,
    locked `FOR UPDATE`, or `None` when the character is uninitialized there."""
    row = connection.execute(
        text("""
            SELECT character_build_id, last_event_id FROM campaign.campaign_character_state
            WHERE campaign_id = :campaign AND character_id = :c FOR UPDATE
        """),
        {"campaign": campaign_id, "c": character_id},
    ).one_or_none()
    return None if row is None else (row.character_build_id, row.last_event_id)


def initialize_character_state(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    character_id: uuid.UUID,
    maximum_hit_points: int,
    current_hit_points: int | None = None,
    plan: AuthorizationPlan,
) -> BuildResult:
    current, maximum = normalize_hit_points(current_hit_points, maximum_hit_points)
    scope = lock_operation_scope(
        connection, campaign_id=campaign_id, actor_user_id=actor_user_id, plan=plan
    )
    _lock_visible_character(
        connection, plan, scope=scope, actor_user_id=actor_user_id, character_id=character_id
    )
    inserted = connection.execute(
        text("""
            INSERT INTO campaign.campaign_character_state
                (campaign_id, timeline_id, character_id, current_hit_points, maximum_hit_points,
                 origin_id)
            VALUES (:campaign, :t, :c, :cur, :max,
                    (SELECT mechanical_state_origin_id FROM campaign.mechanical_state_origins
                     WHERE code = 'initialized'))
            ON CONFLICT (campaign_id, character_id) DO NOTHING
            RETURNING character_id
        """),
        {
            "campaign": campaign_id,
            "t": scope.timeline_id,
            "c": character_id,
            "cur": current,
            "max": maximum,
        },
    ).scalar()
    if inserted is None:
        raise CharacterStateExistsError(f"state of {character_id} exists")
    return BuildResult(
        character_id=character_id,
        world_id=scope.world_id,
        character_build_id=character_id,  # unused for state; kept for one result shape
        changed_fields=audit_initial(
            {"current_hit_points": current, "maximum_hit_points": maximum}
        ),
    )


def activate_character_build(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    character_id: uuid.UUID,
    character_build_id: uuid.UUID,
    expected_active_build_id: uuid.UUID | None,
    plan: AuthorizationPlan,
) -> BuildResult:
    scope = lock_operation_scope(
        connection, campaign_id=campaign_id, actor_user_id=actor_user_id, plan=plan
    )
    character = _lock_visible_character(
        connection, plan, scope=scope, actor_user_id=actor_user_id, character_id=character_id
    )
    # Another campaign's `campaign` build is not found here, exactly as an unknown id (plan §3.2).
    build_row = connection.execute(
        text("""
            SELECT b.ruleset_version_id, s.code AS build_scope
            FROM character.character_builds b
            JOIN character.build_scopes s ON s.build_scope_id = b.build_scope_id
            WHERE b.character_build_id = :b AND b.character_id = :c
              AND (s.code = :shared OR b.origin_campaign_id = :campaign)
        """),
        {
            "b": character_build_id,
            "c": character_id,
            "shared": BUILD_SCOPE_WORLD_SHARED,
            "campaign": campaign_id,
        },
    ).one_or_none()
    if build_row is None:
        raise BuildNotFoundError(f"build {character_build_id} is not {character_id}'s here")
    if build_row.ruleset_version_id != _campaign_ruleset_version(connection, campaign_id):
        # X4: the build and the campaign pin are both immutable, so no lock is needed; refused
        # before the state row lock, so nothing is written.
        raise BuildRulesetMismatchError(f"build {character_build_id} is from another version")
    if build_row.build_scope == BUILD_SCOPE_CAMPAIGN:
        # The transitional guard (rules foundations §5.1 (a+C)). It stays until P15-C17-S02-T02 lifts it, once
        # every precondition in the C17 plan §3.6 holds (the legacy write block among them).
        raise CampaignBuildActivationRequiresIsolationError(
            f"build {character_build_id} is campaign-scoped"
        )
    state = _lock_state(connection, campaign_id, character_id)
    if state is None:
        raise CharacterStateMissingError(f"{character_id} has no state in {campaign_id}")
    active, last_event = state
    if active != expected_active_build_id:
        raise StaleWriteError(f"the active build of {character_id} changed")
    if active == character_build_id:
        raise BuildAlreadyActiveError(f"{character_build_id} is already active")

    changed = {
        BUILD_COMPONENT: audit_change(
            BUILD_COMPONENT,
            None if active is None else str(active),
            str(character_build_id),
        )
    }
    if active is None and last_event is None:
        # The first activation is the administrative baseline (no event).
        connection.execute(
            text("""
                UPDATE campaign.campaign_character_state SET character_build_id = :b
                WHERE campaign_id = :campaign AND character_id = :c
            """),
            {"b": character_build_id, "campaign": campaign_id, "c": character_id},
        )
        return BuildResult(
            character_id=character_id,
            world_id=scope.world_id,
            character_build_id=character_build_id,
            changed_fields=changed,
        )

    if character.canon_status != "canon":
        raise CharacterNotPublishedError(f"{character_id} is {character.canon_status}")
    world_time_id = _clock_time(connection, scope)
    event_id = _insert_event_row(
        connection,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        world_time_id=world_time_id,
        event_type_code=BUILD_EVENT_ACTIVATED,
        name="A character build was activated",
        campaign_id=campaign_id,
        participants=(EventParticipant(entity_id=character_id, role_code="actor"),),
    )
    connection.execute(
        text("""
            INSERT INTO narrative.event_effects
                (event_id, target_entity_id, target_component, previous_value, new_value,
                 effective_world_time_id)
            VALUES (:e, :c, :component, CAST(:previous AS jsonb), CAST(:new AS jsonb), :time)
        """),
        {
            "e": event_id,
            "c": character_id,
            "component": BUILD_COMPONENT,
            "previous": None if active is None else json.dumps(str(active)),
            "new": json.dumps(str(character_build_id)),
            "time": world_time_id,
        },
    )
    record_effect_attributions(
        connection, event_id=event_id, campaign_id=campaign_id, actor_user_id=actor_user_id
    )
    connection.execute(
        text("""
            UPDATE campaign.campaign_character_state
            SET character_build_id = :b, last_event_id = :e, updated_at = now()
            WHERE campaign_id = :campaign AND character_id = :c
        """),
        {"b": character_build_id, "e": event_id, "campaign": campaign_id, "c": character_id},
    )
    return BuildResult(
        character_id=character_id,
        world_id=scope.world_id,
        character_build_id=character_build_id,
        changed_fields=changed,
        event_id=event_id,
    )


def _clock_time(connection: Connection, scope: OperationScope) -> uuid.UUID:
    """The world time an activation event is recorded at: the campaign's effective
    clock. Without one, the campaign has no recorded time and the caller is told
    to set the clock first."""
    effective = resolve_effective_clock(connection, timeline_id=scope.timeline_id)
    if effective is None:
        raise ClockRequiredError("the campaign clock is not set")
    return effective.world_time_id
