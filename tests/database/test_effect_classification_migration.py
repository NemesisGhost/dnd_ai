"""Migration 159 (P15-C16-S01-T01, acceptance cases E1, E4, E6, E7 and E8): the effect-code registry and the origin
attributions, staged.

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §3.1, §3.2 and §6.1. Throwaway databases only.

- E1: install to 159, downgrade to 158 and reinstall; `alembic check` at head finds no drift.
- E4: an effect row with an unregistered code written at 158 survives the upgrade unchanged (the registry key is
  NOT VALID). It is history, not a new write: an update that keeps its code is not re-validated, and nothing
  attributes, converts or deletes it. Re-keying it to another unregistered code is refused.
- E6 (A3): an attribution recorded in a later transaction than its effect is refused. A mechanical effect written
  at 158 keeps a NULL creating-transaction stamp after the upgrade (no backfill), cannot be stamped later and cannot
  be attributed (ADR 0021 A-1). The transaction-identity cases themselves are in
  test_effect_attribution_transaction_identity.py.
- E7: grants. The lookups and the registry are SELECT-only to app_read_write; the attributions SELECT and INSERT
  only; integration_worker and app_read_only hold nothing on any of the four tables.
- E8 (A7): the downgrade succeeds while no attribution exists and removes only revision 159's objects; it refuses,
  naming the table, once one exists.
"""

import importlib.util
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, create_engine, text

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
    make_event,
    make_event_effect,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

_PREVIOUS = "158_campaign_item_state"
_REVISION = "159_effect_classification"
_LOOKUPS = ("effect_attribution_bases", "effect_classes", "effect_component_classes")
_TABLES = (*_LOOKUPS, "event_effect_attributions")
_FUNCTIONS = (
    "campaign.enforce_effect_history_append_only",
    "campaign.enforce_event_effect_attribution",
    "narrative.stamp_event_effect_transaction",
)
_EFFECT_OBJECTS = (
    "fk_event_effects_target_component",
    "ux_event_effects_effect_event",
    "ix_event_effects_target_component",
)
_LEGACY_CODE = "legacy_unregistered_code"


def _current(c: Connection) -> str:
    return str(c.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one())


def _objects(c: Connection) -> dict[str, Any]:
    return {
        "tables": sorted(
            c.execute(
                text(
                    "SELECT tablename FROM pg_tables WHERE schemaname = 'campaign' AND tablename = ANY(:t)"
                ),
                {"t": list(_TABLES)},
            ).scalars()
        ),
        "functions": sorted(
            c.execute(
                text(
                    "SELECT n.nspname || '.' || p.proname FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid = p.pronamespace "
                    "WHERE n.nspname || '.' || p.proname = ANY(:f)"
                ),
                {"f": list(_FUNCTIONS)},
            ).scalars()
        ),
        "effect_objects": sorted(
            c.execute(
                text("""
                    SELECT conname FROM pg_constraint
                    WHERE conrelid = 'narrative.event_effects'::regclass AND conname = ANY(:o)
                    UNION -- a unique constraint is also an index of the same name: count it once
                    SELECT indexname FROM pg_indexes
                    WHERE schemaname = 'narrative' AND tablename = 'event_effects' AND indexname = ANY(:o)
                """),
                {"o": list(_EFFECT_OBJECTS)},
            ).scalars()
        ),
    }


def _effects_catalog(c: Connection) -> list[tuple[Any, ...]]:
    """narrative.event_effects' columns, constraints, indexes and triggers, to prove the downgrade restores them."""
    return [
        tuple(r)
        for r in c.execute(
            text("""
                SELECT 'a', attname, format_type(atttypid, atttypmod) FROM pg_attribute
                WHERE attrelid = 'narrative.event_effects'::regclass AND attnum > 0 AND NOT attisdropped
                UNION ALL
                SELECT 'c', conname, pg_get_constraintdef(oid) FROM pg_constraint
                WHERE conrelid = 'narrative.event_effects'::regclass
                UNION ALL
                SELECT 'i', indexname, indexdef FROM pg_indexes
                WHERE schemaname = 'narrative' AND tablename = 'event_effects'
                UNION ALL
                SELECT 't', tgname, pg_get_triggerdef(oid) FROM pg_trigger
                WHERE tgrelid = 'narrative.event_effects'::regclass AND NOT tgisinternal
                ORDER BY 1, 2
            """)
        )
    ]


