"""Origin-aware event visibility on every event reader (P15-C16-S02-T02; plan §2.2–§2.3, §3.4, §6.4, Amendment K).

Campaigns A and B share one timeline; a third campaign sits on a branch. Events are seeded in the per-test
transaction with the factories: protected (mechanical, knowledge) effects of A carry A's origin attribution, written by
the production helper in the same transaction, exactly as the commands do; "retained-shape" effects carry none, the
shape of every effect written before S02-T01. Reads go through the real routes where one exists, otherwise through
the query or command function that the route calls.

- V1  A's mechanical-only event: absent from B everywhere (summary is per campaign, World Explorer search and counts,
      discoverability links, event detail and GM view 404); A sees it.
- V2  A's mixed award: B sees the event, its GM view lists only the narrative effect.
- V3  retained-shape rows (a seeded mechanical code without attribution, on A's event and on a campaign-less one, alone
      and mixed): no audience, A's GM included, receives the event or the hidden effect.
- V4  filtering before limits: withheld events newer than a visible one do not push it out of A's summary; counts
      equal the rows listed.
- V5  explanation relations to effect-invisible events are omitted, not `unavailable`; `advance_origin` follows RC8.
- V6  clock causes: A's picker omits A's campaign-scoped-only and withheld events; eligibility refuses them.
- V7  branch points list and accept only world-visible times.
- V8  grant targets: a withheld event and A's mechanical-only event are refused to B like a missing one.
- V9  build resolution on a branch counts only build effects attributed to the route campaign.
- V11 A's knowledge-only event: absent from B (search, counts, links, detail, GM view); visible to A's GM; B still reads
      the shared knowledge itself.
- V12 a knowledge list's `source_event_id` is shown to A and redacted to null for B.
- V13 a narrative-plus-knowledge event of A: B sees the event and only its narrative effect.
- V14 within A, a player sees no more than before (no hidden effect, no new event).
- V15 historical (unattributed) knowledge effects are withheld from A's GM; belief tokens unchanged (IF-C16-8).
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, text

from dnd_ai.commands._effect_attribution import record_effect_attributions
from dnd_ai.domain.effect_classes import EFFECT_COMPONENT_CLASSES, SHARED_NARRATIVE
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.content_support import ContentSetup, add_member
from tests.database.test_api_knowledge_runtime import learn, published_claim
from tests.database.test_api_routes_travel import clock_at
from tests.factories import (
    make_campaign,
    make_character,
    make_event,
    make_event_effect,
    make_relationship,
    make_relationship_participant,
    make_session,
    make_timeline,
    make_world_time,
)

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class Two:
    s: ContentSetup
    a: str
    b: str
    b_gm: Actor
    timeline: uuid.UUID
    subject: uuid.UUID
    now: uuid.UUID

    @property
    def c(self) -> Connection:
        return self.s.connection

    @property
    def a_gm(self) -> Actor:
        return self.s.gm

    def event(
        self,
        name: str,
        effects: tuple[tuple[str, bool], ...],
        *,
        campaign: str | None = "a",
        at: uuid.UUID | None = None,
        session: uuid.UUID | None = None,
    ) -> str:
        """An event with `effects` ((code, attributed) pairs). Attributed protected effects get the origin
        attribution of the event's campaign through the production helper, in this transaction."""
        campaign_id = None if campaign is None else uuid.UUID(getattr(self, campaign))
        event_id = make_event(
            self.c,
            self.s.world_id,
            self.timeline,
            at or self.now,
            campaign_id=campaign_id,
            session_id=session,
            name=name,
        )
        for code, attribute in effects:
            if not attribute and EFFECT_COMPONENT_CLASSES.get(code) != SHARED_NARRATIVE:
                self.retained(event_id, code)
                continue
            make_event_effect(
                self.c, event_id, target_entity_id=self.subject, target_component=code
            )
            if attribute:
                assert campaign_id is not None
                record_effect_attributions(
                    self.c, event_id=event_id, campaign_id=campaign_id, actor_user_id=None
                )
        return str(event_id)

    def retained(self, event_id: uuid.UUID, code: str) -> None:
        """A retained-shape effect: written as before revision 159, so with no transaction stamp, no attribution and
        no registry or authoring check (triggers bypassed for this one statement, the session restored at once)."""
        self.c.execute(text("SET LOCAL session_replication_role = replica"))
        make_event_effect(self.c, event_id, target_entity_id=self.subject, target_component=code)
        self.c.execute(text("SET LOCAL session_replication_role = origin"))

    # -- surfaces ------------------------------------------------------------------------------
    def search(self, actor: Actor, campaign: str, **params: object) -> list[str]:
        response = actor.get(
            f"/campaigns/{campaign}/world/search", category="event", limit=100, **params
        )
        assert response.status_code == 200, response.text
        return [item["entity_id"] for item in response.json()["items"]]

    def count(self, actor: Actor, campaign: str) -> int:
        response = actor.get(f"/campaigns/{campaign}/world/search/counts", category="event")
        assert response.status_code == 200, response.text
        return int(response.json()["counts"]["event"])

    def detail(self, actor: Actor, campaign: str, event_id: str) -> int:
        return int(actor.get(f"/campaigns/{campaign}/world/events/{event_id}").status_code)

    def gm_view(self, actor: Actor, campaign: str, event_id: str):  # type: ignore[no-untyped-def]
        return actor.get(f"/campaigns/{campaign}/events/{event_id}")

    def gm_components(self, actor: Actor, campaign: str, event_id: str) -> list[str]:
        response = self.gm_view(actor, campaign, event_id)
        assert response.status_code == 200, response.text
        return sorted(e["component"] for e in response.json()["effects"])

    def summary(self, actor: Actor, campaign: str) -> list[str]:
        response = actor.get(f"/campaigns/{campaign}/summary")
        assert response.status_code == 200, response.text
        return [e["event_id"] for e in response.json()["recent_events"]]

    def everywhere(self, actor: Actor, campaign: str, event_id: str) -> dict[str, object]:
        return {
            "search": event_id in self.search(actor, campaign),
            "summary": event_id in self.summary(actor, campaign),
            "detail": self.detail(actor, campaign, event_id),
            "gm_view": self.gm_view(actor, campaign, event_id).status_code,
        }


