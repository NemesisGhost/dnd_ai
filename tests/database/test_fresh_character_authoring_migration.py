"""Migration 154 (P15-C13-S02-T01): upgrade preserves every row, the exception objects go, downgrade round-trips.

Plan: docs/delivery/p15-c13-s02-fresh-authoring-plan.md §3 and §4.1 (C1-C3). Runs on throwaway databases. A database at
revision 153 is seeded (player characters, an NPC, builds, controller rows, one delegation, one origin); the upgrade must
leave every existing row byte-identical, drop the exception table, its function and the disposition lookup, restrict a
delegated character's delete and grant the writers. It refuses while an exception row exists (C3). The downgrade
recreates the dropped objects empty and reverses the grants; a re-upgrade follows (C2). The drift check at head moved to
`test_build_scope_migration.py` with P15-C14-S01-T02: revision 155 refuses this seeded database, which holds builds.
"""

import pytest
from sqlalchemy import Connection, create_engine, text

from tests.database.test_character_authoring_responsibility_migration import _seed, _snapshot
from tests.database.test_organization_hierarchy_migration import _alembic
from tests.database.test_phase8_populated_upgrade import (
    _alembic_upgrade,
    _connect_args,
    _drop_database,
    _provision_database,
)
from tests.factories import make_user

pytestmark = pytest.mark.database

_PREVIOUS = "153_authoring_responsibility"
_REVISION = "154_fresh_character_authoring"
_DROPPED_TABLES = (
    "character.character_authoring_legacy_exceptions",
    "character.authoring_exception_dispositions",
)
_DROPPED_FUNCTION = "enforce_authoring_legacy_exception_rules"
_DELEGATIONS = "character.character_authoring_delegations"
_ORIGINS = "character.character_authoring_origins"


def _preserved_tables(connection: Connection) -> list[str]:
    """Every table that exists at both revisions: `core.entities`, `character.*` without the dropped two (this
    includes the operations lookup, delegations and origins), and the human-to-character relationships."""
    character_tables = connection.execute(
        text(
            "SELECT 'character.' || tablename FROM pg_tables WHERE schemaname = 'character' "
            "AND 'character.' || tablename <> ALL(:dropped) ORDER BY tablename"
        ),
        {"dropped": list(_DROPPED_TABLES)},
    ).scalars()
    return ["core.entities", *character_tables, "security.membership_character_relationships"]


def _exception_objects(connection: Connection) -> tuple[list[str], int]:
    tables = [
        t
        for t in _DROPPED_TABLES
        if connection.execute(text("SELECT to_regclass(:t)"), {"t": t}).scalar() is not None
    ]
    functions = connection.execute(
        text(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'character' AND p.proname = :name"
        ),
        {"name": _DROPPED_FUNCTION},
    ).scalar_one()
    return tables, int(functions)


def _delegation_character_fk_action(connection: Connection) -> str:
    return str(
        connection.execute(
            text(
                "SELECT confdeltype FROM pg_constraint "
                "WHERE conrelid = CAST(:t AS regclass) AND contype = 'f' "
                "AND conkey = ARRAY[(SELECT attnum FROM pg_attribute "
                "WHERE attrelid = CAST(:t AS regclass) AND attname = 'character_id')]"
            ),
            {"t": _DELEGATIONS},
        ).scalar_one()
    )


def _writer_grants(connection: Connection) -> tuple[bool, bool, bool]:
    """(origin INSERT, delegation INSERT, delegation UPDATE of exactly the revocation pair) for app_read_write."""

    def can(statement: str, **params: object) -> bool:
        return bool(connection.execute(text(statement), params).scalar_one())

    pair = all(
        can("SELECT has_column_privilege('app_read_write', :t, :c, 'UPDATE')", t=_DELEGATIONS, c=c)
        for c in ("revoked_by_user_id", "revoked_at")
    )
    others = any(
        can("SELECT has_column_privilege('app_read_write', :t, :c, 'UPDATE')", t=_DELEGATIONS, c=c)
        for c in ("character_id", "campaign_id", "reason", "granted_at", "granted_by_user_id")
    )
    return (
        can("SELECT has_table_privilege('app_read_write', :t, 'INSERT')", t=_ORIGINS),
        can("SELECT has_table_privilege('app_read_write', :t, 'INSERT')", t=_DELEGATIONS),
        pair and not others,
    )


def _current(connection: Connection) -> str:
    return str(
        connection.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one()
    )


