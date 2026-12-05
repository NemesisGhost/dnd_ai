"""Character core is per campaign (P15-C17-S01-T02, acceptance cases S1-S3, S5-S7 and S9's audit names).

Plan: docs/delivery/p15-c17-character-core-cutover-plan.md §3.1-§3.4, §3.8, §3.9 and §6.2; ADR 0021 §3.4, §3.5 and
§3.7, A-1; rules foundations T1, T22, T24.

Campaigns A and B share the primary timeline; C is on a branch of it. K is a published NPC of the world, so every
campaign's GM can reach it. A legacy timeline-keyed row for K, written by the test with HP and a build, sits on the
shared timeline throughout (S2): no surface may read it, and no write may change it.

- S1: initializing K only in A leaves B uninitialized on every surface (HP 409, activation 409, view HP `null`, builds
  list `initialized: false`, empty sheet, encounter preparation HP `null`). B then initializes with other values; an HP
  change in A leaves B's row byte-identical; A and B activate different world-shared builds and each surface shows its
  own.
- S2: the legacy row is never read, and after every write it is byte-identical.
- S3 (T24): C, on a branch, reads K uninitialized everywhere although A has state and an event-activated build; A's
  later change never appears in C; C initializes and activates independently.
- S5: callers without access get today's non-disclosing answers, identical whether or not any campaign initialized K;
  B's answers are identical whether or not A initialized K.
- S6: a committed HP write whose attribution is missing is refused at COMMIT by A5 and leaves no row change, event or
  effect; activations of K in A and B take different row locks and neither waits for the other.
- S7: an HP request replayed with its key returns the original receipt and writes nothing.
- S9 (part): the audit change log of the HP, initialize and activate routes names `campaign_character_state`.

Replaces (test-grading, ADR §3.4/T24 withdraw the branch-inheritance contract): the branch-inheritance tests listed
in the S01-T02 record (plan §10), whose claims were "a branch inherits the parent's build as of the branch point".
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

import dnd_ai.commands.character_state as character_state_commands
from dnd_ai.commands.character_builds import activate_character_build
from dnd_ai.commands.character_state import adjust_hit_points
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids, make_authored_campaign
from tests.content_support import ContentSetup, add_member
from tests.database.test_api_campaign_clock import _branch_campaign
from tests.database.test_api_character_builds import create_build
from tests.database.test_api_knowledge_runtime import published_npc
from tests.database.test_api_routes_travel import clock_at
from tests.database.test_character_build_concurrency import Fixture
from tests.database.test_character_build_concurrency import fx as build_race  # noqa: F401
from tests.factories import make_character_state
from tests.r01_support import fixture_plan

pytestmark = pytest.mark.database

_LEGACY = "campaign.character_state"
_CAMPAIGN = "campaign.campaign_character_state"


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class World:
    s: ContentSetup
    a: str
    b: str
    timeline: uuid.UUID
    k: str
    now: str
    shared: list[str]

    @property
    def c(self) -> Connection:
        return self.s.connection

    @property
    def gm(self) -> Actor:
        return self.s.gm

    # --- routes, per campaign -------------------------------------------------------------------
    def initialize(self, cid: str, maximum: int, current: int | None = None, *, actor=None):  # type: ignore[no-untyped-def]
        body: dict[str, Any] = {"maximum_hit_points": maximum}
        if current is not None:
            body["current_hit_points"] = current
        who = actor or self.gm
        return who.post_raw(
            f"/campaigns/{cid}/authoring/characters/{self.k}/state/initialize",
            body,
            key=who.fresh_key(),
        )

    def hp(self, cid: str, delta: int, *, actor=None, key: str | None = None):  # type: ignore[no-untyped-def]
        who = actor or self.gm
        return who.post_raw(
            f"/campaigns/{cid}/characters/{self.k}/hit-points",
            {"world_time_id": self.now, "delta": delta},
            key=key or who.fresh_key(),
        )

    def activate(self, cid: str, build: str, expected: str | None, *, actor=None):  # type: ignore[no-untyped-def]
        who = actor or self.gm
        return who.post_raw(
            f"/campaigns/{cid}/authoring/characters/{self.k}/builds/{build}/activate",
            {"expected_active_build_id": expected},
            key=who.fresh_key(),
        )

    def view(self, cid: str, *, actor=None):  # type: ignore[no-untyped-def]
        return (actor or self.gm).get(f"/campaigns/{cid}/characters/{self.k}")

    def sheet(self, cid: str, *, actor=None):  # type: ignore[no-untyped-def]
        return (actor or self.gm).get(f"/campaigns/{cid}/characters/{self.k}/sheet")

    def builds(self, cid: str, *, actor=None):  # type: ignore[no-untyped-def]
        return (actor or self.gm).get(f"/campaigns/{cid}/authoring/characters/{self.k}/builds")

    def prep_hp(self, cid: str) -> tuple[Any, Any]:
        """K's HP in a pending encounter of campaign `cid`, through the preparation route."""
        session = self.gm.post_raw(
            f"/campaigns/{cid}/sessions", {"title": "Prep"}, key=self.gm.fresh_key()
        )
        assert session.status_code == 201, session.text
        encounter = self.gm.post_raw(
            f"/campaigns/{cid}/encounters/prepare",
            {"session_id": session.json()["session_id"]},
            key=self.gm.fresh_key(),
        )
        assert encounter.status_code == 201, encounter.text
        encounter_id = encounter.json()["encounter_id"]
        added = self.gm.post_raw(
            f"/campaigns/{cid}/encounters/{encounter_id}/participants",
            {"participant_entity_id": self.k},
            key=self.gm.fresh_key(),
        )
        assert added.status_code == 201, added.text
        shown = self.gm.get(f"/campaigns/{cid}/authoring/encounters/{encounter_id}")
        assert shown.status_code == 200, shown.text
        (row,) = [p for p in shown.json()["participants"] if p["participant_entity_id"] == self.k]
        return row["current_hit_points"], row["maximum_hit_points"]

    # --- rows -----------------------------------------------------------------------------------
    def row(self, cid: str) -> tuple | None:
        found = self.c.execute(
            text(f"SELECT * FROM {_CAMPAIGN} WHERE campaign_id = :c AND character_id = :k"),
            {"c": cid, "k": self.k},
        ).one_or_none()
        return None if found is None else tuple(found)

    def legacy(self) -> tuple:
        return tuple(
            self.c.execute(
                text(f"SELECT * FROM {_LEGACY} WHERE timeline_id = :t AND character_id = :k"),
                {"t": self.timeline, "k": self.k},
            ).one()
        )


