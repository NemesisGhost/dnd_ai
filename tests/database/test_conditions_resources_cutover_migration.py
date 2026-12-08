"""Revision 162 write refusal, referential cleanup and exact rollback (P15-C18-S02-T01).

Plan §5 and §6.3 (W1a-W1h, W2); the same rule as revision 161 reduced to the one reference `last_event_id`. Each case runs as
`app_read_write` and as `migration_owner` where it writes, on both legacy tables (`campaign.character_conditions` and
`campaign.character_resources`) unless it says otherwise. W3 (the switched paths still work) is the S01 acceptance files
run unchanged after the revision, not a test in this file.
"""

import importlib.util
import uuid
from dataclasses import dataclass
from pathlib import Path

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
    legacy_condition_resource_fixture_write,
    make_campaign,
    make_character,
    make_character_condition,
    make_character_resource,
    make_condition,
    make_event,
    make_resource_definition,
    make_ruleset_version_for_world,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

_PREVIOUS = "161_character_core_cutover"
_REVISION = "162_conditions_resources_cutover"
_REFUSED = "55000"
_ROLES = ("app_read_write", "migration_owner")
_TABLES = ("character_conditions", "character_resources")

# Per table: a statement that changes one protected column, one that changes another, the same together with the
# reference cleared, and a no-op. Every one of them must be refused.
_PROTECTED: dict[str, tuple[str, ...]] = {
    "character_conditions": (
        "SET source_description = 'rewritten'",
        "SET applied_at = applied_at + interval '1 day'",
        "SET source_description = 'rewritten', last_event_id = NULL",
        "SET source_description = source_description",
    ),
    "character_resources": (
        "SET current_amount = current_amount - 1",
        "SET maximum_amount = maximum_amount + 1",
        "SET current_amount = current_amount - 1, last_event_id = NULL",
        "SET current_amount = current_amount",
    ),
}
# What a test-only trigger changes besides the reference.
_RIDER = {
    "character_conditions": "source_description = 'rewritten'",
    "character_resources": "current_amount = current_amount - 1",
}


@dataclass
class Scene:
    world: uuid.UUID
    timeline: uuid.UUID
    campaign: uuid.UUID
    version: uuid.UUID
    characters: list[uuid.UUID]
    event_one: uuid.UUID
    event_two: uuid.UUID
    event_other: uuid.UUID
    condition: uuid.UUID
    resource: uuid.UUID


def _sqlstate(error: DBAPIError) -> str | None:
    return getattr(error.orig, "sqlstate", None)


def _denied(
    connection: Connection, role: str, table: str, statement: str, params: dict[str, object]
) -> None:
    with pytest.raises(DBAPIError) as raised, connection.begin_nested():
        connection.execute(text(f"SET LOCAL ROLE {role}"))
        connection.execute(text(statement), params)
    assert _sqlstate(raised.value) == _REFUSED, (role, statement, raised.value)
    assert f"campaign.{table}" in str(raised.value)
    assert "P15-C18" in str(raised.value)


def _row(connection: Connection, table: str, character: uuid.UUID) -> tuple[object, ...]:
    return tuple(
        connection.execute(
            text(f"SELECT * FROM campaign.{table} WHERE character_id = :c"), {"c": character}
        ).one()
    )


def _all_rows(connection: Connection, table: str) -> list[tuple[object, ...]]:
    return [
        tuple(row)
        for row in connection.execute(
            text(f"SELECT * FROM campaign.{table} ORDER BY character_id")
        ).all()
    ]


def _except(
    connection: Connection, table: str, character: uuid.UUID, excluded: list[str]
) -> object:
    return connection.execute(
        text(
            f"SELECT to_jsonb(t) - CAST(:excluded AS text[]) FROM campaign.{table} t "
            "WHERE character_id = :c"
        ),
        {"c": character, "excluded": excluded},
    ).scalar_one()


def _event_of(connection: Connection, table: str, character: uuid.UUID) -> object:
    return connection.execute(
        text(f"SELECT last_event_id FROM campaign.{table} WHERE character_id = :c"),
        {"c": character},
    ).scalar_one()


