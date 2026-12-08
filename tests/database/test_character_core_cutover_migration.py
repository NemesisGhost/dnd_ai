"""Revision 161 write refusal, referential cleanup, and exact rollback (P15-C17-S02-T01)."""

import importlib.util
import uuid
from pathlib import Path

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
    legacy_character_state_fixture_write,
    make_campaign,
    make_character,
    make_character_build,
    make_character_state,
    make_event,
    make_ruleset_version_for_world,
    make_timeline,
    make_user,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

_PREVIOUS = "160_effect_authoring_rule"
_REVISION = "161_character_core_cutover"
_REFUSED = "55000"
_ROLES = ("app_read_write", "migration_owner")


def _sqlstate(error: DBAPIError) -> str | None:
    return getattr(error.orig, "sqlstate", None)


def _denied(connection: Connection, role: str, statement: str, params: dict[str, object]) -> None:
    with pytest.raises(DBAPIError) as raised, connection.begin_nested():
        connection.execute(text(f"SET LOCAL ROLE {role}"))
        connection.execute(text(statement), params)
    assert _sqlstate(raised.value) == _REFUSED, (role, statement, raised.value)
    assert "campaign.character_state" in str(raised.value)
    assert "P15-C17" in str(raised.value)


def _row(connection: Connection, character: uuid.UUID) -> tuple[object, ...]:
    return tuple(
        connection.execute(
            text("SELECT * FROM campaign.character_state WHERE character_id=:c"), {"c": character}
        ).one()
    )


def _state_except(connection: Connection, character: uuid.UUID, excluded: list[str]) -> object:
    return connection.execute(
        text(
            "SELECT to_jsonb(cs) - CAST(:excluded AS text[]) "
            "FROM campaign.character_state cs WHERE character_id=:c"
        ),
        {"c": character, "excluded": excluded},
    ).scalar_one()


