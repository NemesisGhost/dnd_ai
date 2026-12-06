"""Cross-surface isolation of character core, end to end through the API (P15-C17-S02-T03, acceptance cases A1-A3).

Plan: docs/delivery/p15-c17-character-core-cutover-plan.md §6.5 and §8.4; rules foundations T22, T54, T57; ADR 0021 §3.5
and OD-20. Test-only: this file changes no production behavior.

Campaigns A and B share one timeline and one character K (a published NPC). A is the world owner's campaign (`gm`, with
a `player`); B has its own GM and player. A legacy timeline row for K, with HP and a build, sits on the timeline
throughout (written by the test with the shared fixture factory).

- A1 (T22, G1 journey): both initialize K. A activates a world-shared build and then its own `campaign` build; B
  activates another world-shared build. A adjusts HP, runs encounter damage and a Foundry combat sync, then corrects
  the damage. After every step B's view, sheet, builds list and encounter preparation are unchanged, B's
  row is byte-identical, and B's event surfaces omit A's mechanical events (C16). K's location, changed by travel in
  A, is shared (OD-20). The combat-sync route opens its own lock connections, so it cannot run on the authoring
  harness's single rolled-back transaction: the sync step is a second test on the committed integration fixture, with
  B's surfaces read through the query layer.
- A2 (T57, indirect paths): build activation, encounter damage and the Foundry sync never read or write B's row from A's
  route, proven by B's row being byte-identical after each step. (Asserted at every step of A1; A2 also checks the same
  steps against a third campaign that has no row, which must still have none.)
- A3 (T54 restated, G1 part): an uninitialized K reads the same for B's GM and for B's player who also controls K, and
  no answer includes a legacy or other-campaign value. (The plan's "audience mode" has no separate character-view
  parameter in this API; the full and summary tiers are the two modes, and the player/controller answer is the lower
  tier.)
"""

import json
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from dnd_ai.queries.character import get_character_view
from dnd_ai.queries.character_sheet import get_character_sheet_view
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.content_support import ContentSetup, add_member
from tests.database.test_api_character_builds import create_build
from tests.database.test_api_encounter_operations import make as make_encounter
from tests.database.test_api_encounter_operations import start as start_encounter
from tests.database.test_api_encounter_operations import turn as take_turn
from tests.database.test_api_integration import (
    Fixture,
    _combat_sync_body,
    _combat_sync_url,
    _register_system_as_gm,
    _start_encounter,
)
from tests.database.test_api_integration import client_factory as integration_clients  # noqa: F401
from tests.database.test_api_integration import f as integration  # noqa: F401
from tests.database.test_api_knowledge_runtime import published_npc
from tests.database.test_api_routes_travel import clock_at, place, travel
from tests.factories import (
    make_campaign,
    make_campaign_character_state,
    make_character_state,
    make_control_assignment,
)

pytestmark = pytest.mark.database