def _seed(
    connection: Connection, scene: Scene, character: uuid.UUID, event: uuid.UUID | None
) -> None:
    """One legacy row in each table for `character`, seeded through the fixture helper."""
    make_character_condition(
        connection, scene.timeline, character, scene.condition, source_description="seeded"
    )
    make_character_resource(
        connection, scene.timeline, character, scene.resource, current_amount=2, maximum_amount=3
    )
    if event is not None:
        with legacy_condition_resource_fixture_write(connection):
            for table in _TABLES:
                connection.execute(
                    text(f"UPDATE campaign.{table} SET last_event_id = :e WHERE character_id = :c"),
                    {"e": event, "c": character},
                )


@pytest.fixture
def scene(db_connection: Connection) -> Scene:
    world = make_world(db_connection, f"c18-cutover-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(db_connection, world)
    timeline = make_timeline(db_connection, world, is_primary=True)
    campaign = make_campaign(
        db_connection, timeline, ruleset_version_id=version, lifecycle_status_code="pending"
    )
    when = make_world_time(db_connection, world, 1)
    events = [
        make_event(
            db_connection, world, timeline, when, campaign_id=campaign, event_status_code="draft"
        )
        for _ in range(3)
    ]
    built = Scene(
        world=world,
        timeline=timeline,
        campaign=campaign,
        version=version,
        characters=[make_character(db_connection, world, name=f"Legacy {i}") for i in range(9)],
        event_one=events[0],
        event_two=events[1],
        event_other=events[2],
        condition=make_condition(db_connection, version, "poisoned"),
        resource=make_resource_definition(db_connection, version, "ki_points"),
    )
    chars = built.characters
    for index, event in enumerate(
        (
            built.event_one,
            built.event_one,
            built.event_one,
            built.event_two,
            built.event_other,
            None,
            None,
        )
    ):
        _seed(db_connection, built, chars[index], event)
    return built


@pytest.mark.parametrize("role", _ROLES)
@pytest.mark.parametrize("table", _TABLES)
def test_w1a_inserts_are_refused_for_both_write_roles(
    db_connection: Connection, scene: Scene, role: str, table: str
) -> None:
    character = scene.characters[8]
    statement = (
        "INSERT INTO campaign.character_conditions (timeline_id, character_id, condition_id) "
        "VALUES (:t, :c, :d)"
        if table == "character_conditions"
        else "INSERT INTO campaign.character_resources "
        "(timeline_id, character_id, resource_definition_id, current_amount, maximum_amount) "
        "VALUES (:t, :c, :d, 1, 1)"
    )
    definition = scene.condition if table == "character_conditions" else scene.resource
    before = _all_rows(db_connection, table)
    _denied(
        db_connection,
        role,
        table,
        statement,
        {"t": scene.timeline, "c": character, "d": definition},
    )
    assert _all_rows(db_connection, table) == before


@pytest.mark.parametrize("role", _ROLES)
@pytest.mark.parametrize("table", _TABLES)
def test_w1b_direct_null_and_repoint_are_refused_while_the_event_exists(
    db_connection: Connection, scene: Scene, role: str, table: str
) -> None:
    character = scene.characters[0]
    before = _row(db_connection, table, character)
    for value in (None, scene.event_two):
        _denied(
            db_connection,
            role,
            table,
            f"UPDATE campaign.{table} SET last_event_id = :v WHERE character_id = :c",
            {"v": value, "c": character},
        )
        assert _row(db_connection, table, character) == before


@pytest.mark.parametrize("role", _ROLES)
@pytest.mark.parametrize("table", _TABLES)
def test_w1c_other_columns_and_noop_updates_are_refused(
    db_connection: Connection, scene: Scene, role: str, table: str
) -> None:
    character = scene.characters[0]
    before = _row(db_connection, table, character)
    for change in _PROTECTED[table]:
        _denied(
            db_connection,
            role,
            table,
            f"UPDATE campaign.{table} {change} WHERE character_id = :c",
            {"c": character},
        )
        assert _row(db_connection, table, character) == before


def test_w1d_deleting_events_nulls_only_the_references_of_their_rows_in_both_tables(
    db_connection: Connection, scene: Scene
) -> None:
    chars = scene.characters
    cleared, other = chars[0:4], chars[4]
    excluded = ["last_event_id", "updated_at"]
    before = {
        (table, c): _except(db_connection, table, c, excluded)
        for table in _TABLES
        for c in (*cleared, other)
    }
    # One statement deleting two events, each cited by several rows of both tables.
    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id IN (:a, :b)"),
        {"a": scene.event_one, "b": scene.event_two},
    )
    for table in _TABLES:
        assert [_event_of(db_connection, table, c) for c in cleared] == [None] * 4
        assert _event_of(db_connection, table, other) == scene.event_other
    after = {
        (table, c): _except(db_connection, table, c, excluded)
        for table in _TABLES
        for c in (*cleared, other)
    }
    assert after == before