ABSENT = {"search": False, "summary": False, "detail": 404, "gm_view": 404}


@pytest.fixture
def x(harness: AuthoringHarness, db_connection: Connection) -> Two:
    s = ContentSetup(harness, db_connection)
    now = uuid.UUID(clock_at(s, 5))
    timeline = db_connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    _ruleset, version = dnd5e_ids(db_connection)
    b = s.gm.post(
        "/campaigns",
        {
            "timeline_id": str(timeline),
            "ruleset_version_id": str(version),
            "name": "Campaign B",
            "description": None,
        },
        key=s.gm.fresh_key(),
    ).json()["campaign_id"]
    b_gm = harness.new_actor("B GM")
    add_member(db_connection, b, b_gm.user_id, "gm")
    subject = make_character(db_connection, s.world_id, name="Subject")
    return Two(s=s, a=s.cid, b=b, b_gm=b_gm, timeline=timeline, subject=subject, now=now)


# --- V1, V2, V13: cross-campaign events and their effects -----------------------------------------


def test_v1_a_mechanical_only_event_of_a_is_absent_for_b_and_present_for_a(x: Two) -> None:
    event = x.event("Hurt", (("current_hit_points", True),))
    before = x.count(x.b_gm, x.b)
    assert x.everywhere(x.b_gm, x.b, event) == ABSENT
    assert x.count(x.b_gm, x.b) == before  # V1 count half: unchanged by A's event
    seen = x.everywhere(x.a_gm, x.a, event)
    assert seen == {"search": True, "summary": True, "detail": 200, "gm_view": 200}
    assert x.gm_components(x.a_gm, x.a, event) == ["current_hit_points"]


def test_v2_a_mixed_award_shows_b_only_its_narrative_effect(x: Two) -> None:
    event = x.event(
        "Award",
        (("item_ownership", False), ("item_state", True), ("inventory_entries.location", True)),
    )
    assert event in x.search(x.b_gm, x.b)
    assert x.detail(x.b_gm, x.b, event) == 200
    assert x.gm_components(x.b_gm, x.b, event) == ["item_ownership"]
    assert x.gm_components(x.a_gm, x.a, event) == [
        "inventory_entries.location",
        "item_ownership",
        "item_state",
    ]


def test_v13_a_narrative_plus_knowledge_event_shows_b_only_the_narrative_effect(x: Two) -> None:
    event = x.event("Disarm and discover", (("hazard_status_id", False), ("discovered", True)))
    assert event in x.search(x.b_gm, x.b)
    assert x.gm_components(x.b_gm, x.b, event) == ["hazard_status_id"]
    assert x.gm_components(x.a_gm, x.a, event) == ["discovered", "hazard_status_id"]


