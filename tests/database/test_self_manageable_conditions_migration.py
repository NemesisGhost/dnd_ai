"""Revision 166 (self-manageable condition designations): round trip on a throwaway database (P15-C20-S02-T02,
acceptance case CD12; plan section 4.1.3).

- The upgrade adds the empty table with its partial unique index, history guard and pinned-version trigger.
- A clean downgrade drops the table and its function; a re-upgrade to head passes `alembic check`.
- The downgrade refuses, by name and without removing anything, while a row exists.
- The runtime role can insert, update and read but not delete or truncate, and the history guard refuses everything but
  one ending. The integration worker and the reporting role can do nothing. (The exact grant matrix is asserted in
  test_role_grants.py's TABLE_SPECIFIC_GRANTS.)
"""

import uuid

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from tests.database.test_organization_hierarchy_migration import _alembic
from tests.database.test_phase8_populated_upgrade import (
    _alembic_upgrade,
    _connect_args,
    _drop_database,
    _provision_database,
)
from tests.factories import (
    make_campaign,
    make_condition,
    make_ruleset_version_for_world,
    make_timeline,
    make_user,
    make_world,
)

pytestmark = pytest.mark.database

PREVIOUS = "165_temporary_hit_points_effect"
REVISION = "166_self_manageable_conditions"
TABLE = "campaign.campaign_self_manageable_conditions"


def _table_exists(connection: Connection) -> bool:
    return bool(
        connection.execute(text("SELECT to_regclass(:t) IS NOT NULL"), {"t": TABLE}).scalar()
    )


def _function_exists(connection: Connection) -> bool:
    return bool(
        connection.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                "WHERE n.nspname = 'campaign' "
                "AND p.proname = 'enforce_self_manageable_condition_history')"
            )
        ).scalar()
    )


def _cast(connection: Connection) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]:
    world = make_world(connection)
    timeline = make_timeline(connection, world, is_primary=True)
    version = make_ruleset_version_for_world(connection, world)
    campaign = make_campaign(
        connection, timeline, "C", ruleset_version_id=version, lifecycle_status_code="pending"
    )
    return (
        campaign,
        make_condition(connection, version, "prone"),
        make_user(connection, "gm"),
        world,
    )


