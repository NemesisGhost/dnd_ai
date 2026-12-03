"""The integrity rules of revisions 153-154 (P15-C13-S01-T01, P15-C13-S02-T01): seeds, scope, history, uniqueness,
origins, grants and delete behavior of the delegation and origin tables.

Plans: docs/delivery/p15-c13-s01-authoring-responsibility-plan.md §4.1 and §4.5 (A2-A7, adapted by
docs/delivery/p15-c13-s02-fresh-authoring-plan.md §1.2: the legacy-exception cases are gone with their tables) and
the S02 plan §4.1 (C5 grants, C1 removal of the exception objects). Every row here is a raw test insert that probes
the schema's own refusals, inside the rolled-back `db_connection` transaction.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from types import TracebackType

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from dnd_ai.domain.authoring_responsibility import AUTHORING_OPERATIONS
from tests.factories import (
    make_campaign,
    make_character,
    make_timeline,
    make_user,
    make_world,
)

pytestmark = pytest.mark.database

OPERATIONS = "character.authoring_operations"
DELEGATIONS = "character.character_authoring_delegations"
ORIGINS = "character.character_authoring_origins"
TABLES = (OPERATIONS, DELEGATIONS, ORIGINS)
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


def test_a2_the_lookup_holds_exactly_the_seeded_codes_in_order(db_connection: Connection) -> None:
    rows = db_connection.execute(
        text(f"SELECT code, is_active FROM {OPERATIONS} ORDER BY sort_order")  # noqa: S608
    ).all()
    assert [r.code for r in rows] == list(AUTHORING_OPERATIONS)
    assert all(r.is_active for r in rows)
    assert AUTHORING_OPERATIONS == (
        "identity_edit",
        "lifecycle_submit",
        "lifecycle_publish",
        "lifecycle_archive_restore",
        "build_create_campaign_scoped",
    )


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
# Deletes (OD-C13-6): an origin goes with its character; a delegation restricts the delete
# ---------------------------------------------------------------------------


def test_an_origin_goes_with_a_deleted_character_and_both_tables_block_a_campaign_or_user_delete(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    record_origin(c, s.pc, s.campaign_a, s.granter)
    delegate(c, s.pc_two, s.campaign_a, s.granter)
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
    assert count(c, ORIGINS, s.pc) == 0


def test_a_delegation_restricts_the_physical_delete_of_its_character(
    db_connection: Connection, s: Scene
) -> None:
    c = db_connection
    row = delegate(c, s.pc, s.campaign_a, s.granter)
    with refused(c):
        c.execute(text("DELETE FROM core.entities WHERE entity_id = :c"), {"c": s.pc})
    # A revoked delegation still restricts: history is never physically lost.
    _revoke(c, row, s.reviewer, "2999-01-01T00:00:00Z")
    with refused(c):
        c.execute(text("DELETE FROM core.entities WHERE entity_id = :c"), {"c": s.pc})
    assert count(c, DELEGATIONS, s.pc) == 1
    # Control: the sibling character without a delegation deletes.
    c.execute(text("DELETE FROM core.entities WHERE entity_id = :c"), {"c": s.pc_two})


# ---------------------------------------------------------------------------
# Grants (C5, revision 154): writers for origins and delegations, nothing else
# ---------------------------------------------------------------------------


def _held(c: Connection, role: str, table: str) -> set[str]:
    return {
        p
        for p in PRIVILEGES
        if c.execute(
            text("SELECT has_table_privilege(:r, :t, :p)"), {"r": role, "t": table, "p": p}
        ).scalar_one()
    }


def test_c5_grant_matrix(db_connection: Connection) -> None:
    c = db_connection
    assert _held(c, "app_read_write", OPERATIONS) == {"SELECT"}
    assert _held(c, "app_read_write", ORIGINS) == {"SELECT", "INSERT"}
    # Table-level UPDATE is not held; only the revocation pair carries column privileges.
    assert _held(c, "app_read_write", DELEGATIONS) == {"SELECT", "INSERT"}
    columns = [
        r.column_name
        for r in c.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'character' AND table_name = :t"
            ),
            {"t": DELEGATIONS.split(".")[1]},
        )
    ]
    updatable = {
        column
        for column in columns
        if c.execute(
            text("SELECT has_column_privilege('app_read_write', :t, :c, 'UPDATE')"),
            {"t": DELEGATIONS, "c": column},
        ).scalar_one()
    }
    assert updatable == {"revoked_by_user_id", "revoked_at"}
    for table in TABLES:
        assert _held(c, "integration_worker", table) == set(), table
        assert _held(c, "app_read_only", table) == set(), table


def test_c5_the_application_role_updates_only_the_revocation_pair_by_privilege(
    db_connection: Connection, s: Scene
) -> None:
    """Every other column is refused by privilege (SQLSTATE 42501), which precedes the immutability trigger."""
    c = db_connection
    row = delegate(c, s.pc, s.campaign_a, s.granter)
    record_origin(c, s.pc_two, s.campaign_a, s.granter)
    c.execute(text("SET LOCAL ROLE app_read_write"))
    try:
        # The writers' own statements succeed as the application role.
        c.execute(
            text(
                f"INSERT INTO {ORIGINS} (character_id, origin_campaign_id, created_by_user_id) "  # noqa: S608
                "VALUES (:c, :a, :u)"
            ),
            {"c": s.npc, "a": s.campaign_a, "u": s.granter},
        )
        c.execute(
            text(
                f"INSERT INTO {DELEGATIONS} (character_id, campaign_id, authoring_operation_id, "  # noqa: S608
                "granted_by_user_id, reason) VALUES (:c, :a, :o, :u, 'as the application role')"
            ),
            {
                "c": s.pc_two,
                "a": s.campaign_a,
                "o": operation_id(c, "lifecycle_submit"),
                "u": s.granter,
            },
        )
        _revoke(c, row, s.reviewer, "2999-01-01T00:00:00Z")
        # A second delegation's other columns: refused by privilege, not by the immutability trigger.
        other = c.execute(
            text(
                f"SELECT character_authoring_delegation_id FROM {DELEGATIONS} WHERE reason = 'as the application role'"
            ),  # noqa: S608
        ).scalar_one()
        for column, value in (
            ("character_authoring_delegation_id", uuid.uuid4()),
            ("character_id", s.pc),
            ("campaign_id", s.campaign_b),
            ("authoring_operation_id", operation_id(c, "identity_edit")),
            ("granted_by_user_id", s.reviewer),
            ("granted_at", "2000-01-01T00:00:00Z"),
            ("reason", "rewritten"),
        ):
            savepoint = c.begin_nested()
            with pytest.raises(ProgrammingError) as excinfo:
                c.execute(
                    text(
                        f"UPDATE {DELEGATIONS} SET {column} = :v "  # noqa: S608
                        "WHERE character_authoring_delegation_id = :r"
                    ),
                    {"v": value, "r": other},
                )
            savepoint.rollback()
            assert getattr(excinfo.value.orig, "sqlstate", None) == "42501", column
        # No delete or truncate of either table, and no update of an origin.
        for statement in (
            f"DELETE FROM {DELEGATIONS}",
            f"TRUNCATE {DELEGATIONS}",
            f"DELETE FROM {ORIGINS}",
            f"TRUNCATE {ORIGINS}",
            f"UPDATE {ORIGINS} SET created_at = now()",
        ):
            savepoint = c.begin_nested()
            with pytest.raises(ProgrammingError) as excinfo:
                c.execute(text(statement))
            savepoint.rollback()
            assert getattr(excinfo.value.orig, "sqlstate", None) == "42501", statement
    finally:
        c.execute(text("RESET ROLE"))


def test_the_exception_objects_are_gone(db_connection: Connection) -> None:
    """C1 (revision 154): the exception table, its lookup and its function no longer exist."""
    c = db_connection
    for table in (
        "character.character_authoring_legacy_exceptions",
        "character.authoring_exception_dispositions",
    ):
        assert c.execute(text("SELECT to_regclass(:t)"), {"t": table}).scalar() is None, table
    assert (
        c.execute(
            text(
                "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                "WHERE n.nspname = 'character' "
                "AND p.proname = 'enforce_authoring_legacy_exception_rules'"
            )
        ).scalar_one()
        == 0
    )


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
