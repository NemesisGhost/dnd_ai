"""The controller edit of a character's campaign player profile (P15-C12-S01-T02, plan sections 2 and 5).

A live controller of the character (a live, in-effect control assignment whose matrix entry holds
`character.edit_player_profile`, and no whole-character deny) writes the eleven D13 fields. This module is the
**only** writer of `campaign.character_player_profiles` and `campaign.character_player_profile_versions` in `src/`.

**The edit rule is not a controller operation.** It never consults `CONTROLLER_OPERATIONS` and never extends that
allow-list (ADR 0021 section 2.8); it needs no `canon.edit`, and no role, relationship type or resource grant can
confer it.

**Locks, in order** (plan 2.5, the order the A5c copy and C11's writers already imply): the shared prefix of
`lock_authoring_scope` (world, the actor's role rows, membership, account, the plan's campaign evidence, the campaign
`FOR KEY SHARE`, lifecycle checks), then the character's `core.entities` row `FOR SHARE`, then the caller's live
assignment rows for this character `FOR SHARE`, then a **fresh** `resolve_access_context` and the edit rule on it
(never a context resolved before the waits), then the profile head `FOR UPDATE`, or the insert race. The route also
registers the same decision as a requirement of its `AuthorizationPlan`, judged once more by `plan.finalize` after
the last write. No clock lock is taken: the campaign clock a dated assignment is judged against is read by the
authority statement, and a clock change committed after the final statement does not retract an edit (plan 2.6,
the R-D1 instant residual, documented and not tested).

**Merge semantics** (plan 2.4): the token comes first (`stale_write` in both directions, `player_profile_missing`),
then an omitted field keeps its value, an explicit `null` or blank text clears it, and a result equal to the current
version writes nothing. A write bumps the head's `row_version` (the trigger) and adds one complete version attributed
to the editing membership. Profile text never reaches an error message, an audit row or a receipt.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, text

from dnd_ai.domain.access import AccessContext, AuthoritySnapshot, resolve_access_context
from dnd_ai.domain.authoring import CampaignNotAuthorizedError, StaleWriteError
from dnd_ai.domain.authorization import AuthorizationPlan, Requirement
from dnd_ai.domain.authorization_requirements import judged_requirement
from dnd_ai.domain.organization_authoring import normalize_optional_text
from dnd_ai.domain.player_profiles import (
    PLAYER_PROFILE_FIELDS,
    PLAYER_PROFILE_TEXT_MAX_LENGTH,
    PlayerProfileEditDeniedError,
    PlayerProfileMissingError,
    may_edit_player_profile_as_controller,
    may_read_player_profile,
)
from dnd_ai.domain.public_profiles import PublicProfileNotFoundError, whole_character_denied

from ._content import lock_campaign_actor_prefix
from .character_public_profile import _character_row, _require_canon_and_active

_HEAD = "campaign.character_player_profiles"
_VERSIONS = "campaign.character_player_profile_versions"


@dataclass(frozen=True)
class ControllerProfileScope:
    world_id: uuid.UUID
    access: AccessContext


@dataclass(frozen=True)
class EditPlayerProfileResult:
    """`character_player_profile_id` and `row_version` are `None` only for a creation that set nothing (no profile
    exists and none was written). `changed_fields` holds codes, never text."""

    character_player_profile_id: uuid.UUID | None
    character_id: uuid.UUID
    row_version: int | None
    created: bool
    changed: bool
    changed_fields: tuple[str, ...]


def controller_edit_refusal(access: AccessContext, character_id: uuid.UUID) -> BaseException | None:
    """The edit rule (RC-3), judged on one `AccessContext`: `None` when it holds, otherwise the exact refusal. A
    whole-character deny removes the character (404). A caller without a live controller assignment of the character
    gets 403 `player_profile_edit_denied` when they can still read the profile (a GM) and the generic 404 otherwise."""
    if whole_character_denied(access, character_id):
        return PublicProfileNotFoundError(f"character {character_id} is not visible")
    if may_edit_player_profile_as_controller(access, character_id):
        return None
    if may_read_player_profile(access, character_id):
        return PlayerProfileEditDeniedError(f"editing {character_id} is denied")
    return PublicProfileNotFoundError(f"character {character_id} is not visible")


def controller_edit_requirement(actor_user_id: uuid.UUID, character_id: uuid.UUID) -> Requirement:
    """The edit rule as a requirement of the request's `AuthorizationPlan` (judged over the fresh final snapshot, which
    carries the caller's in-effect assignments). It reads no table the profile commands write."""

    def decide(snapshot: AuthoritySnapshot) -> BaseException | None:
        access = snapshot.access
        if access is None:
            return CampaignNotAuthorizedError(f"user {actor_user_id} has no access")
        return controller_edit_refusal(access, character_id)

    return judged_requirement("player_profile.controller_edit", decide)


