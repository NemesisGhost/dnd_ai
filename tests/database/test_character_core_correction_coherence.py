"""Corrections never report success while changing state the readers ignore (P15-C17-S01-T02, acceptance case S10).

Plan: docs/delivery/p15-c17-character-core-cutover-plan.md §3.7, §3.8 and §6.2; plan finding §10.1-1 (9/10).
Corrections of `current_hit_points` and `character_build_id` effects read and write the route campaign's
`campaign_character_state` row only, with today's value comparison as the interim rule (no OD-C17-1 condition).

Setup: campaign A on timeline T, character K (a published NPC), a legacy timeline row for K inserted by the test, and
A's own row.

- a. Reversal is visible: an HP event E in A (20 -> 15, through the HP route); the legacy row's HP is set to 15, E's
  `new_value`. Correcting E succeeds, A's view and builds list return 20, and the legacy row is byte-identical.
- b. A legacy-only match refuses: a second HP event moves A's row to 12 while the legacy row stays at 15. E's preview
  says `state_changed`; void and correct refuse and write nothing.
- c. Builds likewise: an activation event whose new build equals the legacy row's build, while A's row names another
  build, is not reversible and nothing is written.
- d. A pre-switch event refuses: a C16-era HP event attributed to A changed only the legacy row (written by the test),
  and A has no campaign row: `state_changed`, nothing written.

The invariant, asserted in every case: a correction that reports success changes the value `get_character_view` or
`get_character_builds` returns for A (through their routes), and one that refuses changes no row in either table and
records no correction event, effect, attribution or audit row.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.content_support import ContentSetup
from tests.database.test_api_character_builds import create_build
from tests.database.test_api_knowledge_runtime import published_npc
from tests.database.test_api_routes_travel import clock_at
from tests.factories import (
    legacy_character_state_fixture_write,
    make_character_state,
    make_event,
    make_event_effect,
)

pytestmark = pytest.mark.database

_LEGACY = "campaign.character_state"
_CAMPAIGN = "campaign.campaign_character_state"


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class Scene:
    s: ContentSetup
    timeline: uuid.UUID
    now: str
    k: str

    @property
    def c(self) -> Connection:
        return self.s.connection

    def hp(self, delta: int) -> str:
        response = self.s.gm.post_raw(
            f"/campaigns/{self.s.cid}/characters/{self.k}/hit-points",
            {"world_time_id": self.now, "delta": delta},
            key=self.s.gm.fresh_key(),
        )
        assert response.status_code == 200, response.text
        return str(response.json()["event_id"])

    def activate(self, build: str, expected: str | None) -> str | None:
        response = self.s.gm.post_raw(
            self.s.url(f"characters/{self.k}/builds/{build}/activate"),
            {"expected_active_build_id": expected},
            key=self.s.gm.fresh_key(),
        )
        assert response.status_code == 200, response.text
        return response.json().get("event_id")

    def set_legacy(self, **values: Any) -> None:
        sets = ", ".join(f"{column} = :{column}" for column in values)
        with legacy_character_state_fixture_write(self.c):
            self.c.execute(
                text(f"UPDATE {_LEGACY} SET {sets} WHERE timeline_id = :t AND character_id = :k"),
                {"t": self.timeline, "k": self.k, **values},
            )

    # --- what the readers return, and every row the invariant watches ---------------------------
    def readers(self, character: str | None = None) -> tuple:
        k = character or self.k
        view = self.s.gm.get(f"/campaigns/{self.s.cid}/characters/{k}")
        assert view.status_code == 200, view.text
        builds = self.s.gm.get(self.s.url(f"characters/{k}/builds"))
        assert builds.status_code == 200, builds.text
        listed = builds.json()
        return (view.json()["current_hit_points"], listed["state"], listed["active_build_id"])

    def rows(self, character: str | None = None) -> tuple:
        k = character or self.k
        campaign = self.c.execute(
            text(f"SELECT * FROM {_CAMPAIGN} WHERE campaign_id = :c AND character_id = :k"),
            {"c": self.s.cid, "k": k},
        ).one_or_none()
        legacy = self.c.execute(
            text(f"SELECT * FROM {_LEGACY} WHERE timeline_id = :t AND character_id = :k"),
            {"t": self.timeline, "k": k},
        ).one_or_none()
        return (
            None if campaign is None else tuple(campaign),
            None if legacy is None else tuple(legacy),
        )

    def side_effects(self) -> tuple:
        return tuple(
            self.c.execute(
                text("""
                    SELECT
                      (SELECT count(*) FROM narrative.event_corrections),
                      (SELECT count(*) FROM narrative.events e JOIN narrative.event_types t
                         ON t.event_type_id = e.event_type_id WHERE t.code = 'administrative_correction'),
                      (SELECT count(*) FROM narrative.event_effects),
                      (SELECT count(*) FROM campaign.event_effect_attributions),
                      (SELECT count(*) FROM audit.change_log
                         WHERE command_name IN ('void_event', 'correct_event'))
                """)
            ).one()
        )

    # --- the correction routes ----------------------------------------------------------------------
    def preview(self, event: str) -> dict:
        response = self.s.gm.get(f"/campaigns/{self.s.cid}/events/{event}/correction-preview")
        assert response.status_code == 200, response.text
        return dict(response.json())

    def void(self, event: str) -> Any:
        return self.s.gm.post_raw(
            f"/campaigns/{self.s.cid}/events/{event}/void",
            {"reason": "Recorded by mistake"},
            key=self.s.gm.fresh_key(),
        )

    def correct(self, event: str) -> Any:
        return self.s.gm.post_raw(
            f"/campaigns/{self.s.cid}/events/{event}/correct",
            {
                "reason": "Wrong detail",
                "replacement": {
                    "event_type_code": "other",
                    "name": "What really happened",
                    "world_time_id": self.now,
                },
            },
            key=self.s.gm.fresh_key(),
        )

    def assert_refused_without_writes(self, event: str, character: str | None = None) -> None:
        preview = self.preview(event)
        assert preview["can_correct"] is False
        assert {e["reason"] for e in preview["effects"]} == {"state_changed"}
        readers, rows, effects = self.readers(character), self.rows(character), self.side_effects()
        for attempt in (self.void(event), self.correct(event)):
            assert (attempt.status_code, attempt.json()["error"]["code"]) == (
                409,
                "correction_not_reversible",
            )
            assert self.rows(character) == rows
            assert self.side_effects() == effects
            assert self.readers(character) == readers


@pytest.fixture
def sc(harness: AuthoringHarness, db_connection: Connection) -> Scene:
    s = ContentSetup(harness, db_connection)
    now = clock_at(s, 5)
    timeline = db_connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    k = published_npc(s, "Kestrel")
    make_character_state(
        db_connection, timeline, uuid.UUID(k), current_hit_points=9, maximum_hit_points=40
    )
    initialized = s.gm.post_raw(
        s.url(f"characters/{k}/state/initialize"), {"maximum_hit_points": 20}, key=s.gm.fresh_key()
    )
    assert initialized.status_code == 201, initialized.text
    return Scene(s=s, timeline=timeline, now=now, k=k)


def test_s10a_a_successful_correction_changes_what_the_readers_return(sc: Scene) -> None:
    event = sc.hp(-5)  # A: 20 -> 15
    sc.set_legacy(current_hit_points=15)  # the legacy row now also equals E's new value
    _campaign_before, legacy_before = sc.rows()
    assert sc.readers()[0] == 15
    corrected = sc.correct(event)
    assert corrected.status_code == 200, corrected.text
    hp, state, _active = sc.readers()
    assert hp == 20 and state["current_hit_points"] == 20
    assert sc.rows()[1] == legacy_before
    token = sc.c.execute(
        text(f"SELECT last_event_id FROM {_CAMPAIGN} WHERE campaign_id = :c AND character_id = :k"),
        {"c": sc.s.cid, "k": sc.k},
    ).scalar_one()
    assert str(token) == corrected.json()["correcting_event_id"]


def test_s10b_a_value_matching_only_the_legacy_row_refuses_and_writes_nothing(sc: Scene) -> None:
    event = sc.hp(-5)  # A: 20 -> 15
    sc.set_legacy(current_hit_points=15)
    sc.hp(-3)  # A: 15 -> 12; the legacy row still holds 15, E's new value
    assert sc.readers()[0] == 12
    sc.assert_refused_without_writes(event)


def test_s10c_a_build_matching_only_the_legacy_row_refuses_and_writes_nothing(sc: Scene) -> None:
    one, two, three = (
        create_build(sc.s, sc.k, label=label)["character_build_id"]
        for label in ("One", "Two", "Three")
    )
    assert sc.activate(one, None) is None  # the administrative baseline
    activated_two = sc.activate(two, one)
    assert activated_two is not None
    sc.set_legacy(character_build_id=uuid.UUID(two))  # the legacy row names E's new build
    assert sc.activate(three, two) is not None  # A's row now names another build
    assert sc.readers()[2] == three
    sc.assert_refused_without_writes(activated_two)


def test_s10d_a_pre_switch_event_refuses_when_the_campaign_has_no_row(sc: Scene) -> None:
    other = published_npc(sc.s, "Pre-switch")
    make_character_state(
        sc.c, sc.timeline, uuid.UUID(other), current_hit_points=15, maximum_hit_points=20
    )
    event = make_event(
        sc.c, sc.s.world_id, sc.timeline, uuid.UUID(sc.now), campaign_id=uuid.UUID(sc.s.cid)
    )
    make_event_effect(
        sc.c,
        event,
        target_entity_id=uuid.UUID(other),
        target_component="current_hit_points",
        previous_value=20,
        new_value=15,
        attribute_to_campaign_id=uuid.UUID(sc.s.cid),
    )
    assert sc.rows(other)[0] is None  # A has no campaign row for this character
    assert sc.readers(other)[0] is None
    sc.assert_refused_without_writes(str(event), other)
