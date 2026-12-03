"""P15-C13-S02-T03 correction F-2: a player character's revisions, revision comparison and provenance follow the approved
per-character private-read rule (OD-C13-2, owner clarification 1), while the world-wide sources index and review queue
stay world-scoped. HTTP on the per-test transaction (the cutover tests' `Cut` scene: `plain_gm` is A's GM without a world
role, `b_gm` B's, `gm` the world owner and steward, `other_owner` owns another world and its campaign E).
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection

from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.database.test_character_authoring_cutover import Cut
from tests.database.test_character_authoring_delegations import error

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def c(harness: AuthoringHarness, db_connection: Connection) -> Cut:
    return Cut(harness, db_connection)


def _published_steward_pc(c: Cut) -> str:
    """A steward-created player character (no origin) with an authored edit and published: three or more revisions."""
    pc = c.draft_steward_pc("History Hero")
    assert c.update(c.gm, pc).status_code == 200
    c.to(pc, "submit-for-review", "approve", "publish")
    return pc


def _reads(c: Cut, actor: Actor, entity: str, campaign: str | None = None) -> list[Any]:
    base = f"/campaigns/{campaign or c.cid}/entities/{entity}"
    return [
        actor.get(base + "/revisions"),
        actor.get(base + "/revisions/compare", **{"from": 1, "to": 2}),
        actor.get(base + "/provenance"),
    ]


def _codes(responses: list[Any]) -> list[tuple[int, str | None]]:
    return [(r.status_code, error(r)) for r in responses]


DENIED = [(403, "world_authority_required")] * 3


def test_f2_a_live_delegation_with_campaign_authority_reads_history_and_provenance(c: Cut) -> None:
    pc = _published_steward_pc(c)
    assert [r.status_code for r in _reads(c, c.gm, pc)] == [200, 200, 200]  # stewardship
    assert _codes(_reads(c, c.plain_gm, pc)) == DENIED

    (delegation,) = c.grant(c.gm, ["lifecycle_archive_restore"], character=pc).json()[
        "created_delegation_ids"
    ]
    granted = _reads(c, c.plain_gm, pc)
    assert [r.status_code for r in granted] == [200, 200, 200], [r.text for r in granted]
    assert granted[0].json()["entity_id"] == pc and len(granted[0].json()["revisions"]) >= 3
    assert granted[1].json()["changes"]  # the authored edit
    assert granted[2].json()["entity_id"] == pc

    # campaign isolation: the delegation is A's; B's GM holds nothing through B
    assert _codes(_reads(c, c.b_gm, pc, c.b)) == DENIED
    # a member of A without `canon.edit` is refused by the route requirement
    assert all(r.status_code in (403, 404) for r in _reads(c, c.player, pc))

    c.revoke(c.gm, delegation, character=pc)
    assert _codes(_reads(c, c.plain_gm, pc)) == DENIED


def test_f2_world_isolation_and_non_disclosure(c: Cut) -> None:
    pc = _published_steward_pc(c)
    # another world's owner through their own campaign: not a character of that world (the unknown-id answer)
    assert [r.status_code for r in _reads(c, c.other_owner, pc, c.e)] == [404, 404, 404]
    # a caller without world private read gets the same answer for an unknown id and a hidden player character
    unknown = "00000000-0000-4000-8000-000000000001"
    assert _codes(_reads(c, c.plain_gm, unknown)) == _codes(_reads(c, c.plain_gm, pc)) == DENIED
    # a world private reader gets 404 for both
    assert [r.status_code for r in _reads(c, c.gm, unknown)] == [404, 404, 404]


def test_f2_the_origin_campaign_reads_history_until_first_publication(c: Cut) -> None:
    q = c.create(c.plain_gm).json()["player_character_id"]
    assert c.update(c.plain_gm, q).status_code == 200
    assert [r.status_code for r in _reads(c, c.plain_gm, q)] == [200, 200, 200]
    assert _codes(_reads(c, c.b_gm, q, c.b)) == DENIED
    assert c.act(c.plain_gm, q, "submit-for-review").status_code == 200
    c.to(q, "approve", "publish")
    assert _codes(_reads(c, c.plain_gm, q)) == DENIED


def test_f2_the_sources_index_and_review_queue_stay_world_scoped(c: Cut) -> None:
    pc = _published_steward_pc(c)
    assert c.grant(c.gm, ["identity_edit"], character=pc).status_code == 201
    for path in (f"/campaigns/{c.cid}/sources", f"/campaigns/{c.cid}/review-queue"):
        refused = c.plain_gm.get(path)
        assert (refused.status_code, error(refused)) == (403, "world_authority_required"), path
        assert c.gm.get(path).status_code == 200, path
