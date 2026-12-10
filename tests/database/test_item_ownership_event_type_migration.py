"""Revision 163 (item_ownership_changed event type): round trip on a throwaway database (P15-C19-S01-T01)."""

import pytest
from sqlalchemy import create_engine, text

from tests.database.test_organization_hierarchy_migration import _alembic
from tests.database.test_phase8_populated_upgrade import (
    _alembic_upgrade,
    _connect_args,
    _drop_database,
    _provision_database,
)
from tests.factories import make_event, make_timeline, make_world, make_world_time

pytestmark = pytest.mark.database

CODE = "item_ownership_changed"
PREVIOUS = "162_conditions_resources_cutover"
REVISION = "163_item_ownership_event_type"


def _present(connection) -> int:  # type: ignore[no-untyped-def]
    return int(
        connection.execute(
            text("SELECT count(*) FROM narrative.event_types WHERE code = :c"), {"c": CODE}
        ).scalar()
        or 0
    )


def test_upgrade_downgrade_and_reupgrade_and_the_revision_id_fits_alembic_version() -> None:
    # alembic_version.version_num is varchar(32): a longer revision id fails the upgrade itself.
    assert len(REVISION) <= 32
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.connect() as connection:
            assert _present(connection) == 0
        _alembic_upgrade(test_url, REVISION)
        with engine.connect() as connection:
            assert _present(connection) == 1
        downgraded = _alembic(test_url, "downgrade", PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.connect() as connection:
            assert _present(connection) == 0
        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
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
                event_type_code=CODE,
            )
        refused = _alembic(test_url, "downgrade", PREVIOUS)
        assert refused.returncode != 0
        assert "events of type item_ownership_changed exist" in refused.stdout + refused.stderr
        with engine.connect() as connection:
            assert _present(connection) == 1  # nothing was removed
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)