def test_upgrade_downgrade_refusal_and_reupgrade_and_the_revision_id_fits_alembic_version() -> None:
    assert len(REVISION) <= 32  # alembic_version.version_num is varchar(32)
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.connect() as connection:
            assert not _table_exists(connection)
        _alembic_upgrade(test_url, REVISION)
        with engine.begin() as connection:
            assert _table_exists(connection) and _function_exists(connection)
            campaign, condition, user, _ = _cast(connection)
            connection.execute(
                text(
                    f"INSERT INTO {TABLE} (campaign_id, condition_id, designated_by_user_id) "  # noqa: S608
                    "VALUES (:c, :k, :u)"
                ),
                {"c": campaign, "k": condition, "u": user},
            )
        refused = _alembic(test_url, "downgrade", PREVIOUS)
        assert refused.returncode != 0
        assert "campaign_self_manageable_conditions" in refused.stdout + refused.stderr
        with engine.connect() as connection:  # nothing was removed
            assert _table_exists(connection)
            assert connection.execute(text(f"SELECT count(*) FROM {TABLE}")).scalar() == 1  # noqa: S608
        with engine.begin() as connection:  # the migration owner may clear a throwaway database
            connection.execute(text("SET LOCAL session_replication_role = replica"))
            connection.execute(text(f"ALTER TABLE {TABLE} DISABLE TRIGGER USER"))  # noqa: S608
            connection.execute(text(f"DELETE FROM {TABLE}"))  # noqa: S608
        downgraded = _alembic(test_url, "downgrade", PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.connect() as connection:
            assert not _table_exists(connection) and not _function_exists(connection)
        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        with engine.connect() as connection:
            assert _table_exists(connection)
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_the_table_is_history_one_current_row_per_condition_and_pinned_to_the_campaign_version() -> (
    None
):
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, REVISION)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            campaign, condition, user, world = _cast(connection)
            other_version = make_ruleset_version_for_world(connection, world)
            foreign = make_condition(connection, other_version, "prone")
        insert = text(
            f"INSERT INTO {TABLE} (campaign_id, condition_id, designated_by_user_id) "  # noqa: S608
            "VALUES (:c, :k, :u) RETURNING campaign_self_manageable_condition_id"
        )
        args = {"c": campaign, "k": condition, "u": user}
        with engine.begin() as connection:
            first = connection.execute(insert, args).scalar_one()
        # a second current row for the same (campaign, condition) is refused
        with (
            pytest.raises(IntegrityError, match="ux_campaign_self_manageable_conditions_current"),
            engine.begin() as connection,
        ):
            connection.execute(insert, args)
        # a condition of another ruleset version than the campaign's pin is refused by the trigger
        with pytest.raises(IntegrityError, match="ruleset version"), engine.begin() as connection:
            connection.execute(insert, {**args, "k": foreign})
        # ending: both columns together, once; then a new current row is allowed
        with engine.begin() as connection:
            connection.execute(
                text(
                    f"UPDATE {TABLE} SET ended_at = now(), ended_by_user_id = :u "  # noqa: S608
                    "WHERE campaign_self_manageable_condition_id = :i"
                ),
                {"u": user, "i": first},
            )
        with engine.begin() as connection:
            assert connection.execute(insert, args).scalar_one() != first
        # ended_at without ended_by_user_id
        with pytest.raises((IntegrityError, DBAPIError)), engine.begin() as connection:
            connection.execute(
                text(
                    f"UPDATE {TABLE} SET ended_at = now() "  # noqa: S608
                    "WHERE campaign_id = :c AND ended_at IS NULL"
                ),
                args,
            )
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_the_runtime_role_cannot_delete_truncate_or_edit_an_ended_row_or_any_other_column() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, REVISION)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            campaign, condition, user, world = _cast(connection)
            second = make_condition(
                connection,
                connection.execute(
                    text(
                        "SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"
                    ),
                    {"c": campaign},
                ).scalar_one(),
                "blinded",
            )
            row = connection.execute(
                text(
                    f"INSERT INTO {TABLE} (campaign_id, condition_id, designated_by_user_id) "  # noqa: S608
                    "VALUES (:c, :k, :u) RETURNING campaign_self_manageable_condition_id"
                ),
                {"c": campaign, "k": condition, "u": user},
            ).scalar_one()
        # the runtime role designates and reads as itself
        with engine.begin() as connection:
            third = make_condition(
                connection,
                connection.execute(
                    text(
                        "SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"
                    ),
                    {"c": campaign},
                ).scalar_one(),
                "deafened",
            )
            connection.execute(text("SET LOCAL ROLE app_read_write"))
            connection.execute(
                text(
                    f"INSERT INTO {TABLE} (campaign_id, condition_id, designated_by_user_id) "  # noqa: S608
                    "VALUES (:c, :k, :u)"
                ),
                {"c": campaign, "k": third, "u": user},
            )
            assert (
                connection.execute(
                    text(f"SELECT count(*) FROM {TABLE} WHERE campaign_id = :c"),  # noqa: S608
                    {"c": campaign},
                ).scalar_one()
                == 2
            )
        for statement in (f"DELETE FROM {TABLE}", f"TRUNCATE {TABLE}"):  # noqa: S608
            with pytest.raises(DBAPIError, match="permission denied"), engine.begin() as connection:
                connection.execute(text("SET LOCAL ROLE app_read_write"))
                connection.execute(text(statement))
        # the integration worker and the reporting role can neither read nor write it
        for role in ("integration_worker", "app_read_only"):
            for statement in (
                f"SELECT count(*) FROM {TABLE}",
                f"INSERT INTO {TABLE} (campaign_id, condition_id, designated_by_user_id) "
                f"VALUES ('{campaign}', '{condition}', '{user}')",
                f"UPDATE {TABLE} SET ended_at = now()",
                f"DELETE FROM {TABLE}",
                f"TRUNCATE {TABLE}",
            ):
                with (
                    pytest.raises(DBAPIError, match="permission denied"),
                    engine.begin() as connection,
                ):
                    connection.execute(text(f"SET LOCAL ROLE {role}"))
                    connection.execute(text(statement))
        # another column cannot change, even for the migration owner (the history guard)
        with (
            pytest.raises(DBAPIError, match="only ended_at and ended_by_user_id"),
            engine.begin() as connection,
        ):
            connection.execute(
                text(
                    f"UPDATE {TABLE} SET condition_id = :k "  # noqa: S608
                    "WHERE campaign_self_manageable_condition_id = :i"
                ),
                {"k": second, "i": row},
            )
        with engine.begin() as connection:  # the runtime role may end it, once
            connection.execute(text("SET LOCAL ROLE app_read_write"))
            connection.execute(
                text(
                    f"UPDATE {TABLE} SET ended_at = now(), ended_by_user_id = :u "  # noqa: S608
                    "WHERE campaign_self_manageable_condition_id = :i"
                ),
                {"u": user, "i": row},
            )
        with pytest.raises(DBAPIError, match="never changed"), engine.begin() as connection:
            connection.execute(
                text(
                    f"UPDATE {TABLE} SET ended_at = now() "  # noqa: S608
                    "WHERE campaign_self_manageable_condition_id = :i"
                ),
                {"i": row},
            )
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)