def _code(response: Any) -> str | None:
    try:
        return response.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return None


@pytest.fixture
def w(harness: AuthoringHarness, db_connection: Connection) -> World:
    s = ContentSetup(harness, db_connection)
    now = clock_at(s, 5)
    timeline = db_connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    _ruleset, version = dnd5e_ids(db_connection)
    b = s.gm.post_raw(
        "/campaigns",
        {
            "timeline_id": str(timeline),
            "ruleset_version_id": str(version),
            "name": "Campaign B",
            "description": None,
        },
        key=s.gm.fresh_key(),
    )
    assert b.status_code == 201, b.text
    k = published_npc(s, "Kestrel")
    shared = [create_build(s, k, label=label)["character_build_id"] for label in ("One", "Two")]
    legacy_build = create_build(s, k, label="Legacy")["character_build_id"]
    # S2: a legacy timeline row with HP and a build, as a pre-switch row would exist.
    make_character_state(
        db_connection,
        timeline,
        uuid.UUID(k),
        current_hit_points=3,
        maximum_hit_points=30,
        character_build_id=uuid.UUID(legacy_build),
    )
    return World(
        s=s, a=s.cid, b=b.json()["campaign_id"], timeline=timeline, k=k, now=now, shared=shared
    )


# --- S1 and S2 --------------------------------------------------------------------------------------