def test_w1d_deleting_a_single_event_nulls_only_its_rows(
    db_connection: Connection, scene: Scene
) -> None:
    chars = scene.characters
    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id = :e"), {"e": scene.event_two}
    )
    for table in _TABLES:
        assert _event_of(db_connection, table, chars[3]) is None
        assert _event_of(db_connection, table, chars[0]) == scene.event_one
        assert _event_of(db_connection, table, chars[4]) == scene.event_other


def test_w1e_cascades_and_direct_deletes_remain_available(
    db_connection: Connection, scene: Scene
) -> None:
    other_timeline = make_timeline(db_connection, scene.world, name="Cascade-only timeline")
    cascaded = make_character(db_connection, scene.world, name="Cascade timeline state")
    make_character_condition(db_connection, other_timeline, cascaded, scene.condition)
    make_character_resource(db_connection, other_timeline, cascaded, scene.resource)
    db_connection.execute(
        text("DELETE FROM campaign.timelines WHERE timeline_id = :t"), {"t": other_timeline}
    )
    chars = scene.characters
    db_connection.execute(
        text("DELETE FROM character.characters WHERE character_id = :c"), {"c": chars[5]}
    )
    for table in _TABLES:
        for gone in (cascaded, chars[5]):
            assert (
                db_connection.execute(
                    text(f"SELECT count(*) FROM campaign.{table} WHERE character_id = :c"),
                    {"c": gone},
                ).scalar_one()
                == 0
            )
        # A direct DELETE of a legacy row is not refused (R8: archived data is cleaned, not blocked).
        db_connection.execute(
            text(f"DELETE FROM campaign.{table} WHERE character_id = :c"), {"c": chars[6]}
        )
        assert (
            db_connection.execute(
                text(f"SELECT count(*) FROM campaign.{table} WHERE character_id = :c"),
                {"c": chars[6]},
            ).scalar_one()
            == 0
        )


@pytest.mark.parametrize("role", _ROLES)
@pytest.mark.parametrize("table", _TABLES)
def test_w1f_after_a_deletion_nulling_again_and_any_other_update_still_refuse(
    db_connection: Connection, scene: Scene, role: str, table: str
) -> None:
    character = scene.characters[1]
    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id = :e"), {"e": scene.event_one}
    )
    assert _event_of(db_connection, table, character) is None
    before = _row(db_connection, table, character)
    for change in ("SET last_event_id = NULL", *_PROTECTED[table][:2]):
        _denied(
            db_connection,
            role,
            table,
            f"UPDATE campaign.{table} {change} WHERE character_id = :c",
            {"c": character},
        )
        assert _row(db_connection, table, character) == before


# --- W1g: condition 1 is the only barrier before the foreign key's own cleanup ----------------------------------------
# C17 §10.9 (W1h there) and §10.10. When a user AFTER DELETE trigger on `narrative.events` sorts before the
# `RI_ConstraintTrigger_a_...` that performs the cleanup, the event row is already gone while the legacy row still cites
# it, so the NOT-EXISTS and NULL conditions both hold and only "no other column changes" can refuse a trigger that nulls
# the reference *and* changes another column. W1c cannot show this: its combined case is refused by the target-exists test.

_PRE_TRIGGER = "A_w1g_before_fk_cleanup"
_PRE_FUNCTION = "narrative.w1g_before_fk_cleanup"