@pytest.fixture
def legacy_scene(db_connection: Connection) -> dict[str, object]:
    owner = make_user(db_connection, "C17 cutover fixture")
    world = make_world(db_connection, f"c17-cutover-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(db_connection, world)
    timeline = make_timeline(db_connection, world, is_primary=True)
    campaign = make_campaign(db_connection, timeline, ruleset_version_id=version)
    characters = [make_character(db_connection, world, name=f"Legacy {i}") for i in range(8)]
    transform_target = make_character(db_connection, world, name="Legacy transform target")
    when = make_world_time(db_connection, world, 1)
    event_one = make_event(
        db_connection, world, timeline, when, campaign_id=campaign, event_status_code="draft"
    )
    event_two = make_event(
        db_connection, world, timeline, when, campaign_id=campaign, event_status_code="draft"
    )
    event_other = make_event(
        db_connection, world, timeline, when, campaign_id=campaign, event_status_code="draft"
    )
    build = make_character_build(db_connection, characters[0], version)
    make_character_state(db_connection, timeline, characters[0], character_build_id=build)
    make_character_state(db_connection, timeline, characters[1])
    make_character_state(db_connection, timeline, characters[2])
    make_character_state(db_connection, timeline, characters[3])
    make_character_state(db_connection, timeline, characters[4])
    make_character_state(db_connection, timeline, characters[5])
    make_character_state(db_connection, timeline, characters[6])
    with legacy_character_state_fixture_write(db_connection):
        db_connection.execute(
            text("""
            UPDATE campaign.character_state SET last_event_id=:e, transformed_into_id=:x
            WHERE character_id=:c
        """),
            {"e": event_one, "x": transform_target, "c": characters[0]},
        )
        db_connection.execute(
            text("""
            UPDATE campaign.character_state SET last_event_id=:e WHERE character_id=:c
        """),
            {"e": event_one, "c": characters[1]},
        )
        db_connection.execute(
            text("""
            UPDATE campaign.character_state SET last_event_id=:e WHERE character_id=:c
        """),
            {"e": event_one, "c": characters[2]},
        )
        db_connection.execute(
            text("""
            UPDATE campaign.character_state SET last_event_id=:e WHERE character_id=:c
        """),
            {"e": event_two, "c": characters[3]},
        )
        db_connection.execute(
            text("""
            UPDATE campaign.character_state SET last_event_id=:e WHERE character_id=:c
        """),
            {"e": event_other, "c": characters[4]},
        )
        db_connection.execute(
            text("""
            UPDATE campaign.character_state SET transformed_into_id=:x WHERE character_id=:c
        """),
            {"x": transform_target, "c": characters[5]},
        )
    return {
        "owner": owner,
        "world": world,
        "version": version,
        "timeline": timeline,
        "campaign": campaign,
        "characters": characters,
        "target": transform_target,
        "event_one": event_one,
        "event_two": event_two,
        "event_other": event_other,
        "build": build,
    }


@pytest.mark.parametrize("role", _ROLES)
def test_w1a_inserts_are_refused_for_both_write_roles(
    db_connection: Connection, legacy_scene: dict[str, object], role: str
) -> None:
    characters = legacy_scene["characters"]
    assert isinstance(characters, list)
    _denied(
        db_connection,
        role,
        "INSERT INTO campaign.character_state (timeline_id, character_id, current_hit_points, maximum_hit_points) "
        "VALUES (:t, :c, 10, 10)",
        {"t": legacy_scene["timeline"], "c": characters[7]},
    )


@pytest.mark.parametrize("role", _ROLES)
@pytest.mark.parametrize(
    ("column", "replacement"),
    [
        ("last_event_id", None),
        ("character_build_id", None),
        ("transformed_into_id", None),
    ],
)
def test_w1b_direct_null_assignment_is_refused_while_each_target_exists(
    db_connection: Connection,
    legacy_scene: dict[str, object],
    role: str,
    column: str,
    replacement: object,
) -> None:
    character = legacy_scene["characters"][0]
    before = _row(db_connection, character)
    _denied(
        db_connection,
        role,
        f"UPDATE campaign.character_state SET {column}=:v WHERE character_id=:c",
        {"v": replacement, "c": character},
    )
    assert _row(db_connection, character) == before


@pytest.mark.parametrize("role", _ROLES)
def test_w1b_repointing_an_event_reference_is_refused(
    db_connection: Connection, legacy_scene: dict[str, object], role: str
) -> None:
    character = legacy_scene["characters"][0]
    before = _row(db_connection, character)
    _denied(
        db_connection,
        role,
        "UPDATE campaign.character_state SET last_event_id=:v WHERE character_id=:c",
        {"v": legacy_scene["event_two"], "c": character},
    )
    assert _row(db_connection, character) == before


@pytest.mark.parametrize("role", _ROLES)
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE campaign.character_state SET current_hit_points=11 WHERE character_id=:c",
        "UPDATE campaign.character_state SET current_hit_points=11, last_event_id=NULL WHERE character_id=:c",
        "UPDATE campaign.character_state SET current_hit_points=current_hit_points WHERE character_id=:c",
    ],
)
def test_w1c_protected_and_noop_updates_are_refused(
    db_connection: Connection,
    legacy_scene: dict[str, object],
    role: str,
    statement: str,
) -> None:
    character = legacy_scene["characters"][0]
    before = _row(db_connection, character)
    _denied(db_connection, role, statement, {"c": character})
    assert _row(db_connection, character) == before


def test_w1d_set_null_fks_clean_only_deleted_targets(
    db_connection: Connection, legacy_scene: dict[str, object]
) -> None:
    characters = legacy_scene["characters"]
    affected = characters[0:4]
    untouched = characters[4]
    excluded = ["last_event_id", "updated_at"]
    before = {c: _state_except(db_connection, c, excluded) for c in (*affected, untouched)}
    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id IN (:a, :b)"),
        {"a": legacy_scene["event_one"], "b": legacy_scene["event_two"]},
    )
    refs = db_connection.execute(
        text("""
        SELECT character_id, last_event_id FROM campaign.character_state
        WHERE character_id = ANY(:cs)
    """),
        {"cs": [*affected, untouched]},
    ).all()
    assert {row.character_id: row.last_event_id for row in refs} == {
        affected[0]: None,
        affected[1]: None,
        affected[2]: None,
        affected[3]: None,
        untouched: legacy_scene["event_other"],
    }
    assert {c: _state_except(db_connection, c, excluded) for c in (*affected, untouched)} == before