def _seed_at_158(engine: Engine) -> dict[str, Any]:
    """Campaign A's event with two retained effects: one whose code no registry will hold, and a mechanical one."""
    with engine.begin() as c:
        world = make_world(c, f"ecm-{uuid.uuid4().hex[:8]}")
        timeline = make_timeline(c, world, is_primary=True)
        t0 = make_world_time(c, world, 10)
        # Pending: a committed active campaign must keep an access manager, which this test does not need.
        campaign = make_campaign(c, timeline, "A", lifecycle_status_code="pending")
        character = make_character(c, world, name="Subject")
        event = make_event(c, world, timeline, t0, campaign_id=campaign)
        legacy = make_event_effect(
            c, event, target_entity_id=character, target_component=_LEGACY_CODE, new_value=1
        )
        legacy_hp = make_event_effect(
            c, event, target_entity_id=character, target_component="current_hit_points", new_value=3
        )
    return {
        "world": world,
        "timeline": timeline,
        "t0": t0,
        "campaign": campaign,
        "character": character,
        "event": event,
        "legacy": legacy,
        "legacy_hp": legacy_hp,
    }


def _legacy_row(c: Connection, effect: uuid.UUID) -> tuple[Any, ...]:
    return tuple(
        c.execute(
            text(
                "SELECT target_component, new_value, created_at FROM narrative.event_effects "
                "WHERE event_effect_id = :e"
            ),
            {"e": effect},
        ).one()
    )


def _attribute(c: Connection, effect: uuid.UUID, event: uuid.UUID, campaign: uuid.UUID) -> None:
    c.execute(
        text("""
            INSERT INTO campaign.event_effect_attributions
                (event_effect_id, event_id, campaign_id, effect_attribution_basis_id)
            VALUES (:effect, :event, :campaign,
                    (SELECT effect_attribution_basis_id FROM campaign.effect_attribution_bases
                     WHERE code = 'authorized_at_write'))
        """),
        {"effect": effect, "event": event, "campaign": campaign},
    )


def _grants(c: Connection) -> dict[tuple[str, str], str]:
    rows = c.execute(
        text("""
            SELECT table_name, grantee, string_agg(privilege_type, ',' ORDER BY privilege_type)
            FROM information_schema.role_table_grants
            WHERE table_schema = 'campaign' AND table_name = ANY(:t)
              AND grantee IN ('app_read_write', 'app_read_only', 'integration_worker')
            GROUP BY table_name, grantee
        """),
        {"t": list(_TABLES)},
    ).all()
    return {(str(r[0]), str(r[1])): str(r[2]) for r in rows}


