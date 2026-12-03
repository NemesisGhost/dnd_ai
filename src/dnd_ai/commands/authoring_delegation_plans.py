"""Grant and revoke player-character authoring delegations as unkeyed pre-write plans (P15-C13-S02-T03).

T02 stored delegations through post-write routes. At the T03 cutover the R01 final-check snapshot reads them
(`dnd_ai.domain.access.AUTHORITY_READER_TABLES` names `character.character_authoring_delegations`), and a post-write
route may not write a table its own final check reads (ACCESS_CONTROL, "Authorization timing and the final check").
So both routes are **pre-write**: every lock and refusal precedes `plan.finalize`, and every write is a declared step
after it. Both are **keyed-optional** (`R01_KEYED_PRE_WRITE_ROUTES`), keeping T02's receipt contract (correction of
review finding F-1): a keyed request reserves its key first; a replay is judged by the route's requirements at a fresh
instant (`finalize`) and then returns the stored minimal receipt **without running any effect**, so a retry after an
intervening revocation never re-grants; the same key with another body is the idempotency conflict. A reserved request
completes its receipt as a declared `Exactly(1)` step. An unkeyed request uses the unkeyed declaration and is idempotent
by state (a live triple is a no-op; a revoked row is a no-op).

## Authority (unchanged from T02; ADR 0021 §4.3, OD-5)

Route-campaign `canon.edit` and world `world.canon.review`, plus `world.canon.edit` when a granted operation needs it.
They are judged by `lock_authoring_scope` before the character is resolved (a caller without them learns nothing about
it) and registered on the plan, so `finalize` judges them again at one fresh instant, after every lock wait and before
any write. Neither route's requirements read delegations or origins: a grant never authorizes its own request, and a
revocation cannot remove the authority its own final check needs (self-revocation is ordinary: the revoker keeps
stewardship, which is what revoking requires).

## Lock sequence

1. The authoring prefix (`lock_campaign_actor_prefix`): world `FOR SHARE`, the caller's role rows, membership and
   account, the campaign `FOR KEY SHARE`.
2. `CHARACTER_ANCHOR_LOCK`: the character's `core.entities` row `FOR UPDATE`, bound to the campaign's world. Every
   writer of a character's delegations and every lifecycle transition and identity edit of it take this row first, so
   they serialize per character (a 404 when it is not on this world; the 409 when it is not a player character).
3. `CHARACTER_ROW_LOCK`: `character.characters` `FOR KEY SHARE` (the delegation's character foreign key).
4. Grant: `LIVE_DELEGATIONS_LOCK` (the character's live delegations to this campaign, `FOR UPDATE`), then
   `OPERATION_LOCK` once per operation to insert (`character.authoring_operations` `FOR KEY SHARE`; its evidence is the
   set of operations owed, `PerEvidenceRow`). Revoke: `REVOKE_DELEGATION_LOCK` (the named delegation while live).
5. `CAMPAIGN_KEY_SHARE_LOCK` (the delegation's campaign foreign key).

| Branch | Writes |
|---|---|
| grant, every requested operation already live | none (the operation lock ran once with no candidate: empty evidence) |
| grant, otherwise | one `INSERT_DELEGATION` per owed operation (`PerEvidenceRow`), one `GRANT_AUDIT` per inserted row (`PerConfirmedRow`) |
| revoke, live | `REVOKE_DELEGATION` (`EachLockedRow(complete=True)`), `REVOKE_AUDIT` (`PerEvidence`) |
| revoke, already revoked | none |
"""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Connection, bindparam, func, insert, select, text, update

from dnd_ai.domain.authoring import WorldAuthorityRequiredError
from dnd_ai.domain.authoring_delegations import (
    DELEGATION_AUTHORITY,
    GRANT_COMMAND_NAME,
    REVOKE_COMMAND_NAME,
    AuthoringDelegationNotFoundError,
    AuthoringDelegationTargetNotPlayerCharacterError,
    normalize_operations,
    normalize_reason,
    required_world_capabilities,
)
from dnd_ai.domain.authorization import AuthorizationPlan, ReservationDeclarations
from dnd_ai.domain.authorization_steps import (
    EachLockedRow,
    Event,
    FkBinding,
    KeyBind,
    PerConfirmedRow,
    PerEvidence,
    PerEvidenceRow,
    PreLock,
    PreWriteDeclaration,
    TriggerPin,
    UniqueWait,
    WriteStep,
)
from dnd_ai.persistence.tables.audit import change_log
from dnd_ai.persistence.tables.characters import (
    authoring_operations,
    character_authoring_delegations,
    characters,
)
from dnd_ai.persistence.tables.core import entities
from dnd_ai.queries.world_authority import resolve_world_authority