def _install_pre_fk_trigger(connection: Connection, body: str) -> None:
    """A test-only AFTER DELETE trigger on `narrative.events` that runs `body` for the deleted event. Created inside the
    test's own transaction, so it is rolled back with it."""
    connection.execute(
        text(f"""
            CREATE FUNCTION {_PRE_FUNCTION}() RETURNS trigger LANGUAGE plpgsql AS $fn$
            BEGIN
                {body}
                RETURN OLD;
            END
            $fn$
        """)
    )
    connection.execute(
        text(
            f'CREATE TRIGGER "{_PRE_TRIGGER}" AFTER DELETE ON narrative.events '
            f"FOR EACH ROW EXECUTE FUNCTION {_PRE_FUNCTION}()"
        )
    )


def test_w1g_the_probe_trigger_sorts_before_every_foreign_key_action_trigger(
    db_connection: Connection, scene: Scene
) -> None:
    """The ordering, from the catalog, and the visibility the rule depends on: when the probe trigger runs, the deleted
    event is already gone and the legacy rows still cite it. Nothing is refused here."""
    db_connection.execute(
        text("CREATE TEMP TABLE w1g_seen (tbl text, event_gone boolean) ON COMMIT DROP")
    )
    _install_pre_fk_trigger(
        db_connection,
        """
        INSERT INTO pg_temp.w1g_seen
        SELECT 'character_conditions',
               NOT EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.event_id)
        FROM campaign.character_conditions WHERE last_event_id = OLD.event_id;
        INSERT INTO pg_temp.w1g_seen
        SELECT 'character_resources',
               NOT EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.event_id)
        FROM campaign.character_resources WHERE last_event_id = OLD.event_id;
        """,
    )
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
    ri = [name for name in fired if name.startswith("RI_ConstraintTrigger_a_")]
    assert _PRE_TRIGGER in fired and ri
    assert all(name > _PRE_TRIGGER for name in ri)

    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id = :e"), {"e": scene.event_one}
    )
    seen = db_connection.execute(text("SELECT tbl, event_gone FROM pg_temp.w1g_seen")).all()
    assert (
        sorted(tuple(row) for row in seen)
        == [("character_conditions", True)] * 3 + [("character_resources", True)] * 3
    )
    for table in _TABLES:
        assert _event_of(db_connection, table, scene.characters[0]) is None


@pytest.mark.parametrize("table", _TABLES)
def test_w1g_control_a_pre_cleanup_update_that_only_nulls_the_reference_is_permitted(
    db_connection: Connection, scene: Scene, table: str
) -> None:
    """The control: the same trigger writing exactly what the foreign key itself would is not refused, so the refusal in
    the next test is caused by the protected-column change and not by the trigger's presence."""
    _install_pre_fk_trigger(
        db_connection,
        f"UPDATE campaign.{table} SET last_event_id = NULL WHERE last_event_id = OLD.event_id;",
    )
    db_connection.execute(
        text("DELETE FROM narrative.events WHERE event_id = :e"), {"e": scene.event_two}
    )
    assert _event_of(db_connection, table, scene.characters[3]) is None


@pytest.mark.parametrize("table", _TABLES)
def test_w1g_regression_a_pre_cleanup_trigger_cannot_change_another_column_with_the_reference(
    db_connection: Connection, scene: Scene, table: str
) -> None:
    """With revision 162 intact, deleting the event is refused atomically when a trigger that fires before the foreign
    key's cleanup nulls the reference *and* changes another column. The refusal is the guard's (55000, naming the table
    and P15-C18) raised inside the probe trigger's own UPDATE, so no unrelated error can supply the pass."""
    character = scene.characters[3]
    before_all = {t: _all_rows(db_connection, t) for t in _TABLES}
    _install_pre_fk_trigger(
        db_connection,
        f"UPDATE campaign.{table} SET last_event_id = NULL, {_RIDER[table]} "
        "WHERE last_event_id = OLD.event_id;",
    )
    with pytest.raises(DBAPIError) as raised, db_connection.begin_nested():
        db_connection.execute(
            text("DELETE FROM narrative.events WHERE event_id = :e"), {"e": scene.event_two}
        )
    error = raised.value
    assert _sqlstate(error) == _REFUSED
    assert f"campaign.{table}" in str(error) and "P15-C18" in str(error)
    assert "w1g_before_fk_cleanup" in str(getattr(error.orig.diag, "context", ""))  # type: ignore[union-attr]
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM narrative.events WHERE event_id = :e"),
            {"e": scene.event_two},
        ).scalar_one()
        == 1
    )
    assert _event_of(db_connection, table, character) == scene.event_two
    assert {t: _all_rows(db_connection, t) for t in _TABLES} == before_all


