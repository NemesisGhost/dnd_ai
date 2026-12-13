"""A branch campaign reads its ancestors' narrative events through the branch point (P15-C22-S02-T26, F-C22-037).

docs/ENTITY_LIFECYCLE.md §9 items 4, 5 and 7 and §9.1: parent events through the branch point are inherited (by
world-time position, exactly as `campaign.effective_events` computes it) and later ones are not; nested branches cap
each ancestor at the branch point of the timeline below it. The World Explorer reads (search, counts, event detail and
the shared discoverability rule) follow it. Authorization stays the route campaign's: origin-aware effect disclosure,
the branch campaign's own denies, character discovery and draft rules apply to an inherited event as to its own.

Shape: campaign A on the root timeline; campaign B on a branch forked at sort key 9200; campaign N on a nested branch
of B's timeline forked at 9300. Times: pre 9100 < fork 9200 < mid 9250 < fork2 9300 < late 9350.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, text

from dnd_ai.commands._effect_attribution import record_effect_attributions
from dnd_ai.queries.world_explorer import (
    CharacterVisibility,
    WorldEntityVisibility,
    discoverable_entity_ids,
)
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.content_support import ContentSetup, add_member
from tests.factories import (
    lookup_id,
    make_character,
    make_event,
    make_event_effect,
    make_resource_grant,
    make_session,
    make_timeline,
    make_world_time,
)

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class Tree:
    s: ContentSetup
    a: str
    b: str
    n: str
    root: uuid.UUID
    branch: uuid.UUID
    nested: uuid.UUID
    b_gm: Actor
    b_player: Actor
    n_gm: Actor
    times: dict[str, uuid.UUID]
    subject: uuid.UUID

    @property
    def c(self) -> Connection:
        return self.s.connection

    @property
    def a_gm(self) -> Actor:
        return self.s.gm

    def event(
        self,
        name: str,
        *,
        on: str = "root",
        at: str = "pre",
        campaign: str | None = "a",
        status: str = "recorded",
        effects: tuple[str, ...] = (),
        session: uuid.UUID | None = None,
    ) -> str:
        """An event on timeline `on` at time `at`; each effect code is attributed to the event's campaign by the
        production helper, as the commands do."""
        campaign_id = None if campaign is None else uuid.UUID(getattr(self, campaign))
        event_id = make_event(
            self.c,
            self.s.world_id,
            getattr(self, on),
            self.times[at],
            campaign_id=campaign_id,
            session_id=session,
            event_status_code=status,
            name=name,
        )
        for code in effects:
            make_event_effect(
                self.c, event_id, target_entity_id=self.subject, target_component=code
            )
        if effects and campaign_id is not None:
            record_effect_attributions(
                self.c, event_id=event_id, campaign_id=campaign_id, actor_user_id=None
            )
        return str(event_id)

    def search(self, actor: Actor, campaign: str) -> list[str]:
        response = actor.get(f"/campaigns/{campaign}/world/search", category="event", limit=100)
        assert response.status_code == 200, response.text
        return [item["entity_id"] for item in response.json()["items"]]

    def count(self, actor: Actor, campaign: str) -> int:
        response = actor.get(f"/campaigns/{campaign}/world/search/counts", category="event")
        assert response.status_code == 200, response.text
        return int(response.json()["counts"]["event"])

    def detail(self, actor: Actor, campaign: str, event: str):  # type: ignore[no-untyped-def]
        return actor.get(f"/campaigns/{campaign}/world/events/{event}")

    def seen(self, actor: Actor, campaign: str, event: str) -> tuple[bool, int]:
        return event in self.search(actor, campaign), self.detail(
            actor, campaign, event
        ).status_code


SHOWN = (True, 200)
ABSENT = (False, 404)


def _membership(c: Connection, campaign: str, user: uuid.UUID) -> uuid.UUID:
    value = c.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": campaign, "u": user},
    ).scalar()
    assert isinstance(value, uuid.UUID)
    return value


@pytest.fixture
def t(harness: AuthoringHarness, db_connection: Connection) -> Tree:
    c = db_connection
    s = ContentSetup(harness, c)
    world = s.world_id
    root = c.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    times = {
        name: make_world_time(c, world, key)
        for name, key in (
            ("pre", 9100),
            ("fork", 9200),
            ("mid", 9250),
            ("fork2", 9300),
            ("late", 9350),
        )
    }
    branch = make_timeline(
        c, world, "Branch", parent_timeline_id=root, branch_world_time_id=times["fork"]
    )
    nested = make_timeline(
        c, world, "Nested", parent_timeline_id=branch, branch_world_time_id=times["fork2"]
    )
    _ruleset, version = dnd5e_ids(c)

    def campaign(timeline: uuid.UUID, name: str) -> str:
        response = s.gm.post(
            "/campaigns",
            {
                "timeline_id": str(timeline),
                "ruleset_version_id": str(version),
                "name": name,
                "description": None,
            },
            key=s.gm.fresh_key(),
        )
        assert response.status_code == 201, response.text
        return str(response.json()["campaign_id"])

    b, n = campaign(branch, "Branch campaign"), campaign(nested, "Nested campaign")
    b_gm, b_player, n_gm = (
        harness.new_actor("B GM"),
        harness.new_actor("B player"),
        harness.new_actor("N GM"),
    )
    add_member(c, b, b_gm.user_id, "gm")
    add_member(c, b, b_player.user_id, "player")
    add_member(c, n, n_gm.user_id, "gm")
    subject = make_character(c, world, name="Subject")
    return Tree(s, s.cid, b, n, root, branch, nested, b_gm, b_player, n_gm, times, subject)


# --- inheritance by world-time position --------------------------------------------------------


def test_a_parent_event_before_the_branch_point_is_branch_history(t: Tree) -> None:
    """Recorded on the parent after the branch was made, at a pre-branch time: inherited (§9.1)."""
    event = t.event("The bridge fell", at="pre")
    assert t.seen(t.b_gm, t.b, event) == SHOWN
    assert t.seen(t.b_player, t.b, event) == SHOWN
    assert t.seen(t.n_gm, t.n, event) == SHOWN  # nested: within both cutoffs
    assert t.seen(t.a_gm, t.a, event) == SHOWN  # the parent's own reads are unchanged
    body = t.detail(t.b_gm, t.b, event).json()
    assert (body["name"], body["event_status_code"]) == ("The bridge fell", "recorded")


def test_a_parent_event_at_the_branch_point_is_inherited(t: Tree) -> None:
    event = t.event("At the fork", at="fork")
    assert t.seen(t.b_gm, t.b, event) == SHOWN


def test_a_parent_event_after_the_branch_point_is_absent_everywhere(t: Tree) -> None:
    before = t.count(t.b_gm, t.b)
    after_fork = t.event("Later on the root", at="mid")
    far_later = t.event("Much later on the root", at="late")
    for event in (after_fork, far_later):
        assert t.seen(t.b_gm, t.b, event) == ABSENT
        assert t.seen(t.b_player, t.b, event) == ABSENT
        assert t.seen(t.n_gm, t.n, event) == ABSENT
        assert t.seen(t.a_gm, t.a, event) == SHOWN
    assert t.count(t.b_gm, t.b) == before


def test_a_nested_branch_caps_each_ancestor_at_the_branch_point_below_it(t: Tree) -> None:
    """The grandparent is capped at B's fork (9200), not N's (9300); B's own events at N's fork."""
    root_between = t.event("Root, between the forks", at="mid")  # 9250: after B's fork
    b_before = t.event("Branch, before the nested fork", on="branch", campaign="b", at="mid")
    b_after = t.event("Branch, after the nested fork", on="branch", campaign="b", at="late")
    assert t.seen(t.n_gm, t.n, root_between) == ABSENT
    assert t.seen(t.n_gm, t.n, b_before) == SHOWN
    assert t.seen(t.n_gm, t.n, b_after) == ABSENT
    # The branch's own history and the root's are unchanged by the nested campaign.
    assert t.seen(t.b_gm, t.b, b_after) == SHOWN
    assert t.seen(t.a_gm, t.a, b_before) == ABSENT


def test_a_parent_draft_is_never_inherited(t: Tree) -> None:
    draft = t.event("A draft on the root", at="pre", status="draft")
    assert t.seen(t.b_gm, t.b, draft) == ABSENT
    assert t.seen(t.a_gm, t.a, draft) == SHOWN  # the parent's GM still sees its own draft


def test_counts_equal_the_rows_listed_in_the_branch(t: Tree) -> None:
    for at in ("pre", "fork", "mid", "late"):
        t.event(f"Root at {at}", at=at)
    t.event("Root draft", at="pre", status="draft")
    t.event("Branch own", on="branch", campaign="b", at="late")
    for actor in (t.b_gm, t.b_player):
        listed = t.search(actor, t.b)
        assert t.count(actor, t.b) == len(listed)


# --- corrections made in the parent after branching ----------------------------------------------


def _void(t: Tree, event: str) -> None:
    response = t.a_gm.post_raw(
        f"/campaigns/{t.a}/events/{event}/void",
        {"reason": "Recorded by mistake"},
        key=t.a_gm.fresh_key(),
    )
    assert response.status_code == 200, response.text


def _correct(t: Tree, event: str) -> dict:
    response = t.a_gm.post_raw(
        f"/campaigns/{t.a}/events/{event}/correct",
        {
            "reason": "Wrong detail",
            "replacement": {"event_type_code": "other", "name": "What really happened"},
        },
        key=t.a_gm.fresh_key(),
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


def _correction_ids(t: Tree, event: str) -> tuple[str, str | None]:
    row = t.c.execute(
        text(
            "SELECT correcting_event_id, replacement_event_id FROM narrative.event_corrections "
            "WHERE corrected_event_id = :e"
        ),
        {"e": event},
    ).one()
    return str(row[0]), None if row[1] is None else str(row[1])


def _timeline_and_time(t: Tree, event: str) -> tuple[uuid.UUID, uuid.UUID]:
    row = t.c.execute(
        text("SELECT timeline_id, world_time_id FROM narrative.events WHERE event_id = :e"),
        {"e": event},
    ).one()
    return row[0], row[1]


def test_a_parent_void_after_branching_removes_the_event_from_the_branch(t: Tree) -> None:
    event = t.event("Mistaken", at="pre")
    assert t.seen(t.b_gm, t.b, event) == SHOWN
    _void(t, event)
    assert t.seen(t.b_gm, t.b, event) == ABSENT
    assert t.seen(t.a_gm, t.a, event) == ABSENT  # as on the parent itself


def test_a_parent_correction_after_branching_shows_the_corrected_original_as_the_parent_does(
    t: Tree,
) -> None:
    event = t.event("Slightly wrong", at="pre")
    _correct(t, event)
    correcting, replacement = _correction_ids(t, event)
    # Lifecycle §8.2, pinned: the correcting event sits at the original's time on the original's timeline.
    assert _timeline_and_time(t, correcting) == _timeline_and_time(t, event)
    for actor, campaign in ((t.a_gm, t.a), (t.b_gm, t.b)):
        assert t.seen(actor, campaign, event) == SHOWN
        assert t.detail(actor, campaign, event).json()["event_status_code"] == "corrected"
        assert t.seen(actor, campaign, correcting) == SHOWN
    if replacement is not None:
        # The replacement follows the same rule as any parent event: inherited exactly when the parent shows it
        # and its time is not after the branch point.
        replacement_time = _timeline_and_time(t, replacement)[1]
        pre_branch = t.c.execute(
            text(
                "SELECT (SELECT sort_key FROM core.world_times WHERE world_time_id = :r) "
                "<= (SELECT sort_key FROM core.world_times WHERE world_time_id = :f)"
            ),
            {"r": replacement_time, "f": t.times["fork"]},
        ).scalar()
        assert (replacement in t.search(t.b_gm, t.b)) == bool(
            pre_branch and replacement in t.search(t.a_gm, t.a)
        )


def test_a_corrected_parent_event_after_the_branch_point_stays_absent(t: Tree) -> None:
    event = t.event("Wrong, and later", at="mid")
    _correct(t, event)
    correcting, _replacement = _correction_ids(t, event)
    assert t.seen(t.b_gm, t.b, event) == ABSENT
    assert t.seen(t.b_gm, t.b, correcting) == ABSENT


# --- origin-aware disclosure and the branch campaign's own authorization ----------------------


def test_mechanical_and_knowledge_only_parent_events_stay_with_their_campaign(t: Tree) -> None:
    hurt = t.event("Hurt", effects=("current_hit_points",))
    assert t.seen(t.a_gm, t.a, hurt) == SHOWN
    assert t.seen(t.b_gm, t.b, hurt) == ABSENT


def test_a_mixed_parent_event_is_inherited(t: Tree) -> None:
    mixed = t.event("Walked and hurt", effects=("current_location_id", "current_hit_points"))
    assert t.seen(t.b_gm, t.b, mixed) == SHOWN


def test_the_branch_campaigns_own_entity_deny_hides_an_inherited_event(t: Tree) -> None:
    event = t.event("Hidden from one player", at="pre")
    make_resource_grant(
        t.c,
        uuid.UUID(t.b),
        lookup_id(t.c, "security", "capabilities", "capability_id", "campaign.view"),
        grantee_campaign_membership_id=_membership(t.c, t.b, t.b_player.user_id),
        entity_id=uuid.UUID(event),
        effect="deny",
    )
    assert t.seen(t.b_player, t.b, event) == ABSENT
    assert t.seen(t.b_gm, t.b, event) == SHOWN
    assert t.count(t.b_player, t.b) == len(t.search(t.b_player, t.b))


def test_an_inherited_events_participants_follow_the_branch_campaigns_denies(t: Tree) -> None:
    event = t.event("A meeting", at="pre")
    t.c.execute(
        text(
            "INSERT INTO narrative.event_participants "
            "(event_id, participant_entity_id, participant_role_id) "
            "SELECT :e, :p, event_participant_role_id FROM narrative.event_participant_roles "
            "ORDER BY sort_order LIMIT 1"
        ),
        {"e": event, "p": t.subject},
    )
    make_resource_grant(
        t.c,
        uuid.UUID(t.b),
        lookup_id(t.c, "security", "capabilities", "capability_id", "campaign.view"),
        grantee_campaign_membership_id=_membership(t.c, t.b, t.b_player.user_id),
        entity_id=t.subject,
        effect="deny",
    )
    gm_view = t.detail(t.b_gm, t.b, event)
    player_view = t.detail(t.b_player, t.b, event)
    assert gm_view.status_code == player_view.status_code == 200
    assert [p["entity_id"] for p in gm_view.json()["participants"]] == [str(t.subject)]
    assert player_view.json()["participants"] == []


def test_an_inherited_event_never_links_the_parent_campaigns_session(t: Tree) -> None:
    session = make_session(t.c, uuid.UUID(t.a), 1)
    event = t.event("Played at the parent table", at="pre", session=session)
    assert t.detail(t.a_gm, t.a, event).json()["session_id"] == str(session)
    shown = t.detail(t.b_gm, t.b, event)
    assert shown.status_code == 200
    assert shown.json()["session_id"] is None


def test_the_discoverability_rule_admits_inherited_events_only(t: Tree) -> None:
    pre = uuid.UUID(t.event("Before", at="pre"))
    later = uuid.UUID(t.event("After", at="mid"))
    draft = uuid.UUID(t.event("Drafted", at="pre", status="draft"))
    visibility = WorldEntityVisibility(
        campaign_view_denied_entity_ids=frozenset(),
        character_visibility=CharacterVisibility(discover_all=True, campaign_id=uuid.UUID(t.b)),
        include_draft_events=True,
        draft_event_allowed_ids=frozenset(),
        draft_event_denied_ids=frozenset(),
    )
    found = discoverable_entity_ids(
        t.c,
        [pre, later, draft],
        world_id=t.s.world_id,
        timeline_id=t.branch,
        visibility=visibility,
    )
    assert found == frozenset({pre})


def test_a_sibling_campaigns_own_timeline_reads_are_unchanged(t: Tree) -> None:
    """The root timeline's own events, every status rule included, read exactly as before."""
    own = [t.event(f"Root {at}", at=at) for at in ("pre", "mid", "late")]
    draft = t.event("Root draft", at="pre", status="draft")
    listed = t.search(t.a_gm, t.a)
    assert set(own) | {draft} <= set(listed)
    assert t.count(t.a_gm, t.a) == len(listed)
    branch_own = t.event("Branch only", on="branch", campaign="b", at="pre")
    assert (
        t.seen(t.a_gm, t.a, branch_own) == ABSENT
    )  # a branch's divergence never reaches its parent


