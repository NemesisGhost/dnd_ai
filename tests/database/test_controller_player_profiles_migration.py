# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""Migration 152 (P15-C12-S01-T02, B8): the two profile capability rows, the refusal triggers and the RC-10 grants.

Runs on throwaway databases: a populated upgrade (an existing profile and its version are untouched), the grants checked
**as the role** (`app_read_write` inserts and updates the head and inserts a version, and cannot delete, truncate or
update what it must not; `integration_worker` and `app_read_only` gain nothing), the refusal trigger on each of its three
tables for both effects, the lossless downgrade (profile data stays), a re-upgrade, and `alembic check` for drift. A
second case shows the vocabulary rows give the effective-access explanation its display names instead of raw codes.
"""

import uuid

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import DBAPIError

from dnd_ai.queries.effective_access import resolve_member_effective_access
from tests.database.test_control_assignment_resolution import (  # noqa: F401 - fixtures used by name
    ContentSetup,
    _character,
    _membership,
    _timeline,
    harness,
    s,
)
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
    make_control_assignment,
    make_membership_role,
    make_timeline,
    make_user,
    make_world,
)
from tests.player_profile_support import seed_player_profile

pytestmark = pytest.mark.database

PREVIOUS = "151_assign_control_delegations"
REVISION = "152_controller_player_profiles"
CODES = ("character.view_player_profile", "character.edit_player_profile")
HEAD = "campaign.character_player_profiles"
VERSIONS = "campaign.character_player_profile_versions"
GUARDS = "tr_%_reject_controller_profile"


def _capability_count(connection: Connection) -> int:
    return int(
        connection.execute(
            text("SELECT count(*) FROM security.capabilities WHERE code = ANY(:codes)"),
            {"codes": list(CODES)},
        ).scalar_one()
    )


def _guard_count(connection: Connection) -> int:
    return int(
        connection.execute(
            text("SELECT count(*) FROM pg_trigger WHERE tgname LIKE :p"), {"p": GUARDS}
        ).scalar_one()
    )


def _function_count(connection: Connection) -> int:
    return int(
        connection.execute(
            text(
                "SELECT count(*) FROM pg_proc "
                "WHERE proname = 'reject_controller_profile_capability_row'"
            )
        ).scalar_one()
    )


def _privileges(connection: Connection, role: str, table: str) -> set[str]:
    return {
        privilege
        for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE")
        if connection.execute(
            text("SELECT has_table_privilege(:r, :t, :p)"),
            {"r": role, "t": table, "p": privilege},
        ).scalar_one()
    }


def _refused(
    connection: Connection, statement: str, params: dict[str, object] | None = None
) -> str:
    nested = connection.begin_nested()
    try:
        with pytest.raises(DBAPIError) as raised:
            connection.execute(text(statement), params or {})
    finally:
        nested.rollback()
    return str(raised.value)


def test_populated_upgrade_grants_as_the_role_triggers_lossless_downgrade_and_no_drift() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            assert _capability_count(connection) == 0 and _guard_count(connection) == 0
            assert _privileges(connection, "app_read_write", HEAD) == {"SELECT"}
            world = make_world(connection, slug=f"c12-mig-{uuid.uuid4().hex[:8]}")
            timeline = make_timeline(connection, world, is_primary=True)
            campaign = make_campaign(
                connection, timeline, "C12 Migration", lifecycle_status_code="active"
            )
            character = make_character(connection, world, name="C12 Existing")
            user = make_user(connection, "C12 Migration Editor")
            membership = make_campaign_membership(connection, campaign, user)
            owner_role = connection.execute(
                text(
                    "SELECT role_id FROM security.roles WHERE code = 'campaign_owner' "
                    "AND campaign_id IS NULL"
                )
            ).scalar_one()
            make_membership_role(connection, membership, owner_role)
        head = seed_player_profile(
            engine,
            campaign_id=campaign,
            character_id=character,
            editor_membership_id=membership,
            fields={"personality": "Keeps promises"},
        )

        _alembic_upgrade(test_url, REVISION)
        with engine.connect() as connection:
            # the two vocabulary rows, the function and its three triggers; the existing profile is untouched
            rows = connection.execute(
                text(
                    "SELECT code, display_name, is_active FROM security.capabilities "
                    "WHERE code = ANY(:codes) ORDER BY sort_order"
                ),
                {"codes": list(CODES)},
            ).all()
            assert [r.code for r in rows] == list(CODES) and all(r.is_active for r in rows)
            assert all(r.display_name and r.display_name != r.code for r in rows)
            assert _function_count(connection) == 1 and _guard_count(connection) == 3
            assert connection.execute(text(f"SELECT count(*) FROM {HEAD}")).scalar_one() == 1  # noqa: S608
            assert (
                connection.execute(
                    text(
                        f"SELECT personality FROM {VERSIONS} WHERE character_player_profile_id = :h"
                    ),  # noqa: S608
                    {"h": head},
                ).scalar_one()
                == "Keeps promises"
            )
            # RC-10: the grants, as privileges and then as the role itself
            assert _privileges(connection, "app_read_write", HEAD) == {"SELECT", "INSERT", "UPDATE"}
            assert _privileges(connection, "app_read_write", VERSIONS) == {"SELECT", "INSERT"}
            for role in ("integration_worker", "app_read_only"):
                assert not _privileges(connection, role, HEAD) | _privileges(
                    connection, role, VERSIONS
                )

            other = make_character(connection, world, name="C12 Second")
            connection.execute(text("SET LOCAL ROLE app_read_write"))
            created = connection.execute(
                text(
                    f"INSERT INTO {HEAD} (campaign_id, character_id) VALUES (:c, :ch) "  # noqa: S608
                    "RETURNING character_player_profile_id, row_version"
                ),
                {"c": campaign, "ch": other},
            ).one()
            connection.execute(
                text(
                    f"INSERT INTO {VERSIONS} (character_player_profile_id, campaign_id, character_id, "  # noqa: S608
                    "profile_row_version, edited_by_campaign_membership_id, goals) "
                    "VALUES (:h, :c, :ch, :v, :m, 'as the application role')"
                ),
                {
                    "h": created.character_player_profile_id,
                    "c": campaign,
                    "ch": other,
                    "v": created.row_version,
                    "m": membership,
                },
            )
            bumped = connection.execute(
                text(
                    f"UPDATE {HEAD} SET updated_at = now() WHERE character_player_profile_id = :h RETURNING row_version"
                ),  # noqa: S608
                {"h": created.character_player_profile_id},
            ).scalar_one()
            assert bumped == created.row_version + 1
            # refused: delete and truncate of either table, and any update of a version (permission denied)
            for statement in (
                f"DELETE FROM {HEAD}",
                f"TRUNCATE {HEAD}",
                f"DELETE FROM {VERSIONS}",
                f"TRUNCATE {VERSIONS}",
                f"UPDATE {VERSIONS} SET goals = 'rewritten'",
            ):
                assert "permission denied" in _refused(connection, statement), statement
            connection.rollback()  # nothing above was committed

        with engine.begin() as connection:
            # the refusal trigger fires on each of its three tables, for both effects and for either code
            capability = connection.execute(
                text("SELECT capability_id FROM security.capabilities WHERE code = :c"),
                {"c": CODES[0]},
            ).scalar_one()
            other_cap = connection.execute(
                text("SELECT capability_id FROM security.capabilities WHERE code = :c"),
                {"c": CODES[1]},
            ).scalar_one()
            role_id = connection.execute(
                text(
                    "SELECT role_id FROM security.roles WHERE code = 'player' AND campaign_id IS NULL"
                )
            ).scalar_one()
            type_id = connection.execute(
                text(
                    "SELECT character_relationship_type_id FROM security.character_relationship_types "
                    "WHERE code = 'primary_controller'"
                )
            ).scalar_one()
            for cap in (capability, other_cap):
                for statement, params in (
                    (
                        "INSERT INTO security.role_capabilities (role_id, capability_id) VALUES (:r, :c)",
                        {"r": role_id, "c": cap},
                    ),
                    (
                        "INSERT INTO security.character_relationship_type_capabilities "
                        "(character_relationship_type_id, capability_id) VALUES (:t, :c)",
                        {"t": type_id, "c": cap},
                    ),
                    *(
                        (
                            "INSERT INTO security.resource_grants (campaign_id, timeline_id, "
                            "grantee_campaign_membership_id, capability_id, effect, entity_id, "
                            "grant_source) VALUES (:camp, :tl, :m, :c, :e, :ch, 'test')",
                            {
                                "camp": campaign,
                                "tl": timeline,
                                "m": membership,
                                "c": cap,
                                "e": effect,
                                "ch": character,
                            },
                        )
                        for effect in ("allow", "deny")
                    ),
                ):
                    message = _refused(connection, statement, params)
                    assert "come only from a live control assignment" in message, (
                        statement,
                        message,
                    )

        # the lossless downgrade: grants, triggers, function and rows go; the profile stays
        downgraded = _alembic(test_url, "downgrade", PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.connect() as connection:
            assert _capability_count(connection) == 0
            assert _guard_count(connection) == 0 and _function_count(connection) == 0
            assert _privileges(connection, "app_read_write", HEAD) == {"SELECT"}
            assert _privileges(connection, "app_read_write", VERSIONS) == {"SELECT"}
            assert connection.execute(text(f"SELECT count(*) FROM {HEAD}")).scalar_one() == 1  # noqa: S608
            assert (
                connection.execute(text(f"SELECT count(*) FROM {VERSIONS}")).scalar_one() == 1  # noqa: S608
            )
        _alembic_upgrade(test_url, "head")
        with engine.connect() as connection:
            assert _capability_count(connection) == 2 and _guard_count(connection) == 3
            assert _privileges(connection, "app_read_write", HEAD) == {"SELECT", "INSERT", "UPDATE"}
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_the_effective_access_explanation_shows_the_profile_display_names_not_raw_codes(
    s: ContentSetup,
) -> None:
    hero = _character(s)
    member = _membership(s)
    make_control_assignment(s.connection, member, hero, "primary_controller", "ongoing")
    view = resolve_member_effective_access(
        s.connection,
        campaign_id=uuid.UUID(s.cid),
        campaign_membership_id=member,
        timeline_id=_timeline(s),
    )
    assert view is not None
    names = {c.code: c.display_name for c in view.capabilities}
    assert names["character.view_player_profile"] == "View the character's player profile"
    assert names["character.edit_player_profile"] == "Edit the character's player profile"
