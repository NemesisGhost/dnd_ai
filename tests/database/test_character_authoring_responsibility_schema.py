"""The integrity rules of migration 153 (P15-C13-S01-T01): seeds, scope, history, uniqueness, exceptions, origins,
grants and delete behavior.

Plan: docs/delivery/p15-c13-s01-authoring-responsibility-plan.md §4.1 and §4.5 (A2-A7). No production code writes
these tables in S01, so every row here is a raw test insert that probes the schema's own refusals, inside the
rolled-back `db_connection` transaction.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from types import TracebackType

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from dnd_ai.domain.authoring_responsibility import (
    AUTHORING_EXCEPTION_DISPOSITIONS,
    AUTHORING_OPERATIONS,
    LEGACY_EXCEPTION_BASIS,
)
from tests.factories import (
    make_campaign,
    make_character,
    make_timeline,
    make_user,
    make_world,
)

pytestmark = pytest.mark.database

OPERATIONS = "character.authoring_operations"
DISPOSITIONS = "character.authoring_exception_dispositions"
DELEGATIONS = "character.character_authoring_delegations"
EXCEPTIONS = "character.character_authoring_legacy_exceptions"
ORIGINS = "character.character_authoring_origins"
TABLES = (OPERATIONS, DISPOSITIONS, DELEGATIONS, EXCEPTIONS, ORIGINS)
PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE")


class refused:  # noqa: N801 - used as a statement-like context manager
    """`with refused(c):` expects the database to refuse the statement, and rolls back to a savepoint."""

    def __init__(self, connection: Connection) -> None:
        self._savepoint = connection.begin_nested()

    def __enter__(self) -> None:
        return None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> bool:
        self._savepoint.rollback()
        if exc_type is None:
            raise AssertionError("expected the database to refuse the statement")
        return isinstance(exc, IntegrityError)


@dataclass(frozen=True)
class Scene:
    world_id: uuid.UUID
    campaign_a: uuid.UUID
    campaign_b: uuid.UUID  # same world as A
    campaign_other_world: uuid.UUID
    pc: uuid.UUID  # player-character marker
    pc_two: uuid.UUID  # a second PC on the same world
    npc: uuid.UUID  # NPC marker only
    bare: uuid.UUID  # no marker
    granter: uuid.UUID
    reviewer: uuid.UUID


def _player_character(c: Connection, world_id: uuid.UUID, name: str) -> uuid.UUID:
    character_id = make_character(c, world_id, name=name, entity_type_code="player_character")
    c.execute(
        text("INSERT INTO character.player_characters (player_character_id) VALUES (:c)"),
        {"c": character_id},
    )
    return character_id


def _npc(c: Connection, world_id: uuid.UUID, name: str) -> uuid.UUID:
    character_id = make_character(c, world_id, name=name, entity_type_code="npc")
    c.execute(text("INSERT INTO character.npcs (npc_id) VALUES (:c)"), {"c": character_id})
    return character_id


@pytest.fixture
def s(db_connection: Connection) -> Scene:
    c = db_connection
    suffix = uuid.uuid4().hex[:8]
    world_id = make_world(c, slug=f"authoring-responsibility-{suffix}")
    timeline = make_timeline(c, world_id, "Primary", is_primary=True)
    other_world = make_world(c, slug=f"authoring-responsibility-other-{suffix}")
    other_timeline = make_timeline(c, other_world, "Primary", is_primary=True)
    return Scene(
        world_id=world_id,
        campaign_a=make_campaign(c, timeline, "A", lifecycle_status_code="pending"),
        campaign_b=make_campaign(c, timeline, "B", lifecycle_status_code="pending"),
        campaign_other_world=make_campaign(c, other_timeline, "E", lifecycle_status_code="pending"),
        pc=_player_character(c, world_id, "Sella"),
        pc_two=_player_character(c, world_id, "Orrin"),
        npc=_npc(c, world_id, "Warden"),
        bare=make_character(c, world_id, name="Bare"),
        granter=make_user(c, "Granter"),
        reviewer=make_user(c, "Reviewer"),
    )


def operation_id(c: Connection, code: str) -> uuid.UUID:
    value = c.execute(
        text(f"SELECT authoring_operation_id FROM {OPERATIONS} WHERE code = :code"),  # noqa: S608
        {"code": code},
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


def disposition_id(c: Connection, code: str) -> uuid.UUID:
    value = c.execute(
        text(
            f"SELECT authoring_exception_disposition_id FROM {DISPOSITIONS} WHERE code = :code"  # noqa: S608
        ),
        {"code": code},
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


def delegate(
    c: Connection,
    character_id: uuid.UUID,
    campaign_id: uuid.UUID,
    granter: uuid.UUID,
    *,
    operation: str = "identity_edit",
    operation_uuid: uuid.UUID | None = None,
    reason: str = "Campaign A runs this character",
) -> uuid.UUID:
    value = c.execute(
        text(f"""
            INSERT INTO {DELEGATIONS}
                (character_id, campaign_id, authoring_operation_id, granted_by_user_id, reason)
            VALUES (:character, :campaign, :operation, :granter, :reason)
            RETURNING character_authoring_delegation_id
        """),  # noqa: S608
        {
            "character": character_id,
            "campaign": campaign_id,
            "operation": operation_uuid or operation_id(c, operation),
            "granter": granter,
            "reason": reason,
        },
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


def record_exception(
    c: Connection,
    character_id: uuid.UUID,
    *,
    disposition: str = "pending",
    disposed_by: uuid.UUID | None = None,
    disposed: bool = False,
) -> None:
    c.execute(
        text(f"""
            INSERT INTO {EXCEPTIONS}
                (character_id, basis, authoring_exception_disposition_id, disposed_by_user_id,
                 disposed_at)
            VALUES (:character, :basis, :disposition, :by,
                    CASE WHEN :disposed THEN now() ELSE NULL END)
        """),  # noqa: S608
        {
            "character": character_id,
            "basis": LEGACY_EXCEPTION_BASIS,
            "disposition": disposition_id(c, disposition),
            "by": disposed_by,
            "disposed": disposed,
        },
    )


def dispose(
    c: Connection,
    character_id: uuid.UUID,
    disposition: str,
    by: uuid.UUID | None,
    *,
    disposed: bool = True,
) -> None:
    c.execute(
        text(f"""
            UPDATE {EXCEPTIONS}
            SET authoring_exception_disposition_id = :disposition, disposed_by_user_id = :by,
                disposed_at = CASE WHEN :disposed THEN now() ELSE NULL END
            WHERE character_id = :character
        """),  # noqa: S608
        {
            "character": character_id,
            "disposition": disposition_id(c, disposition),
            "by": by,
            "disposed": disposed,
        },
    )


def record_origin(
    c: Connection, character_id: uuid.UUID, campaign_id: uuid.UUID, creator: uuid.UUID
) -> None:
    c.execute(
        text(f"""
            INSERT INTO {ORIGINS} (character_id, origin_campaign_id, created_by_user_id)
            VALUES (:character, :campaign, :creator)
        """),  # noqa: S608
        {"character": character_id, "campaign": campaign_id, "creator": creator},
    )


def count(c: Connection, table: str, character_id: uuid.UUID) -> int:
    return int(
        c.execute(
            text(f"SELECT count(*) FROM {table} WHERE character_id = :c"),  # noqa: S608
            {"c": character_id},
        ).scalar_one()
    )


# ---------------------------------------------------------------------------
# A2: seeds
# ---------------------------------------------------------------------------


def test_a2_the_lookups_hold_exactly_the_seeded_codes_in_order(db_connection: Connection) -> None:
    for table, expected in (
        (OPERATIONS, AUTHORING_OPERATIONS),
        (DISPOSITIONS, AUTHORING_EXCEPTION_DISPOSITIONS),
    ):
        rows = db_connection.execute(
            text(f"SELECT code, is_active FROM {table} ORDER BY sort_order")  # noqa: S608
        ).all()
        assert [r.code for r in rows] == list(expected), table
        assert all(r.is_active for r in rows), table
    assert AUTHORING_OPERATIONS == (
        "identity_edit",
        "lifecycle_submit",
        "lifecycle_publish",
        "lifecycle_archive_restore",
        "build_create_campaign_scoped",
    )
    assert AUTHORING_EXCEPTION_DISPOSITIONS == ("pending", "kept", "replaced")


# ---------------------------------------------------------------------------
# A3: delegation scope
# ---------------------------------------------------------------------------


def test_a3_a_delegation_names_a_campaign_on_the_characters_world_and_a_known_operation(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    for operation in AUTHORING_OPERATIONS:
        delegate(c, s.pc, s.campaign_a, s.granter, operation=operation)
    assert count(c, DELEGATIONS, s.pc) == len(AUTHORING_OPERATIONS)
    with refused(c):
        delegate(c, s.pc, s.campaign_other_world, s.granter)
    with refused(c):
        delegate(c, s.pc, s.campaign_a, s.granter, operation_uuid=uuid.uuid4())
    # The campaign cannot be moved to another world after the insert either (immutable, and in scope).
    row = delegate(c, s.pc_two, s.campaign_a, s.granter)
    with refused(c):
        c.execute(
            text(
                f"UPDATE {DELEGATIONS} SET campaign_id = :e "  # noqa: S608
                "WHERE character_authoring_delegation_id = :r"
            ),
            {"e": s.campaign_other_world, "r": row},
        )


# ---------------------------------------------------------------------------
# A4: delegation history
# ---------------------------------------------------------------------------


def test_a4_every_structural_column_of_a_delegation_is_immutable(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    row = delegate(c, s.pc, s.campaign_a, s.granter)
    for column, value in (
        ("character_authoring_delegation_id", uuid.uuid4()),
        ("character_id", s.pc_two),
        ("campaign_id", s.campaign_b),
        ("authoring_operation_id", operation_id(c, "lifecycle_submit")),
        ("granted_by_user_id", s.reviewer),
        ("granted_at", "2000-01-01T00:00:00Z"),
        ("reason", "rewritten"),
    ):
        with refused(c):
            c.execute(
                text(
                    f"UPDATE {DELEGATIONS} SET {column} = :v "  # noqa: S608
                    "WHERE character_authoring_delegation_id = :r"
                ),
                {"v": value, "r": row},
            )


def _revoke(c: Connection, row: uuid.UUID, by: uuid.UUID | None, at: str | None) -> None:
    c.execute(
        text(
            f"UPDATE {DELEGATIONS} SET revoked_by_user_id = :by, "  # noqa: S608
            "revoked_at = CAST(:at AS timestamptz) WHERE character_authoring_delegation_id = :r"
        ),
        {"by": by, "at": at, "r": row},
    )


def test_a4_revocation_is_one_consistent_pair_set_once_never_before_the_grant(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    row = delegate(c, s.pc, s.campaign_a, s.granter)
    with refused(c):
        _revoke(c, row, s.reviewer, None)  # revoker without a time
    with refused(c):
        _revoke(c, row, None, "2999-01-01T00:00:00Z")  # time without a revoker
    with refused(c):
        _revoke(c, row, s.reviewer, "2000-01-01T00:00:00Z")  # before the grant
    _revoke(c, row, s.reviewer, "2999-01-01T00:00:00Z")
    with refused(c):
        _revoke(c, row, s.granter, "2999-01-01T00:00:00Z")  # a second revoker
    with refused(c):
        _revoke(c, row, s.reviewer, "2999-06-01T00:00:00Z")  # a second revocation time
    with refused(c):
        _revoke(c, row, None, None)  # un-revoking
    # The revocation is stored exactly once.
    stored = c.execute(
        text(
            f"SELECT revoked_by_user_id, revoked_at FROM {DELEGATIONS} "  # noqa: S608
            "WHERE character_authoring_delegation_id = :r"
        ),
        {"r": row},
    ).one()
    assert stored.revoked_by_user_id == s.reviewer
    assert stored.revoked_at == datetime(2999, 1, 1, tzinfo=UTC)


def test_a4_a_delegation_reason_is_one_to_one_thousand_characters(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    with refused(c):
        delegate(c, s.pc, s.campaign_a, s.granter, reason="")
    with refused(c):
        delegate(c, s.pc, s.campaign_a, s.granter, reason="x" * 1001)
    delegate(c, s.pc, s.campaign_a, s.granter, operation="identity_edit", reason="x")
    delegate(c, s.pc, s.campaign_a, s.granter, operation="lifecycle_submit", reason="x" * 1000)


# ---------------------------------------------------------------------------
# A5: live uniqueness
# ---------------------------------------------------------------------------


def test_a5_one_live_row_per_character_campaign_and_operation(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    first = delegate(c, s.pc, s.campaign_a, s.granter)
    with refused(c):
        delegate(c, s.pc, s.campaign_a, s.granter)
    # Another operation, campaign or character is a different triple.
    delegate(c, s.pc, s.campaign_a, s.granter, operation="lifecycle_publish")
    delegate(c, s.pc, s.campaign_b, s.granter)
    delegate(c, s.pc_two, s.campaign_a, s.granter)
    # After revocation the same triple may be granted again, and history keeps both rows.
    _revoke(c, first, s.reviewer, "2999-01-01T00:00:00Z")
    delegate(c, s.pc, s.campaign_a, s.granter)
    triple = c.execute(
        text(
            f"SELECT count(*) FILTER (WHERE revoked_at IS NULL), count(*) FROM {DELEGATIONS} "  # noqa: S608
            "WHERE character_id = :c AND campaign_id = :a AND authoring_operation_id = :o"
        ),
        {"c": s.pc, "a": s.campaign_a, "o": operation_id(c, "identity_edit")},
    ).one()
    assert tuple(triple) == (1, 2)


# ---------------------------------------------------------------------------
# A6: legacy exception rules
# ---------------------------------------------------------------------------


def test_a6_an_exception_needs_a_player_character_marker_and_the_one_basis(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    with refused(c):
        record_exception(c, s.npc)
    with refused(c):
        record_exception(c, s.bare)
    with refused(c):
        c.execute(
            text(f"""
                INSERT INTO {EXCEPTIONS} (character_id, basis, authoring_exception_disposition_id)
                VALUES (:c, 'adr0020_d6_npc', :d)
            """),  # noqa: S608
            {"c": s.pc, "d": disposition_id(c, "pending")},
        )
    record_exception(c, s.pc)
    assert count(c, EXCEPTIONS, s.pc) == 1


def test_a6_disposed_columns_are_null_exactly_while_pending(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    with refused(c):
        record_exception(c, s.pc, disposed_by=s.reviewer, disposed=True)  # pending, disposed
    with refused(c):
        record_exception(c, s.pc, disposed_by=s.reviewer)  # pending, half a pair
    with refused(c):
        record_exception(c, s.pc, disposition="kept")  # kept, not disposed
    with refused(c):
        record_exception(c, s.pc, disposition="kept", disposed=True)  # kept, no reviewer
    record_exception(c, s.pc, disposition="kept", disposed_by=s.reviewer, disposed=True)
    record_exception(c, s.pc_two)
    with refused(c):
        dispose(c, s.pc_two, "kept", None, disposed=False)  # disposing without the pair
    with refused(c):
        dispose(c, s.pc_two, "replaced", s.reviewer, disposed=False)  # half a pair
    dispose(c, s.pc_two, "kept", s.reviewer)


def test_a6_a_disposed_exception_never_returns_to_pending(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    record_exception(c, s.pc)
    dispose(c, s.pc, "kept", s.reviewer)
    with refused(c):
        dispose(c, s.pc, "pending", None, disposed=False)
    dispose(c, s.pc, "replaced", s.reviewer)  # a reviewed change between disposed states
    with refused(c):
        dispose(c, s.pc, "pending", None, disposed=False)
    code = c.execute(
        text(f"""
            SELECT d.code FROM {EXCEPTIONS} e
            JOIN {DISPOSITIONS} d USING (authoring_exception_disposition_id)
            WHERE e.character_id = :c
        """),  # noqa: S608
        {"c": s.pc},
    ).scalar_one()
    assert code == "replaced"


def test_a6_character_basis_and_recorded_at_are_immutable(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    record_exception(c, s.pc)
    for column, value in (
        ("character_id", s.pc_two),
        ("basis", LEGACY_EXCEPTION_BASIS + "_changed"),
        ("recorded_at", "2000-01-01T00:00:00Z"),
    ):
        with refused(c):
            c.execute(
                text(f"UPDATE {EXCEPTIONS} SET {column} = :v WHERE character_id = :c"),  # noqa: S608
                {"v": value, "c": s.pc},
            )


# ---------------------------------------------------------------------------
# A7: origins
# ---------------------------------------------------------------------------


def test_a7_an_origin_is_on_the_characters_world_and_never_updated(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    with refused(c):
        record_origin(c, s.pc, s.campaign_other_world, s.granter)
    record_origin(c, s.pc, s.campaign_a, s.granter)
    for column, value in (
        ("character_id", s.pc_two),
        ("origin_campaign_id", s.campaign_b),
        ("created_by_user_id", s.reviewer),
        ("created_at", "2000-01-01T00:00:00Z"),
    ):
        with refused(c):
            c.execute(
                text(f"UPDATE {ORIGINS} SET {column} = :v WHERE character_id = :c"),  # noqa: S608
                {"v": value, "c": s.pc},
            )
    assert count(c, ORIGINS, s.pc) == 1


# ---------------------------------------------------------------------------
# Deletes (§4.1): the rows go with a deleted character, never with a campaign or a user
# ---------------------------------------------------------------------------


def test_the_rows_go_with_a_deleted_character_and_block_a_campaign_or_user_delete(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    delegate(c, s.pc, s.campaign_a, s.granter)
    record_exception(c, s.pc)
    record_origin(c, s.pc, s.campaign_a, s.granter)
    with refused(c):
        c.execute(
            text("DELETE FROM campaign.campaigns WHERE campaign_id = :a"), {"a": s.campaign_a}
        )
    with refused(c):
        c.execute(text("DELETE FROM security.users WHERE user_id = :u"), {"u": s.granter})
    # Controls: the same deletes succeed where no responsibility row names the campaign or user.
    c.execute(text("DELETE FROM campaign.campaigns WHERE campaign_id = :b"), {"b": s.campaign_b})
    c.execute(text("DELETE FROM security.users WHERE user_id = :u"), {"u": s.reviewer})
    c.execute(text("DELETE FROM core.entities WHERE entity_id = :c"), {"c": s.pc})
    assert [count(c, table, s.pc) for table in (DELEGATIONS, EXCEPTIONS, ORIGINS)] == [0, 0, 0]


# ---------------------------------------------------------------------------
# Grants (RC-6, deviation D-3) and foreign-key indexes
# ---------------------------------------------------------------------------


def test_the_application_reads_and_nobody_writes_before_s02(db_connection: Connection) -> None:
    def held(role: str, table: str) -> set[str]:
        return {
            p
            for p in PRIVILEGES
            if db_connection.execute(
                text("SELECT has_table_privilege(:r, :t, :p)"), {"r": role, "t": table, "p": p}
            ).scalar_one()
        }

    for table in TABLES:
        assert held("app_read_write", table) == {"SELECT"}, table
        assert held("integration_worker", table) == set(), table
        assert held("app_read_only", table) == set(), table


def test_every_foreign_key_of_the_new_tables_leads_an_index(db_connection: Connection) -> None:
    unindexed = db_connection.execute(
        text("""
            SELECT con.conrelid::regclass::text AS tbl, a.attname
            FROM pg_constraint con
            JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = con.conkey[1]
            WHERE con.contype = 'f'
              AND con.conrelid::regclass::text = ANY(:tables)
              AND NOT EXISTS (
                  SELECT 1 FROM pg_index i
                  WHERE i.indrelid = con.conrelid AND i.indkey[0] = con.conkey[1]
              )
        """),
        {"tables": list(TABLES)},
    ).all()
    assert not unindexed, unindexed
