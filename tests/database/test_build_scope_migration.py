"""Migration 155 (P15-C14-S01-T02, acceptance case B1): explicit build scope on a fresh schema.

Plan: docs/delivery/p15-c14-actor-consumers-plan.md §5.1 and §6.2 (B1). Throwaway databases only. Under ADR 0021 A-1
nothing is converted: the upgrade refuses a database holding any build, naming the reset guide, and changes nothing;
on an empty build table it upgrades, downgrades and re-upgrades. At head the lookup holds exactly the two codes, the
scope/origin agreement, origin-world and immutability triggers refuse violations, the lookup grants match
`character.authoring_operations`, the downgrade refuses while a `campaign` build exists, and `alembic check` finds no
drift from the metadata.
"""

import uuid
from typing import Any

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import DBAPIError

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
    make_character_build,
    make_ruleset_version_for_world,
    make_timeline,
    make_user,
    make_world,
)

pytestmark = pytest.mark.database

_PREVIOUS = "154_fresh_character_authoring"
_REVISION = "155_build_scope"
_COLUMNS = ("build_scope_id", "created_by_user_id", "origin_campaign_id")


def _current(connection: Connection) -> str:
    return str(
        connection.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one()
    )


def _scope_objects(connection: Connection) -> tuple[bool, list[str], int]:
    """(the lookup exists, the new build columns, the new trigger function count)."""
    lookup = (
        connection.execute(text("SELECT to_regclass('character.build_scopes')")).scalar()
        is not None
    )
    columns = (
        connection.execute(
            text(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = 'character' "
                "AND table_name = 'character_builds' AND column_name = ANY(:c) ORDER BY column_name"
            ),
            {"c": list(_COLUMNS)},
        )
        .scalars()
        .all()
    )
    functions = connection.execute(
        text(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'character' AND p.proname = 'enforce_build_scope_origin'"
        )
    ).scalar_one()
    return lookup, list(columns), int(functions)