@pytest.mark.parametrize("table", _TABLES)
def test_w1h_the_fixture_helper_allows_a_legacy_insert_then_restores_the_refusal(
    db_connection: Connection, scene: Scene, table: str
) -> None:
    character = scene.characters[8]
    definition = scene.condition if table == "character_conditions" else scene.resource
    insert = (
        "INSERT INTO campaign.character_conditions (timeline_id, character_id, condition_id) "
        "VALUES (:t, :c, :d)"
        if table == "character_conditions"
        else "INSERT INTO campaign.character_resources "
        "(timeline_id, character_id, resource_definition_id, current_amount, maximum_amount) "
        "VALUES (:t, :c, :d, 1, 1)"
    )
    params = {"t": scene.timeline, "c": character, "d": definition}
    with legacy_condition_resource_fixture_write(db_connection):
        db_connection.execute(text(insert), params)
    assert _event_of(db_connection, table, character) is None  # the row exists
    # Inside the helper the legacy primary key still refuses a duplicate.
    with pytest.raises(IntegrityError), legacy_condition_resource_fixture_write(db_connection):
        db_connection.execute(text(insert), params)
    # Once it has exited, an ordinary insert is refused again (the same refusal as W1a).
    other = make_character(db_connection, scene.world, name="After the helper")
    with pytest.raises(DBAPIError) as raised, db_connection.begin_nested():
        db_connection.execute(text(insert), {**params, "c": other})
    assert _sqlstate(raised.value) == _REFUSED
    enabled = db_connection.execute(
        text("""
            SELECT tgenabled FROM pg_trigger
            WHERE tgrelid = CAST(:t AS regclass) AND tgname = :n
        """),
        {"t": f"campaign.{table}", "n": f"tr_{table}_legacy_write_block"},
    ).scalar_one()
    assert enabled == "O"


# --- W2: migration ---------------------------------------------------------------------------------------------------

_COMMENT_OBJECTS = (
    ("TABLE", "campaign.character_conditions"),
    ("TABLE", "campaign.character_resources"),
    ("TABLE", "campaign.campaign_character_conditions"),
    ("TABLE", "campaign.campaign_character_resources"),
    ("FUNCTION", "campaign.enforce_campaign_condition_pinned_version()"),
    ("FUNCTION", "campaign.enforce_campaign_resource_pinned_version()"),
)


def _current(connection: Connection) -> str:
    return str(
        connection.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one()
    )


def _comments(connection: Connection) -> tuple[str | None, ...]:
    values: list[str | None] = []
    for kind, name in _COMMENT_OBJECTS:
        if kind == "TABLE":
            statement = "SELECT obj_description(CAST(:n AS regclass), 'pg_class')"
        else:
            statement = "SELECT obj_description(CAST(:n AS regprocedure), 'pg_proc')"
        values.append(connection.execute(text(statement), {"n": name}).scalar_one())
    return tuple(values)