def test_c1_c2_c3_upgrade_preserves_rows_refuses_exceptions_and_downgrade_round_trips() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            seeded = _seed(connection)
            operation = connection.execute(
                text(
                    "SELECT authoring_operation_id FROM character.authoring_operations "
                    "WHERE code = 'identity_edit'"
                )
            ).scalar_one()
            granter = make_user(connection, "Granter")
            connection.execute(
                text(
                    f"INSERT INTO {_DELEGATIONS} (character_id, campaign_id, authoring_operation_id, "  # noqa: S608
                    "granted_by_user_id, reason) VALUES (:c, :a, :o, :u, 'kept across 154')"
                ),
                {"c": seeded["pc"], "a": seeded["campaign"], "o": operation, "u": granter},
            )
            connection.execute(
                text(
                    f"INSERT INTO {_ORIGINS} (character_id, origin_campaign_id, created_by_user_id) "  # noqa: S608
                    "VALUES (:c, :a, :u)"
                ),
                {"c": seeded["pc"], "a": seeded["campaign"], "u": granter},
            )
            # C3: an exception row, inserted directly (no writer ever existed).
            connection.execute(
                text(
                    "INSERT INTO character.character_authoring_legacy_exceptions "
                    "(character_id, basis, authoring_exception_disposition_id) "
                    "VALUES (:c, 'adr0020_d6_player_character', (SELECT authoring_exception_disposition_id "
                    "FROM character.authoring_exception_dispositions WHERE code = 'pending'))"
                ),
                {"c": seeded["pc"]},
            )
            tables = _preserved_tables(connection)
            before = _snapshot(connection, tables)
            assert before[_DELEGATIONS][0] == 1 and before[_ORIGINS][0] == 1
            assert _delegation_character_fk_action(connection) == "c"
            assert _writer_grants(connection) == (False, False, False)

        # C3: the upgrade refuses, and changes nothing.
        refused = _alembic(test_url, "upgrade", _REVISION)
        assert refused.returncode != 0
        assert "Refusing to drop" in refused.stderr, refused.stderr
        with engine.begin() as connection:
            assert _current(connection) == _PREVIOUS
            assert _exception_objects(connection) == (list(_DROPPED_TABLES), 1)
            assert (
                connection.execute(
                    text("SELECT count(*) FROM character.character_authoring_legacy_exceptions")
                ).scalar_one()
                == 1
            )
            connection.execute(text("DELETE FROM character.character_authoring_legacy_exceptions"))

        # C1: with the table empty the upgrade runs; no existing row changes.
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _current(connection) == _REVISION
            assert _exception_objects(connection) == ([], 0)
            assert _preserved_tables(connection) == tables
            assert _snapshot(connection, tables) == before
            assert _delegation_character_fk_action(connection) == "r"
            assert _writer_grants(connection) == (True, True, True)

        # C2: the downgrade restores 153 exactly (empty exception objects, the three seeds, CASCADE, no writer grants).
        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as connection:
            assert _current(connection) == _PREVIOUS
            assert _exception_objects(connection) == (list(_DROPPED_TABLES), 1)
            assert connection.execute(
                text(
                    "SELECT code FROM character.authoring_exception_dispositions ORDER BY sort_order"
                )
            ).scalars().all() == ["pending", "kept", "replaced"]
            assert (
                connection.execute(
                    text("SELECT count(*) FROM character.character_authoring_legacy_exceptions")
                ).scalar_one()
                == 0
            )
            assert _preserved_tables(connection) == tables
            assert _snapshot(connection, tables) == before
            assert _delegation_character_fk_action(connection) == "c"
            assert _writer_grants(connection) == (False, False, False)

        # ... and upgrading to 154 again succeeds. (P15-C14-S01-T02: revision 155 refuses a database holding builds,
        # as this seeded one does, so head and its drift check are asserted on an empty build table by
        # test_build_scope_migration.py; the seeded rows are not deleted to get past the refusal.)
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _current(connection) == _REVISION
            assert _exception_objects(connection) == ([], 0)
            assert _snapshot(connection, tables) == before
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_154_is_the_only_one_and_follows_153() -> None:
    import importlib.util
    from pathlib import Path

    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("154_*.py"))
    assert [m.name for m in matches] == ["154_fresh_character_authoring.py"]
    spec = importlib.util.spec_from_file_location("rev154", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
    assert len(module.revision) <= 32