# --- V3, V15: retained-shape history -----------------------------------------------------------------


@pytest.mark.parametrize(
    "code", ["current_hit_points", "awareness_level", "retired_unregistered_code"]
)
def test_v3_v15_retained_protected_effects_reach_no_audience(x: Two, code: str) -> None:
    alone = x.event("Old alone", ((code, False),))
    loose = x.event("Old loose", ((code, False),), campaign=None)
    mixed = x.event("Old mixed", ((code, False), ("current_location_id", False)))
    for actor, campaign in ((x.a_gm, x.a), (x.b_gm, x.b), (x.s.player, x.a)):
        assert alone not in x.search(actor, campaign), (actor, campaign)
        assert loose not in x.search(actor, campaign)
        assert x.detail(actor, campaign, alone) == 404
        assert x.detail(actor, campaign, loose) == 404
    # A's own GM: the event pages and the summary withhold the retained event entirely.
    assert alone not in x.summary(x.a_gm, x.a)
    assert x.gm_view(x.a_gm, x.a, alone).status_code == 404
    assert x.gm_view(x.a_gm, x.a, loose).status_code == 404
    # The mixed one keeps its narrative part for everyone, and never the retained effect.
    for actor, campaign in ((x.a_gm, x.a), (x.b_gm, x.b)):
        assert mixed in x.search(actor, campaign)
        assert x.gm_components(actor, campaign, mixed) == ["current_location_id"]


# --- V4: filtering before limits and counts -----------------------------------------------------------


def test_v4_withheld_events_never_displace_visible_ones_and_counts_equal_rows(x: Two) -> None:
    times = [make_world_time(x.c, x.s.world_id, 900 + i) for i in range(25)]
    visible = x.event("Visible", (("current_location_id", False),), at=times[0])
    for i, at in enumerate(times[1:]):  # all newer than the visible event
        x.event(f"Withheld {i}", (("current_hit_points", False),), at=at)
    assert visible in x.summary(x.a_gm, x.a)
    listed = x.search(x.a_gm, x.a)
    assert x.count(x.a_gm, x.a) == len(listed)
    assert visible in listed and not any(
        name.startswith("Withheld")
        for name in (
            x.c.execute(
                text(
                    "SELECT canonical_name FROM core.entities WHERE entity_id = ANY(CAST(:i AS uuid[]))"
                ),
                {"i": listed},
            ).scalars()
        )
    )
    # Keyset paging over two-row pages skips nothing visible.
    paged: list[str] = []
    cursor: str | None = None
    while True:
        params: dict[str, object] = {"category": "event", "limit": 2}
        if cursor:
            params["cursor"] = cursor
        page = x.a_gm.get(f"/campaigns/{x.a}/world/search", **params).json()
        paged.extend(i["entity_id"] for i in page["items"])
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert sorted(paged) == sorted(listed)


# --- V5: explanation relations and advance origin -------------------------------------------------------


def _cause(x: Two, event: str, cause: str) -> None:
    x.c.execute(
        text("INSERT INTO narrative.event_causes (event_id, cause_event_id) VALUES (:e, :c)"),
        {"e": event, "c": cause},
    )


def test_v5_relations_to_effect_invisible_events_are_omitted(x: Two) -> None:
    hidden_cause = x.event("A's hurt", (("current_hit_points", True),))
    visible_cause = x.event("A's walk", (("current_location_id", False),))
    effect = x.event("B's walk", (("current_location_id", False),), campaign="b")
    _cause(x, effect, hidden_cause)
    _cause(x, effect, visible_cause)
    explanation = x.gm_view(x.b_gm, x.b, effect).json()["explanation"]
    linked = [r["event"] for r in explanation["relations"]]
    assert {"state": "named", "kind": "event", "entity_id": visible_cause} in [
        {k: r[k] for k in ("state", "kind", "entity_id")} for r in linked
    ]
    assert all(r.get("entity_id") != hidden_cause for r in linked)
    assert all(r["state"] != "unavailable" for r in linked)  # omitted, never `unavailable`
    # A, whose event it is, still sees the link.
    a_linked = [
        r["event"].get("entity_id")
        for r in x.gm_view(x.a_gm, x.a, effect).json()["explanation"]["relations"]
    ]
    assert hidden_cause in a_linked