from ._content import (
    EntityNotFoundError,
    lock_authoring_scope,
    register_authoring_requirements,
)
from ._pre_write_steps import (
    CAMPAIGN_KEY_SHARE_LOCK,
    CHANGE_LOG_ACTION_FK,
    CHANGE_LOG_ACTOR_FK,
    CHANGE_LOG_UNLOCKED_FK_TARGETS,
    RECEIPT_LOCK,
    RECEIPT_STEP,
    fk_of,
    receipt_params,
)
from ._shared import lookup_id
from .membership_role_plans import _IMMUTABLE, _pin

dl = character_authoring_delegations
ao = authoring_operations

PLAYER_CHARACTER = "player_character"

#: "No candidate": never a valid v4 id, so `OPERATION_LOCK` bound to it matches nothing (empty evidence).
_NO_CANDIDATE = uuid.UUID(int=0)

# -- triggers (revision 153), pinned by name, timing, events and function source hash ------------------------------

DELEGATION_TRIGGERS: frozenset[TriggerPin] = frozenset(
    {
        _pin(
            "tr_character_authoring_delegations_enforce_immutable",
            *_IMMUTABLE,
            events=frozenset({Event.UPDATE}),
            args=(
                "character_authoring_delegation_id",
                "character_id",
                "campaign_id",
                "authoring_operation_id",
                "granted_by_user_id",
                "granted_at",
                "reason",
            ),
        ),
        _pin(
            "tr_character_authoring_delegations_revocation_once",
            "character",
            "enforce_authoring_delegation_revocation_once",
            "50d651550dda9f02cee35965c0b7c284",
            events=frozenset({Event.UPDATE}),
        ),
        _pin(
            "tr_character_authoring_delegations_enforce_world",
            "character",
            "enforce_authoring_campaign_world",
            "718f972f57d81212ad7012629c9ab3dc",
            args=("campaign_id",),
        ),
    }
)

# -- locks ------------------------------------------------------------------------------------------------------------

#: The character's root row, `FOR UPDATE`, only on this world (bound `character`, `world`): the per-character anchor.
CHARACTER_ANCHOR_LOCK = PreLock(
    "authoring_delegation_character_anchor",
    select(entities.c.entity_id)
    .where(entities.c.entity_id == bindparam("character"))
    .where(entities.c.world_id == bindparam("world"))
    .with_for_update(),
)
#: `character.characters`, `FOR KEY SHARE` (the delegation's character foreign key; bound `character`).
CHARACTER_ROW_LOCK = PreLock(
    "authoring_delegation_character_row",
    select(characters.c.character_id)
    .where(characters.c.character_id == bindparam("character"))
    .with_for_update(read=True, key_share=True),
)
#: The character's live delegations to this campaign, `FOR UPDATE` (bound `character`, `campaign`).
LIVE_DELEGATIONS_LOCK = PreLock(
    "authoring_delegation_live_rows",
    select(dl.c.character_authoring_delegation_id)
    .where(dl.c.character_id == bindparam("character"))
    .where(dl.c.campaign_id == bindparam("campaign"))
    .where(dl.c.revoked_at.is_(None))
    .order_by(dl.c.character_authoring_delegation_id)
    .with_for_update(),
)
#: One operation to delegate, `FOR KEY SHARE` (the delegation's operation foreign key; bound `operation`). Its merged
#: evidence is exactly the operations this grant owes an INSERT for.
OPERATION_LOCK = PreLock(
    "authoring_delegation_operation",
    select(ao.c.authoring_operation_id)
    .where(ao.c.authoring_operation_id == bindparam("operation"))
    .with_for_update(read=True, key_share=True),
)
#: The named delegation of this character and campaign while live, `FOR UPDATE` (bound `delegation`, `character`,
#: `campaign`).
REVOKE_DELEGATION_LOCK = PreLock(
    "authoring_delegation_revoke_row",
    select(dl.c.character_authoring_delegation_id)
    .where(dl.c.character_authoring_delegation_id == bindparam("delegation"))
    .where(dl.c.character_id == bindparam("character"))
    .where(dl.c.campaign_id == bindparam("campaign"))
    .where(dl.c.revoked_at.is_(None))
    .with_for_update(),
)

