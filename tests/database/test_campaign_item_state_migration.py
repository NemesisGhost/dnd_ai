"""Migration 158 (P15-C15-S01-T02, acceptance cases B1 and B7): the campaign-keyed item tables, staged empty.

Plan: docs/delivery/p15-c15-campaign-state-staging-plan.md §5.2 and §6.2. Throwaway databases only. A database at 157
holding legacy item state upgrades without conversion: the legacy rows are untouched and the new tables are empty.
At 158 the tables carry the campaign schema's default grants, the reused and new trigger functions are attached, and
revision 157's objects are intact. `campaign.item_ownership` and `campaign.character_location_history` keep exactly
their 157 catalog (B7). The downgrade removes only revision 158's objects, refuses while any of the three tables holds
a row, naming it, and `alembic check` finds no drift.
"""

import importlib.util
import uuid
from pathlib import Path
from typing import Any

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
    make_character,
    make_item_definition,
    make_item_instance,
    make_ruleset_version_for_world,
    make_timeline,
    make_world,
)

pytestmark = pytest.mark.database

_PREVIOUS = "157_campaign_character_state"
_REVISION = "158_campaign_item_state"
_TABLES = ("campaign_inventory_entries", "campaign_item_attunements", "campaign_item_state")
_SHARED = ("item_ownership", "character_location_history")

_TRIGGERS = {
    "campaign_item_state": {
        "tr_campaign_item_state_enforce_immutable": "core.enforce_immutable_columns",
        "tr_campaign_item_state_enforce_world": "campaign.enforce_item_state_world",
        "tr_campaign_item_state_enforce_event_campaign": (
            "campaign.enforce_campaign_state_event_campaign"
        ),
        "tr_campaign_item_state_set_updated_at": "core.set_updated_at",
    },
    "campaign_inventory_entries": {
        "tr_campaign_inventory_entries_enforce_immutable": "core.enforce_immutable_columns",
        "tr_campaign_inventory_entries_enforce_world": "campaign.enforce_inventory_entry_world",
        "tr_campaign_inventory_entries_enforce_event_campaign": (
            "campaign.enforce_campaign_state_event_campaign"
        ),
        "tr_campaign_inventory_entries_set_updated_at": "core.set_updated_at",
    },
    "campaign_item_attunements": {
        "tr_campaign_item_attunements_enforce_immutable": "core.enforce_immutable_columns",
        "tr_campaign_item_attunements_enforce_world": (
            "campaign.enforce_campaign_item_attunement_world"
        ),
        "tr_campaign_item_attunements_enforce_event_campaign": (
            "campaign.enforce_campaign_state_event_campaign"
        ),
        "tr_campaign_item_attunements_set_updated_at": "core.set_updated_at",
    },
}


def _current(c: Connection) -> str:
    return str(c.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one())


def _objects(c: Connection) -> tuple[list[str], int]:
    """(the staged item tables present, the new function count)."""
    tables = (
        c.execute(
            text(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'campaign' AND tablename = ANY(:t) "
                "ORDER BY tablename"
            ),
            {"t": list(_TABLES)},
        )
        .scalars()
        .all()
    )
    functions = c.execute(
        text(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'campaign' AND p.proname = 'enforce_campaign_item_attunement_world'"
        )
    ).scalar_one()
    return list(tables), int(functions)


def _catalog(c: Connection, table: str) -> dict[str, list[tuple[Any, ...]]]:
    """A table's columns, constraints, indexes and triggers, for comparison across revisions."""
    oid = f"campaign.{table}"
    return {
        "columns": [
            tuple(r)
            for r in c.execute(
                text("""
                    SELECT attname, format_type(atttypid, atttypmod), attnotnull,
                           pg_get_expr(d.adbin, d.adrelid)
                    FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
                    WHERE a.attrelid = CAST(:t AS regclass) AND a.attnum > 0 AND NOT a.attisdropped
                    ORDER BY a.attnum
                """),
                {"t": oid},
            )
        ],
        "constraints": [
            tuple(r)
            for r in c.execute(
                text(
                    "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
                    "WHERE conrelid = CAST(:t AS regclass) ORDER BY conname"
                ),
                {"t": oid},
            )
        ],
        "indexes": [
            tuple(r)
            for r in c.execute(
                text(
                    "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'campaign' "
                    "AND tablename = :n ORDER BY indexname"
                ),
                {"n": table},
            )
        ],
        "triggers": [
            tuple(r)
            for r in c.execute(
                text(
                    "SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger "
                    "WHERE tgrelid = CAST(:t AS regclass) AND NOT tgisinternal ORDER BY tgname"
                ),
                {"t": oid},
            )
        ],
    }


def _revision_157_objects(c: Connection) -> list[str]:
    return [
        str(r)
        for r in c.execute(
            text(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'campaign' AND tablename = ANY(:t) "
                "ORDER BY tablename"
            ),
            {
                "t": [
                    "campaign_character_state",
                    "campaign_character_conditions",
                    "campaign_character_resources",
                    "mechanical_state_origins",
                ]
            },
        ).scalars()
    ]