# --- explanations, references and the GM view (P15-C22-S02-T27) ---------------------------------


def _gm_view(t: Tree, actor: Actor, campaign: str, event: str):  # type: ignore[no-untyped-def]
    return actor.get(f"/campaigns/{campaign}/events/{event}")


def _relations(t: Tree, actor: Actor, campaign: str, event: str) -> dict[str, dict]:
    explanation = t.detail(actor, campaign, event).json()["explanation"]
    assert explanation is not None
    return {r["relation"]: r["event"] for r in explanation["relations"]}


def test_an_inherited_event_is_explained_in_the_branch(t: Tree) -> None:
    event = t.event("Explained", at="pre")
    for actor in (t.b_gm, t.b_player):
        body = t.detail(actor, t.b, event).json()
        assert body["explanation"] is not None
        assert body["explanation"]["event_id"] == event


def test_an_inherited_correction_links_to_the_parents_correcting_event(t: Tree) -> None:
    event = t.event("Wrongly told", at="pre")
    _correct(t, event)
    correcting, _replacement = _correction_ids(t, event)
    corrected_by = _relations(t, t.b_gm, t.b, event)["corrected_by"]
    assert (corrected_by["state"], corrected_by["entity_id"]) == ("named", correcting)


def test_a_replacement_after_the_branch_point_is_left_out_of_the_branch(t: Tree) -> None:
    event = t.event("Placed wrongly", at="pre")
    response = t.a_gm.post_raw(
        f"/campaigns/{t.a}/events/{event}/correct",
        {
            "reason": "It happened later",
            "replacement": {
                "event_type_code": "other",
                "name": "It happened later",
                "world_time_id": str(t.times["mid"]),
            },
        },
        key=t.a_gm.fresh_key(),
    )
    assert response.status_code == 200, response.text
    correcting, replacement = _correction_ids(t, event)
    assert replacement is not None
    assert "replaced_by" in _relations(t, t.a_gm, t.a, event)  # the parent links it
    assert "replaced_by" not in _relations(t, t.b_gm, t.b, event)  # never `unavailable` here
    assert t.seen(t.b_gm, t.b, replacement) == ABSENT
    view = _gm_view(t, t.b_gm, t.b, event)
    assert view.status_code == 200, view.text
    assert view.json()["correction"]["correcting_event_id"] == correcting
    assert view.json()["correction"]["replacement_event_id"] is None


