"""F-C22-019 (owner decision D-6, access control §3v): a whole-character `campaign.view` deny governs the campaign's
discovery, profiles, mechanics and play. It does not reach identity or portrayal authoring, which is world definition
work authorized separately, so an otherwise authorized author still reads and updates both.

HTTP through the real routes on the per-test transaction, reusing C13's cutover scene: the author of the player
character holds a live `identity_edit` delegation, the author of the NPC holds the world editor role.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.database.test_character_authoring_cutover import Cut

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> Cut:
    return Cut(harness, db_connection)


def _deny_whole_character(s: Cut, member: Actor, character: str) -> None:
    membership = s.connection.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": s.cid, "u": member.user_id},
    ).scalar_one()
    response = s.gm.post_raw(
        f"/campaigns/{s.cid}/resource-grants",
        {
            "capability_code": "campaign.view",
            "effect": "deny",
            "entity_id": character,
            "grantee_campaign_membership_id": str(membership),
        },
        key=s.gm.fresh_key(),
    )
    assert response.status_code == 201, response.text


def _authoring_still_works(s: Cut, author: Actor, kind: str, character: str) -> None:
    base = f"/campaigns/{s.cid}/authoring"
    identity = f"{base}/{kind}/{character}"
    portrayal = f"{base}/characters/{character}/portrayal"

    view = author.get(identity)
    assert view.status_code == 200, view.text
    current: dict[str, Any] = view.json()
    updated = author.post_raw(
        f"{identity}/update",
        {
            "expected_row_version": s.version(character),
            "name": "Renamed under deny",
            "species_id": current["species"]["species_id"],
            "size_category": current["size"]["code"],
        },
        key=author.fresh_key(),
    )
    assert updated.status_code == 200, updated.text
    assert author.get(identity).json()["name"] == "Renamed under deny"

    read = author.get(portrayal)
    assert read.status_code == 200, read.text
    saved = author.post_raw(
        portrayal,
        {"expected_version": read.json()["current_version"], "voice": "Low and measured"},
        key=author.fresh_key(),
    )
    assert saved.status_code == 200, saved.text
    assert author.get(portrayal).json()["current_version"] == read.json()["current_version"] + 1


def test_a_denied_delegated_author_still_reads_and_updates_a_player_character(s: Cut) -> None:
    character = s.draft_steward_pc()
    s.to(character, "submit-for-review", "approve", "publish")
    delegated = s.gm.post_raw(
        f"/campaigns/{s.cid}/characters/{character}/authoring-delegations",
        {"operations": ["identity_edit"], "reason": "Author under deny"},
        key=s.gm.fresh_key(),
    )
    assert delegated.status_code == 201, delegated.text
    assert s.detail(s.plain_gm, character).status_code == 200

    _deny_whole_character(s, s.plain_gm, character)

    # The campaign side is removed for the denied person ...
    assert s.detail(s.plain_gm, character).status_code == 404
    # ... and the separately authorized world definition work is not.
    _authoring_still_works(s, s.plain_gm, "player-characters", character)


def test_a_denied_world_editor_still_reads_and_updates_an_npc(s: Cut) -> None:
    assert s.detail(s.editor_reviewer, s.npc).status_code == 200

    _deny_whole_character(s, s.editor_reviewer, s.npc)

    assert s.detail(s.editor_reviewer, s.npc).status_code == 404
    _authoring_still_works(s, s.editor_reviewer, "npcs", s.npc)
