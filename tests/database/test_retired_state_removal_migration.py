"""Revision 164 (P15-C19-S02-T01, acceptance cases D1-D4): the retired timeline-keyed mechanical state removal.

Plan: docs/delivery/p15-c19-item-state-cutover-plan.md sections 3.10, 5.2, 6.3 and 10.11 (the owner-authorized amendment
for the dependent view); ADR 0021 sections 3.2, 3.5, 4.9 and 4.10; owner decision OD-C19-1 option (b). Throwaway databases
only. A database at 163 holding rows in all six legacy tables, the view that reads two of them, and live campaign-keyed
state upgrades to 164 with the view and the tables dropped explicitly (no CASCADE), the rows discarded and everything else
intact; the downgrade rebuilds the exact 163 catalog, view included, with empty tables; the re-upgrade works.

- D1: head has none of the 6 tables, the view, or the 5 legacy functions, keeps the shared ones, and `alembic check` is clean.
- D2: the downgrade restores the 163 catalog for the tables, the view (definition, owner, ACL, comment, column comments), the
  functions, the ruleset guard and every changed comment, and the re-upgrade repeats D1.
- D3: rows present are dropped with their tables; campaign-keyed state, ownership, events and audit rows are untouched.
- D4: the live ruleset guard is intact: it keeps every branch except the two legacy ones, and the campaign-keyed condition
  and resource branches still refuse (`test_campaign_character_state_schema.py` A7 exercises the refusals).
"""

import importlib.util
import re
import uuid
from pathlib import Path
from types import ModuleType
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
    make_campaign_character_condition,
    make_campaign_character_resource,
    make_campaign_character_state,
    make_character,
    make_condition,
    make_item_definition,
    make_item_instance,
    make_item_ownership,
    make_resource_definition,
    make_ruleset_version_for_world,
    make_timeline,
    make_world,
)

pytestmark = pytest.mark.database

_PREVIOUS = "163_item_ownership_event_type"
_REVISION = "164_retire_timeline_mech_state"
_VERSIONS = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
_TABLES = (
    "character_state",
    "character_conditions",
    "character_resources",
    "item_state",
    "inventory_entries",
    "item_attunements",
)
_VIEW = "character_inventory"
_FUNCTIONS = (
    "refuse_legacy_character_state_write",
    "refuse_legacy_condition_resource_write",
    "enforce_condition_ruleset_allowed",
    "enforce_resource_ruleset_allowed",
    "enforce_item_attunement_world",
)
# Functions the remaining triggers still use, which must survive (plan section 3.10).
_KEPT_FUNCTIONS = (
    ("campaign", "enforce_character_state_world"),
    ("campaign", "enforce_character_state_build_character"),
    ("campaign", "enforce_character_state_transformation_world"),
    ("campaign", "enforce_item_state_world"),
    ("campaign", "enforce_inventory_entry_world"),
    ("campaign", "enforce_state_event_timeline"),
    ("core", "set_updated_at"),
)
_BLOCK_TRIGGERS = (
    ("character_state", "tr_character_state_legacy_write_block"),
    ("character_conditions", "tr_character_conditions_legacy_write_block"),
    ("character_resources", "tr_character_resources_legacy_write_block"),
)
# The shared and live objects whose catalog the migration must not change.
_LIVE_TABLES = (
    "campaign_character_state",
    "campaign_character_conditions",
    "campaign_character_resources",
    "campaign_item_state",
    "campaign_inventory_entries",
    "campaign_item_attunements",
    "item_ownership",
)


def _current(c: Connection) -> str:
    return str(c.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one())