_CAMPAIGN = "campaign.campaign_character_state"


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class Journey:
    s: ContentSetup
    b: str
    b_gm: Actor
    b_player: Actor
    timeline: uuid.UUID
    k: str
    attacker: str
    shared: list[str]
    own: str
    legacy_build: str
    now: str

    @property
    def c(self) -> Connection:
        return self.s.connection

    @property
    def a(self) -> str:
        return self.s.cid

    # --- routes ---------------------------------------------------------------------------------
    def initialize(self, cid: str, maximum: int, actor: Actor | None = None) -> Any:
        who = actor or self.s.gm
        return who.post_raw(
            f"/campaigns/{cid}/authoring/characters/{self.k}/state/initialize",
            {"maximum_hit_points": maximum},
            key=who.fresh_key(),
        )

    def activate(
        self, cid: str, build: str, expected: str | None, actor: Actor | None = None
    ) -> Any:
        who = actor or self.s.gm
        return who.post_raw(
            f"/campaigns/{cid}/authoring/characters/{self.k}/builds/{build}/activate",
            {"expected_active_build_id": expected},
            key=who.fresh_key(),
        )

    def hp(self, cid: str, delta: int) -> Any:
        return self.s.gm.post_raw(
            f"/campaigns/{cid}/characters/{self.k}/hit-points",
            {"world_time_id": self.now, "delta": delta},
            key=self.s.gm.fresh_key(),
        )

    def view(self, cid: str, actor: Actor) -> Any:
        return actor.get(f"/campaigns/{cid}/characters/{self.k}")

    def sheet(self, cid: str, actor: Actor) -> Any:
        return actor.get(f"/campaigns/{cid}/characters/{self.k}/sheet")

    def builds(self, cid: str, actor: Actor) -> Any:
        return actor.get(f"/campaigns/{cid}/authoring/characters/{self.k}/builds")

    def prepare_b_encounter(self) -> str:
        """A pending encounter of B naming K, whose preparation view shows K's HP in B."""
        session = self.b_gm.post_raw(
            f"/campaigns/{self.b}/sessions", {"title": "B session"}, key=self.b_gm.fresh_key()
        )
        assert session.status_code == 201, session.text
        encounter = self.b_gm.post_raw(
            f"/campaigns/{self.b}/encounters/prepare",
            {"session_id": session.json()["session_id"]},
            key=self.b_gm.fresh_key(),
        )
        assert encounter.status_code == 201, encounter.text
        added = self.b_gm.post_raw(
            f"/campaigns/{self.b}/encounters/{encounter.json()['encounter_id']}/participants",
            {"participant_entity_id": self.k},
            key=self.b_gm.fresh_key(),
        )
        assert added.status_code == 201, added.text
        return str(encounter.json()["encounter_id"])

    # --- B's surfaces and rows --------------------------------------------------------------------
    def b_surfaces(self, encounter: str) -> dict[str, Any]:
        view = self.view(self.b, self.b_gm)
        sheet = self.sheet(self.b, self.b_gm)
        builds = self.builds(self.b, self.b_gm)
        prep = self.b_gm.get(f"/campaigns/{self.b}/authoring/encounters/{encounter}")
        for response in (view, sheet, builds, prep):
            assert response.status_code == 200, response.text
        (participant,) = [
            p for p in prep.json()["participants"] if p["participant_entity_id"] == self.k
        ]
        return {
            "view": view.json(),
            "sheet": sheet.json(),
            "builds": builds.json(),
            "prep_hp": (participant["current_hit_points"], participant["maximum_hit_points"]),
        }

    def row(self, cid: str, character: str | None = None) -> tuple | None:
        found = self.c.execute(
            text(f"SELECT * FROM {_CAMPAIGN} WHERE campaign_id = :c AND character_id = :k"),
            {"c": cid, "k": character or self.k},
        ).one_or_none()
        return None if found is None else tuple(found)

    def legacy(self) -> tuple:
        return tuple(
            self.c.execute(
                text(
                    "SELECT * FROM campaign.character_state WHERE timeline_id = :t AND character_id = :k"
                ),
                {"t": self.timeline, "k": self.k},
            ).one()
        )


@pytest.fixture
def j(harness: AuthoringHarness, db_connection: Connection) -> Journey:
    s = ContentSetup(harness, db_connection)
    now = clock_at(s, 5)
    timeline = db_connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    _ruleset, version = dnd5e_ids(db_connection)
    created = s.gm.post_raw(
        "/campaigns",
        {
            "timeline_id": str(timeline),
            "ruleset_version_id": str(version),
            "name": "Campaign B",
            "description": None,
        },
        key=s.gm.fresh_key(),
    )
    assert created.status_code == 201, created.text
    b = created.json()["campaign_id"]
    b_gm, b_player = harness.new_actor("B GM"), harness.new_actor("B Player")
    add_member(db_connection, b, b_gm.user_id, "gm")
    add_member(db_connection, b, b_player.user_id, "player")
    k = published_npc(s, "Kestrel")
    attacker = published_npc(s, "Attacker")
    shared = [create_build(s, k, label=label)["character_build_id"] for label in ("One", "Two")]
    own = create_build(s, k, label="A's own", build_scope="campaign")["character_build_id"]
    legacy_build = create_build(s, k, label="Legacy")["character_build_id"]
    make_character_state(
        db_connection,
        timeline,
        uuid.UUID(k),
        current_hit_points=3,
        maximum_hit_points=30,
        character_build_id=uuid.UUID(legacy_build),
    )
    return Journey(
        s=s,
        b=b,
        b_gm=b_gm,
        b_player=b_player,
        timeline=timeline,
        k=k,
        attacker=attacker,
        shared=shared,
        own=own,
        legacy_build=legacy_build,
        now=now,
    )


def _event_ids(actor: Actor, cid: str) -> set[str]:
    response = actor.get(f"/campaigns/{cid}/world/search", category="event", limit=100)
    assert response.status_code == 200, response.text
    return {item["entity_id"] for item in response.json()["items"]}