def test_s1_s2_state_is_per_campaign_on_one_timeline_and_the_legacy_row_is_inert(w: World) -> None:
    legacy = w.legacy()
    # Nothing initialized anywhere: both campaigns answer uninitialized, although the legacy row has HP and a build.
    for cid in (w.a, w.b):
        assert w.view(cid).json()["current_hit_points"] is None
        builds = w.builds(cid).json()
        assert builds["state"]["initialized"] is False and builds["active_build_id"] is None
        assert w.sheet(cid).json()["character_build_id"] is None
        refused = w.hp(cid, -1)
        assert (refused.status_code, _code(refused)) == (409, "character_state_not_initialized")
        missing = w.activate(cid, w.shared[0], None)
        assert (missing.status_code, _code(missing)) == (409, "character_state_missing")

    assert w.initialize(w.a, 20).status_code == 201
    assert w.row(w.a) is not None and w.row(w.b) is None
    # B: every surface still answers uninitialized.
    refused = w.hp(w.b, -1)
    assert (refused.status_code, _code(refused)) == (409, "character_state_not_initialized")
    missing = w.activate(w.b, w.shared[0], None)
    assert (missing.status_code, _code(missing)) == (409, "character_state_missing")
    view_b = w.view(w.b).json()
    assert [view_b[f] for f in ("current_hit_points", "maximum_hit_points")] == [None, None]
    builds_b = w.builds(w.b).json()
    assert builds_b["state"] == {
        "initialized": False,
        "current_hit_points": None,
        "maximum_hit_points": None,
    }
    assert w.sheet(w.b).json()["character_build_id"] is None
    assert w.prep_hp(w.b) == (None, None)
    # A works.
    assert w.hp(w.a, -5).status_code == 200
    assert w.view(w.a).json()["current_hit_points"] == 15
    assert w.builds(w.a).json()["state"]["initialized"] is True
    assert w.prep_hp(w.a) == (15, 20)

    # B initializes with other values; an HP change in A leaves B's row byte-identical.
    assert w.initialize(w.b, 12, 9).status_code == 201
    b_row = w.row(w.b)
    assert w.hp(w.a, -3).status_code == 200
    assert w.row(w.b) == b_row
    assert (w.view(w.a).json()["current_hit_points"], w.view(w.b).json()["current_hit_points"]) == (
        12,
        9,
    )

    # A and B activate different world-shared builds; each surface shows its own.
    assert w.activate(w.a, w.shared[0], None).status_code == 200
    assert w.activate(w.b, w.shared[1], None).status_code == 200
    for cid, build in ((w.a, w.shared[0]), (w.b, w.shared[1])):
        assert w.sheet(cid).json()["character_build_id"] == build
        listed = w.builds(cid).json()
        assert listed["active_build_id"] == build
        assert [b["character_build_id"] for b in listed["builds"] if b["is_active"]] == [build]
    # S2: after every write the legacy row is byte-identical.
    assert w.legacy() == legacy


# --- S3 ---------------------------------------------------------------------------------------------


def test_s3_a_branch_campaign_starts_uninitialized_and_never_sees_a_later_change(w: World) -> None:
    legacy = w.legacy()
    assert w.initialize(w.a, 20).status_code == 201
    assert w.activate(w.a, w.shared[0], None).status_code == 200  # administrative baseline
    assert w.activate(w.a, w.shared[1], w.shared[0]).status_code == 200  # an event-activated build
    c_cid = _branch_campaign(w.s, w.now)  # branches at the campaign clock, after A's activations
    assert w.view(c_cid).json()["current_hit_points"] is None
    assert w.builds(c_cid).json()["state"]["initialized"] is False
    assert w.builds(c_cid).json()["active_build_id"] is None
    assert w.sheet(c_cid).json()["character_build_id"] is None
    assert w.prep_hp(c_cid) == (None, None)
    refused = w.hp(c_cid, -1)
    assert (refused.status_code, _code(refused)) == (409, "character_state_not_initialized")
    # A later change in A never appears in C.
    assert w.hp(w.a, -4).status_code == 200
    assert w.view(c_cid).json()["current_hit_points"] is None
    # C initializes and activates independently.
    assert w.initialize(c_cid, 7).status_code == 201
    assert w.activate(c_cid, w.shared[0], None).status_code == 200
    assert w.view(c_cid).json()["current_hit_points"] == 7
    assert w.sheet(c_cid).json()["character_build_id"] == w.shared[0]
    assert w.view(w.a).json()["current_hit_points"] == 16
    assert w.sheet(w.a).json()["character_build_id"] == w.shared[1]
    assert w.legacy() == legacy


# --- S5 ---------------------------------------------------------------------------------------------


def _answers(w: World, cid: str, actor: Actor) -> dict[str, tuple]:
    """Every surface's answer to `actor` in campaign `cid`: the status and error code, plus the body of a read.
    Writes that would succeed are not attempted by the callers used here (none holds `canon.edit` for K there)."""

    def shape(response: Any, *, body: bool) -> tuple:
        payload = response.json() if body else None
        if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
            payload = {**payload, "error": {**payload["error"], "correlation_id": None}}
        return (response.status_code, _code(response), payload)

    return {
        "initialize": shape(w.initialize(cid, 9, actor=actor), body=False),
        "activate": shape(w.activate(cid, w.shared[0], None, actor=actor), body=False),
        "hp": shape(w.hp(cid, -1, actor=actor), body=False),
        "view": shape(w.view(cid, actor=actor), body=True),
        "sheet": shape(w.sheet(cid, actor=actor), body=True),
        "builds": shape(w.builds(cid, actor=actor), body=True),
    }