def test_e1_e4_e6_e7_e8_install_retained_code_same_transaction_grants_and_downgrade() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        seed = _seed_at_158(engine)
        with engine.begin() as c:
            catalog_158 = _effects_catalog(c)
            legacy_158 = _legacy_row(c, seed["legacy"])
            assert _objects(c) == {"tables": [], "functions": [], "effect_objects": []}

        # E4: the upgrade validates no existing row.
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as c:
            assert _current(c) == _REVISION
            assert _objects(c) == {
                "tables": sorted(_TABLES),
                "functions": sorted(_FUNCTIONS),
                "effect_objects": sorted(_EFFECT_OBJECTS),
            }
            assert _legacy_row(c, seed["legacy"]) == legacy_158
            validated = c.execute(
                text(
                    "SELECT convalidated FROM pg_constraint WHERE conname = 'fk_event_effects_target_component'"
                )
            ).scalar_one()
            assert validated is False
            # The stamp's types, asserted here because `alembic check` cannot reflect xid8 and so ignores its type.
            stamp_types = c.execute(
                text("""
                    SELECT attname, format_type(atttypid, atttypmod), attnotnull FROM pg_attribute
                    WHERE attrelid = 'narrative.event_effects'::regclass
                      AND attname IN ('created_transaction_id', 'created_system_identifier')
                    ORDER BY attname
                """)
            ).all()
            assert [tuple(r) for r in stamp_types] == [
                ("created_system_identifier", "bigint", False),
                ("created_transaction_id", "xid8", False),
            ]
            assert (
                c.execute(
                    text("SELECT count(*) FROM campaign.event_effect_attributions")
                ).scalar_one()
                == 0
            )
            # E7: grants.
            assert _grants(c) == {
                ("effect_attribution_bases", "app_read_write"): "SELECT",
                ("effect_classes", "app_read_write"): "SELECT",
                ("effect_component_classes", "app_read_write"): "SELECT",
                ("event_effect_attributions", "app_read_write"): "INSERT,SELECT",
            }

        # E4: the retained row is history. Keeping its code, it is not re-validated; re-keying it is refused.
        with engine.begin() as c:
            c.execute(
                text(
                    "UPDATE narrative.event_effects SET new_value = '2'::jsonb WHERE event_effect_id = :e"
                ),
                {"e": seed["legacy"]},
            )
        with engine.connect() as c, pytest.raises(Exception) as exc, c.begin():
            c.execute(
                text(
                    "UPDATE narrative.event_effects SET target_component = 'another_unregistered' "
                    "WHERE event_effect_id = :e"
                ),
                {"e": seed["legacy"]},
            )
        assert "fk_event_effects_target_component" in str(exc.value)
        with engine.begin() as c:
            assert (
                c.execute(
                    text(
                        "SELECT target_component FROM narrative.event_effects WHERE event_effect_id = :e"
                    ),
                    {"e": seed["legacy"]},
                ).scalar_one()
                == _LEGACY_CODE
            )

        # E8: the downgrade succeeds while no attribution exists and restores event_effects exactly.
        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as c:
            assert _current(c) == _PREVIOUS
            assert _objects(c) == {"tables": [], "functions": [], "effect_objects": []}
            assert _effects_catalog(c) == catalog_158
        _alembic_upgrade(test_url, _REVISION)

        # E6 (A3): a mechanical effect committed in one transaction cannot be attributed in a later one.
        with engine.begin() as c:
            hp = make_event_effect(
                c,
                seed["event"],
                target_entity_id=seed["character"],
                target_component="current_hit_points",
                new_value=5,
            )
        with engine.connect() as c, pytest.raises(Exception) as exc, c.begin():
            _attribute(c, hp, seed["event"], seed["campaign"])
        assert "was not written in this transaction" in str(exc.value)

        # E6 (A3) for history: the mechanical effect written at 158 was not stamped by the upgrade, cannot be
        # stamped now, and cannot be attributed.
        with engine.begin() as c:
            assert tuple(
                c.execute(
                    text(
                        "SELECT created_transaction_id, created_system_identifier FROM narrative.event_effects "
                        "WHERE event_effect_id = :e"
                    ),
                    {"e": seed["legacy_hp"]},
                ).one()
            ) == (None, None)
        with engine.connect() as c, pytest.raises(Exception) as exc, c.begin():
            c.execute(
                text(
                    "UPDATE narrative.event_effects SET created_transaction_id = pg_current_xact_id(), "
                    "created_system_identifier = (SELECT system_identifier FROM pg_control_system()) "
                    "WHERE event_effect_id = :e"
                ),
                {"e": seed["legacy_hp"]},
            )
        assert "are set only by the INSERT" in str(exc.value)
        with engine.connect() as c, pytest.raises(Exception) as exc, c.begin():
            _attribute(c, seed["legacy_hp"], seed["event"], seed["campaign"])
        assert "was not written in this transaction" in str(exc.value)

        # The same-transaction write is accepted, and from then on the downgrade refuses.
        with engine.begin() as c:
            fresh = make_event_effect(
                c,
                seed["event"],
                target_entity_id=seed["character"],
                target_component="current_hit_points",
                new_value=4,
            )
            _attribute(c, fresh, seed["event"], seed["campaign"])
        refused = _alembic(test_url, "downgrade", _PREVIOUS)
        assert refused.returncode != 0
        assert (
            "Refusing to drop campaign.event_effect_attributions: it holds rows" in refused.stderr
        ), refused.stderr
        with engine.begin() as c:
            assert _current(c) == _REVISION
            assert (
                c.execute(
                    text("SELECT count(*) FROM campaign.event_effect_attributions")
                ).scalar_one()
                == 1
            )
            # Nothing attributed or changed the retained row.
            assert (
                c.execute(
                    text(
                        "SELECT target_component FROM narrative.event_effects WHERE event_effect_id = :e"
                    ),
                    {"e": seed["legacy"]},
                ).scalar_one()
                == _LEGACY_CODE
            )

        # E1: head has no drift.
        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_159_is_the_only_one_and_follows_158() -> None:
    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("159_*.py"))
    assert [m.name for m in matches] == ["159_effect_classification.py"]
    spec = importlib.util.spec_from_file_location("rev159", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
    assert len(module.revision) <= 32
