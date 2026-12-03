"""P15-C13-S02-T03 (commit 1): origin records for new campaign player characters (ADR 0021 §4.4).

A player character created through a campaign route by a caller without `world.canon.edit` records its immutable origin
(the route campaign, the caller) in the same transaction; a caller who holds the capability creates under stewardship
and records nothing, and no other character kind records one. The rule that reads origins is the cutover
(`tests/database/test_character_authoring_cutover.py`).
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.database.test_character_authoring_delegations import Scene

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> Scene:
    return Scene(harness, db_connection)


def _origin(s: Scene, entity: str) -> Any:
    return s.connection.execute(
        text("""
            SELECT origin_campaign_id, created_by_user_id
            FROM character.character_authoring_origins WHERE character_id = :e
        """),
        {"e": entity},
    ).one_or_none()


def test_only_a_creator_without_world_canon_edit_records_an_origin(s: Scene) -> None:
    species = next(
        o["species_id"]
        for o in s.gm.get(f"/campaigns/{s.cid}/authoring/player-characters/options").json()[
            "species"
        ]
        if o["name"].lower() == "human"
    )
    body = {"name": "Quill", "species_id": species, "size_category": "medium"}
    path = f"/campaigns/{s.cid}/authoring/player-characters"

    campaign_gm = s.plain_gm.post_raw(path, body, key=s.plain_gm.fresh_key())
    assert campaign_gm.status_code == 201, campaign_gm.text
    origin = _origin(s, campaign_gm.json()["player_character_id"])
    assert origin is not None
    assert (str(origin.origin_campaign_id), origin.created_by_user_id) == (
        s.cid,
        s.plain_gm.user_id,
    )

    # A reviewer without `world.canon.edit` is not a steward for creation either.
    reviewer = s.reviewer_gm.post_raw(path, body, key=s.reviewer_gm.fresh_key())
    assert reviewer.status_code == 201, reviewer.text
    assert _origin(s, reviewer.json()["player_character_id"]) is not None

    steward = s.gm.post_raw(path, body, key=s.gm.fresh_key())
    assert steward.status_code == 201, steward.text
    assert _origin(s, steward.json()["player_character_id"]) is None
    assert _origin(s, s.npc) is None