def test_s5_unauthorized_callers_get_the_same_non_disclosing_answer_whatever_the_state(
    w: World, harness: AuthoringHarness
) -> None:
    b_only_gm = harness.new_actor("B only GM")
    add_member(w.c, w.b, b_only_gm.user_id, "gm")
    callers = {
        "A's player (no canon.edit)": (w.a, w.s.player),
        "B's GM on A's routes": (w.a, b_only_gm),
        "another world's GM": (w.a, w.s.stranger),
    }
    before = {name: _answers(w, cid, actor) for name, (cid, actor) in callers.items()}
    b_view_before = w.view(w.b).json()
    b_builds_before = w.builds(w.b).json()
    b_sheet_before = w.sheet(w.b).json()

    assert w.initialize(w.a, 20).status_code == 201
    assert w.activate(w.a, w.shared[0], None).status_code == 200

    after = {name: _answers(w, cid, actor) for name, (cid, actor) in callers.items()}
    assert after == before
    for answers in after.values():
        for status, code, _body in answers.values():
            assert code not in {"character_state_not_initialized", "character_state_missing"}
            assert status != 201
    # B's own GM: B's answers do not depend on A's state.
    assert w.view(w.b).json() == b_view_before
    assert w.builds(w.b).json() == b_builds_before
    assert w.sheet(w.b).json() == b_sheet_before


def test_s5_a_hidden_player_character_answers_alike_whether_or_not_its_campaign_initialized_it(
    w: World, harness: AuthoringHarness
) -> None:
    """A draft player character authored in B is invisible through A (C13) to a GM of A without a world role: that
    caller gets the same non-disclosing answers before and after B initializes it."""
    a_only_gm = harness.new_actor("A only GM")
    add_member(w.c, w.a, a_only_gm.user_id, "gm")
    species = w.gm.get(w.s.url("player-characters/options", w.b)).json()["species"][0]["species_id"]
    created = w.gm.post_raw(
        w.s.url("player-characters", w.b),
        {"name": "Hidden", "species_id": species, "size_category": "medium"},
        key=w.gm.fresh_key(),
    )
    assert created.status_code == 201, created.text
    hidden = World(
        s=w.s,
        a=w.a,
        b=w.b,
        timeline=w.timeline,
        k=created.json()["player_character_id"],
        now=w.now,
        shared=w.shared,
    )
    before = _answers(hidden, w.a, a_only_gm)
    assert hidden.initialize(w.b, 10).status_code == 201
    after = _answers(hidden, w.a, a_only_gm)
    assert after == before
    assert all(code != "character_state_not_initialized" for _s, code, _b in after.values())


# --- S6 ---------------------------------------------------------------------------------------------


def _campaign_hp(engine: Engine, campaign: uuid.UUID, character: uuid.UUID) -> tuple:
    with engine.connect() as connection:
        return tuple(
            connection.execute(
                text(
                    f"SELECT current_hit_points, last_event_id FROM {_CAMPAIGN} "
                    "WHERE campaign_id = :c AND character_id = :k"
                ),
                {"c": campaign, "k": character},
            ).one()
        )


def _hp_events(engine: Engine, campaign: uuid.UUID) -> int:
    with engine.connect() as connection:
        return int(
            connection.execute(
                text(
                    "SELECT count(*) FROM narrative.events e JOIN narrative.event_types t "
                    "ON t.event_type_id = e.event_type_id "
                    "WHERE e.campaign_id = :c AND t.code = 'hit_points_adjusted'"
                ),
                {"c": campaign},
            ).scalar_one()
        )