def _seed(c: Connection) -> dict[str, Any]:
    """A world, a campaign, an item and a character, plus legacy item state (never converted)."""
    world = make_world(c, f"mi-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(c, world)
    timeline = make_timeline(c, world, is_primary=True)
    item = make_item_instance(
        c, world, make_item_definition(c, version, code=f"r_{uuid.uuid4().hex[:6]}")
    )
    c.execute(
        text(
            "INSERT INTO campaign.item_state (timeline_id, item_instance_id, quantity) VALUES (:t, :i, 5)"
        ),
        {"t": timeline, "i": item},
    )
    return {
        "campaign": make_campaign(
            c, timeline, ruleset_version_id=version, lifecycle_status_code="pending"
        ),
        "timeline": timeline,
        "item": item,
        "character": make_character(c, world, name="Bearer"),
    }


_ROWS = {
    "campaign_item_state": (
        "INSERT INTO campaign.campaign_item_state (campaign_id, timeline_id, item_instance_id) "
        "VALUES (:campaign, :timeline, :item)"
    ),
    "campaign_inventory_entries": (
        "INSERT INTO campaign.campaign_inventory_entries (campaign_id, timeline_id, item_instance_id, "
        "holder_entity_id) VALUES (:campaign, :timeline, :item, :character)"
    ),
    "campaign_item_attunements": (
        "INSERT INTO campaign.campaign_item_attunements (campaign_id, timeline_id, item_instance_id, "
        "character_id) VALUES (:campaign, :timeline, :item, :character)"
    ),
}


def test_b1_fresh_schema_round_trip_shared_tables_unchanged_refused_downgrade_and_no_drift() -> (
    None
):
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as c:
            seed = _seed(c)
            shared_157 = {t: _catalog(c, t) for t in _SHARED}
            revision_157 = _revision_157_objects(c)
            assert len(revision_157) == 4
            assert _objects(c) == ([], 0)

        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as c:
            assert _current(c) == _REVISION
            assert _objects(c) == (list(_TABLES), 1)
            for table in _TABLES:
                assert (
                    c.execute(text(f"SELECT count(*) FROM campaign.{table}")).scalar_one() == 0
                ), table
            assert (
                c.execute(
                    text("SELECT quantity FROM campaign.item_state WHERE item_instance_id = :i"),
                    {"i": seed["item"]},
                ).scalar_one()
                == 5
            )
            # B7: ownership and location history keep their catalog; revision 157 is intact.
            assert {t: _catalog(c, t) for t in _SHARED} == shared_157
            assert _revision_157_objects(c) == revision_157

            for table in _TABLES:
                privileges = c.execute(
                    text("""
                        SELECT grantee, string_agg(privilege_type, ',' ORDER BY privilege_type)
                        FROM information_schema.role_table_grants
                        WHERE table_schema = 'campaign' AND table_name = :t
                          AND grantee IN ('app_read_write', 'app_read_only', 'integration_worker')
                        GROUP BY grantee
                    """),
                    {"t": table},
                ).all()
                assert [tuple(p) for p in privileges] == [
                    ("app_read_write", "DELETE,INSERT,SELECT,UPDATE")
                ], table

            for table, expected in _TRIGGERS.items():
                attached = c.execute(
                    text("""
                        SELECT t.tgname, n.nspname || '.' || p.proname
                        FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid
                        JOIN pg_namespace n ON n.oid = p.pronamespace
                        WHERE t.tgrelid = CAST(:t AS regclass) AND NOT t.tgisinternal
                    """),
                    {"t": f"campaign.{table}"},
                ).all()
                assert {str(r[0]): str(r[1]) for r in attached} == expected, table

        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as c:
            assert _current(c) == _PREVIOUS
            assert _objects(c) == ([], 0)
            assert {t: _catalog(c, t) for t in _SHARED} == shared_157
            assert _revision_157_objects(c) == revision_157
        _alembic_upgrade(test_url, _REVISION)

        params = {
            "campaign": seed["campaign"],
            "timeline": seed["timeline"],
            "item": seed["item"],
            "character": seed["character"],
        }
        for table, insert in _ROWS.items():
            with engine.begin() as c:
                c.execute(text(insert), params)
            refused = _alembic(test_url, "downgrade", _PREVIOUS)
            assert refused.returncode != 0
            assert f"Refusing to drop campaign.{table}: it holds rows" in refused.stderr, (
                refused.stderr
            )
            with engine.begin() as c:
                assert _current(c) == _REVISION
                assert c.execute(text(f"SELECT count(*) FROM campaign.{table}")).scalar_one() == 1
                c.execute(text(f"DELETE FROM campaign.{table}"))

        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_158_is_the_only_one_and_follows_157() -> None:
    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("158_*.py"))
    assert [m.name for m in matches] == ["158_campaign_item_state.py"]
    spec = importlib.util.spec_from_file_location("rev158", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
    assert len(module.revision) <= 32
