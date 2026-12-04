"""Revision 160 `160_effect_authoring_rule` (P15-C16-S02-T01; plan §3.2 A5, §5.2, §8.2).

On a throwaway database: install to head, the deferred constraint trigger and its function are present; downgrade
to 159 drops exactly those and leaves every effect and attribution in place (A-1: nothing is rewritten); reinstall;
`alembic check` finds no drift. A protected effect committed unattributed at 159 survives the upgrade to 160 unchanged
and unchecked (the rule is for new rows only).
"""

import importlib.util
import uuid
from pathlib import Path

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
    make_event,
    make_event_effect,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

_PREVIOUS = "159_effect_classification"
_REVISION = "160_effect_authoring_rule"


def _rule(c: Connection) -> list[tuple[str, bool, bool, str]]:
    """(trigger, deferrable, initially deferred, function) for the authoring rule, if installed."""
    rows = c.execute(
        text("""
            SELECT t.tgname, t.tgdeferrable, t.tginitdeferred, p.proname
            FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid
            WHERE t.tgrelid = 'narrative.event_effects'::regclass
              AND t.tgname = 'tr_event_effects_require_origin_attribution'
        """)
    ).all()
    return [(str(r[0]), bool(r[1]), bool(r[2]), str(r[3])) for r in rows]


def _function_exists(c: Connection) -> bool:
    return bool(
        c.execute(
            text(
                "SELECT to_regprocedure('narrative.enforce_effect_origin_attribution()') IS NOT NULL"
            )
        ).scalar_one()
    )


def _current(c: Connection) -> str:
    return str(c.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one())


def test_install_downgrade_reinstall_and_no_drift() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        # At 159 a protected effect commits without attribution: the shape every pre-160 effect has.
        with engine.begin() as c:
            world = make_world(c, f"rev160-{uuid.uuid4().hex[:8]}")
            timeline = make_timeline(c, world, is_primary=True)
            campaign = make_campaign(c, timeline, "A", lifecycle_status_code="pending")
            event = make_event(
                c, world, timeline, make_world_time(c, world, 10), campaign_id=campaign
            )
            legacy = make_event_effect(
                c,
                event,
                target_entity_id=make_character(c, world, name="Subject"),
                target_component="current_hit_points",
            )
            assert _rule(c) == [] and not _function_exists(c)

        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as c:
            assert _current(c) == _REVISION
            assert _rule(c) == [
                (
                    "tr_event_effects_require_origin_attribution",
                    True,
                    True,
                    "enforce_effect_origin_attribution",
                )
            ]
            # The retained effect is untouched and still unattributed (A-1).
            assert (
                c.execute(
                    text(
                        "SELECT count(*) FROM narrative.event_effects ee "
                        "LEFT JOIN campaign.event_effect_attributions a USING (event_effect_id) "
                        "WHERE ee.event_effect_id = :e AND a.event_effect_id IS NULL"
                    ),
                    {"e": legacy},
                ).scalar_one()
                == 1
            )
            # A later write to the same event commits: the rule checks only the rows a transaction inserts, never
            # the retained one, and a narrative effect needs no attribution.
            make_event_effect(c, event, target_component="current_world_time_id")

        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as c:
            assert _current(c) == _PREVIOUS
            assert _rule(c) == [] and not _function_exists(c)
            assert (
                c.execute(
                    text("SELECT count(*) FROM narrative.event_effects WHERE event_effect_id = :e"),
                    {"e": legacy},
                ).scalar_one()
                == 1
            )

        _alembic_upgrade(test_url, "head")
        with engine.begin() as c:
            assert len(_rule(c)) == 1
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_160_is_the_only_one_and_follows_159() -> None:
    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("160_*.py"))
    assert [m.name for m in matches] == ["160_effect_authoring_rule.py"]
    spec = importlib.util.spec_from_file_location("rev160", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
    # core.alembic_version.version_num is VARCHAR(32): the planned name `160_mechanical_effect_attribution` is 33.
    assert len(module.revision) <= 32 < len("160_mechanical_effect_attribution")