def test_s6_an_hp_write_refused_at_commit_leaves_no_row_change_event_or_effect(
    build_race: Fixture,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fx = build_race
    with fx.engine.connect() as connection:
        now = connection.execute(
            text(
                "SELECT tc.current_world_time_id FROM campaign.timeline_clocks tc "
                "JOIN campaign.campaigns c ON c.timeline_id = tc.timeline_id WHERE c.campaign_id = :c"
            ),
            {"c": fx.campaign_id},
        ).scalar_one()
        timeline = connection.execute(
            text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": fx.campaign_id},
        ).scalar_one()
    before = _campaign_hp(fx.engine, fx.campaign_id, fx.character_id)
    # The attribution is skipped, after the row update: A5 refuses the whole transaction at COMMIT.
    monkeypatch.setattr(
        character_state_commands, "record_effect_attributions", lambda *a, **k: None
    )
    with pytest.raises(DBAPIError, match="has no origin attribution"):
        adjust_hit_points(
            fx.engine,
            timeline_id=timeline,
            character_id=fx.character_id,
            world_time_id=now,
            delta=-3,
            campaign_id=fx.campaign_id,
            actor_user_id=fx.owner,
        )
    assert _campaign_hp(fx.engine, fx.campaign_id, fx.character_id) == before
    assert _hp_events(fx.engine, fx.campaign_id) == 0
    with fx.engine.connect() as connection:
        effects = connection.execute(
            text(
                "SELECT count(*) FROM narrative.event_effects WHERE target_entity_id = :k "
                "AND target_component = 'current_hit_points'"
            ),
            {"k": fx.character_id},
        ).scalar_one()
    assert effects == 0


def test_s6_activations_in_two_campaigns_on_one_timeline_never_wait_for_each_other(
    build_race: Fixture,  # noqa: F811
) -> None:
    fx = build_race
    with fx.engine.begin() as setup:
        world, timeline = setup.execute(
            text("""
                SELECT t.world_id, t.timeline_id FROM campaign.campaigns c
                JOIN campaign.timelines t ON t.timeline_id = c.timeline_id WHERE c.campaign_id = :c
            """),
            {"c": fx.campaign_id},
        ).one()
        version = setup.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": fx.campaign_id},
        ).scalar_one()

        class _World:
            world_id = world
            primary_timeline_id = timeline
            ruleset_version_id = version
            owner_user_id = fx.owner

        b = make_authored_campaign(setup, _World, timeline_id=timeline, name="Race B")  # type: ignore[arg-type]
        from dnd_ai.commands.character_builds import initialize_character_state  # noqa: PLC0415

        initialize_character_state(
            setup,
            campaign_id=b,
            actor_user_id=fx.owner,
            character_id=fx.character_id,
            maximum_hit_points=10,
            plan=fixture_plan(setup, b),
        )
    one = fx.builds[0]
    # A takes its row lock and holds it (event activation, uncommitted)...
    with fx.engine.connect() as holder, fx.engine.connect() as other:
        held = holder.begin()
        fx.activate(holder, 1, one)
        # ...while B activates on its own row, refusing to wait at all.
        racing = other.begin()
        other.execute(text("SET LOCAL lock_timeout = '2s'"))
        activate_character_build(
            other,
            campaign_id=b,
            actor_user_id=fx.owner,
            character_id=fx.character_id,
            character_build_id=fx.builds[2],
            expected_active_build_id=None,
            plan=fixture_plan(other, b),
        )
        racing.commit()
        held.commit()
    with fx.engine.connect() as connection:
        rows = dict(
            connection.execute(
                text(
                    f"SELECT campaign_id, character_build_id FROM {_CAMPAIGN} WHERE character_id = :k"
                ),
                {"k": fx.character_id},
            ).all()
        )
    assert rows == {fx.campaign_id: fx.builds[1], b: fx.builds[2]}


# --- S7 ---------------------------------------------------------------------------------------------


def test_s7_a_keyed_hp_replay_returns_the_original_receipt_and_writes_nothing(w: World) -> None:
    assert w.initialize(w.a, 20).status_code == 201
    key = w.gm.fresh_key()
    first = w.hp(w.a, -6, key=key)
    assert first.status_code == 200, first.text
    row = w.row(w.a)
    events = w.c.execute(text("SELECT count(*) FROM narrative.events")).scalar_one()
    replay = w.hp(w.a, -6, key=key)
    assert (replay.status_code, replay.json()) == (200, first.json())
    assert w.row(w.a) == row
    assert w.c.execute(text("SELECT count(*) FROM narrative.events")).scalar_one() == events


# --- S9: audit table names --------------------------------------------------------------------------


def test_s9_the_three_routes_audit_the_campaign_table(w: World) -> None:
    assert w.initialize(w.a, 20).status_code == 201
    assert w.hp(w.a, -2).status_code == 200
    assert w.activate(w.a, w.shared[0], None).status_code == 200
    rows = w.c.execute(
        text("""
            SELECT command_name, schema_name, table_name FROM audit.change_log
            WHERE entity_id = :k AND command_name IN
                  ('initialize_character_state', 'adjust_hit_points', 'activate_character_build')
            ORDER BY command_name
        """),
        {"k": w.k},
    ).all()
    assert [tuple(r) for r in rows] == [
        ("activate_character_build", "campaign", "campaign_character_state"),
        ("adjust_hit_points", "campaign", "campaign_character_state"),
        ("initialize_character_state", "campaign", "campaign_character_state"),
    ]