def _clock_version(x: Two) -> int:
    return int(
        x.c.execute(
            text("""
                SELECT tc.row_version FROM campaign.timeline_clocks tc
                JOIN campaign.campaigns c ON c.timeline_id = tc.timeline_id WHERE c.campaign_id = :c
            """),
            {"c": x.a},
        ).scalar_one()
    )


def _advance_with_cause(x: Two, year: int, cause: str):  # type: ignore[no-untyped-def]
    from tests.database.test_api_clock_cause import Times, advance  # noqa: PLC0415

    return advance(
        x.s, Times(x.s).at(year), _clock_version(x), cause_event_id=cause, explanation="Because."
    )


def test_v5_advance_origin_ignores_causes_not_every_campaign_could_see(x: Two) -> None:
    """RC8: an advance whose only recorded gameplay cause is campaign-scoped has no origin marker, never `manual`."""
    cause = x.event("Walked", (("current_location_id", False),))
    advanced = _advance_with_cause(x, 6, cause)
    assert advanced.status_code == 200, advanced.text
    event = advanced.json()["event_id"]
    assert x.gm_view(x.a_gm, x.a, event).json()["explanation"]["advance_origin"] == "event_cause"
    # An advance whose only recorded gameplay cause is A's mechanical-only event (as a legacy advance could have):
    # cause rows are append-only, so a manual advance gains that cause row directly.
    from tests.database.test_api_clock_cause import Times, advance  # noqa: PLC0415

    manual = advance(x.s, Times(x.s).at(7), _clock_version(x), explanation="Because.")
    assert manual.status_code == 200, manual.text
    later = manual.json()["event_id"]
    assert x.gm_view(x.a_gm, x.a, later).json()["explanation"]["advance_origin"] == "manual"
    _cause(x, later, x.event("Only mechanical", (("current_hit_points", True),)))
    assert x.gm_view(x.a_gm, x.a, later).json()["explanation"]["advance_origin"] is None


# --- V6: clock causes -----------------------------------------------------------------------------


def test_v6_the_cause_picker_and_eligibility_take_only_shared_visible_events(x: Two) -> None:
    narrative = x.event("Walked", (("current_location_id", False),))
    mechanical = x.event("Hurt", (("current_hit_points", True),))
    knowledge = x.event("Told", (("party_discovered", True),))
    mixed_withheld = x.event("Old", (("current_hit_points", False), ("current_location_id", False)))
    b_event = x.event("B walked", (("current_location_id", False),), campaign="b")
    choices = [
        c["event_id"] for c in x.a_gm.get(f"/campaigns/{x.a}/clock/cause-choices").json()["choices"]
    ]
    assert narrative in choices
    assert mechanical not in choices and knowledge not in choices
    # Its narrative effect is visible to every campaign; the hidden sibling never is (RC8 judges the event).
    assert mixed_withheld in choices
    assert b_event not in choices  # unchanged: another campaign's event
    unknown = _advance_with_cause(x, 6, str(uuid.uuid4()))
    assert unknown.status_code >= 400
    for refused in (mechanical, knowledge):
        answer = _advance_with_cause(x, 7, refused)
        assert answer.status_code == unknown.status_code, answer.text
        assert answer.json()["error"]["code"] == unknown.json()["error"]["code"]
    assert _advance_with_cause(x, 8, narrative).status_code == 200


# --- V7: branch points -------------------------------------------------------------------------------


def test_v7_branch_points_list_and_accept_only_world_visible_times(x: Two) -> None:
    from dnd_ai.commands.timelines import (  # noqa: PLC0415
        BranchPointInvalidError,
        _LockedTimeline,
        _resolve_existing_branch_point,
    )
    from dnd_ai.queries.timelines import list_branch_points  # noqa: PLC0415

    t_mech, t_know, t_narr, t_old = (make_world_time(x.c, x.s.world_id, 800 + i) for i in range(4))
    x.event("Hurt", (("current_hit_points", True),), at=t_mech)
    x.event("Told", (("party_discovered", True),), at=t_know)
    x.event("Walked", (("current_location_id", False),), at=t_narr)
    x.event("Old", (("current_hit_points", False),), at=t_old)
    listed = {
        p.world_time_id
        for p in list_branch_points(x.c, parent_timeline_id=x.timeline, limit=500, after=None)
    }
    assert t_narr in listed
    assert not ({t_mech, t_know, t_old} & listed)
    parent = _LockedTimeline(x.timeline, "Main", None, True, "active", 1, None, None)
    assert (
        _resolve_existing_branch_point(
            x.c, world_id=x.s.world_id, parent=parent, world_time_id=t_narr
        )
        == t_narr
    )
    for refused in (t_mech, t_know, t_old):
        with pytest.raises(BranchPointInvalidError):
            _resolve_existing_branch_point(
                x.c, world_id=x.s.world_id, parent=parent, world_time_id=refused
            )