def test_w1e_build_and_transformation_target_deletions_clear_only_their_fk(
    db_connection: Connection, legacy_scene: dict[str, object]
) -> None:
    character = legacy_scene["characters"][0]
    before = _state_except(db_connection, character, ["character_build_id", "updated_at"])
    db_connection.execute(
        text("DELETE FROM character.character_builds WHERE character_build_id=:b"),
        {"b": legacy_scene["build"]},
    )
    assert (
        db_connection.execute(
            text("SELECT character_build_id FROM campaign.character_state WHERE character_id=:c"),
            {"c": character},
        ).scalar_one()
        is None
    )
    assert _state_except(db_connection, character, ["character_build_id", "updated_at"]) == before

    target = legacy_scene["target"]
    trans_character = legacy_scene["characters"][5]
    before = _state_except(db_connection, trans_character, ["transformed_into_id", "updated_at"])
    db_connection.execute(
        text("DELETE FROM character.characters WHERE character_id=:c"), {"c": target}
    )
    assert (
        db_connection.execute(
            text("SELECT transformed_into_id FROM campaign.character_state WHERE character_id=:c"),
            {"c": trans_character},
        ).scalar_one()
        is None
    )
    assert (
        _state_except(db_connection, trans_character, ["transformed_into_id", "updated_at"])
        == before
    )


def test_w1f_timeline_and_character_cascades_and_state_delete_remain_available(
    db_connection: Connection, legacy_scene: dict[str, object]
) -> None:
    world = legacy_scene["world"]
    timeline = make_timeline(db_connection, world, name="Cascade-only timeline")
    character = make_character(db_connection, world, name="Cascade timeline state")
    make_character_state(db_connection, timeline, character)
    db_connection.execute(
        text("DELETE FROM campaign.timelines WHERE timeline_id=:t"), {"t": timeline}
    )
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM campaign.character_state WHERE character_id=:c"),
            {"c": character},
        ).scalar_one()
        == 0
    )

    character = legacy_scene["characters"][6]
    db_connection.execute(
        text("DELETE FROM character.characters WHERE character_id=:c"), {"c": character}
    )
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM campaign.character_state WHERE character_id=:c"),
            {"c": character},
        ).scalar_one()
        == 0
    )

    remaining = legacy_scene["characters"][7]
    make_character_state(db_connection, legacy_scene["timeline"], remaining)
    db_connection.execute(
        text("DELETE FROM campaign.character_state WHERE character_id=:c"), {"c": remaining}
    )
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM campaign.character_state WHERE character_id=:c"),
            {"c": remaining},
        ).scalar_one()
        == 0
    )


@pytest.mark.parametrize("role", _ROLES)
def test_w1g_nulling_a_missing_reference_and_any_other_update_still_refuses(
    db_connection: Connection, legacy_scene: dict[str, object], role: str
) -> None:
    character = legacy_scene["characters"][1]
    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id=:e"), {"e": legacy_scene["event_one"]}
    )
    before = _row(db_connection, character)
    for statement in (
        "UPDATE campaign.character_state SET last_event_id=NULL WHERE character_id=:c",
        "UPDATE campaign.character_state SET current_hit_points=11 WHERE character_id=:c",
    ):
        _denied(db_connection, role, statement, {"c": character})
        assert _row(db_connection, character) == before


# --- W1h: condition 1 (no other column changes) is the only barrier before the foreign key's cleanup ------------------
# S02-T01-F1 (7/10). Revision 161's first rule refuses any update that changes a column other than the three references
# and `updated_at`. W1c cannot show it (its combined case is refused by the target-exists check), and W1d/W1e observe only
# the foreign key's own outcome. Condition 1 is the sole barrier when another AFTER DELETE trigger on the referenced
# table runs BEFORE PostgreSQL's own foreign-key cleanup: the event row is already gone, the legacy row still cites it, and
# a trigger can null the reference while also changing a protected column. PostgreSQL fires same-timing row triggers in
# name order, so a trigger named `A_...` precedes the `RI_ConstraintTrigger_...` that performs the cleanup.

_W1H_TRIGGER = "A_w1h_before_fk_cleanup"
_W1H_FUNCTION = "narrative.w1h_before_fk_cleanup"


def _install_pre_fk_trigger(connection: Connection, body: str) -> None:
    """A test-only AFTER DELETE trigger on `narrative.events` that runs `body` for the deleted event. Created in the
    test's own transaction, so it is rolled back with it."""
    connection.execute(
        text(f"""
            CREATE FUNCTION {_W1H_FUNCTION}() RETURNS trigger LANGUAGE plpgsql AS $fn$
            BEGIN
                {body}
                RETURN OLD;
            END
            $fn$
        """)
    )
    connection.execute(
        text(
            f'CREATE TRIGGER "{_W1H_TRIGGER}" AFTER DELETE ON narrative.events '
            f"FOR EACH ROW EXECUTE FUNCTION {_W1H_FUNCTION}()"
        )
    )


