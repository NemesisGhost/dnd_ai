"""Migration 153 (P15-C13-S01-T01): preservation on a populated upgrade (A1) and the downgrade round trip (A10).

Plan: docs/delivery/p15-c13-s01-authoring-responsibility-plan.md §4.1 and §4.5. Runs on throwaway databases. A
database at revision 152 is seeded with player characters, NPCs, legacy controller rows, a control assignment, builds
and portrayal versions; the upgrade must leave every one of those rows byte-identical and write no responsibility row
(plan RC-2). The downgrade drops exactly the five new tables and four functions and changes nothing else; a
re-upgrade follows. Revision 154 then drops the exception objects, so the check that the metadata matches the schema
moved to `test_fresh_character_authoring_migration.py`.
"""

import uuid

import pytest
from sqlalchemy import Connection, create_engine, text

from tests.database.test_organization_hierarchy_migration import _alembic
from tests.database.test_phase8_populated_upgrade import (
    _alembic_upgrade,
    _connect_args,
    _drop_database,
    _provision_database,
)
from tests.factories import (
    make_campaign,
    make_campaign_membership,
    make_character,
    make_character_build,
    make_control_assignment,
    make_ruleset_version_for_world,
    make_timeline,
    make_user,
    make_world,
)

pytestmark = pytest.mark.database

_PREVIOUS = "152_controller_player_profiles"
_REVISION = "153_authoring_responsibility"
_NEW_TABLES = (
    "character.authoring_operations",
    "character.authoring_exception_dispositions",
    "character.character_authoring_delegations",
    "character.character_authoring_legacy_exceptions",
    "character.character_authoring_origins",
)
_RESPONSIBILITY_TABLES = _NEW_TABLES[2:]
_NEW_FUNCTIONS = (
    "enforce_authoring_campaign_world",
    "reject_authoring_origin_update",
    "enforce_authoring_legacy_exception_rules",
    "enforce_authoring_delegation_revocation_once",
)


def _preserved_tables(connection: Connection) -> list[str]:
    """Every table A1 names: `core.entities`, each `character.*` table that existed before 153, and the
    human-to-character relationships (legacy rows and control assignments)."""
    character_tables = connection.execute(
        text(
            "SELECT 'character.' || tablename FROM pg_tables WHERE schemaname = 'character' "
            "AND 'character.' || tablename <> ALL(:new) ORDER BY tablename"
        ),
        {"new": list(_NEW_TABLES)},
    ).scalars()
    return ["core.entities", *character_tables, "security.membership_character_relationships"]


def _snapshot(connection: Connection, tables: list[str]) -> dict[str, tuple[int, str]]:
    """(row count, digest of every row's full text) per table."""
    result = {}
    for table in tables:
        row = connection.execute(
            text(
                f"SELECT count(*), coalesce(md5(string_agg(t::text, '|' ORDER BY t::text)), '') "  # noqa: S608
                f"FROM {table} t"
            )
        ).one()
        result[table] = (int(row[0]), str(row[1]))
    return result


def _present(connection: Connection) -> tuple[list[str], int]:
    tables = [
        t
        for t in _NEW_TABLES
        if connection.execute(text("SELECT to_regclass(:t)"), {"t": t}).scalar() is not None
    ]
    functions = connection.execute(
        text(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'character' AND p.proname = ANY(:names)"
        ),
        {"names": list(_NEW_FUNCTIONS)},
    ).scalar_one()
    return tables, int(functions)


def _seed(connection: Connection) -> dict[str, uuid.UUID]:
    """PCs, NPCs, a legacy controller row, a control assignment, builds and portrayal versions."""
    c = connection
    world = make_world(c, slug=f"authoring-migration-{uuid.uuid4().hex[:8]}")
    timeline = make_timeline(c, world, "Primary", is_primary=True)
    campaign = make_campaign(c, timeline, "Pre-153 Campaign", lifecycle_status_code="pending")
    ruleset_version = make_ruleset_version_for_world(c, world)
    pcs = []
    for name in ("Sella", "Orrin"):
        pc = make_character(c, world, name=name, entity_type_code="player_character")
        c.execute(
            text("INSERT INTO character.player_characters (player_character_id) VALUES (:c)"),
            {"c": pc},
        )
        make_character_build(c, pc, ruleset_version, label=f"{name} build", pre_scope_schema=True)
        pcs.append(pc)
    npc = make_character(c, world, name="Warden", entity_type_code="npc")
    c.execute(text("INSERT INTO character.npcs (npc_id) VALUES (:c)"), {"c": npc})
    make_character_build(c, npc, ruleset_version, label="Warden build", pre_scope_schema=True)
    for version in (1, 2):
        c.execute(
            text(
                "INSERT INTO character.npc_portrayal_profiles (npc_id, version_number, voice) "
                "VALUES (:n, :v, :voice)"
            ),
            {"n": npc, "v": version, "voice": f"voice {version}"},
        )
    legacy_member = make_campaign_membership(c, campaign, make_user(c, "Legacy Controller"))
    assigned_member = make_campaign_membership(c, campaign, make_user(c, "Assigned Controller"))
    make_control_assignment(
        c, legacy_member, pcs[0], "primary_controller", None, is_assignment=False
    )
    make_control_assignment(c, assigned_member, pcs[1], "primary_controller", "ongoing")
    return {"world": world, "campaign": campaign, "pc": pcs[0], "npc": npc}


def test_a1_a10_populated_upgrade_preserves_everything_and_the_downgrade_round_trips() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            assert _present(connection) == ([], 0)
            _seed(connection)
            tables = _preserved_tables(connection)
            before = _snapshot(connection, tables)
        # The seed reached every source A1 names.
        assert before["character.player_characters"][0] == 2
        assert before["character.npcs"][0] == 1
        assert before["character.character_builds"][0] == 3
        assert before["character.npc_portrayal_profiles"][0] == 2
        assert before["security.membership_character_relationships"][0] == 2

        # A1: upgrade to 153.
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _present(connection) == (list(_NEW_TABLES), len(_NEW_FUNCTIONS))
            assert _snapshot(connection, tables) == before
            for table in _RESPONSIBILITY_TABLES:
                assert (
                    connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == 0  # noqa: S608
                ), table

        # A10: downgrade to 152 removes exactly the new objects and changes nothing else.
        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as connection:
            assert _present(connection) == ([], 0)
            assert _preserved_tables(connection) == tables
            assert _snapshot(connection, tables) == before

        # ... and upgrading to 153 again succeeds. (Drift against the metadata is asserted at head,
        # where revision 154 has dropped the exception objects: test_fresh_character_authoring_migration.py.)
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _present(connection) == (list(_NEW_TABLES), len(_NEW_FUNCTIONS))
            assert _snapshot(connection, tables) == before
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)