# --- V8: grant targets ---------------------------------------------------------------------------------


def test_v8_withheld_and_other_campaign_scoped_events_are_refused_as_grant_targets(x: Two) -> None:
    from dnd_ai.commands.access_grants import (  # noqa: PLC0415
        TargetNotInCampaignWorldError,
        _validate_resource_grant_target,
    )

    loose_narrative = x.event("Loose walk", (("current_location_id", False),), campaign=None)
    loose_withheld = x.event("Loose old", (("current_hit_points", False),), campaign=None)
    a_mechanical = x.event("A hurt", (("current_hit_points", True),))

    def validate(event: str) -> None:
        _validate_resource_grant_target(
            x.c,
            campaign_id=uuid.UUID(x.b),
            expected_world_id=x.s.world_id,
            character_id=None,
            entity_id=None,
            knowledge_item_id=None,
            quest_id=None,
            session_id=None,
            event_id=uuid.UUID(event),
            effect="deny",
        )

    validate(
        loose_narrative
    )  # authorized control: a visible campaign-less event is a target, as before
    for refused in (loose_withheld, a_mechanical):
        with pytest.raises(TargetNotInCampaignWorldError):
            validate(refused)


# --- V9: build resolution on a branch -------------------------------------------------------------------


def test_v9_branch_build_resolution_counts_only_the_route_campaigns_build_effects(x: Two) -> None:
    from dnd_ai.queries.character_build_resolution import (  # noqa: PLC0415
        resolve_effective_character_build_id,
    )

    character = make_character(x.c, x.s.world_id, name="Brancher")
    builds = [uuid.uuid4(), uuid.uuid4()]
    earlier = make_world_time(x.c, x.s.world_id, 3)
    branch_at = make_world_time(x.c, x.s.world_id, 4)
    attributed = make_event(x.c, x.s.world_id, x.timeline, earlier, campaign_id=uuid.UUID(x.a))
    make_event_effect(
        x.c,
        attributed,
        target_entity_id=character,
        target_component="character_build_id",
        new_value=str(builds[0]),
        attribute_to_campaign_id=uuid.UUID(x.a),
    )
    branch = make_timeline(
        x.c, x.s.world_id, "Branch", parent_timeline_id=x.timeline, branch_world_time_id=branch_at
    )
    c_campaign = make_campaign(x.c, branch, "C", lifecycle_status_code="pending")

    def resolve(campaign: uuid.UUID) -> uuid.UUID | None:
        return resolve_effective_character_build_id(
            x.c, character_id=character, timeline_id=branch, campaign_id=campaign
        )

    assert resolve(uuid.UUID(x.a)) == builds[0]
    assert resolve(uuid.UUID(x.b)) is None
    assert resolve(c_campaign) is None
    # A retained, unattributed build effect counts for nobody.
    other = make_character(x.c, x.s.world_id, name="Retained")
    retained = make_event(x.c, x.s.world_id, x.timeline, earlier, campaign_id=uuid.UUID(x.a))
    make_event_effect(
        x.c,
        retained,
        target_entity_id=other,
        target_component="character_build_id",
        new_value=str(builds[1]),
    )
    for campaign in (uuid.UUID(x.a), uuid.UUID(x.b)):
        assert (
            resolve_effective_character_build_id(
                x.c, character_id=other, timeline_id=branch, campaign_id=campaign
            )
            is None
        )


# --- V11, V12: knowledge events and knowledge links -------------------------------------------------


