"""Migration 157 (P15-C15-S01-T01, acceptance case A1): the campaign-keyed character-state tables, staged empty.

Plan: docs/delivery/p15-c15-campaign-state-staging-plan.md §5.1 and §6.1 (A1, A8). Throwaway databases only. Under
ADR 0021 A-1 nothing is converted: a database at 156 holding a legacy character-state row upgrades, the legacy row is
untouched and the new tables are empty. At 157 the lookup holds exactly `initialized`, the tables carry the campaign
schema's default grants and the lookup is read-only, the reused and new trigger functions are attached, and the
world-ruleset guard (V2) names the campaign tables. The downgrade restores the guard's revision 068 body and comment
exactly (compared with the database's own catalog at 156), refuses while any of the three tables holds a row, naming
it, and `alembic check` finds no drift.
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
    make_condition,
    make_resource_definition,
    make_ruleset_version_for_world,
    make_timeline,
    make_world,
)

pytestmark = pytest.mark.database

_PREVIOUS = "156_portrayal_character_key"
_REVISION = "157_campaign_character_state"
_TABLES = (
    "campaign_character_state",
    "campaign_character_conditions",
    "campaign_character_resources",
)
_FUNCTIONS = (
    "enforce_campaign_state_event_campaign",
    "enforce_campaign_condition_pinned_version",
    "enforce_campaign_resource_pinned_version",
)
_GUARD = "rules.enforce_world_ruleset_still_in_use()"

# Each table's triggers and the function each runs (W1 and B1 reuse the legacy functions; their bodies read only
# NEW.timeline_id, NEW.character_id, NEW.transformed_into_id and NEW.character_build_id).
_TRIGGERS = {
    "campaign_character_state": {
        "tr_campaign_character_state_enforce_immutable": "core.enforce_immutable_columns",
        "tr_campaign_character_state_enforce_world": "campaign.enforce_character_state_world",
        "tr_campaign_character_state_enforce_transformation_world": (
            "campaign.enforce_character_state_transformation_world"
        ),
        "tr_campaign_character_state_enforce_build_character": (
            "campaign.enforce_character_state_build_character"
        ),
        "tr_campaign_character_state_enforce_event_campaign": (
            "campaign.enforce_campaign_state_event_campaign"
        ),
        "tr_campaign_character_state_set_updated_at": "core.set_updated_at",
    },
    "campaign_character_conditions": {
        "tr_campaign_character_conditions_enforce_immutable": "core.enforce_immutable_columns",
        "tr_campaign_character_conditions_enforce_world": "campaign.enforce_character_state_world",
        "tr_campaign_character_conditions_enforce_pinned_version": (
            "campaign.enforce_campaign_condition_pinned_version"
        ),
        "tr_campaign_character_conditions_enforce_event_campaign": (
            "campaign.enforce_campaign_state_event_campaign"
        ),
    },
    "campaign_character_resources": {
        "tr_campaign_character_resources_enforce_immutable": "core.enforce_immutable_columns",
        "tr_campaign_character_resources_enforce_world": "campaign.enforce_character_state_world",
        "tr_campaign_character_resources_enforce_pinned_version": (
            "campaign.enforce_campaign_resource_pinned_version"
        ),
        "tr_campaign_character_resources_enforce_event_campaign": (
            "campaign.enforce_campaign_state_event_campaign"
        ),
        "tr_campaign_character_resources_set_updated_at": "core.set_updated_at",
    },
}


def _current(c: Connection) -> str:
    return str(c.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one())


def _objects(c: Connection) -> tuple[list[str], bool, int, bool]:
    """(the staged tables present, the lookup exists, the new function count, the unique constraint exists)."""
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
    lookup = (
        c.execute(text("SELECT to_regclass('campaign.mechanical_state_origins')")).scalar()
        is not None
    )
    functions = c.execute(
        text(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'campaign' AND p.proname = ANY(:f)"
        ),
        {"f": list(_FUNCTIONS)},
    ).scalar_one()
    unique = c.execute(
        text(
            "SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ux_campaigns_campaign_timeline')"
        )
    ).scalar_one()
    return list(tables), bool(lookup), int(functions), bool(unique)


def _guard(c: Connection) -> tuple[str, str]:
    return (
        str(
            c.execute(
                text(f"SELECT pg_get_functiondef(CAST('{_GUARD}' AS regprocedure))")
            ).scalar_one()
        ),
        str(
            c.execute(
                text(f"SELECT obj_description(CAST('{_GUARD}' AS regprocedure), 'pg_proc')")
            ).scalar_one()
        ),
    )


def _legacy_seed(c: Connection) -> dict[str, Any]:
    """A world, a campaign and one legacy timeline-keyed character-state row (the shape A-1 never converts)."""
    world = make_world(c, f"m-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(c, world)
    timeline = make_timeline(c, world, is_primary=True)
    campaign = make_campaign(
        c, timeline, ruleset_version_id=version, lifecycle_status_code="pending"
    )
    character = make_character(c, world, name="Legacy")
    c.execute(
        text(
            "INSERT INTO campaign.character_state (timeline_id, character_id, current_hit_points, "
            "maximum_hit_points) VALUES (:t, :k, 6, 9)"
        ),
        {"t": timeline, "k": character},
    )
    return {
        "timeline": timeline,
        "campaign": campaign,
        "character": character,
        "condition": make_condition(c, version, "poisoned"),
        "resource": make_resource_definition(c, version, "ki_points"),
    }


_ORIGIN = "(SELECT mechanical_state_origin_id FROM campaign.mechanical_state_origins WHERE code = 'initialized')"
_ROWS = {
    "campaign_character_state": (
        "INSERT INTO campaign.campaign_character_state (campaign_id, timeline_id, character_id, origin_id, "
        f"current_hit_points, maximum_hit_points) VALUES (:campaign, :timeline, :character, {_ORIGIN}, 3, 9)"
    ),
    "campaign_character_conditions": (
        "INSERT INTO campaign.campaign_character_conditions (campaign_id, timeline_id, character_id, condition_id) "
        "VALUES (:campaign, :timeline, :character, :condition)"
    ),
    "campaign_character_resources": (
        "INSERT INTO campaign.campaign_character_resources (campaign_id, timeline_id, character_id, "
        "resource_definition_id, current_amount, maximum_amount) "
        "VALUES (:campaign, :timeline, :character, :resource, 1, 2)"
    ),
}


def test_a1_fresh_schema_round_trip_grants_guard_restoration_refused_downgrade_and_no_drift() -> (
    None
):
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as c:
            seed = _legacy_seed(c)
            guard_156 = _guard(c)
            assert _objects(c) == ([], False, 0, False)

        # Upgrade over a database holding legacy state: nothing is converted.
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as c:
            assert _current(c) == _REVISION
            assert _objects(c) == (sorted(_TABLES), True, 3, True)
            for table in _TABLES:
                assert (
                    c.execute(text(f"SELECT count(*) FROM campaign.{table}")).scalar_one() == 0
                ), table
            assert (
                c.execute(
                    text(
                        "SELECT current_hit_points FROM campaign.character_state WHERE character_id = :k"
                    ),
                    {"k": seed["character"]},
                ).scalar_one()
                == 6
            )
            assert c.execute(
                text("SELECT code FROM campaign.mechanical_state_origins ORDER BY sort_order")
            ).scalars().all() == ["initialized"]

            # Grants: the tables take the campaign defaults; the lookup is read-only, as character.build_scopes.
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
            lookup = c.execute(
                text("""
                    SELECT has_table_privilege('app_read_write', 'campaign.mechanical_state_origins', 'SELECT'),
                           has_table_privilege('app_read_write', 'campaign.mechanical_state_origins', 'INSERT'),
                           has_table_privilege('app_read_write', 'campaign.mechanical_state_origins', 'UPDATE'),
                           has_table_privilege('app_read_write', 'campaign.mechanical_state_origins', 'DELETE'),
                           has_table_privilege('integration_worker', 'campaign.mechanical_state_origins', 'SELECT'),
                           has_table_privilege('app_read_only', 'campaign.mechanical_state_origins', 'SELECT')
                """)
            ).one()
            assert tuple(lookup) == (True, False, False, False, False, False)

            # The triggers and the functions they run.
            for table, expected in _TRIGGERS.items():
                attached = c.execute(
                    text("""
                        SELECT t.tgname, n.nspname || '.' || p.proname
                        FROM pg_trigger t JOIN pg_class cl ON cl.oid = t.tgrelid
                        JOIN pg_proc p ON p.oid = t.tgfoid JOIN pg_namespace n ON n.oid = p.pronamespace
                        WHERE cl.oid = CAST(:t AS regclass) AND NOT t.tgisinternal
                    """),
                    {"t": f"campaign.{table}"},
                ).all()
                assert {str(r[0]): str(r[1]) for r in attached} == expected, table

            # V2 names both campaign tables; its comment says so.
            body, comment = _guard(c)
            assert "campaign.campaign_character_conditions" in body
            assert "campaign.campaign_character_resources" in body
            assert "campaign character condition or resource" in comment
            assert (body, comment) != guard_156

        # Downgrade on empty tables: every object goes, and the guard's revision 068 body and comment come back.
        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as c:
            assert _current(c) == _PREVIOUS
            assert _objects(c) == ([], False, 0, False)
            assert _guard(c) == guard_156
        _alembic_upgrade(test_url, _REVISION)

        # The downgrade refuses, naming the table, while any one of the three tables holds a row.
        params = {
            "campaign": seed["campaign"],
            "timeline": seed["timeline"],
            "character": seed["character"],
            "condition": seed["condition"],
            "resource": seed["resource"],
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

        # Head equals the metadata.
        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_157_is_the_only_one_and_follows_156() -> None:
    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("157_*.py"))
    assert [m.name for m in matches] == ["157_campaign_character_state.py"]
    spec = importlib.util.spec_from_file_location("rev157", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
    assert len(module.revision) <= 32