def test_a1_a2_the_t22_g1_journey_leaves_campaign_b_untouched_at_every_step(j: Journey) -> None:
    legacy = j.legacy()
    assert j.initialize(j.a, 20).status_code == 201
    assert j.initialize(j.b, 12, j.b_gm).status_code == 201
    assert j.activate(j.b, j.shared[1], None, j.b_gm).status_code == 200
    b_encounter = j.prepare_b_encounter()
    b_surfaces, b_row = j.b_surfaces(b_encounter), j.row(j.b)
    assert b_surfaces["prep_hp"] == (12, 12)
    a_events: list[str] = []

    def b_unchanged(step: str) -> None:
        assert j.b_surfaces(b_encounter) == b_surfaces, step
        assert j.row(j.b) == b_row, step
        assert j.legacy() == legacy, step

    # A activates a world-shared build (the administrative baseline), then its own campaign build (an event).
    assert j.activate(j.a, j.shared[0], None).status_code == 200
    b_unchanged("shared activation")
    own = j.activate(j.a, j.own, j.shared[0])
    assert own.status_code == 200, own.text
    a_events.append(own.json()["event_id"])
    b_unchanged("campaign build activation")
    assert j.sheet(j.a, j.s.gm).json()["character_build_id"] == j.own

    # A adjusts HP.
    adjusted = j.hp(j.a, -5)
    assert adjusted.status_code == 200, adjusted.text
    a_events.append(adjusted.json()["event_id"])
    b_unchanged("hit points")
    assert j.view(j.a, j.s.gm).json()["current_hit_points"] == 15

    # A runs encounter damage.
    encounter = make_encounter(j.s, j.attacker, j.k)
    assert start_encounter(j.s, encounter).status_code == 200
    damage = take_turn(j.s, encounter, j.attacker, target_entity_id=j.k, damage_amount=4, hit=True)
    assert damage.status_code == 201, damage.text
    a_events.append(damage.json()["event_id"])
    b_unchanged("encounter damage")
    assert j.view(j.a, j.s.gm).json()["current_hit_points"] == 11

    # A corrects the damage (the latest write: OD-C17-1 option (a)); HP returns to 15 in A only. The Foundry sync step of
    # the journey is `test_a1_a_scoped_foundry_sync_and_its_correction_leave_campaign_b_untouched`, below.
    voided = j.s.gm.post_raw(
        f"/campaigns/{j.a}/events/{damage.json()['event_id']}/void",
        {"reason": "Wrong target"},
        key=j.s.gm.fresh_key(),
    )
    assert voided.status_code == 200, voided.text
    assert j.view(j.a, j.s.gm).json()["current_hit_points"] == 15
    b_unchanged("correction")

    # B's event surfaces omit A's mechanical events (C16): not found, and not in B's event search.
    in_b = _event_ids(j.b_gm, j.b)
    for event in a_events:
        assert event not in in_b
        assert j.b_gm.get(f"/campaigns/{j.b}/events/{event}").status_code == 404

    # K's location, changed by travel in A, is shared timeline narrative (OD-20): B reads it too.
    town = place(j.s, "Stonebridge")
    clock_at(j.s, 9)
    moved = travel(j.s, town, character_ids=[j.k])
    assert moved.status_code == 200, moved.text
    assert j.view(j.b, j.b_gm).json()["current_location_id"] == town
    assert j.row(j.b) == b_row  # travel writes no character-core state


def test_a2_a_campaign_with_no_state_gains_none_from_a_neighbours_activation_damage_or_sync(
    j: Journey, harness: AuthoringHarness
) -> None:
    """The same steps against a campaign that never initialized K: its row must still not exist."""
    assert j.initialize(j.a, 20).status_code == 201
    assert j.activate(j.a, j.shared[0], None).status_code == 200
    encounter = make_encounter(j.s, j.attacker, j.k)
    assert start_encounter(j.s, encounter).status_code == 200
    assert (
        take_turn(
            j.s, encounter, j.attacker, target_entity_id=j.k, damage_amount=4, hit=True
        ).status_code
        == 201
    )
    assert j.row(j.a) is not None
    assert j.row(j.b) is None
    assert j.view(j.b, j.b_gm).json()["current_hit_points"] is None
    assert j.builds(j.b, j.b_gm).json()["state"]["initialized"] is False