# -- steps ------------------------------------------------------------------------------------------------------------

_RACE_TESTS = "tests/database/test_character_authoring_delegation_races.py::"


def _audit_values(command: str) -> dict[str, Any]:
    return {
        "change_action_id": bindparam("action"),
        "schema_name": "character",
        "table_name": "character_authoring_delegations",
        "record_id": bindparam("record"),
        "entity_id": bindparam("entity"),
        "world_id": bindparam("world"),
        "actor_user_id": bindparam("actor"),
        "correlation_id": bindparam("correlation"),
        "command_name": command,
        "changed_fields": bindparam("changed"),
        "reason": bindparam("why"),
    }


_AUDIT_BINDS = frozenset({"record", "entity", "world", "correlation", "changed", "why"})

_OPERATION_FK = FkBinding(
    fk_of(dl, "authoring_operation_id"),
    (KeyBind(dl.c.authoring_operation_id, "operation"),),
    OPERATION_LOCK,
)
INSERT_DELEGATION = WriteStep(
    name="insert_authoring_delegation",
    statement=insert(dl)
    .values(
        character_id=bindparam("character"),
        campaign_id=bindparam("campaign"),
        authoring_operation_id=bindparam("operation"),
        granted_by_user_id=bindparam("granter"),
        reason=bindparam("reason"),
    )
    .returning(dl.c.character_authoring_delegation_id),
    cardinality=PerEvidenceRow(OPERATION_LOCK, _OPERATION_FK),
    fks=(
        FkBinding(
            fk_of(dl, "character_id"),
            (KeyBind(dl.c.character_id, "character"),),
            CHARACTER_ROW_LOCK,
        ),
        FkBinding(
            fk_of(dl, "campaign_id"),
            (KeyBind(dl.c.campaign_id, "campaign"),),
            CAMPAIGN_KEY_SHARE_LOCK,
        ),
        _OPERATION_FK,
        FkBinding(
            fk_of(dl, "granted_by_user_id"),
            (KeyBind(dl.c.granted_by_user_id, "granter"),),
            None,
        ),
    ),
    value_binds=frozenset({"reason"}),
    unique_waits=frozenset(
        {
            UniqueWait(
                "character.ux_character_authoring_delegations_live",
                _RACE_TESTS + "test_d3_two_concurrent_grants_of_one_triple_leave_one_live_row",
            )
        }
    ),
    triggers=frozenset(t for t in DELEGATION_TRIGGERS if Event.INSERT in t.events),
)
GRANT_AUDIT = WriteStep(
    name="audit_authoring_delegation_granted",
    statement=insert(change_log)
    .values(**_audit_values(GRANT_COMMAND_NAME))
    .returning(change_log.c.change_log_id),
    cardinality=PerConfirmedRow(INSERT_DELEGATION, "record"),
    fks=(CHANGE_LOG_ACTION_FK, CHANGE_LOG_ACTOR_FK),
    value_binds=_AUDIT_BINDS,
)
REVOKE_DELEGATION = WriteStep(
    name="revoke_authoring_delegation",
    statement=update(dl)
    .where(dl.c.character_authoring_delegation_id == bindparam("delegation"))
    .values(
        revoked_by_user_id=bindparam("revoker"),
        revoked_at=func.pg_catalog.clock_timestamp(),
    )
    .returning(dl.c.character_authoring_delegation_id),
    cardinality=EachLockedRow(complete=True),
    target=(KeyBind(dl.c.character_authoring_delegation_id, "delegation"),),
    target_lock=REVOKE_DELEGATION_LOCK,
    fks=(
        FkBinding(
            fk_of(dl, "revoked_by_user_id"),
            (KeyBind(dl.c.revoked_by_user_id, "revoker"),),
            None,
        ),
    ),
    # Setting `revoked_at` *leaves* the partial live index (`WHERE revoked_at IS NULL`): the new row version has no index
    # entry, so the step never waits for a competitor's key (pinned by the named test).
    unique_waits=frozenset(
        {
            UniqueWait(
                "character.ux_character_authoring_delegations_live",
                _RACE_TESTS
                + "test_a_revocation_leaving_the_live_index_never_waits_for_a_competing_insert",
            )
        }
    ),
    triggers=DELEGATION_TRIGGERS,
)
REVOKE_AUDIT = WriteStep(
    name="audit_authoring_delegation_revoked",
    statement=insert(change_log)
    .values(**_audit_values(REVOKE_COMMAND_NAME))
    .returning(change_log.c.change_log_id),
    cardinality=PerEvidence(REVOKE_DELEGATION_LOCK),
    fks=(CHANGE_LOG_ACTION_FK, CHANGE_LOG_ACTOR_FK),
    value_binds=_AUDIT_BINDS,
)