def require_may_edit_player_profile(
    connection: Connection,
    *,
    access: AccessContext,
    character_id: uuid.UUID,
    plan: AuthorizationPlan,
) -> None:
    """The route's pre-check and the command's fresh re-judgement: raise the edit rule's refusal, otherwise register
    the decision with `plan` for the final check. Before the idempotency lookup, so a caller who lost control cannot
    replay a stored edit."""
    refusal = controller_edit_refusal(access, character_id)
    if refusal is not None:
        raise refusal
    requirement = controller_edit_requirement(access.user_id, character_id)
    # The command re-judges once more under its locks and registers nothing twice.
    if requirement.name not in {registered.name for registered in plan.requirements}:
        plan.require(connection, requirement)


def lock_controller_profile_scope(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    plan: AuthorizationPlan,
) -> ControllerProfileScope:
    """Lock and re-authorize a controller profile edit (plan 2.5). Requires no `canon.edit`."""
    world_id = lock_campaign_actor_prefix(
        connection, campaign_id=campaign_id, actor_user_id=actor_user_id, plan=plan
    )
    character = _character_row(
        connection, world_id=world_id, character_id=character_id, lock_clause="FOR SHARE"
    )
    membership_id = connection.execute(
        text("""
            SELECT campaign_membership_id FROM security.campaign_memberships
            WHERE campaign_id = :c AND user_id = :u AND ended_at IS NULL
        """),
        {"c": campaign_id, "u": actor_user_id},
    ).scalar()
    if membership_id is not None:
        # The caller's live assignment rows for this character, re-read under lock. A revocation or replacement
        # (C11's writers take these rows FOR UPDATE, after the entity) serializes against this edit here.
        connection.execute(
            text("""
                SELECT membership_character_relationship_id
                FROM security.membership_character_relationships
                WHERE campaign_membership_id = :m AND character_id = :ch
                  AND campaign_id = :c AND is_control_assignment AND revoked_at IS NULL
                ORDER BY membership_character_relationship_id
                FOR SHARE
            """),
            {"m": membership_id, "ch": character_id, "c": campaign_id},
        ).all()
    # A fresh context, never one resolved before the waits above (ADR 0021 section 2.8).
    access = resolve_access_context(connection, user_id=actor_user_id, campaign_id=campaign_id)
    if access is None:
        raise CampaignNotAuthorizedError(f"user {actor_user_id} has no access to {campaign_id}")
    require_may_edit_player_profile(connection, access=access, character_id=character_id, plan=plan)
    _require_canon_and_active(character, character_id)
    return ControllerProfileScope(world_id=world_id, access=access)