def _world(connection: Connection) -> dict[str, Any]:
    world = make_world(connection, f"w-{uuid.uuid4().hex[:8]}")
    other_world = make_world(connection, f"o-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(connection, world)
    # pending: no access manager is needed (as the revision 153 seed)
    campaign = make_campaign(
        connection,
        make_timeline(connection, world),
        ruleset_version_id=version,
        lifecycle_status_code="pending",
    )
    other_campaign = make_campaign(
        connection, make_timeline(connection, other_world), lifecycle_status_code="pending"
    )
    return {
        "world": world,
        "version": version,
        "campaign": campaign,
        "other_campaign": other_campaign,
        "character": make_character(connection, world, name="Built"),
        "user": make_user(connection, "Builder"),
        "other_user": make_user(connection, "Another Builder"),
    }


def _insert(connection: Connection, w: dict[str, Any], scope: str, origin: Any) -> uuid.UUID:
    return connection.execute(
        text("""
            INSERT INTO character.character_builds
                (character_id, ruleset_version_id, build_scope_id, origin_campaign_id, created_by_user_id)
            VALUES (:c, :v, (SELECT build_scope_id FROM character.build_scopes WHERE code = :s), :o, :u)
            RETURNING character_build_id
        """),
        {"c": w["character"], "v": w["version"], "s": scope, "o": origin, "u": w["user"]},
    ).scalar_one()


def _refused(engine: Any, sql: str, params: dict[str, Any], fragment: str) -> None:
    with pytest.raises(DBAPIError) as exc, engine.begin() as connection:
        connection.execute(text(sql), params)
    assert fragment in str(exc.value), exc.value


def test_b1_the_upgrade_refuses_a_database_holding_a_build_and_changes_nothing() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            w = _world(connection)
            make_character_build(connection, w["character"], w["version"], pre_scope_schema=True)
        refused = _alembic(test_url, "upgrade", _REVISION)
        assert refused.returncode != 0
        assert "docs/operations/reset-development-database.md" in refused.stderr, refused.stderr
        with engine.begin() as connection:
            assert _current(connection) == _PREVIOUS
            assert _scope_objects(connection) == (False, [], 0)
            assert (
                connection.execute(
                    text("SELECT count(*) FROM character.character_builds")
                ).scalar_one()
                == 1
            )
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_b1_fresh_schema_round_trip_lookup_triggers_grants_refused_downgrade_and_no_drift() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())

        # Upgrade, downgrade and re-upgrade on an empty build table.
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _scope_objects(connection) == (True, list(_COLUMNS), 1)
        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as connection:
            assert _current(connection) == _PREVIOUS
            assert _scope_objects(connection) == (False, [], 0)
        _alembic_upgrade(test_url, _REVISION)

        with engine.begin() as connection:
            assert _current(connection) == _REVISION
            # The lookup holds exactly the two codes.
            assert connection.execute(
                text("SELECT code FROM character.build_scopes ORDER BY sort_order")
            ).scalars().all() == ["world_shared", "campaign"]
            # Its grants match character.authoring_operations: read-only to the application, nothing to the others.
            grants = connection.execute(
                text("""
                    SELECT has_table_privilege('app_read_write', 'character.build_scopes', 'SELECT'),
                           has_table_privilege('app_read_write', 'character.build_scopes', 'INSERT'),
                           has_table_privilege('app_read_write', 'character.build_scopes', 'UPDATE'),
                           has_table_privilege('app_read_write', 'character.build_scopes', 'DELETE'),
                           has_table_privilege('integration_worker', 'character.build_scopes', 'SELECT'),
                           has_table_privilege('app_read_only', 'character.build_scopes', 'SELECT')
                """)
            ).one()
            assert tuple(grants) == (True, False, False, False, False, False)
            w = _world(connection)
            shared = _insert(connection, w, "world_shared", None)
            campaign_build = _insert(connection, w, "campaign", w["campaign"])

        insert = (
            "INSERT INTO character.character_builds "
            "(character_id, ruleset_version_id, build_scope_id, origin_campaign_id, created_by_user_id) "
            "VALUES (:c, :v, (SELECT build_scope_id FROM character.build_scopes WHERE code = :s), :o, :u)"
        )
        base = {"c": w["character"], "v": w["version"], "u": w["user"]}
        # The origin is set exactly when the scope is campaign.
        _refused(
            engine,
            insert,
            {**base, "s": "campaign", "o": None},
            "exactly when the scope is campaign",
        )
        _refused(
            engine,
            insert,
            {**base, "s": "world_shared", "o": w["campaign"]},
            "exactly when the scope",
        )
        # The origin campaign is on the character's world.
        _refused(
            engine, insert, {**base, "s": "campaign", "o": w["other_campaign"]}, "belongs to world"
        )
        # Scope, origin and creator are NOT NULL where required.
        _refused(
            engine,
            insert.replace(":u)", "NULL)"),
            {**base, "s": "world_shared", "o": None},
            "created_by",
        )
        # Immutability: scope, origin and creator never change, even NULL -> value on a world_shared build.
        # (A NULL -> value origin on a world_shared build passes the generic immutability guard, which allows a first
        # set, and is refused by the scope/origin agreement.)
        for sql, params, fragment in (
            (
                "UPDATE character.character_builds SET build_scope_id = "
                "(SELECT build_scope_id FROM character.build_scopes WHERE code = 'world_shared') "
                "WHERE character_build_id = :b",
                {"b": campaign_build},
                "cannot be changed once set",
            ),
            (
                "UPDATE character.character_builds SET origin_campaign_id = NULL "
                "WHERE character_build_id = :b",
                {"b": campaign_build},
                "cannot be changed once set",
            ),
            (
                "UPDATE character.character_builds SET created_by_user_id = :u WHERE character_build_id = :b",
                {"b": shared, "u": w["other_user"]},
                "cannot be changed once set",
            ),
            (
                "UPDATE character.character_builds SET origin_campaign_id = :o WHERE character_build_id = :b",
                {"b": shared, "o": w["campaign"]},
                "exactly when the scope is campaign",
            ),
        ):
            _refused(engine, sql, params, fragment)

        # The downgrade refuses while a campaign build exists, and changes nothing.
        refused = _alembic(test_url, "downgrade", _PREVIOUS)
        assert refused.returncode != 0
        assert "a campaign build exists" in refused.stderr, refused.stderr
        with engine.begin() as connection:
            assert _current(connection) == _REVISION
            assert (
                connection.execute(
                    text("SELECT count(*) FROM character.character_builds")
                ).scalar_one()
                == 2
            )

        # Head equals the metadata (the drift check moved here from the revision 154 test). Since P15-C14-S02-T01 head
        # is a later revision, which accepts builds: upgrade to it first, keeping the seeded builds.
        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_155_is_the_only_one_and_follows_154() -> None:
    import importlib.util
    from pathlib import Path

    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("155_*.py"))
    assert [m.name for m in matches] == ["155_build_scope.py"]
    spec = importlib.util.spec_from_file_location("rev155", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
    assert len(module.revision) <= 32