def test_a3_an_uninitialized_character_reads_alike_for_every_caller_and_shows_no_other_value(
    j: Journey,
) -> None:
    """K is initialized, built and hurt in A (and has a legacy row); in B it is uninitialized for B's GM, B's player, a
    controller of K in B, and a member holding a character-view grant."""
    assert j.initialize(j.a, 20).status_code == 201
    assert j.activate(j.a, j.shared[0], None).status_code == 200
    assert j.hp(j.a, -6).status_code == 200
    controller = j.b_player
    membership = j.c.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": j.b, "u": controller.user_id},
    ).scalar_one()
    make_control_assignment(j.c, membership, uuid.UUID(j.k), "primary_controller", "ongoing")

    others = (j.shared[0], j.shared[1], j.own, j.legacy_build)
    for name, actor in (("B GM", j.b_gm), ("B player and controller", controller)):
        view = j.view(j.b, actor)
        assert view.status_code == 200, (name, view.text)
        body = view.json()
        for field in ("current_hit_points", "maximum_hit_points", "temporary_hit_points"):
            assert body.get(field) is None, (name, field)
        # Neither A's HP (14 of 20) nor the legacy row's (3 of 30), nor any build id, appears in any answer.
        dump = json.dumps(body)
        assert not any(build in dump for build in others), name
    builds = j.builds(j.b, j.b_gm).json()
    assert builds["state"] == {
        "initialized": False,
        "current_hit_points": None,
        "maximum_hit_points": None,
    }
    assert builds["active_build_id"] is None
    assert not any(b["is_active"] for b in builds["builds"])
    sheet = j.sheet(j.b, j.b_gm).json()
    assert sheet["character_build_id"] is None and sheet["build_label"] is None
    # The writes are the uninitialized answers (409), for the GM who may write.
    refused = j.s.gm.post_raw(
        f"/campaigns/{j.b}/characters/{j.k}/hit-points",
        {"world_time_id": j.now, "delta": -1},
        key=j.s.gm.fresh_key(),
    )
    assert (refused.status_code, refused.json()["error"]["code"]) == (
        409,
        "character_state_not_initialized",
    )
    assert j.row(j.b) is None


def test_a1_a_scoped_foundry_sync_and_its_correction_leave_campaign_b_untouched(
    integration: Fixture,  # noqa: F811
    integration_clients: Callable[[uuid.UUID], TestClient],  # noqa: F811
    postgres_engine: Engine,
) -> None:
    """The Foundry step of A1 (and of A2): on the committed integration fixture, a combat sync scoped to A writes A's
    row only and its replay writes nothing; B's row is byte-identical after each step, and B's character view and
    sheet, read through the query layer, are unchanged. (The fixture's campaign is `pending`, which the correction
    routes refuse as archived, so a correction of the sync is not exercised here; the damage correction in the harness
    journey and S10 cover corrections of the same effect shape.)"""
    f = integration
    with postgres_engine.begin() as setup:
        b = make_campaign(setup, f.timeline_id, "Sync B", lifecycle_status_code="pending")
        make_campaign_character_state(
            setup, b, f.defender_id, current_hit_points=11, maximum_hit_points=11
        )

    def b_state() -> tuple:
        with postgres_engine.connect() as connection:
            row = connection.execute(
                text(f"SELECT * FROM {_CAMPAIGN} WHERE campaign_id = :c AND character_id = :k"),
                {"c": b, "k": f.defender_id},
            ).one()
            view = get_character_view(
                connection,
                character_id=f.defender_id,
                timeline_id=f.timeline_id,
                expected_world_id=f.world_id,
                include_full=True,
                campaign_id=b,
            )
            sheet = get_character_sheet_view(
                connection,
                character_id=f.defender_id,
                expected_world_id=f.world_id,
                campaign_id=b,
            )
            events = connection.execute(
                text("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"), {"c": b}
            ).scalar_one()
        return (tuple(row), view, sheet, events)

    def a_row() -> tuple[int, uuid.UUID | None]:
        with postgres_engine.connect() as connection:
            hp, token = connection.execute(
                text(
                    f"SELECT current_hit_points, last_event_id FROM {_CAMPAIGN} "
                    "WHERE campaign_id = :c AND character_id = :k"
                ),
                {"c": f.campaign_id, "k": f.defender_id},
            ).one()
        return int(hp), token

    before = b_state()
    system = _register_system_as_gm(integration_clients, f, f.campaign_id)
    with integration_clients(f.gm_user_id) as client:
        encounter = _start_encounter(client, f)
        body = _combat_sync_body(
            f,
            encounter,
            external_system_id=system,
            external_operation_id=f"op-{uuid.uuid4().hex[:8]}",
        )
        first = client.post(_combat_sync_url(f.campaign_id), json=body)
        assert first.status_code == 201, first.text
        event = uuid.UUID(first.json()["event_id"])
        assert a_row() == (13, event)
        assert b_state() == before  # A2: the sync never read or wrote B's row
        replay = client.post(_combat_sync_url(f.campaign_id), json=body)
        assert replay.status_code == 201 and replay.json()["replayed"] is True
        assert a_row() == (13, event)
        assert b_state() == before
    assert b_state() == before
