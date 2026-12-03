"""C4 (P15-C13-S02-T01, OD-C13-6): what `delete_draft` does with authoring-responsibility rows.

Plan: docs/delivery/p15-c13-s02-fresh-authoring-plan.md §2 (clarification 3) and §4.1 (C4). A delegation row, live or
revoked, blocks the delete with `entity_referenced` and nothing is removed; an origin cascades with the draft and its
audit row records an origin snapshot. Rows are raw inserts (no writer exists yet); the route is the real one.
"""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.database.test_api_entity_lifecycle import Setup
from tests.factories import make_character, status_id

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> Setup:
    return Setup(harness, db_connection)


def _draft_player_character(s: Setup, name: str = "Draft Hero") -> str:
    character_id = make_character(
        s.connection, s.world_id, name=name, entity_type_code="player_character"
    )
    s.connection.execute(
        text("INSERT INTO character.player_characters (player_character_id) VALUES (:c)"),
        {"c": character_id},
    )
    s.connection.execute(
        text("UPDATE core.entities SET canon_status_id = :s WHERE entity_id = :e"),
        {"s": status_id(s.connection, "canon_statuses", "draft"), "e": character_id},
    )
    return str(character_id)


def _origin(s: Setup, character: str) -> uuid.UUID:
    s.connection.execute(
        text(
            "INSERT INTO character.character_authoring_origins "
            "(character_id, origin_campaign_id, created_by_user_id) VALUES (:c, :a, :u)"
        ),
        {"c": character, "a": s.cid, "u": s.gm.user_id},
    )
    return s.gm.user_id


def _delegation(s: Setup, character: str, *, revoked: bool) -> None:
    s.connection.execute(
        text("""
            INSERT INTO character.character_authoring_delegations
                (character_id, campaign_id, authoring_operation_id, granted_by_user_id, reason,
                 revoked_by_user_id, revoked_at)
            VALUES (:c, :a, (SELECT authoring_operation_id FROM character.authoring_operations
                             WHERE code = 'identity_edit'), :u, 'delegated',
                    CASE WHEN :revoked THEN CAST(:u AS uuid) END,
                    CASE WHEN :revoked THEN now() END)
        """),
        {"c": character, "a": s.cid, "u": s.gm.user_id, "revoked": revoked},
    )


def _delete(s: Setup, character: str):  # type: ignore[no-untyped-def]
    return s.gm.post(
        s.url(character, "/delete-draft"),
        {"expected_row_version": s.view(character)["row_version"], "reason": "mistaken draft"},
    )


def _count(s: Setup, table: str, character: str) -> int:
    return int(
        s.connection.execute(
            text(f"SELECT count(*) FROM {table} WHERE character_id = :c"),  # noqa: S608
            {"c": character},
        ).scalar_one()
    )


@pytest.mark.parametrize("revoked", [False, True], ids=["live", "revoked"])
def test_c4_a_delegation_row_blocks_the_delete_and_nothing_is_removed(
    s: Setup, revoked: bool
) -> None:
    character = _draft_player_character(s)
    _origin(s, character)
    _delegation(s, character, revoked=revoked)
    response = _delete(s, character)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "entity_referenced"
    assert _count(s, "character.character_authoring_delegations", character) == 1
    assert _count(s, "character.character_authoring_origins", character) == 1
    assert s.gm.get(s.url(character)).status_code == 200
    assert s.audit("delete_draft_entity") == []


def test_c4_an_origin_only_draft_is_deleted_and_its_audit_row_snapshots_the_origin(
    s: Setup,
) -> None:
    character = _draft_player_character(s)
    creator = _origin(s, character)
    stored = s.connection.execute(
        text(
            "SELECT created_at FROM character.character_authoring_origins WHERE character_id = :c"
        ),
        {"c": character},
    ).scalar_one()
    response = _delete(s, character)
    assert response.status_code == 200 and response.json() == {
        "entity_id": character,
        "deleted": True,
    }
    assert _count(s, "character.character_authoring_origins", character) == 0
    assert _count(s, "character.characters", character) == 0
    (row,) = s.audit("delete_draft_entity")
    assert row.changed_fields == {
        "canonical_name": "Draft Hero",
        "entity_type_code": "player_character",
        "authoring_origin": {
            "origin_campaign_id": s.cid,
            "created_by_user_id": str(creator),
            "created_at": stored.isoformat(),
        },
    }


def test_c4_a_draft_without_an_origin_records_no_snapshot(s: Setup) -> None:
    character = _draft_player_character(s)
    assert _delete(s, character).status_code == 200
    (row,) = s.audit("delete_draft_entity")
    assert row.changed_fields == {
        "canonical_name": "Draft Hero",
        "entity_type_code": "player_character",
    }