def test_w1h_the_probe_trigger_runs_before_the_foreign_key_cleanup(
    db_connection: Connection, legacy_scene: dict[str, object]
) -> None:
    """The ordering and execution path, observed without refusing anything: when the probe trigger runs, the deleted
    event is already gone and the legacy row still cites it; afterwards the foreign key's cleanup nulls the reference."""
    character = legacy_scene["characters"][3]
    db_connection.execute(
        text("CREATE TEMP TABLE w1h_seen (cited uuid, event_gone boolean) ON COMMIT DROP")
    )
    _install_pre_fk_trigger(
        db_connection,
        """
        INSERT INTO pg_temp.w1h_seen
        SELECT cs.last_event_id,
               NOT EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.event_id)
        FROM campaign.character_state cs WHERE cs.last_event_id = OLD.event_id;
        """,
    )
    # By name order the probe trigger fires before every foreign-key action trigger on the same event.
    fired = (
        db_connection.execute(
            text("""
            SELECT tgname FROM pg_trigger
            WHERE tgrelid = 'narrative.events'::regclass AND (tgtype & 1) = 1 AND (tgtype & 64) = 0
              AND (tgtype & 8) = 8 AND (tgtype & 2) = 0
            ORDER BY tgname COLLATE "C"
        """)
        )
        .scalars()
        .all()
    )
    assert _W1H_TRIGGER in fired
    assert all(name > _W1H_TRIGGER for name in fired if name.startswith("RI_ConstraintTrigger_a_"))
    assert any(name.startswith("RI_ConstraintTrigger_a_") for name in fired)

    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id = :e"), {"e": legacy_scene["event_two"]}
    )
    seen = db_connection.execute(text("SELECT cited, event_gone FROM pg_temp.w1h_seen")).all()
    assert [tuple(row) for row in seen] == [(legacy_scene["event_two"], True)]
    assert (
        db_connection.execute(
            text("SELECT last_event_id FROM campaign.character_state WHERE character_id = :c"),
            {"c": character},
        ).scalar_one()
        is None
    )


def test_w1h_a_pre_cleanup_update_that_only_nulls_the_reference_is_the_permitted_outcome(
    db_connection: Connection, legacy_scene: dict[str, object]
) -> None:
    """The control: the same trigger, writing exactly what the foreign key itself would, is not refused. So the refusal
    in the next test is caused by the protected-column change and not by the trigger's mere presence."""
    character = legacy_scene["characters"][3]
    _install_pre_fk_trigger(
        db_connection,
        "UPDATE campaign.character_state SET last_event_id = NULL WHERE last_event_id = OLD.event_id;",
    )
    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id = :e"), {"e": legacy_scene["event_two"]}
    )
    assert (
        db_connection.execute(
            text("SELECT last_event_id FROM campaign.character_state WHERE character_id = :c"),
            {"c": character},
        ).scalar_one()
        is None
    )


def test_w1h_a_pre_cleanup_trigger_cannot_change_a_protected_column_with_the_reference(
    db_connection: Connection, legacy_scene: dict[str, object]
) -> None:
    """With revision 161 intact, deleting the event is refused atomically when a trigger that fires before the foreign
    key's cleanup nulls the reference while also changing a protected column. The refusal is the guard's (55000, naming
    the table and P15-C17) raised inside the probe trigger's own UPDATE, so no unrelated error can supply the pass."""
    character = legacy_scene["characters"][3]
    event = legacy_scene["event_two"]
    all_rows = db_connection.execute(
        text("SELECT * FROM campaign.character_state ORDER BY character_id")
    ).all()
    before_row = _row(db_connection, character)
    _install_pre_fk_trigger(
        db_connection,
        "UPDATE campaign.character_state SET last_event_id = NULL, "
        "current_hit_points = current_hit_points - 1 WHERE last_event_id = OLD.event_id;",
    )
    with pytest.raises(DBAPIError) as raised, db_connection.begin_nested():
        db_connection.execute(
            text("DELETE FROM narrative.events WHERE event_id = :e"), {"e": event}
        )
    error = raised.value
    assert _sqlstate(error) == _REFUSED
    assert "campaign.character_state" in str(error) and "P15-C17" in str(error)
    # The refusal came from the probe trigger's UPDATE inside the delete (its function is in the error context).
    assert "w1h_before_fk_cleanup" in str(getattr(error.orig.diag, "context", ""))  # type: ignore[union-attr]
    # Atomic: the event survives, the citing row is byte-identical, and no legacy row changed.
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM narrative.events WHERE event_id = :e"), {"e": event}
        ).scalar_one()
        == 1
    )
    assert _row(db_connection, character) == before_row
    assert (
        db_connection.execute(
            text("SELECT * FROM campaign.character_state ORDER BY character_id")
        ).all()
        == all_rows
    )