def test_v11_a_knowledge_only_event_of_a_is_absent_for_b_while_the_knowledge_stays_shared(
    x: Two,
) -> None:
    claim = published_claim(x.s)
    knower = published_pc(x)
    learned = learn(x.s, claim, knower)
    assert learned.status_code == 201, learned.text
    event = learned.json()["event_id"]
    assert x.everywhere(x.b_gm, x.b, event) == ABSENT
    assert x.gm_components(x.a_gm, x.a, event) == ["knowledge_learned"]
    assert event in x.search(x.a_gm, x.a)
    # The knowledge itself is shared timeline state: B's GM still reads the knower's belief.
    audience = x.b_gm.get(f"/campaigns/{x.b}/knowledge/{claim}/audience")
    assert audience.status_code == 200, audience.text
    [row] = audience.json()["knowers"]
    assert row["knower_entity_id"] == knower
    # IF-C16-8, approved within bounds as OD-C16-3 (C16 plan §4.5): the raw id appears only as this knower's
    # belief token, nowhere else in the response, and grants no access to the event.
    assert row["last_event_id"] == event
    assert audience.text.count(event) == 1
    assert x.b_gm.get(f"/campaigns/{x.b}/events/{event}").status_code == 404


def published_pc(x: Two, name: str = "Aldric") -> str:
    from tests.database.test_api_event_corrections import published_pc as make_pc  # noqa: PLC0415

    return make_pc(x.s, name)


def test_v12_a_knowledge_lists_source_event_is_redacted_for_b(x: Two) -> None:
    claim = published_claim(x.s)
    knower = published_pc(x)
    event = learn(x.s, claim, knower).json()["event_id"]

    def source(actor: Actor, campaign: str) -> object:
        listed = actor.get(
            f"/campaigns/{campaign}/knowledge", view="character_private", character_id=knower
        )
        assert listed.status_code == 200, listed.text
        [item] = [i for i in listed.json()["items"] if i["knowledge_item_id"] == claim]
        return item["source_event_id"]

    assert source(x.a_gm, x.a) == event
    assert source(x.b_gm, x.b) is None


def test_relationship_list_suppresses_a_campaign_invisible_event_participant(x: Two) -> None:
    """The relationship projection uses the shared discoverability gate for event participants too."""
    event = x.event("A's private event", (("current_hit_points", True),))
    relationship = make_relationship(
        x.c, x.s.world_id, description="A relationship that names an event"
    )
    make_relationship_participant(x.c, relationship, uuid.UUID(event))
    make_relationship_participant(x.c, relationship, x.subject, role_code="object")

    def listed(actor: Actor, campaign: str) -> set[str]:
        response = actor.get(f"/campaigns/{campaign}/world/relationships", limit=100)
        assert response.status_code == 200, response.text
        return {row["relationship_id"] for row in response.json()["items"]}

    assert str(relationship) in listed(x.a_gm, x.a)
    assert str(relationship) not in listed(x.b_gm, x.b)


# --- V14: within A the gate never widens ---------------------------------------------------------------


def test_v14_a_player_of_a_sees_no_more_than_before(x: Two) -> None:
    session = make_session(x.c, uuid.UUID(x.a), 1)
    mixed = x.event(
        "Award",
        (("item_ownership", False), ("item_state", True)),
        session=session,
    )
    retained = x.event("Old", (("current_hit_points", False),), session=session)
    # The player reads events but never the GM view, and a retained event is withheld from the player too.
    assert x.gm_view(x.s.player, x.a, mixed).status_code in (403, 404)
    assert retained not in x.search(x.s.player, x.a)
    session_events = x.a_gm.get(f"/campaigns/{x.a}/sessions/{session}").json()["events"]
    ids = [e["event_id"] for e in session_events]
    assert mixed in ids and retained not in ids


# --- V2: explanations derive nothing from hidden effects ------------------------------------------------


def test_v2_an_explanation_never_takes_its_subject_from_a_hidden_effect(x: Two) -> None:
    """A party join whose only targeted effect is A's hidden mechanical one: B's explanation must not name that
    effect's character as the subject (the subject is derived from the first targeted effect)."""
    secret = make_character(x.c, x.s.world_id, name="Secret Target")
    event = make_event(
        x.c,
        x.s.world_id,
        x.timeline,
        x.now,
        campaign_id=uuid.UUID(x.a),
        event_type_code="party_member_joined",
        name="Joined",
    )
    make_event_effect(x.c, event, target_component="party_membership")
    make_event_effect(
        x.c,
        event,
        target_entity_id=secret,
        target_component="current_hit_points",
        attribute_to_campaign_id=uuid.UUID(x.a),
    )

    def subject(actor: Actor, campaign: str) -> object:
        explanation = x.gm_view(actor, campaign, str(event)).json()["explanation"]
        return (explanation["subject"] or {}).get("entity_id")

    assert subject(x.a_gm, x.a) == str(secret)
    assert subject(x.b_gm, x.b) != str(secret)