def test_the_gm_view_reads_an_inherited_event_as_inherited(t: Tree) -> None:
    session = make_session(t.c, uuid.UUID(t.a), 1)
    event = t.event("Seen from the branch", at="pre", session=session)
    own = _gm_view(t, t.a_gm, t.a, event).json()
    assert (own["inherited"], own["session_id"]) == (False, str(session))
    branch = _gm_view(t, t.b_gm, t.b, event)
    assert branch.status_code == 200, branch.text
    assert (branch.json()["inherited"], branch.json()["session_id"]) == (True, None)
    assert _gm_view(t, t.b_gm, t.b, t.event("Later", at="mid")).status_code == 404
    branch_own = t.event("The branch's own", on="branch", campaign="b", at="mid")
    assert _gm_view(t, t.b_gm, t.b, branch_own).json()["inherited"] is False


def test_an_inherited_event_can_not_be_corrected_voided_or_previewed_from_the_branch(
    t: Tree,
) -> None:
    event = t.event("Only the parent may correct this", at="pre")
    base = f"/campaigns/{t.b}/events/{event}"
    assert t.b_gm.get(f"{base}/correction-preview").status_code == 404
    for path, body in (
        ("void", {"reason": "Not ours"}),
        (
            "correct",
            {"reason": "Not ours", "replacement": {"event_type_code": "other", "name": "No"}},
        ),
    ):
        response = t.b_gm.post_raw(f"{base}/{path}", body, key=t.b_gm.fresh_key())
        assert response.status_code == 404, (path, response.text)
    status = t.c.execute(
        text(
            "SELECT es.code FROM narrative.events ev JOIN narrative.event_statuses es "
            "ON es.event_status_id = ev.event_status_id WHERE ev.event_id = :e"
        ),
        {"e": event},
    ).scalar()
    assert status == "recorded"
    assert (
        t.c.execute(
            text("SELECT count(*) FROM narrative.event_corrections WHERE corrected_event_id = :e"),
            {"e": event},
        ).scalar()
        == 0
    )


def test_an_inherited_event_is_not_a_grant_target_in_the_branch(t: Tree) -> None:
    from dnd_ai.commands.access_grants import (  # noqa: PLC0415
        TargetNotInCampaignWorldError,
        _validate_resource_grant_target,
    )

    event = t.event("The parent's own", at="pre")
    with pytest.raises(TargetNotInCampaignWorldError):
        _validate_resource_grant_target(
            t.c,
            campaign_id=uuid.UUID(t.b),
            expected_world_id=t.s.world_id,
            character_id=None,
            entity_id=None,
            knowledge_item_id=None,
            quest_id=None,
            session_id=None,
            event_id=uuid.UUID(event),
            effect="deny",
        )
