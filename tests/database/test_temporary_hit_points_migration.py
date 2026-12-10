"""Revision 165 (temporary_hit_points event type and effect component): round trip on a throwaway database
(P15-C20-S01-T01, acceptance case H9; plan section 5).

- The upgrade adds one event type and one registry row (`temporary_hit_points` -> `campaign_mechanical`).
- A clean downgrade removes both, leaves revision 159's registry guard enabled and the registry at its 35 rows, and a
  re-upgrade to head passes `alembic check`.
- The downgrade refuses, by name and without removing anything, while an event of the type exists, and while an effect
  with the component exists (the two protections are separate: the second is reached with no typed event).
"""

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
    make_character,
    make_event,
    make_event_effect,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

EVENT_TYPE = "temporary_hit_points_set"
COMPONENT = "temporary_hit_points"
PREVIOUS = "164_retire_timeline_mech_state"
REVISION = "165_temporary_hit_points_effect"
GUARD = "tr_effect_component_classes_append_only"


def _type_rows(connection: Connection) -> int:
    return int(
        connection.execute(
            text("SELECT count(*) FROM narrative.event_types WHERE code = :c"), {"c": EVENT_TYPE}
        ).scalar()
        or 0
    )


def _registry(connection: Connection) -> dict[str, str]:
    return {
        str(r[0]): str(r[1])
        for r in connection.execute(
            text("""
                SELECT r.target_component, c.code FROM campaign.effect_component_classes r
                JOIN campaign.effect_classes c ON c.effect_class_id = r.effect_class_id
            """)
        )
    }


def _guard_enabled(connection: Connection) -> bool:
    return (
        connection.execute(
            text(
                "SELECT tgenabled FROM pg_trigger WHERE tgname = :n "
                "AND tgrelid = 'campaign.effect_component_classes'::regclass"
            ),
            {"n": GUARD},
        ).scalar()
        == "O"
    )


def test_upgrade_downgrade_and_reupgrade_and_the_revision_id_fits_alembic_version() -> None:
    # alembic_version.version_num is varchar(32): a longer revision id fails the upgrade itself.
    assert len(REVISION) <= 32
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.connect() as connection:
            assert _type_rows(connection) == 0
            before = _registry(connection)
            assert len(before) == 35 and COMPONENT not in before
        _alembic_upgrade(test_url, REVISION)
        with engine.connect() as connection:
            assert _type_rows(connection) == 1
            after = _registry(connection)
            assert len(after) == 36 and after[COMPONENT] == "campaign_mechanical"
            assert {k: v for k, v in after.items() if k != COMPONENT} == before
            assert _guard_enabled(connection)
        downgraded = _alembic(test_url, "downgrade", PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.connect() as connection:
            assert _type_rows(connection) == 0
            assert _registry(connection) == before
            assert _guard_enabled(connection)  # the registry is append-only again
        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        with engine.connect() as connection:
            assert _type_rows(connection) == 1 and COMPONENT in _registry(connection)
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_the_registry_stays_append_only_for_the_app_role_after_the_revision() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, REVISION)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL ROLE app_read_write"))
            with pytest.raises(Exception, match="permission denied|append-only"):
                connection.execute(
                    text(
                        "DELETE FROM campaign.effect_component_classes "
                        "WHERE target_component = 'temporary_hit_points'"
                    )
                )
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_downgrade_refuses_while_an_event_of_the_type_exists() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, REVISION)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            world = make_world(connection)
            timeline = make_timeline(connection, world, is_primary=True)
            make_event(
                connection,
                world,
                timeline,
                make_world_time(connection, world, 1),
                event_type_code=EVENT_TYPE,
            )
        refused = _alembic(test_url, "downgrade", PREVIOUS)
        assert refused.returncode != 0
        assert "events of type temporary_hit_points_set exist" in refused.stdout + refused.stderr
        with engine.connect() as connection:  # nothing was removed, the guard is untouched
            assert _type_rows(connection) == 1 and COMPONENT in _registry(connection)
            assert _guard_enabled(connection)
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_downgrade_refuses_while_an_effect_with_the_component_exists() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, REVISION)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            world = make_world(connection)
            timeline = make_timeline(connection, world, is_primary=True)
            time_id = make_world_time(connection, world, 1)
            character = make_character(connection, world)
            # An event of another type: only the component protection can be the one that refuses. The effect is a
            # retained-shape row, written with triggers bypassed for this statement (no campaign, so no attribution).
            event = make_event(connection, world, timeline, time_id, event_type_code="other")
            connection.execute(text("SET LOCAL session_replication_role = replica"))
            make_event_effect(
                connection, event, target_entity_id=character, target_component=COMPONENT
            )
            connection.execute(text("SET LOCAL session_replication_role = origin"))
        refused = _alembic(test_url, "downgrade", PREVIOUS)
        assert refused.returncode != 0
        assert "effects of component temporary_hit_points exist" in refused.stdout + refused.stderr
        with engine.connect() as connection:
            assert _type_rows(connection) == 1 and COMPONENT in _registry(connection)
            assert _guard_enabled(connection)
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)