def _current(connection: Connection) -> str:
    return str(
        connection.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one()
    )


def _comments(connection: Connection) -> tuple[str | None, str | None, str | None]:
    return tuple(
        connection.execute(
            text("""
            SELECT obj_description('campaign.character_state'::regclass, 'pg_class'),
                   obj_description('campaign.campaign_character_state'::regclass, 'pg_class'),
                   obj_description('campaign.mechanical_state_origins'::regclass, 'pg_class')
        """)
        ).one()
    )


def _catalog(connection: Connection) -> tuple[object, ...]:
    return (
        tuple(
            connection.execute(
                text("""
            SELECT attname, format_type(atttypid, atttypmod), attnotnull
            FROM pg_attribute WHERE attrelid='campaign.character_state'::regclass
              AND attnum>0 AND NOT attisdropped ORDER BY attnum
        """)
            ).all()
        ),
        tuple(
            connection.execute(
                text("""
            SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint
            WHERE conrelid='campaign.character_state'::regclass ORDER BY conname
        """)
            ).all()
        ),
        tuple(
            connection.execute(
                text("""
            SELECT indexname, indexdef FROM pg_indexes
            WHERE schemaname='campaign' AND tablename='character_state' ORDER BY indexname
        """)
            ).all()
        ),
        tuple(
            connection.execute(
                text("""
            SELECT grantee, privilege_type FROM information_schema.role_table_grants
            WHERE table_schema='campaign' AND table_name='character_state'
            ORDER BY grantee, privilege_type
        """)
            ).all()
        ),
    )


def test_revision_161_upgrade_downgrade_reinstall_preserves_rows_and_comments() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            original_comments = _comments(connection)
            original_catalog = _catalog(connection)
            world = make_world(connection, f"revision161-{uuid.uuid4().hex[:8]}")
            version = make_ruleset_version_for_world(connection, world)
            timeline = make_timeline(connection, world, is_primary=True)
            campaign = make_campaign(
                connection,
                timeline,
                ruleset_version_id=version,
                lifecycle_status_code="pending",
            )
            character = make_character(connection, world, name="Retained legacy row")
            event = make_event(
                connection,
                world,
                timeline,
                make_world_time(connection, world, 1),
                campaign_id=campaign,
                event_status_code="draft",
            )
            make_character_state(connection, timeline, character)
            connection.execute(
                text("UPDATE campaign.character_state SET last_event_id=:e WHERE character_id=:c"),
                {"e": event, "c": character},
            )
            original_row = _row(connection, character)

        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _current(connection) == _REVISION
            assert _catalog(connection) == original_catalog
            assert _row(connection, character) == original_row
            assert (
                connection.execute(
                    text("""
                SELECT tgname FROM pg_trigger WHERE tgrelid='campaign.character_state'::regclass
                  AND NOT tgisinternal AND tgname='tr_character_state_legacy_write_block'
            """)
                ).scalar_one()
                == "tr_character_state_legacy_write_block"
            )
            assert "read-only since the G1 cutover" in str(_comments(connection)[0])
            assert "Staged (P15-C15)" not in str(_comments(connection)[1])
            assert _comments(connection)[2] == original_comments[2]

        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stdout + downgraded.stderr
        with engine.begin() as connection:
            assert _current(connection) == _PREVIOUS
            assert _comments(connection) == original_comments
            assert _catalog(connection) == original_catalog
            assert _row(connection, character) == original_row
            assert connection.execute(
                text("""
                SELECT to_regprocedure('campaign.refuse_legacy_character_state_write()') IS NULL
            """)
            ).scalar_one()

        _alembic_upgrade(test_url, _REVISION)
        # P15-C18-S02-T01: the metadata now carries revision 162's comments, so drift is checked at head.
        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_161_is_unique_and_follows_160() -> None:
    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("161_*.py"))
    assert [path.name for path in matches] == ["161_character_core_cutover.py"]
    spec = importlib.util.spec_from_file_location("rev161", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