def _module() -> ModuleType:
    path = _VERSIONS / "164_retire_timeline_mech_state.py"
    spec = importlib.util.spec_from_file_location("rev164", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _rows(c: Connection, sql: str, **params: Any) -> list[tuple[Any, ...]]:
    return [tuple(r) for r in c.execute(text(sql), params)]


def _table_fingerprint(c: Connection, table: str) -> dict[str, Any]:
    regclass = f"campaign.{table}"
    return {
        "relation": _rows(
            c,
            """
            SELECT c.relkind, c.relowner::regrole::text, c.relacl::text, c.reloptions::text,
                   c.relrowsecurity, c.relreplident, obj_description(c.oid, 'pg_class')
            FROM pg_class c WHERE c.oid = CAST(:t AS regclass)
            """,
            t=regclass,
        ),
        "columns": _rows(
            c,
            """
            SELECT a.attnum, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
                   pg_get_expr(d.adbin, d.adrelid), a.attidentity, a.attgenerated, a.attacl::text,
                   col_description(a.attrelid, a.attnum)
            FROM pg_attribute a
            LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
            WHERE a.attrelid = CAST(:t AS regclass) AND a.attnum > 0 AND NOT a.attisdropped
            ORDER BY a.attnum
            """,
            t=regclass,
        ),
        "constraints": _rows(
            c,
            """
            SELECT conname, contype, pg_get_constraintdef(oid), convalidated, obj_description(oid, 'pg_constraint')
            FROM pg_constraint WHERE conrelid = CAST(:t AS regclass) ORDER BY conname
            """,
            t=regclass,
        ),
        "indexes": _rows(
            c,
            "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'campaign' AND tablename = :n ORDER BY 1",
            n=table,
        ),
        "triggers": _rows(
            c,
            """
            SELECT tgname, pg_get_triggerdef(oid), tgenabled, obj_description(oid, 'pg_trigger')
            FROM pg_trigger WHERE tgrelid = CAST(:t AS regclass) AND NOT tgisinternal ORDER BY tgname
            """,
            t=regclass,
        ),
    }


def _view_fingerprint(c: Connection) -> dict[str, Any]:
    regclass = f"campaign.{_VIEW}"
    fingerprint = _table_fingerprint(c, _VIEW)
    fingerprint["definition"] = _rows(
        c, "SELECT pg_get_viewdef(CAST(:t AS regclass), true)", t=regclass
    )
    return fingerprint


def _function_fingerprint(c: Connection, schema: str, name: str) -> list[tuple[Any, ...]]:
    return _rows(
        c,
        """
        SELECT p.oid::regprocedure::text, pg_get_functiondef(p.oid), p.proowner::regrole::text, p.proacl::text,
               p.provolatile, p.prosecdef, p.proconfig::text, obj_description(p.oid, 'pg_proc')
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = :s AND p.proname = :n ORDER BY 1
        """,
        s=schema,
        n=name,
    )


def _descriptions(c: Connection) -> list[tuple[Any, ...]]:
    """Every comment on an object of the campaign, rules, world and core schemas, named by what it describes."""
    return _rows(
        c,
        """
        SELECT pg_describe_object(d.classoid, d.objoid, d.objsubid), d.description
        FROM pg_description d
        WHERE d.classoid IN ('pg_class'::regclass, 'pg_proc'::regclass)
          AND (
            (d.classoid = 'pg_class'::regclass AND EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.oid = d.objoid AND n.nspname IN ('campaign', 'rules', 'world', 'core')))
            OR (d.classoid = 'pg_proc'::regclass AND EXISTS (
                SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
                WHERE p.oid = d.objoid AND n.nspname IN ('campaign', 'rules', 'world', 'core')))
          )
        ORDER BY 1, 2
        """,
    )


def _catalog_163(c: Connection) -> dict[str, Any]:
    """Everything revision 164 removes or rewrites, as the catalog states it."""
    return {
        "tables": {t: _table_fingerprint(c, t) for t in _TABLES},
        "view": _view_fingerprint(c),
        "functions": {f: _function_fingerprint(c, "campaign", f) for f in _FUNCTIONS},
        "guard": _function_fingerprint(c, "rules", "enforce_world_ruleset_still_in_use"),
        "descriptions": _descriptions(c),
    }


def _live_catalog(c: Connection) -> dict[str, Any]:
    return {
        "tables": {t: _table_fingerprint(c, t) for t in _LIVE_TABLES},
        "kept": {f"{s}.{n}": _function_fingerprint(c, s, n) for s, n in _KEPT_FUNCTIONS},
    }


def _without_comments(catalog: dict[str, Any]) -> dict[str, Any]:
    """The live catalog with every comment blanked: the upgrade rewrites the "Staged" comments of live objects."""

    def blank(rows: list[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
        return [(*row[:-1], None) for row in rows]

    return {
        "tables": {
            table: {
                key: blank(rows)
                if key in ("relation", "columns", "constraints", "triggers")
                else rows
                for key, rows in fingerprint.items()
            }
            for table, fingerprint in catalog["tables"].items()
        },
        "kept": {name: blank(rows) for name, rows in catalog["kept"].items()},
    }


def _present(c: Connection) -> dict[str, list[str]]:
    return {
        "relations": [
            str(r[0])
            for r in c.execute(
                text(
                    "SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'campaign' AND c.relname = ANY(:r) ORDER BY 1"
                ),
                {"r": [*_TABLES, _VIEW]},
            )
        ],
        "functions": [
            str(r[0])
            for r in c.execute(
                text(
                    "SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                    "WHERE n.nspname = 'campaign' AND p.proname = ANY(:f) ORDER BY 1"
                ),
                {"f": list(_FUNCTIONS)},
            )
        ],
    }


def _seed(c: Connection) -> dict[str, Any]:
    """Legacy rows in all six tables and live campaign-keyed state, on a database at revision 163."""
    world = make_world(c, f"rm-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(c, world)
    timeline = make_timeline(c, world, is_primary=True)
    campaign = make_campaign(
        c, timeline, ruleset_version_id=version, lifecycle_status_code="pending"
    )
    character = make_character(c, world, name="Bearer")
    item = make_item_instance(
        c, world, make_item_definition(c, version, code=f"r_{uuid.uuid4().hex[:6]}")
    )
    condition = make_condition(c, version, "poisoned")
    resource = make_resource_definition(c, version, "ki_points")
    params = {
        "t": timeline,
        "ch": character,
        "i": item,
        "co": condition,
        "re": resource,
    }
    for table, trigger in _BLOCK_TRIGGERS:
        c.execute(text(f"ALTER TABLE campaign.{table} DISABLE TRIGGER {trigger}"))
    for sql in (
        "INSERT INTO campaign.character_state (timeline_id, character_id, current_hit_points, maximum_hit_points) "
        "VALUES (:t, :ch, 7, 12)",
        "INSERT INTO campaign.character_conditions (timeline_id, character_id, condition_id) VALUES (:t, :ch, :co)",
        "INSERT INTO campaign.character_resources (timeline_id, character_id, resource_definition_id, "
        "current_amount, maximum_amount) VALUES (:t, :ch, :re, 1, 4)",
        "INSERT INTO campaign.item_state (timeline_id, item_instance_id, quantity) VALUES (:t, :i, 5)",
        "INSERT INTO campaign.inventory_entries (timeline_id, item_instance_id, holder_entity_id) "
        "VALUES (:t, :i, :ch)",
        "INSERT INTO campaign.item_attunements (timeline_id, item_instance_id, character_id) VALUES (:t, :i, :ch)",
    ):
        c.execute(text(sql), params)
    for table, trigger in _BLOCK_TRIGGERS:
        c.execute(text(f"ALTER TABLE campaign.{table} ENABLE TRIGGER {trigger}"))

    make_campaign_character_state(
        c, campaign, character, current_hit_points=3, maximum_hit_points=9
    )
    make_campaign_character_condition(c, campaign, character, condition, source_description="live")
    make_campaign_character_resource(
        c, campaign, character, resource, current_amount=2, maximum_amount=3
    )
    c.execute(
        text(
            "INSERT INTO campaign.campaign_item_state (campaign_id, timeline_id, item_instance_id, quantity) "
            "VALUES (:c, :t, :i, 2)"
        ),
        {"c": campaign, "t": timeline, "i": item},
    )
    c.execute(
        text(
            "INSERT INTO campaign.campaign_inventory_entries (campaign_id, timeline_id, item_instance_id, "
            "holder_entity_id) VALUES (:c, :t, :i, :ch)"
        ),
        {"c": campaign, "t": timeline, "i": item, "ch": character},
    )
    c.execute(
        text(
            "INSERT INTO campaign.campaign_item_attunements (campaign_id, timeline_id, item_instance_id, "
            "character_id) VALUES (:c, :t, :i, :ch)"
        ),
        {"c": campaign, "t": timeline, "i": item, "ch": character},
    )
    make_item_ownership(c, timeline, item, owner_entity_id=character)
    return {"campaign": campaign, "timeline": timeline, "item": item, "character": character}


_LIVE_COUNTS = {
    "campaign_character_state": 1,
    "campaign_character_conditions": 1,
    "campaign_character_resources": 1,
    "campaign_item_state": 1,
    "campaign_inventory_entries": 1,
    "campaign_item_attunements": 1,
    "item_ownership": 1,
}


def _live_counts(c: Connection) -> dict[str, int]:
    return {
        t: int(c.execute(text(f"SELECT count(*) FROM campaign.{t}")).scalar_one())
        for t in _LIVE_COUNTS
    }


def test_d1_d2_d3_rows_present_view_and_tables_are_dropped_and_the_downgrade_rebuilds_the_163_catalog() -> (
    None
):
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as c:
            assert _current(c) == _PREVIOUS
            seed = _seed(c)
            # The legacy rows and the view that reads two of the tables are there.
            for table in _TABLES:
                assert c.execute(text(f"SELECT count(*) FROM campaign.{table}")).scalar_one() == 1
            assert c.execute(text(f"SELECT count(*) FROM campaign.{_VIEW}")).scalar_one() == 1
            before = _catalog_163(c)
            live_before = _live_catalog(c)
            assert _live_counts(c) == _LIVE_COUNTS
            assert before["view"]["relation"][0][0] == "v"
            assert before["view"]["relation"][0][6] is not None  # the view carries a comment
            audit_before = c.execute(text("SELECT count(*) FROM audit.change_log")).scalar_one()

        # D1 and D3: the upgrade drops everything, rows included, and keeps the live state.
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as c:
            assert _current(c) == _REVISION
            assert _present(c) == {"relations": [], "functions": []}
            for schema, name in _KEPT_FUNCTIONS:
                assert _function_fingerprint(c, schema, name), (schema, name)
            assert _live_counts(c) == _LIVE_COUNTS
            assert (
                c.execute(text("SELECT count(*) FROM audit.change_log")).scalar_one()
                == audit_before
            )
            assert _without_comments(_live_catalog(c)) == _without_comments(live_before)
            held = c.execute(
                text(
                    "SELECT current_hit_points, maximum_hit_points FROM campaign.campaign_character_state "
                    "WHERE campaign_id = :c AND character_id = :k"
                ),
                {"c": seed["campaign"], "k": seed["character"]},
            ).one()
            assert tuple(held) == (3, 9)
            owner = c.execute(
                text(
                    "SELECT owner_entity_id FROM campaign.item_ownership WHERE item_instance_id = :i"
                ),
                {"i": seed["item"]},
            ).scalar_one()
            assert owner == seed["character"]
            # Nothing at head depends on a retired name: no object, no function body, no comment.
            assert _retired_references(c) == []

        # D2: the downgrade rebuilds the 163 catalog, view included; the tables come back empty.
        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as c:
            assert _current(c) == _PREVIOUS
            after = _catalog_163(c)
            assert after == before
            for table in _TABLES:
                assert c.execute(text(f"SELECT count(*) FROM campaign.{table}")).scalar_one() == 0
            assert c.execute(text(f"SELECT count(*) FROM campaign.{_VIEW}")).scalar_one() == 0
            assert _live_catalog(c) == live_before
            assert _live_counts(c) == _LIVE_COUNTS

        # The re-upgrade repeats D1 and leaves no drift.
        _alembic_upgrade(test_url, "head")
        with engine.begin() as c:
            assert _present(c) == {"relations": [], "functions": []}
            assert _retired_references(c) == []
            assert _live_counts(c) == _LIVE_COUNTS
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


_RETIRED_NAME = re.compile(
    r"(?<![A-Za-z_])campaign\.(character_state|character_conditions|character_resources|item_state|"
    r"inventory_entries|item_attunements|character_inventory)(?![A-Za-z_])"
)
_RETIRED_FUNCTION = re.compile("|".join(_FUNCTIONS))


def _retired_references(c: Connection) -> list[str]:
    """Function bodies and comments in the application schemas that still name a retired table, view or function."""
    found: list[str] = []
    for signature, body in c.execute(
        text(
            "SELECT p.oid::regprocedure::text, p.prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname IN ('campaign', 'rules', 'world', 'core', 'character', 'narrative', 'knowledge', "
            "'security', 'audit')"
        )
    ):
        if _RETIRED_NAME.search(body) or _RETIRED_FUNCTION.search(body):
            found.append(f"function {signature}")
    for name, description in _descriptions(c):
        if _RETIRED_NAME.search(description) or _RETIRED_FUNCTION.search(description):
            found.append(f"comment on {name}")
    return found


def test_d4_the_live_ruleset_guard_keeps_every_branch_but_the_two_legacy_ones(
    db_connection: Connection,
) -> None:
    body = db_connection.execute(
        text(
            "SELECT prosrc FROM pg_proc WHERE oid = 'rules.enforce_world_ruleset_still_in_use()'::regprocedure"
        )
    ).scalar_one()
    assert _RETIRED_NAME.search(body) is None
    # The campaign-keyed branches and the pin, build and species branches remain.
    for needle in (
        "campaign.campaign_character_conditions",
        "campaign.campaign_character_resources",
        "campaign.campaigns",
        "character.character_builds",
        "campaign character condition",
        "campaign character resource",
    ):
        assert needle in body, needle
    assert "applied character condition" not in body and "tracked character resource" not in body
    for schema, name in _KEPT_FUNCTIONS:
        assert _function_fingerprint(db_connection, schema, name), (schema, name)
    assert _present(db_connection) == {"relations": [], "functions": []}


def test_revision_164_is_the_only_one_follows_163_has_a_short_id_and_never_cascades() -> None:
    matches = sorted(_VERSIONS.glob("164_*.py"))
    assert [m.name for m in matches] == ["164_retire_timeline_mech_state.py"]
    module = _module()
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
    assert len(module.revision) <= 32
    source = matches[0].read_text(encoding="utf-8")
    code = "\n".join(
        line for line in source.splitlines() if not line.lstrip().startswith(("#", '"""'))
    )
    assert not re.search(
        r"\bCASCADE\b", code.split("def upgrade", 1)[1].split("def downgrade", 1)[0]
    )
    # The view is dropped explicitly and before the tables it reads.
    upgrade = source.split("def upgrade", 1)[1].split("def downgrade", 1)[0]
    assert upgrade.index("DROP VIEW campaign.character_inventory") < upgrade.index("DROP TABLE")
