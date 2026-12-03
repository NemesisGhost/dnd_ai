"""Grant and revoke player-character authoring delegations (P15-C13-S02-T02; ADR 0021 §4.2-§4.3, OD-5, OD-C13-8).

Both commands are authoring-scope writers on the request transaction, with a final R01 check at the route:

1. `lock_authoring_scope` with `world.canon.review` (the delegation authority): the world `FOR SHARE`, the caller's
   role rows, membership and account, the campaign, then campaign `canon.edit` and the world capability, each
   registered on the plan.
2. The grant only: every further world capability its operations need (`world.canon.edit`), resolved under the same
   world lock and registered the same way, so nobody delegates more than they hold.
3. The character's entity row `FOR UPDATE`, the anchor that serializes every grant and revoke of that character.
   A character of another world (or none) is the same 404 as a missing one; a non-player character is refused.
4. The character's delegation rows to the route campaign `FOR UPDATE`, in id order.
5. The writes: one row per newly delegated operation, or the revocation pair.

Authority is always judged before the character is resolved, so a caller without it learns nothing about the
character. The route writes one audit row per row written, then finalizes the plan as its last statement.

Idempotent by state: a live row for the same (character, campaign, operation) is a no-op; revoking a revoked row
is a no-op. Neither writes or audits anything. T02 changes no authorization: nothing reads delegations to decide
authoring until the P15-C13-S02-T03 cutover. Creator, kind, first campaign, `player_user_id` and audit never
create a delegation.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Connection, text

from dnd_ai.domain.authoring import WorldAuthorityRequiredError
from dnd_ai.domain.authoring_delegations import (
    DELEGATION_AUTHORITY,
    AuthoringDelegationNotFoundError,
    AuthoringDelegationTargetNotPlayerCharacterError,
    normalize_operations,
    normalize_reason,
    required_world_capabilities,
)
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.queries.world_authority import resolve_world_authority

from ._content import (
    EntityNotFoundError,
    lock_authoring_scope,
    lock_entities,
    register_authoring_requirements,
)

PLAYER_CHARACTER = "player_character"


@dataclass(frozen=True)
class DelegationRow:
    character_authoring_delegation_id: uuid.UUID
    operation: str
    granted_at: datetime
    created: bool


@dataclass(frozen=True)
class GrantResult:
    character_id: uuid.UUID
    campaign_id: uuid.UUID
    world_id: uuid.UUID
    delegations: tuple[DelegationRow, ...]
    reason: str

    @property
    def granted(self) -> bool:
        return any(row.created for row in self.delegations)


@dataclass(frozen=True)
class RevokeResult:
    character_authoring_delegation_id: uuid.UUID
    character_id: uuid.UUID
    campaign_id: uuid.UUID
    world_id: uuid.UUID
    operation: str
    revoked: bool
    revoked_at: datetime


def _operation_codes(connection: Connection) -> dict[uuid.UUID, str]:
    """The operation vocabulary by id, read without a lock (it never changes at run time)."""
    return {
        row.authoring_operation_id: row.code
        for row in connection.execute(
            text("SELECT authoring_operation_id, code FROM character.authoring_operations")
        )
    }


def _lock_player_character(
    connection: Connection, *, world_id: uuid.UUID, character_id: uuid.UUID
) -> None:
    """The character's entity row `FOR UPDATE` (the anchor), then the refusal if it is not a player character."""
    locked = lock_entities(connection, world_id=world_id, update_ids=[character_id])
    target = locked.get(character_id)
    if target is None:
        raise EntityNotFoundError(f"character {character_id} is not on this campaign's world")
    is_player_character = target.entity_type_code == PLAYER_CHARACTER and bool(
        connection.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM character.player_characters "
                "WHERE player_character_id = :c)"
            ),
            {"c": character_id},
        ).scalar()
    )
    if not is_player_character:
        raise AuthoringDelegationTargetNotPlayerCharacterError(f"{character_id} is not a PC")


def _require_world_capability(
    connection: Connection,
    *,
    plan: AuthorizationPlan,
    actor_user_id: uuid.UUID,
    campaign_id: uuid.UUID,
    world_id: uuid.UUID,
    world_capability: str,
) -> None:
    """One further world capability, judged exactly as `lock_authoring_scope` judges its own: under the world
    `FOR SHARE` the scope already holds, then registered on the plan for the final check."""
    authority = resolve_world_authority(connection, user_id=actor_user_id, world_id=world_id)
    if authority is None or not authority.has_capability(world_capability):
        raise WorldAuthorityRequiredError(
            f"user {actor_user_id} lacks {world_capability} on world {world_id}"
        )
    register_authoring_requirements(
        connection,
        plan,
        actor_user_id=actor_user_id,
        campaign_id=campaign_id,
        world_id=world_id,
        world_capability=world_capability,
    )