def _catalog(connection: Connection) -> tuple[object, ...]:
    out: list[object] = []
    for table in _TABLES:
        out.append(
            tuple(
                connection.execute(
                    text("""
                        SELECT attname, format_type(atttypid, atttypmod), attnotnull
                        FROM pg_attribute WHERE attrelid = CAST(:t AS regclass)
                          AND attnum > 0 AND NOT attisdropped ORDER BY attnum
                    """),
                    {"t": f"campaign.{table}"},
                ).all()
            )
        )
        out.append(
            tuple(
                connection.execute(
                    text("""
                        SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint
                        WHERE conrelid = CAST(:t AS regclass) ORDER BY conname
                    """),
                    {"t": f"campaign.{table}"},
                ).all()
            )
        )
        out.append(
            tuple(
                connection.execute(
                    text("""
                        SELECT indexname, indexdef FROM pg_indexes
                        WHERE schemaname = 'campaign' AND tablename = :t ORDER BY indexname
                    """),
                    {"t": table},
                ).all()
            )
        )
        out.append(
            tuple(
                connection.execute(
                    text("""
                        SELECT grantee, privilege_type FROM information_schema.role_table_grants
                        WHERE table_schema = 'campaign' AND table_name = :t
                        ORDER BY grantee, privilege_type
                    """),
                    {"t": table},
                ).all()
            )
        )
        out.append(
            tuple(
                connection.execute(
                    text("""
                        SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger
                        WHERE tgrelid = CAST(:t AS regclass) AND NOT tgisinternal
                          AND tgname NOT LIKE 'tr\\_%\\_legacy\\_write\\_block' ORDER BY tgname
                    """),
                    {"t": f"campaign.{table}"},
                ).all()
            )
        )
    out.append(
        connection.execute(
            text("""
                SELECT pg_get_triggerdef(oid) FROM pg_trigger
                WHERE tgrelid = 'campaign.character_state'::regclass
                  AND tgname = 'tr_character_state_legacy_write_block'
            """)
        ).scalar_one_or_none()
    )
    return tuple(out)


def _block_triggers(connection: Connection) -> list[str]:
    return list(
        connection.execute(
            text("""
                SELECT tgname FROM pg_trigger
                WHERE tgrelid IN ('campaign.character_conditions'::regclass,
                                  'campaign.character_resources'::regclass)
                  AND NOT tgisinternal AND tgname LIKE 'tr\\_%\\_legacy\\_write\\_block'
                ORDER BY tgname
            """)
        ).scalars()
    )


def test_revision_162_upgrade_downgrade_reinstall_preserves_rows_comments_and_catalog() -> None:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            original_comments = _comments(connection)
            original_catalog = _catalog(connection)
            assert _block_triggers(connection) == []
            world = make_world(connection, f"revision162-{uuid.uuid4().hex[:8]}")
            version = make_ruleset_version_for_world(connection, world)
            timeline = make_timeline(connection, world, is_primary=True)
            campaign = make_campaign(
                connection, timeline, ruleset_version_id=version, lifecycle_status_code="pending"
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
            make_character_condition(
                connection,
                timeline,
                character,
                make_condition(connection, version, "poisoned"),
                source_description="retained",
            )
            make_character_resource(
                connection,
                timeline,
                character,
                make_resource_definition(connection, version, "ki_points"),
                current_amount=1,
                maximum_amount=2,
            )
            for table in _TABLES:
                connection.execute(
                    text(f"UPDATE campaign.{table} SET last_event_id = :e WHERE character_id = :c"),
                    {"e": event, "c": character},
                )
            original_rows = {table: _row(connection, table, character) for table in _TABLES}

        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _current(connection) == _REVISION
            assert _block_triggers(connection) == [
                "tr_character_conditions_legacy_write_block",
                "tr_character_resources_legacy_write_block",
            ]
            # No row, column, constraint, index or grant changed, and revision 161's trigger is untouched.
            assert _catalog(connection) == original_catalog
            assert {table: _row(connection, table, character) for table in _TABLES} == original_rows
            comments = _comments(connection)
            assert "read-only since the G2 cutover" in str(comments[0])
            assert "read-only since the G2 cutover" in str(comments[1])
            for staged in comments[2:]:
                assert "Staged (P15-C15)" not in str(staged)
                assert "Live G2 storage" in str(staged)

        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stdout + downgraded.stderr
        with engine.begin() as connection:
            assert _current(connection) == _PREVIOUS
            assert _comments(connection) == original_comments  # all six, exactly
            assert _catalog(connection) == original_catalog
            assert _block_triggers(connection) == []
            assert {table: _row(connection, table, character) for table in _TABLES} == original_rows
            assert connection.execute(
                text(
                    "SELECT to_regprocedure('campaign.refuse_legacy_condition_resource_write()') IS NULL"
                )
            ).scalar_one()

        _alembic_upgrade(test_url, _REVISION)
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_162_is_unique_and_follows_161() -> None:
    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("162_*.py"))
    assert [path.name for path in matches] == ["162_conditions_resources_cutover.py"]
    spec = importlib.util.spec_from_file_location("rev162", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