_GRANT_LOCKS = (
    CHARACTER_ANCHOR_LOCK,
    CHARACTER_ROW_LOCK,
    LIVE_DELEGATIONS_LOCK,
    OPERATION_LOCK,
    CAMPAIGN_KEY_SHARE_LOCK,
)
_REVOKE_LOCKS = (
    CHARACTER_ANCHOR_LOCK,
    CHARACTER_ROW_LOCK,
    REVOKE_DELEGATION_LOCK,
    CAMPAIGN_KEY_SHARE_LOCK,
)
#: The unkeyed declarations (no receipt).
GRANT_DECLARATION = PreWriteDeclaration(
    locks=_GRANT_LOCKS,
    steps=(INSERT_DELEGATION, GRANT_AUDIT),
    unlocked_fk_targets=CHANGE_LOG_UNLOCKED_FK_TARGETS,
)
REVOKE_DECLARATION = PreWriteDeclaration(
    locks=_REVOKE_LOCKS,
    steps=(REVOKE_DELEGATION, REVOKE_AUDIT),
    unlocked_fk_targets=CHANGE_LOG_UNLOCKED_FK_TARGETS,
)
#: What a keyed-optional route's plan chooses from (`R01_KEYED_PRE_WRITE_ROUTES`): a reserved request also locks its
#: reservation row last and completes it (`RECEIPT_STEP`, `Exactly(1)`); a replay is `REPLAY_DECLARATION` (no step).
GRANT_DECLARATIONS = ReservationDeclarations(
    reserved=PreWriteDeclaration(
        locks=(*_GRANT_LOCKS, RECEIPT_LOCK),
        steps=(INSERT_DELEGATION, GRANT_AUDIT, RECEIPT_STEP),
        unlocked_fk_targets=CHANGE_LOG_UNLOCKED_FK_TARGETS,
    ),
    unkeyed=GRANT_DECLARATION,
)
REVOKE_DECLARATIONS = ReservationDeclarations(
    reserved=PreWriteDeclaration(
        locks=(*_REVOKE_LOCKS, RECEIPT_LOCK),
        steps=(REVOKE_DELEGATION, REVOKE_AUDIT, RECEIPT_STEP),
        unlocked_fk_targets=CHANGE_LOG_UNLOCKED_FK_TARGETS,
    ),
    unkeyed=REVOKE_DECLARATION,
)

# -- prepare (every lock, read and refusal, before `finalize`) --------------------------------------------------------


@dataclass(frozen=True)
class DelegationRow:
    character_authoring_delegation_id: uuid.UUID | None
    operation: str
    created: bool


@dataclass(frozen=True)
class GrantPrepared:
    world_id: uuid.UUID
    action_id: uuid.UUID
    reason: str
    #: Every requested operation, in `AUTHORING_OPERATIONS` order, with its live row when one exists.
    existing: tuple[tuple[str, uuid.UUID | None], ...]
    #: The operations owed an INSERT, with their lookup ids (the operation lock's evidence).
    owed: tuple[tuple[str, uuid.UUID], ...]


@dataclass(frozen=True)
class RevokePrepared:
    world_id: uuid.UUID
    action_id: uuid.UUID
    reason: str
    delegation_id: uuid.UUID
    operation: str
    #: Whether the delegation was live under its lock (a revocation is owed).
    live: bool