def grant_character_authoring_delegation(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    operations: list[str],
    reason: str,
    plan: AuthorizationPlan,
) -> GrantResult:
    """Delegate `operations` on the player character to the route campaign: one row per operation that has no
    live row yet. Raises `KeyError` for an operation outside the closed set (the route refuses it first)."""
    requested = normalize_operations(operations)
    cleaned = normalize_reason(reason)
    capabilities = required_world_capabilities(requested)
    scope = lock_authoring_scope(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_capability=DELEGATION_AUTHORITY,
        plan=plan,
    )
    for capability in capabilities[1:]:
        _require_world_capability(
            connection,
            plan=plan,
            actor_user_id=actor_user_id,
            campaign_id=campaign_id,
            world_id=scope.world_id,
            world_capability=capability,
        )
    _lock_player_character(connection, world_id=scope.world_id, character_id=character_id)
    codes = _operation_codes(connection)
    live = {
        codes[row.authoring_operation_id]: row
        for row in connection.execute(
            text("""
                SELECT character_authoring_delegation_id, authoring_operation_id, granted_at,
                       revoked_at
                FROM character.character_authoring_delegations
                WHERE character_id = :c AND campaign_id = :a
                ORDER BY character_authoring_delegation_id
                FOR UPDATE
            """),
            {"c": character_id, "a": campaign_id},
        )
        if row.revoked_at is None
    }
    rows: list[DelegationRow] = []
    for operation in requested:
        existing = live.get(operation)
        if existing is not None:
            rows.append(
                DelegationRow(
                    character_authoring_delegation_id=existing.character_authoring_delegation_id,
                    operation=operation,
                    granted_at=existing.granted_at,
                    created=False,
                )
            )
            continue
        inserted = connection.execute(
            text("""
                INSERT INTO character.character_authoring_delegations
                    (character_id, campaign_id, authoring_operation_id, granted_by_user_id, reason)
                VALUES (:c, :a,
                        (SELECT authoring_operation_id FROM character.authoring_operations
                         WHERE code = :op AND is_active),
                        :u, :reason)
                RETURNING character_authoring_delegation_id, granted_at
            """),
            {
                "c": character_id,
                "a": campaign_id,
                "op": operation,
                "u": actor_user_id,
                "reason": cleaned,
            },
        ).one()
        rows.append(
            DelegationRow(
                character_authoring_delegation_id=inserted.character_authoring_delegation_id,
                operation=operation,
                granted_at=inserted.granted_at,
                created=True,
            )
        )
    return GrantResult(
        character_id=character_id,
        campaign_id=campaign_id,
        world_id=scope.world_id,
        delegations=tuple(rows),
        reason=cleaned,
    )


def revoke_character_authoring_delegation(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    delegation_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    reason: str,
    plan: AuthorizationPlan,
) -> RevokeResult:
    """Revoke one delegation of the player character to the route campaign. The row is kept (history); the
    revocation pair is set once. An already-revoked row is a no-op. The reason is the route's audit row's."""
    normalize_reason(reason)
    scope = lock_authoring_scope(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_capability=DELEGATION_AUTHORITY,
        plan=plan,
    )
    _lock_player_character(connection, world_id=scope.world_id, character_id=character_id)
    row = connection.execute(
        text("""
            SELECT authoring_operation_id, revoked_at
            FROM character.character_authoring_delegations
            WHERE character_authoring_delegation_id = :d AND character_id = :c AND campaign_id = :a
            FOR UPDATE
        """),
        {"d": delegation_id, "c": character_id, "a": campaign_id},
    ).one_or_none()
    if row is None:
        raise AuthoringDelegationNotFoundError(f"delegation {delegation_id} not found")
    operation = _operation_codes(connection)[row.authoring_operation_id]
    if row.revoked_at is not None:
        return RevokeResult(
            character_authoring_delegation_id=delegation_id,
            character_id=character_id,
            campaign_id=campaign_id,
            world_id=scope.world_id,
            operation=operation,
            revoked=False,
            revoked_at=row.revoked_at,
        )
    revoked_at = connection.execute(
        text("""
            UPDATE character.character_authoring_delegations
            SET revoked_by_user_id = :u, revoked_at = now()
            WHERE character_authoring_delegation_id = :d
            RETURNING revoked_at
        """),
        {"u": actor_user_id, "d": delegation_id},
    ).scalar_one()
    return RevokeResult(
        character_authoring_delegation_id=delegation_id,
        character_id=character_id,
        campaign_id=campaign_id,
        world_id=scope.world_id,
        operation=operation,
        revoked=True,
        revoked_at=revoked_at,
    )
