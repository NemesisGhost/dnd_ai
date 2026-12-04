"""Migration 156 (P15-C14-S02-T01, acceptance cases R1-R3): portrayal profiles keyed by character.

Plan: docs/delivery/p15-c14-actor-consumers-plan.md §5.2 and §6.3. Throwaway databases only. Profile rows written at
revision 155 (keyed `npc_id`) are read unchanged through `character_id` after the upgrade, again through `npc_id`
after the downgrade, and through `character_id` after the re-upgrade (R1). At head the versions stay append-only:
UPDATE and a direct DELETE are refused by the trigger itself, and deleting the character removes its profiles (R2).
The downgrade refuses while a profile belongs to a character without an NPC marker, and changes nothing (R3).
`alembic check` finds no drift at head.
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
from tests.factories import make_character, make_user, make_world

pytestmark = pytest.mark.database

_PREVIOUS = "155_build_scope"
_REVISION = "156_portrayal_character_key"
_APPEND_ONLY = "npc_portrayal_profiles versions are append-only"


def _current(connection: Connection) -> str:
    return str(
        connection.execute(text("SELECT version_num FROM core.alembic_version")).scalar_one()
    )


def _key(connection: Connection) -> tuple[str, str, str]:
    """(the key column, the table its foreign key references, the unique constraint's name)."""
    column = connection.execute(
        text(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'character' "
            "AND table_name = 'npc_portrayal_profiles' AND column_name IN ('npc_id', 'character_id')"
        )
    ).scalar_one()
    referenced = connection.execute(
        text(
            "SELECT replace(confrelid::regclass::text, '\"', '') FROM pg_constraint "
            "WHERE conrelid = 'character.npc_portrayal_profiles'::regclass AND contype = 'f' "
            "AND conkey = ARRAY[(SELECT attnum FROM pg_attribute "
            "WHERE attrelid = 'character.npc_portrayal_profiles'::regclass AND attname = :c)]"
        ),
        {"c": column},
    ).scalar_one()
    unique = connection.execute(
        text(
            "SELECT conname FROM pg_constraint "
            "WHERE conrelid = 'character.npc_portrayal_profiles'::regclass AND contype = 'u'"
        )
    ).scalar_one()
    return str(column), str(referenced), str(unique)


def _profiles(connection: Connection, column: str, character: uuid.UUID) -> list[tuple[Any, ...]]:
    return [
        tuple(row)
        for row in connection.execute(
            text(
                "SELECT npc_portrayal_profile_id, version_number, voice, change_note, created_by_user_id, "  # noqa: S608
                f"created_at FROM character.npc_portrayal_profiles WHERE {column} = :c ORDER BY version_number"
            ),
            {"c": character},
        )
    ]


def _npc(connection: Connection, world: uuid.UUID, name: str) -> uuid.UUID:
    character = make_character(connection, world, name=name, entity_type_code="npc")
    connection.execute(text("INSERT INTO character.npcs (npc_id) VALUES (:c)"), {"c": character})
    return character


def _refused(engine: Any, sql: str, params: dict[str, Any], fragment: str) -> None:
    with pytest.raises(DBAPIError) as exc, engine.begin() as connection:
        connection.execute(text(sql), params)
    assert fragment in str(exc.value), exc.value


def test_r1_r2_r3_profiles_survive_the_round_trip_stay_append_only_and_the_downgrade_guards() -> (
    None
):
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, _PREVIOUS)
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as connection:
            assert _key(connection) == (
                "npc_id",
                "character.npcs",
                "ux_npc_portrayal_profiles_version",
            )
            world = make_world(connection, f"portrayal-{uuid.uuid4().hex[:8]}")
            author = make_user(connection, "Portrayal Author")
            npc = _npc(connection, world, "Warden")
            doomed = _npc(connection, world, "Doomed")
            for character in (npc, doomed):
                for version in (1, 2):
                    connection.execute(
                        text(
                            "INSERT INTO character.npc_portrayal_profiles "
                            "(npc_id, version_number, voice, change_note, created_by_user_id) "
                            "VALUES (:c, :v, :voice, 'written at 155', :u)"
                        ),
                        {"c": character, "v": version, "voice": f"voice {version}", "u": author},
                    )
            before = _profiles(connection, "npc_id", npc)
        assert [row[1] for row in before] == [1, 2]

        # R1: upgrade; the same rows, read through the character key.
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _current(connection) == _REVISION
            assert _key(connection) == (
                "character_id",
                "character.characters",
                "ux_npc_portrayal_profiles_character_version",
            )
            assert _profiles(connection, "character_id", npc) == before

        # R2: append-only, refused by the trigger itself; deleting the character removes its profiles.
        _refused(
            engine,
            "UPDATE character.npc_portrayal_profiles SET voice = 'Loud' WHERE character_id = :c",
            {"c": npc},
            _APPEND_ONLY,
        )
        _refused(
            engine,
            "DELETE FROM character.npc_portrayal_profiles WHERE character_id = :c",
            {"c": npc},
            _APPEND_ONLY,
        )
        with engine.begin() as connection:
            assert _profiles(connection, "character_id", npc) == before
            connection.execute(
                text("DELETE FROM core.entities WHERE entity_id = :c"), {"c": doomed}
            )
            assert _profiles(connection, "character_id", doomed) == []

        # R3: a profile of a bare character (inserted as the migration owner) blocks the downgrade.
        with engine.begin() as connection:
            bare = make_character(connection, world, name="Bare")
            connection.execute(
                text(
                    "INSERT INTO character.npc_portrayal_profiles (character_id, version_number, voice) "
                    "VALUES (:c, 1, 'not an NPC')"
                ),
                {"c": bare},
            )
        refused = _alembic(test_url, "downgrade", _PREVIOUS)
        assert refused.returncode != 0
        assert "without an NPC marker" in refused.stderr, refused.stderr
        with engine.begin() as connection:
            assert _current(connection) == _REVISION
            assert _key(connection)[0] == "character_id"
            assert len(_profiles(connection, "character_id", bare)) == 1
            # The bare character's profile is removed with the character (R2's cascade), not by a direct delete.
            connection.execute(text("DELETE FROM core.entities WHERE entity_id = :c"), {"c": bare})

        # R1: downgrade, and the rows read through the NPC key again; then re-upgrade.
        downgraded = _alembic(test_url, "downgrade", _PREVIOUS)
        assert downgraded.returncode == 0, downgraded.stderr
        with engine.begin() as connection:
            assert _current(connection) == _PREVIOUS
            assert _key(connection) == (
                "npc_id",
                "character.npcs",
                "ux_npc_portrayal_profiles_version",
            )
            assert _profiles(connection, "npc_id", npc) == before
        _alembic_upgrade(test_url, _REVISION)
        with engine.begin() as connection:
            assert _profiles(connection, "character_id", npc) == before
        # The drift check compares the metadata with the head schema, so bring the database to head
        # first (later revisions, from 157 on, follow 156).
        _alembic_upgrade(test_url, "head")
        checked = _alembic(test_url, "check")
        assert checked.returncode == 0, checked.stdout + checked.stderr
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def test_revision_156_is_the_only_one_and_follows_155() -> None:
    import importlib.util
    from pathlib import Path

    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    matches = sorted(versions.glob("156_*.py"))
    assert [m.name for m in matches] == ["156_portrayal_character_key.py"]
    spec = importlib.util.spec_from_file_location("rev156", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.revision, module.down_revision) == (_REVISION, _PREVIOUS)
    assert len(module.revision) <= 32