def _anchor_player_character(
    connection: Connection,
    plan: AuthorizationPlan,
    *,
    world_id: uuid.UUID,
    character_id: uuid.UUID,
) -> None:
    """Steps 2-3: the anchor (404 when not on this world), the player-character check (409), the characters row."""
    if not plan.lock(
        connection, CHARACTER_ANCHOR_LOCK, {"character": character_id, "world": world_id}
    ):
        raise EntityNotFoundError(f"character {character_id} is not on this campaign's world")
    is_player_character = bool(
        connection.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1 FROM core.entities e
                    JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
                    JOIN character.player_characters pc ON pc.player_character_id = e.entity_id
                    WHERE e.entity_id = :c AND et.code = :pc_type
                )
            """),
            {"c": character_id, "pc_type": PLAYER_CHARACTER},
        ).scalar()
    )
    if not is_player_character:
        raise AuthoringDelegationTargetNotPlayerCharacterError(f"{character_id} is not a PC")
    plan.lock(connection, CHARACTER_ROW_LOCK, {"character": character_id})


def _operation_ids(connection: Connection) -> dict[str, uuid.UUID]:
    """The active operation vocabulary by code (seed data; it never changes at run time)."""
    return {
        str(row.code): row.authoring_operation_id
        for row in connection.execute(
            text(
                "SELECT code, authoring_operation_id FROM character.authoring_operations WHERE is_active"
            )
        )
    }


def prepare_grant(
    connection: Connection,
    plan: AuthorizationPlan,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    operations: list[str],
    reason: str,
    reservation_id: uuid.UUID | None = None,
) -> GrantPrepared:
    requested = normalize_operations(operations)
    cleaned = normalize_reason(reason)
    scope = lock_authoring_scope(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_capability=DELEGATION_AUTHORITY,
        plan=plan,
    )
    for capability in required_world_capabilities(requested)[1:]:
        authority = resolve_world_authority(
            connection, user_id=actor_user_id, world_id=scope.world_id
        )
        if authority is None or not authority.has_capability(capability):
            raise WorldAuthorityRequiredError(
                f"user {actor_user_id} lacks {capability} on world {scope.world_id}"
            )
        register_authoring_requirements(
            connection,
            plan,
            actor_user_id=actor_user_id,
            campaign_id=campaign_id,
            world_id=scope.world_id,
            world_capability=capability,
        )
    _anchor_player_character(connection, plan, world_id=scope.world_id, character_id=character_id)
    live_ids = [
        key[0]
        for key in plan.lock(
            connection, LIVE_DELEGATIONS_LOCK, {"character": character_id, "campaign": campaign_id}
        )
    ]
    live: dict[str, uuid.UUID] = {}
    if live_ids:
        live = {
            str(row.code): row.character_authoring_delegation_id
            for row in connection.execute(
                text("""
                    SELECT d.character_authoring_delegation_id, ao.code
                    FROM character.character_authoring_delegations d
                    JOIN character.authoring_operations ao
                      ON ao.authoring_operation_id = d.authoring_operation_id
                    WHERE d.character_authoring_delegation_id = ANY(:ids)
                """),
                {"ids": live_ids},
            )
        }
    ids = _operation_ids(connection)
    owed = tuple((op, ids[op]) for op in requested if op not in live)
    for _op, operation_id in owed:
        plan.lock(connection, OPERATION_LOCK, {"operation": operation_id})
    if not owed:
        plan.lock(connection, OPERATION_LOCK, {"operation": _NO_CANDIDATE})
    plan.lock(connection, CAMPAIGN_KEY_SHARE_LOCK, {"campaign": campaign_id})
    if reservation_id is not None:
        plan.lock(connection, RECEIPT_LOCK, {"receipt": reservation_id})
    return GrantPrepared(
        world_id=scope.world_id,
        action_id=lookup_id(connection, "audit", "change_actions", "change_action_id", "created"),
        reason=cleaned,
        existing=tuple((op, live.get(op)) for op in requested),
        owed=owed,
    )


def write_grant(
    connection: Connection,
    plan: AuthorizationPlan,
    prepared: GrantPrepared,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    correlation_id: str | None,
) -> tuple[DelegationRow, ...]:
    """The declared writes, after `finalize`, in declaration order: one INSERT per owed operation, then one audit row
    per inserted delegation (the plan's step cursor only moves forward)."""
    created: dict[str, uuid.UUID] = {}
    for operation, operation_id in prepared.owed:
        outcome = plan.execute(
            connection,
            INSERT_DELEGATION,
            {
                "character": character_id,
                "campaign": campaign_id,
                "operation": operation_id,
                "granter": actor_user_id,
                "reason": prepared.reason,
            },
        )
        delegation_id = outcome.keys[0][0]
        assert isinstance(delegation_id, uuid.UUID)
        created[operation] = delegation_id
    for operation, delegation_id in created.items():
        plan.execute(
            connection,
            GRANT_AUDIT,
            {
                "action": prepared.action_id,
                "record": delegation_id,
                "entity": character_id,
                "world": prepared.world_id,
                "actor": actor_user_id,
                "correlation": uuid.UUID(correlation_id) if correlation_id is not None else None,
                "changed": {"campaign_id": str(campaign_id), "operation": operation},
                "why": prepared.reason,
            },
        )
    return tuple(
        DelegationRow(
            character_authoring_delegation_id=created.get(op, existing),
            operation=op,
            created=op in created,
        )
        for op, existing in prepared.existing
    )


def prepare_revoke(
    connection: Connection,
    plan: AuthorizationPlan,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    delegation_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    reason: str,
    reservation_id: uuid.UUID | None = None,
) -> RevokePrepared:
    cleaned = normalize_reason(reason)
    scope = lock_authoring_scope(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_capability=DELEGATION_AUTHORITY,
        plan=plan,
    )
    _anchor_player_character(connection, plan, world_id=scope.world_id, character_id=character_id)
    row = connection.execute(
        text("""
            SELECT ao.code
            FROM character.character_authoring_delegations d
            JOIN character.authoring_operations ao
              ON ao.authoring_operation_id = d.authoring_operation_id
            WHERE d.character_authoring_delegation_id = :d AND d.character_id = :c AND d.campaign_id = :a
        """),
        {"d": delegation_id, "c": character_id, "a": campaign_id},
    ).one_or_none()
    if row is None:
        raise AuthoringDelegationNotFoundError(f"delegation {delegation_id} not found")
    locked = plan.lock(
        connection,
        REVOKE_DELEGATION_LOCK,
        {"delegation": delegation_id, "character": character_id, "campaign": campaign_id},
    )
    plan.lock(connection, CAMPAIGN_KEY_SHARE_LOCK, {"campaign": campaign_id})
    if reservation_id is not None:
        plan.lock(connection, RECEIPT_LOCK, {"receipt": reservation_id})
    return RevokePrepared(
        world_id=scope.world_id,
        action_id=lookup_id(connection, "audit", "change_actions", "change_action_id", "updated"),
        reason=cleaned,
        delegation_id=delegation_id,
        operation=str(row.code),
        live=bool(locked),
    )


def write_revoke(
    connection: Connection,
    plan: AuthorizationPlan,
    prepared: RevokePrepared,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    correlation_id: str | None,
) -> bool:
    """The declared revocation and its audit row; nothing when the delegation was already revoked."""
    if not prepared.live:
        return False
    plan.execute(
        connection,
        REVOKE_DELEGATION,
        {"delegation": prepared.delegation_id, "revoker": actor_user_id},
    )
    plan.execute(
        connection,
        REVOKE_AUDIT,
        {
            "action": prepared.action_id,
            "record": prepared.delegation_id,
            "entity": character_id,
            "world": prepared.world_id,
            "actor": actor_user_id,
            "correlation": uuid.UUID(correlation_id) if correlation_id is not None else None,
            "changed": {
                "campaign_id": str(campaign_id),
                "operation": prepared.operation,
                "revoked": True,
            },
            "why": prepared.reason,
        },
    )
    return True


def complete_receipt(
    connection: Connection,
    plan: AuthorizationPlan,
    reservation_id: uuid.UUID | None,
    *,
    status: int,
    body: dict[str, Any],
) -> None:
    """The declared receipt step of a reserved request (nothing for an unkeyed one). `body` is the minimal receipt."""
    if reservation_id is not None:
        plan.execute(connection, RECEIPT_STEP, receipt_params(reservation_id, status, body))
