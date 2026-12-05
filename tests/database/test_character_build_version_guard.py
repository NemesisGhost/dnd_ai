"""P15-C14-S01-T01: activation refuses a build from another ruleset version (X4).

Two campaigns on one timeline pin different ruleset versions of the same world: A on v1 (the
seeded D&D 5e version) and B on v2. A build is validated against the pin of the campaign it was
created through, so activating it through a campaign on another version would make a build's rule
references disagree with the campaign that uses it. Activation therefore refuses it with 400
`build_ruleset_mismatch`, after the build is found to belong to the character (an unknown or
foreign build stays 404) and before the state row is locked: no state change, no event, no effect,
no audit row (plan §3.1, acceptance cases A1-A5).
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.content_support import ContentSetup
from tests.database.test_api_campaign_clock import Times, _advance
from tests.factories import make_ruleset_version_for_world

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class TwoVersions:
    s: ContentSetup
    a: str  # campaign A, pinned to v1
    b: str  # campaign B, pinned to v2, on A's timeline
    v1: uuid.UUID
    v2: uuid.UUID
    npc: str  # K, a published NPC of the world


@pytest.fixture
def w(harness: AuthoringHarness, db_connection: Connection) -> TwoVersions:
    s = ContentSetup(harness, db_connection)
    timeline_id, v1 = db_connection.execute(
        text(
            "SELECT timeline_id, ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"
        ),
        {"c": s.cid},
    ).one()
    v2 = make_ruleset_version_for_world(db_connection, s.world_id)
    assert v2 != v1
    created = s.gm.post_raw(
        "/campaigns",
        {
            "timeline_id": str(timeline_id),
            "ruleset_version_id": str(v2),
            "name": "Campaign B",
            "description": None,
        },
        key=s.gm.fresh_key(),
    )
    assert created.status_code == 201, created.text
    b = created.json()["campaign_id"]
    species = s.gm.get(s.url("npcs/options")).json()["species"][0]["species_id"]
    npc = s.gm.post(
        s.url("npcs"),
        {"name": "Korrin", "species_id": species, "size_category": "medium"},
        key=s.gm.fresh_key(),
    ).json()["npc_id"]
    s.publish(npc, s.gm.get(s.url(f"npcs/{npc}")).json()["row_version"])
    return TwoVersions(s=s, a=s.cid, b=b, v1=v1, v2=v2, npc=npc)


def create_build(w: TwoVersions, cid: str, label: str) -> str:
    response = w.s.gm.post_raw(
        w.s.url(f"characters/{w.npc}/builds", cid), {"label": label}, key=w.s.gm.fresh_key()
    )
    assert response.status_code == 201, response.text
    return response.json()["character_build_id"]


def initialize(w: TwoVersions, cid: str) -> None:
    response = w.s.gm.post_raw(
        w.s.url(f"characters/{w.npc}/state/initialize", cid),
        {"maximum_hit_points": 12},
        key=w.s.gm.fresh_key(),
    )
    assert response.status_code == 201, response.text


def activate(w: TwoVersions, cid: str, build_id: str, expected: str | None):  # type: ignore[no-untyped-def]
    return w.s.gm.post_raw(
        w.s.url(f"characters/{w.npc}/builds/{build_id}/activate", cid),
        {"expected_active_build_id": expected},
        key=w.s.gm.fresh_key(),
    )


def build_version(w: TwoVersions, build_id: str) -> uuid.UUID:
    value = w.s.connection.execute(
        text(
            "SELECT ruleset_version_id FROM character.character_builds WHERE character_build_id = :b"
        ),
        {"b": build_id},
    ).scalar()
    assert isinstance(value, uuid.UUID)
    return value


def snapshot(w: TwoVersions, campaign: str | None = None) -> tuple:
    """K's state row in campaign A (campaign-keyed since P15-C17), and every event, effect and activation audit
    row that could record an activation."""
    state = w.s.connection.execute(
        text(
            "SELECT cs.character_build_id, cs.last_event_id, cs.updated_at "
            "FROM campaign.campaign_character_state cs "
            "WHERE cs.campaign_id = :c AND cs.character_id = :k"
        ),
        {"c": campaign or w.a, "k": w.npc},
    ).one_or_none()
    return (
        None if state is None else tuple(state),
        w.s.count("narrative.events"),
        w.s.count("narrative.event_effects"),
        len(w.s.audit("activate_character_build")),
    )


def assert_mismatch(response) -> None:  # type: ignore[no-untyped-def]
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "build_ruleset_mismatch"


def test_a1_a_v1_build_activated_through_the_v2_campaign_is_refused_without_effect(
    w: TwoVersions,
) -> None:
    one = create_build(w, w.a, "v1 build")
    assert build_version(w, one) == w.v1
    # The version answer precedes every state-row answer (plan §3.1: before the state row lock).
    assert_mismatch(activate(w, w.b, one, None))  # not 409 character_state_missing
    initialize(w, w.a)
    before = snapshot(w)
    assert before[0] is not None and before[0][0] is None  # state exists, nothing active

    assert_mismatch(activate(w, w.b, one, None))
    assert_mismatch(activate(w, w.b, one, str(uuid.uuid4())))  # not 409 stale_write
    assert snapshot(w) == before


def test_a2_the_same_build_activated_through_its_own_version_campaign_succeeds(
    w: TwoVersions,
) -> None:
    one = create_build(w, w.a, "v1 build")
    initialize(w, w.a)
    assert_mismatch(activate(w, w.b, one, None))
    events = w.s.count("narrative.events")

    first = activate(w, w.a, one, None)
    assert first.status_code == 200, first.text
    assert "event_id" not in first.json()  # the administrative first activation
    state = snapshot(w)[0]
    assert (state[0], state[1]) == (uuid.UUID(one), None)
    assert w.s.count("narrative.events") == events


def test_a3_a_later_event_recorded_activation_of_a_mismatched_build_is_refused_without_event(
    w: TwoVersions,
) -> None:
    one = create_build(w, w.a, "v1 build")
    two = create_build(w, w.a, "another v1 build")
    initialize(w, w.a)
    assert activate(w, w.a, one, None).status_code == 200
    # The clock is set, K is published and `one` is active: through A the change would be recorded.
    assert _advance(w.s, Times(w.s).at(1), 0).status_code == 200
    before = snapshot(w)

    assert_mismatch(activate(w, w.b, two, one))
    assert snapshot(w) == before

    recorded = activate(w, w.a, two, one)  # the control: the same change through A is an event
    assert recorded.status_code == 200, recorded.text
    assert recorded.json()["event_id"]


def test_a4_a_v2_build_created_through_the_v2_campaign_activates_there(w: TwoVersions) -> None:
    two = create_build(w, w.b, "v2 build")
    assert build_version(w, two) == w.v2
    initialize(w, w.b)

    response = activate(w, w.b, two, None)
    assert response.status_code == 200, response.text
    # P15-C17-S01-T02 adaptation: B's activation writes B's own row (was: the timeline row shared with A).
    assert snapshot(w, w.b)[0][0] == uuid.UUID(two)
    assert snapshot(w)[0] is None


def test_a5_a_foreign_or_unknown_build_is_404_before_any_version_answer(w: TwoVersions) -> None:
    species = w.s.gm.get(w.s.url("npcs/options")).json()["species"][0]["species_id"]
    other = w.s.gm.post(
        w.s.url("npcs"),
        {"name": "Other", "species_id": species, "size_category": "medium"},
        key=w.s.gm.fresh_key(),
    ).json()["npc_id"]
    foreign = w.s.gm.post_raw(
        w.s.url(f"characters/{other}/builds"), {"label": "v1, not K's"}, key=w.s.gm.fresh_key()
    )
    assert foreign.status_code == 201, foreign.text
    initialize(w, w.a)
    before = snapshot(w)

    # Activated through B, the foreign build is from another version too; not-found answers first.
    for build_id in (foreign.json()["character_build_id"], str(uuid.uuid4())):
        refused = activate(w, w.b, build_id, None)
        assert refused.status_code == 404, refused.text
        assert refused.json()["error"]["code"] == "not_found"
    assert snapshot(w) == before