def edit_character_player_profile(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    expected_row_version: int | None,
    fields: dict[str, str | None],
    plan: AuthorizationPlan,
) -> EditPlayerProfileResult:
    """Creates or updates the character's player profile in the campaign.

    `fields` holds only the fields the request named (a code left out is untouched; `None` or blank text clears).
    `expected_row_version` is the head version the caller read, or `None` for "there is no profile yet". Raises
    `StaleWriteError`, `PlayerProfileMissingError` and the scope's refusals; a refusal writes nothing."""
    unknown = set(fields) - set(PLAYER_PROFILE_FIELDS)
    if unknown:
        raise ValueError(f"unknown player-profile fields: {sorted(unknown)}")
    clean = {
        name: normalize_optional_text(value, field=name, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
        for name, value in fields.items()
    }
    scope = lock_controller_profile_scope(
        connection,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        plan=plan,
    )
    editor = scope.access.campaign_membership_id

    head = connection.execute(
        text(f"""
            SELECT character_player_profile_id, row_version
            FROM {_HEAD}
            WHERE campaign_id = :campaign AND character_id = :character
            FOR UPDATE
        """),  # noqa: S608 - the table name is a module constant
        {"campaign": campaign_id, "character": character_id},
    ).one_or_none()

    if head is None:
        # 1. The token first: an integer names a profile that is not there.
        if expected_row_version is not None:
            raise PlayerProfileMissingError(f"{character_id} has no player profile")
        # A missing profile counts as all-null, so a creation that sets nothing writes nothing.
        changed = tuple(code for code in PLAYER_PROFILE_FIELDS if clean.get(code) is not None)
        if not changed:
            return EditPlayerProfileResult(None, character_id, None, False, False, ())
        inserted = connection.execute(
            text(f"""
                INSERT INTO {_HEAD} (campaign_id, character_id)
                VALUES (:campaign, :character)
                ON CONFLICT (campaign_id, character_id) DO NOTHING
                RETURNING character_player_profile_id, row_version
            """),  # noqa: S608
            {"campaign": campaign_id, "character": character_id},
        ).one_or_none()
        if inserted is None:
            # Another request created the profile first (we waited on its unique-index entry).
            raise StaleWriteError(f"the player profile of {character_id} already exists")
        _insert_version(
            connection,
            profile_id=inserted.character_player_profile_id,
            campaign_id=campaign_id,
            character_id=character_id,
            row_version=int(inserted.row_version),
            editor_membership_id=editor,
            state={code: clean.get(code) for code in PLAYER_PROFILE_FIELDS},
        )
        return EditPlayerProfileResult(
            inserted.character_player_profile_id,
            character_id,
            int(inserted.row_version),
            True,
            True,
            changed,
        )

    # 1. The token first, before any comparison: `None` when a profile exists is as stale as an old number.
    if expected_row_version is None or int(head.row_version) != expected_row_version:
        raise StaleWriteError(f"the player profile of {character_id} is at {head.row_version}")
    columns = ", ".join(PLAYER_PROFILE_FIELDS)
    current = connection.execute(
        text(f"""
            SELECT {columns} FROM {_VERSIONS}
            WHERE character_player_profile_id = :profile AND profile_row_version = :version
        """),  # noqa: S608 - the columns are the eleven fixed codes
        {"profile": head.character_player_profile_id, "version": int(head.row_version)},
    ).one()
    state = {code: current._mapping[code] for code in PLAYER_PROFILE_FIELDS}
    changed = tuple(
        code for code in PLAYER_PROFILE_FIELDS if code in clean and clean[code] != state[code]
    )
    if not changed:
        return EditPlayerProfileResult(
            head.character_player_profile_id, character_id, int(head.row_version), False, False, ()
        )
    new_version = connection.execute(
        text(f"""
            UPDATE {_HEAD} SET updated_at = now()
            WHERE character_player_profile_id = :profile
            RETURNING row_version
        """),  # noqa: S608
        {"profile": head.character_player_profile_id},
    ).scalar_one()
    _insert_version(
        connection,
        profile_id=head.character_player_profile_id,
        campaign_id=campaign_id,
        character_id=character_id,
        row_version=int(new_version),
        editor_membership_id=editor,
        state={
            code: clean[code] if code in clean else state[code] for code in PLAYER_PROFILE_FIELDS
        },
    )
    return EditPlayerProfileResult(
        head.character_player_profile_id, character_id, int(new_version), False, True, changed
    )


def _insert_version(
    connection: Connection,
    *,
    profile_id: uuid.UUID,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    row_version: int,
    editor_membership_id: uuid.UUID,
    state: dict[str, str | None],
) -> None:
    columns = ", ".join(PLAYER_PROFILE_FIELDS)
    placeholders = ", ".join(f":f_{code}" for code in PLAYER_PROFILE_FIELDS)
    connection.execute(
        text(f"""
            INSERT INTO {_VERSIONS} (
                character_player_profile_id, campaign_id, character_id, profile_row_version,
                edited_by_campaign_membership_id, {columns})
            VALUES (:profile, :campaign, :character, :row_version, :editor, {placeholders})
        """),  # noqa: S608 - the columns are the eleven fixed codes
        {
            "profile": profile_id,
            "campaign": campaign_id,
            "character": character_id,
            "row_version": row_version,
            "editor": editor_membership_id,
            **{f"f_{code}": state[code] for code in PLAYER_PROFILE_FIELDS},
        },
    )
