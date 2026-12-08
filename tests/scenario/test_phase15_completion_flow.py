"""Phase 15 completion exit scenario (PLANv2 15.8, built incrementally).

A GM sets up and runs a campaign using only the HTTP API with a real cookie
session, CSRF token, and Origin check on every write: no seed script, no Foundry,
no importer, no AI, and no SQL that creates or discovers product data. The player
is enrolled through the invitation, acceptance, Access-overview, role and
character-relationship routes (`ContentSetup(..., enrol_player=False)`; the
`add_member` fixture helper is not used, and a static guard in
`test_phase15_acceptance_guards.py` keeps it that way). The only database access in
this file is read-only verification: the player's session bootstrap, and the closing
guard over the audit and replay rows the flow wrote. Each Phase 15 completion
checkpoint appends its steps to this one flow and keeps the earlier steps green;
checkpoint 15.4 runs the whole flow against a freshly migrated database.

Steps implemented so far (numbering follows the plan's §11 table):

  1  create a world (owner)                 -- Phase 14, via the shared setup
  2  create a campaign                      -- Phase 14, via the shared setup
  3  calendar and world times               -- 15.2W-1
  4  invitation, acceptance, role (Access)    -- Phase 13, via the API
  5  player character identity (builds: B-2) -- 15.2B-1
  6  grant relationship, perspective          -- 15.2B-1
  7  party, member, party perspective        -- 15.2C-1, 15.2C-2
  9  advance (and correct) the clock          -- 15.2W-2
 10  schedule and edit a session             -- 15.2D-1
 11  participants, start, log, end           -- 15.2D-2
 12  record and correct an event             -- 15.2E-1
"""

import uuid
from collections.abc import Callable, Collection, Iterator

import pytest
from sqlalchemy import Connection, text

from dnd_ai.domain.data_classification import replay_body
from dnd_ai.queries.bootstrap import get_session_bootstrap
from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.content_support import ContentSetup

pytestmark = pytest.mark.scenario


def assert_scenario_receipts_hold_no_prose(
    connection: Connection,
    *,
    actor_user_ids: Collection[uuid.UUID],
    expected_keys: Collection[str],
) -> int:
    """The 15.2A-4 replay guard over the receipts this scenario's actors stored, and only those: every stored body is
    exactly its `replay_body` (ids, flags, numbers and closed codes; no prose). The actors are the scenario's own freshly
    created accounts, so another test's committed receipt (for example a C12 player-profile receipt, whose validated
    `changed_fields` codes `replay_body` does not keep) is out of scope. The selection must be nonempty and hold every
    expected request key, so a narrowed query cannot pass vacuously. Returns the number of receipts checked."""
    rows = connection.execute(
        text(
            "SELECT idempotency_key, response_body FROM security.idempotent_requests "
            "WHERE actor_user_id = ANY(:users) AND response_body IS NOT NULL"
        ),
        {"users": list(actor_user_ids)},
    ).all()
    missing = set(expected_keys) - {row.idempotency_key for row in rows}
    assert rows and not missing, ("scenario receipts", len(rows), sorted(missing))
    for row in rows:
        body = row.response_body
        assert isinstance(body, dict) and body == replay_body(body), body
    return len(rows)


def _recording(fresh_key: Callable[[], str], issued: list[str]) -> Callable[[], str]:
    def record() -> str:
        key = fresh_key()
        issued.append(key)
        return key

    return record


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


def test_a_gm_sets_up_and_runs_a_campaign(
    harness: AuthoringHarness, db_connection: Connection
) -> None:
    # Steps 1-2: the shared setup creates the world, timeline, and campaign through
    # the production routes (a GM who owns the world, a player, and an outsider).
    s = ContentSetup(harness, db_connection, enrol_player=False)
    # Every Idempotency-Key the scenario's actors issue from here on (the setup's own world and campaign writes are
    # covered by actor below), and the keys of the scenario's successful campaign-scoped `write` calls, each of which
    # stores a campaign receipt (`security.idempotent_requests`). A world-scoped write (the calendar) keeps its receipt
    # in `security.actor_idempotent_requests`, which this guard has never covered.
    issued: list[str] = []
    for actor in (s.gm, s.player, s.stranger):
        actor.fresh_key = _recording(actor.fresh_key, issued)  # type: ignore[method-assign]
    written: list[str] = []

    def write(path: str, body: dict, status: int = 201) -> dict:
        key = s.gm.fresh_key()
        response = s.gm.post_raw(path, body, key=key)
        assert response.status_code == status, (path, response.text)
        if path.startswith("/campaigns/"):
            written.append(key)
        return response.json()

    # --- Step 4 (invitation and access): the player joins ---------------------------
    # The player joins through the supported contracts only: the GM issues an
    # invitation, the player accepts it, the GM reads the resulting membership from the
    # Access overview, then assigns the player role and the character relationship.
    invitation = write(f"/campaigns/{s.cid}/invitations", {})
    assert sorted(invitation) == ["campaign_invitation_id", "token"]
    accepted = s.player.post_raw("/campaign-invitations/accept", {"token": invitation["token"]})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["campaign_id"] == s.cid
    access = s.gm.get(f"/campaigns/{s.cid}/access-overview").json()
    joined_members = [m for m in access["members"] if m["user_id"] == str(s.player.user_id)]
    assert len(joined_members) == 1
    membership = joined_members[0]["campaign_membership_id"]
    assert joined_members[0]["status_code"] == "active"
    # Acceptance grants no role, relationship, or grant on its own.
    assert joined_members[0]["roles"] == []
    assert joined_members[0]["character_relationships"] == []
    player_role = next(r["role_id"] for r in access["assignable_roles"] if r["code"] == "player")
    write(f"/campaigns/{s.cid}/memberships/{membership}/roles", {"role_id": player_role})

    # --- Step 3 (15.2W-1): a calendar, calendar dates, and a narrative moment ----------
    calendar = write(
        f"/worlds/{s.world_id}/calendars",
        {
            "name": "Common Reckoning",
            "description": None,
            "days_per_week": 7,
            "epoch_label": "Founding",
            "months": [{"name": "Frost", "day_count": 30}, {"name": "Bloom", "day_count": 30}],
        },
    )
    times = f"/campaigns/{s.cid}/world-times"
    opening = write(
        times, {"calendar_id": calendar["calendar_id"], "year": 1, "month_number": 1, "day": 1}
    )
    siege = write(
        times, {"label": "After the siege", "after_world_time_id": opening["world_time_id"]}
    )
    listed = s.gm.get(times).json()["items"]
    assert [i["world_time_id"] for i in listed] == [
        siege["world_time_id"],
        opening["world_time_id"],
    ]
    assert listed[1]["display"] == "Year 1 (Founding), Frost 1"
    # The player sees none of this authoring surface.
    assert s.player.get(times).status_code == 403
    assert s.player.post_raw(times, {"label": "x", "after_world_time_id": None}).status_code == 403

    # --- Step 9 (15.2W-2): advance the campaign clock, then correct a mistake ----------
    clock = f"/campaigns/{s.cid}/clock"
    assert s.gm.get(clock).json()["current"] is None
    advanced = write(
        f"{clock}/advance",
        {"world_time_id": siege["world_time_id"], "expected_row_version": 0},
        status=200,
    )
    assert s.gm.get(clock).json()["current"]["display"] == "After the siege"
    # A mistaken advance is corrected, not rewritten: the original event stays.
    corrected = write(
        f"{clock}/correct",
        {
            "world_time_id": opening["world_time_id"],
            "expected_row_version": advanced["row_version"],
            "corrects_event_id": advanced["event_id"],
        },
        status=200,
    )
    assert corrected["event_id"] != advanced["event_id"]
    assert s.gm.get(clock).json()["current"]["world_time_id"] == opening["world_time_id"]
    # Any member may read the clock; only an editor may change it.
    assert s.player.get(clock).status_code == 200
    assert (
        s.player.post_raw(
            f"{clock}/advance",
            {"world_time_id": opening["world_time_id"], "expected_row_version": 2},
        ).status_code
        == 403
    )

    # --- Steps 5-6 (15.2B-1): a player character is authored, published, and linked ---
    species = s.gm.get(f"/campaigns/{s.cid}/authoring/player-characters/options").json()["species"][
        0
    ]["species_id"]
    pc = write(
        f"/campaigns/{s.cid}/authoring/player-characters",
        {"name": "Aldric", "species_id": species, "size_category": "medium"},
    )
    pc_id = pc["player_character_id"]
    link = f"/campaigns/{s.cid}/memberships/{membership}/character-relationships"

    def perspectives() -> list[str]:
        bootstrap = get_session_bootstrap(db_connection, user_id=s.player.user_id)
        campaign = next(c for c in bootstrap.campaigns if str(c.campaign_id) == s.cid)
        return [str(p.character_id) for p in campaign.character_perspectives]

    # A draft is invisible to the player, and linking a player to it confers nothing yet.
    assert s.player.get(f"/campaigns/{s.cid}/characters/{pc_id}").status_code == 404
    write(link, {"character_id": pc_id, "relationship_type_code": "owner"})
    assert perspectives() == []
    # Publishing makes the identity (without GM notes) and the perspective available.
    s.publish(pc_id, pc["row_version"])
    assert s.player.get(f"/campaigns/{s.cid}/characters/{pc_id}").status_code == 200
    assert perspectives() == [pc_id]

    # --- Step 5 (15.2B-2): a build, starting state, and the first activation ----------
    options = s.gm.get(f"/campaigns/{s.cid}/authoring/character-build-options").json()
    builds = f"/campaigns/{s.cid}/authoring/characters/{pc_id}/builds"
    build = write(
        builds,
        {
            "label": "Level 1 Fighter",
            "ability_scores": [{"ability_id": options["abilities"][0]["id"], "score": 15}],
            "class_levels": [
                {"class_id": options["classes"][0]["id"], "subclass_id": None, "level": 1}
            ],
        },
    )
    write(
        f"/campaigns/{s.cid}/authoring/characters/{pc_id}/state/initialize",
        {"maximum_hit_points": 12},
    )
    activated = write(
        f"{builds}/{build['character_build_id']}/activate",
        {"expected_active_build_id": None},
        status=200,
    )
    assert "event_id" not in activated  # the first activation is the administrative baseline
    listing = s.gm.get(builds).json()
    assert listing["active_build_id"] == build["character_build_id"]
    assert listing["state"]["current_hit_points"] == 12
    assert s.player.get(builds).status_code == 403

    # --- Step 7 (15.2C-1, 15.2C-2): a party, a member, and the party perspective -------
    party = write(f"/campaigns/{s.cid}/parties", {"name": "The Company"})
    members = f"/campaigns/{s.cid}/parties/{party['party_id']}/members"
    joined = write(
        members,
        {
            "character_id": pc_id,
            "effective_from_world_time_id": opening["world_time_id"],
            "expected_party_row_version": party["row_version"],
        },
    )
    assert [m["character_name"] for m in s.gm.get(members).json()["members"]] == ["Aldric"]
    campaign_view = next(
        c
        for c in get_session_bootstrap(db_connection, user_id=s.player.user_id).campaigns
        if str(c.campaign_id) == s.cid
    )
    assert [
        str(p.party_id)
        for pv in campaign_view.character_perspectives
        for p in pv.authorized_parties
    ] == [party["party_id"]]
    write(
        f"{members}/{joined['party_membership_id']}/end",
        {
            "effective_to_world_time_id": siege["world_time_id"],
            "expected_party_row_version": joined["row_version"],
        },
        status=200,
    )
    # B1-DEF7a: ending a membership at "After the siege" does not make it ended while the campaign
    # clock still reads "Opening" (the join boundary is in the past, the leave boundary is not
    # reached); `left_at` records the end, `period_status` the position against the clock.
    (ended_row,) = s.gm.get(members).json()["members"]
    assert ended_row["left_at"] is not None
    assert ended_row["is_current"] is True and ended_row["period_status"] == "in_effect"
    assert s.player.get(members).status_code == 403

    # --- Step 10 (15.2D-1): schedule a session, edit it, and see its derived status ----
    sessions = f"/campaigns/{s.cid}/sessions"
    session = write(sessions, {"title": "The Hollow Road", "scheduled_for": "2026-12-01T19:00:00Z"})
    assert session["session_number"] == 1
    write(
        f"{sessions}/{session['session_id']}/update",
        {
            "expected_row_version": session["row_version"],
            "title": "The Hollow Road, part one",
            "scheduled_for": "2026-12-01T19:00:00Z",
            "summary": "The party sets out.",
        },
        status=200,
    )
    listed_sessions = s.gm.get(sessions).json()
    assert [(i["title"], i["play_status"]) for i in listed_sessions] == [
        ("The Hollow Road, part one", "scheduled")
    ]
    assert s.player.get(sessions).json()[0]["row_version"] is None
    assert s.player.post_raw(sessions, {"title": "x"}).status_code == 403

    # --- Step 11 (15.2D-2): run the session: participant, start, log, end ---------------
    session_url = f"{sessions}/{session['session_id']}"

    def session_version() -> int:
        return int(s.gm.get(session_url).json()["row_version"])

    write(
        f"{session_url}/participants",
        {
            "expected_row_version": session_version(),
            "character_id": pc_id,
            "participation_role": "player_character",
        },
    )
    write(f"{session_url}/start", {"expected_row_version": session_version()}, status=200)
    logged = write(
        f"{session_url}/log",
        {"entry": "The party sets out.", "details": "GM only: the road is watched"},
    )
    assert logged["event_id"]
    played = s.gm.get(session_url).json()
    assert played["play_status"] == "in_progress"
    assert [p["character_name"] for p in played["participants"]] == ["Aldric"]
    seen_by_player = s.player.get(session_url).json()
    assert [p["character_name"] for p in seen_by_player["participants"]] == [
        "Aldric"
    ]  # CP-8: the player's own, discoverable PC
    assert [e["details"] for e in seen_by_player["events"]] == [None]
    write(
        f"{session_url}/end",
        {
            "expected_row_version": session_version(),
            "end_world_time_id": siege["world_time_id"],
            "summary": "A good start.",
        },
        status=200,
    )
    assert s.gm.get(session_url).json()["play_status"] == "completed"

    # --- Step 12 (15.2E-1): record an event, then correct it without losing history ----
    recorded = write(
        f"/campaigns/{s.cid}/events",
        {
            "world_time_id": opening["world_time_id"],
            "event_type_code": "other",
            "name": "The gate is found locked",
        },
    )
    event_url = f"/campaigns/{s.cid}/events/{recorded['event_id']}"
    assert s.gm.get(f"{event_url}/correction-preview").json()["can_correct"] is True
    corrected = write(
        f"{event_url}/correct",
        {
            "reason": "The gate was only stuck.",
            "replacement": {"event_type_code": "other", "name": "The gate is found stuck"},
        },
        status=200,
    )
    assert corrected["status"] == "corrected" and corrected["replacement_event_id"]
    history = s.gm.get(event_url).json()
    assert history["status"] == "corrected" and history["name"] == "The gate is found locked"
    assert history["correction"]["replacement_event_id"] == corrected["replacement_event_id"]
    assert s.player.get(f"{event_url}/correction-preview").status_code == 403

    # --- Step 13 (15.2E-2a): a quest gets dependencies, an outcome, a reward and notes ----
    quests = f"/campaigns/{s.cid}/authoring/quests"
    quest = write(quests, {"name": "The Lost Amulet", "summary": "Find it."})
    quest_url = f"{quests}/{quest['quest_id']}"

    def quest_write(suffix: str, body: dict) -> dict:
        version = int(s.gm.get(quest_url).json()["row_version"])
        write(f"{quest_url}{suffix}", {"expected_row_version": version, **body}, status=200)
        return dict(s.gm.get(quest_url).json())

    view = quest_write(
        "/stages", {"name": "Search", "description": None, "stage_type": "sequential"}
    )
    for name in ("Find the map", "Reach the ruin"):
        view = quest_write(
            f"/stages/{view['stages'][0]['quest_stage_id']}/objectives",
            {
                "name": name,
                "description": None,
                "objective_type": "other",
                "requirement_level": "required",
                "completion_mode": "automatic",
                "visibility_policy": "visible",
                "quantity_required": None,
                "target_entity_id": None,
            },
        )
    first, second = (o["quest_objective_id"] for o in view["stages"][0]["objectives"])
    view = quest_write(
        "/dependencies",
        {
            "objective_id": second,
            "depends_on_objective_id": first,
            "dependency_type": "prerequisite",
        },
    )
    assert len(view["dependencies"]) == 1
    view = quest_write(
        "/outcomes",
        {
            "code": "saved",
            "name": "The village is saved",
            "description": None,
            "outcome_category": "success",
        },
    )
    outcome_id = view["outcomes"][0]["quest_outcome_id"]
    view = quest_write(
        f"/outcomes/{outcome_id}/rewards",
        {"reward_type": "other", "description": "50 gold", "reward_knowledge_item_id": None},
    )
    assert view["outcomes"][0]["rewards"][0]["description"] == "50 gold"
    view = quest_write(
        "/update", {"name": view["name"], "summary": view["summary"], "gm_notes": "Twist"}
    )
    assert view["gm_notes"] == "Twist"
    assert "gm_notes" not in s.player.get(f"/campaigns/{s.cid}/quests/{quest['quest_id']}").text

    # --- Step 14 (15.2E-2b): publish the quest and run it with explicit GM commands -----
    for action in ("submit-for-review", "approve", "publish"):
        lifecycle = f"/campaigns/{s.cid}/entities/{quest['quest_id']}/lifecycle"
        version = int(s.gm.get(quest_url).json()["row_version"])
        write(f"{lifecycle}/{action}", {"expected_row_version": version}, status=200)
    quest_runtime = f"/campaigns/{s.cid}/quests/{quest['quest_id']}"
    write(f"{quest_runtime}/activate", {"expected_status": None}, status=200)
    write(
        f"/campaigns/{s.cid}/quests/objectives/{first}/status",
        {"new_status": "completed", "expected_status": None},
        status=200,
    )
    scope = s.gm.get(f"{quest_runtime}/progress").json()["scopes"][0]
    assert scope["status"] == "active" and scope["all_required_complete"] is False
    write(f"{quest_runtime}/complete", {"expected_status": "active", "note": "Done."}, status=200)
    assert s.gm.get(f"{quest_runtime}/progress").json()["scopes"][0]["status"] == "completed"
    assert s.player.get(f"{quest_runtime}/progress").status_code == 403

    # --- Step 15 (15.2E-3): a claim is learned, believed differently, and made public ----
    claim = write(
        f"/campaigns/{s.cid}/authoring/knowledge",
        {
            "statement": "The duke is a vampire.",
            "knowledge_type": "secret",
            "truth_status": "true",
            "sensitivity": "secret",
        },
    )
    for action in ("submit-for-review", "approve", "publish"):
        lifecycle = f"/campaigns/{s.cid}/entities/{claim['knowledge_item_id']}/lifecycle"
        version = int(
            s.gm.get(f"/campaigns/{s.cid}/authoring/knowledge/{claim['knowledge_item_id']}").json()[
                "row_version"
            ]
        )
        write(f"{lifecycle}/{action}", {"expected_row_version": version}, status=200)
    knowledge = f"/campaigns/{s.cid}/knowledge/{claim['knowledge_item_id']}"
    learned = write(
        f"{knowledge}/learn",
        {"knower_entity_id": pc_id, "awareness_level": "suspected", "interpretation": "He is ill."},
    )
    audience = s.gm.get(f"{knowledge}/audience").json()
    belief = audience["knowers"][0]
    assert (
        belief["awareness_level"] == "suspected" and belief["last_event_id"] == learned["event_id"]
    )
    write(
        f"/campaigns/{s.cid}/knowledge/knowers/{belief['entity_knowledge_id']}/belief",
        {"expected_last_event_id": learned["event_id"], "interpretation": "He is undead."},
        status=200,
    )
    assert (
        s.gm.get(f"{knowledge}/audience").json()["knowers"][0]["interpretation"] == "He is undead."
    )
    assert s.player.get(f"{knowledge}/audience").status_code == 403

    # --- Step 16 (15.3A-1): a dungeon is authored, published, run and read by a player ----
    authoring = f"/campaigns/{s.cid}/authoring"
    dungeon = write(f"{authoring}/dungeons", {"name": "The Sunken Vault", "danger_level": 6})
    dungeon_url = f"{authoring}/dungeons/{dungeon['dungeon_id']}"

    def dungeon_version() -> int:
        return int(s.gm.get(dungeon_url).json()["row_version"])

    areas = []
    for name in ("Entry Hall", "Vault"):
        created = write(f"{dungeon_url}/areas", {"name": name})
        areas.append(created["dungeon_area_id"])
    write(
        f"{dungeon_url}/connections",
        {
            "expected_row_version": dungeon_version(),
            "from_area_id": areas[0],
            "to_area_id": areas[1],
            "connection_type": "door",
        },
    )
    write(
        f"{dungeon_url}/hazards",
        {
            "expected_row_version": dungeon_version(),
            "dungeon_area_id": areas[0],
            "child_type": "trap",
            "severity": 5,
            "is_hidden": True,
        },
    )
    for entity_id in (dungeon["dungeon_id"], *areas):
        for action in ("submit-for-review", "approve", "publish"):
            current = (
                s.gm.get(dungeon_url)
                if entity_id == dungeon["dungeon_id"]
                else s.gm.get(f"{authoring}/dungeon-areas/{entity_id}")
            ).json()
            write(
                f"/campaigns/{s.cid}/entities/{entity_id}/lifecycle/{action}",
                {"expected_row_version": current["row_version"]},
                status=200,
            )
    hall = s.gm.get(f"{authoring}/dungeon-areas/{areas[0]}").json()
    door = hall["connections"][0]["area_connection_id"]
    write(
        f"/campaigns/{s.cid}/dungeon-areas/{areas[0]}/state",
        {
            "kind": "connection",
            "target_id": door,
            "expected_last_event_id": None,
            "connection_status": "open",
        },
        status=200,
    )
    seen = s.player.get(f"/campaigns/{s.cid}/dungeon-areas/{areas[0]}").json()
    assert seen["connections"][0]["connection_status_code"] == "open"
    assert seen["hazards"] == []  # hidden and undiscovered

    # --- Step 17 (15.3A-2a): two places are related, seen by a player, then archived ----
    places = []
    for name in ("Northmark", "Southmark"):
        place = write(f"{authoring}/locations", {"category": "settlement", "name": name})
        current = s.gm.get(f"{authoring}/locations/{place['location_id']}").json()
        version = int(current["row_version"])
        for action in ("submit-for-review", "approve", "publish"):
            version = int(
                write(
                    f"/campaigns/{s.cid}/entities/{place['location_id']}/lifecycle/{action}",
                    {"expected_row_version": version},
                    status=200,
                )["row_version"]
            )
        places.append(place["location_id"])
    edge = write(
        f"{authoring}/relationships",
        {
            "kind": "general",
            "relationship_type": "adjacency",
            "participants": [
                {"entity_id": places[0], "role": "subject"},
                {"entity_id": places[1], "role": "object"},
            ],
            "description": "They share a border.",
        },
    )
    edge_url = f"{authoring}/relationships/{edge['relationship_id']}"
    write(
        f"{edge_url}/perspectives",
        {
            "expected_row_version": int(s.gm.get(edge_url).json()["row_version"]),
            "holder_entity_id": places[0],
            "affinity": 30,
        },
        status=200,
    )
    visible = s.player.get(f"/campaigns/{s.cid}/world/relationships").json()["items"]
    assert [i["relationship_id"] for i in visible] == [edge["relationship_id"]]
    write(
        f"{edge_url}/archive",
        {"expected_row_version": int(s.gm.get(edge_url).json()["row_version"])},
        status=200,
    )
    assert s.player.get(f"/campaigns/{s.cid}/world/relationships").json()["items"] == []

    # --- Step 18 (15.3A-2b): an organization takes a member with an office and changes status ----
    guild = write(
        f"{authoring}/organizations",
        {"kind": "organization", "organization_type": "guild", "name": "The Guild"},
    )
    guild_id = guild["organization_id"]
    version = int(guild["row_version"])
    for action in ("submit-for-review", "approve", "publish"):
        version = int(
            write(
                f"/campaigns/{s.cid}/entities/{guild_id}/lifecycle/{action}",
                {"expected_row_version": version},
                status=200,
            )["row_version"]
        )
    joined = write(
        f"{authoring}/relationships",
        {
            "kind": "membership",
            "relationship_type": "membership",
            "participants": [
                {"entity_id": pc_id, "role": "member"},
                {"entity_id": guild_id, "role": "organization"},
            ],
            "started_world_time_id": opening["world_time_id"],
            "role": "Quartermaster",
            "is_public": True,
        },
    )
    roster = s.gm.get(f"/campaigns/{s.cid}/organizations/{guild_id}/members").json()
    assert [m["role"] for m in roster["members"]] == ["Quartermaster"]
    write(
        f"/campaigns/{s.cid}/organizations/{guild_id}/status",
        {
            "world_time_id": siege["world_time_id"],
            "new_status_code": "dormant",
            "expected_status": None,
        },
        status=200,
    )
    assert (
        s.gm.get(f"/campaigns/{s.cid}/organizations/{guild_id}/members").json()["status"]
        == "dormant"
    )
    assert joined["kind"] == "membership"

    # --- Step 19 (15.3A-2c): a route joins two places and the character travels along it ----
    road = write(
        f"{authoring}/relationships",
        {
            "kind": "route",
            "relationship_type": "route",
            "participants": [
                {"entity_id": places[0], "role": "origin"},
                {"entity_id": places[1], "role": "destination"},
            ],
            "distance_text": "40 miles",
            "travel_mode": "On foot",
            "is_hidden": True,
        },
    )
    assert (
        s.player.get(f"/campaigns/{s.cid}/relationships/{road['relationship_id']}").status_code
        == 404
    )
    write(
        f"/campaigns/{s.cid}/travel",
        {
            "destination_location_id": places[0],
            "character_ids": [pc_id],
            "world_time_id": opening["world_time_id"],
        },
        status=200,
    )
    journey = write(
        f"/campaigns/{s.cid}/travel",
        {
            "destination_location_id": places[1],
            "character_ids": [pc_id],
            "route_id": road["relationship_id"],
            "world_time_id": siege["world_time_id"],
        },
        status=200,
    )
    assert journey["moved"] == [pc_id] and journey["event_id"]

    # --- Step 20 (15.3A-3): an NPC gets a detail level and a versioned portrayal profile ----
    species = s.gm.get(f"{authoring}/npcs/options").json()["species"][0]["species_id"]
    npc = write(
        f"{authoring}/npcs", {"name": "Mira", "species_id": species, "size_category": "medium"}
    )
    portrayal = f"{authoring}/npcs/{npc['npc_id']}/portrayal"
    first_profile = write(
        portrayal,
        {"expected_version": 0, "voice": "Low and gravelly", "emotional_baseline": "Wary"},
        status=200,
    )
    assert first_profile["current_version"] == 1
    second_profile = write(
        portrayal,
        {"expected_version": 1, "voice": "Low and gravelly", "mannerisms": "Taps the table"},
        status=200,
    )
    assert second_profile["current_version"] == 2
    leveled = write(
        f"{authoring}/npcs/{npc['npc_id']}/detail-level",
        {"expected_row_version": second_profile["row_version"], "detail_level": "major"},
        status=200,
    )
    assert leveled["detail_level"] == "major"
    assert s.player.get(portrayal).status_code == 403

    # --- Step 21 (15.3B-1a): a clean install has generic definitions; homebrew is per world ----
    definitions = f"{authoring}/item-definitions"
    generic = s.gm.get(definitions).json()["items"]
    assert any(item["code"] == "longsword" and not item["is_homebrew"] for item in generic)
    homebrew = write(definitions, {"name": "Moonblade", "category": "weapon", "rarity": "rare"})
    assert homebrew["code"] == "moonblade" and homebrew["canon_status"] == "draft"
    published = write(
        f"{definitions}/{homebrew['item_definition_id']}/update",
        {
            "expected_row_version": homebrew["row_version"],
            "name": "Moonblade",
            "category": "weapon",
            "rarity": "rare",
            "canon_status": "canon",
        },
        status=200,
    )
    assert published["canon_status"] == "canon" and published["changed"] is True
    other_world = s.stranger.get(f"/campaigns/{s.other_cid}/authoring/item-definitions")
    assert "moonblade" not in {item["code"] for item in other_world.json()["items"]}

    # --- Step 22 (15.3B-1b): an item is authored, awarded, used, and its last event voided ----
    s.publish(npc["npc_id"], leveled["row_version"])
    generic_sword = next(item for item in generic if item["code"] == "longsword")
    sword = write(
        f"{authoring}/items",
        {"name": "Mira's Sword", "item_definition_id": generic_sword["item_definition_id"]},
    )
    s.publish(sword["item_instance_id"], sword["row_version"])
    item_url = f"/campaigns/{s.cid}/items/{sword['item_instance_id']}"
    awarded = write(
        f"{item_url}/award",
        {
            "expected_last_event_id": None,
            "holder_entity_id": npc["npc_id"],
            # Adapted: the award assigned the owner implicitly; the assertion below still expects an owner.
            "ownership": "assign_to_holder",
            "expected_ownership_event_id": None,
        },
        status=200,
    )
    assert awarded["holder"]["entity_id"] == npc["npc_id"] and awarded["owner"] is not None
    equipped = write(
        f"{item_url}/equip", {"expected_last_event_id": awarded["last_event_id"]}, status=200
    )
    damaged = write(
        f"{item_url}/damage",
        {"expected_last_event_id": equipped["last_event_id"], "amount": 25},
        status=200,
    )
    assert damaged["is_equipped"] is True and damaged["condition_percentage"] == 75
    stale = s.gm.post_raw(
        f"{item_url}/destroy",
        {"expected_last_event_id": awarded["last_event_id"]},
        key=s.gm.fresh_key(),
    )
    assert stale.status_code == 409
    voided = write(
        f"/campaigns/{s.cid}/events/{damaged['event_id']}/void",
        {"reason": "The blow never landed"},
        status=200,
    )
    assert voided["correcting_event_id"]
    restored = s.gm.get(f"{authoring}/items/{sword['item_instance_id']}").json()
    assert (
        restored["condition_percentage"] is None
        and restored["last_event_id"] == equipped["event_id"]
    )
    assert s.player.get(f"{authoring}/items/{sword['item_instance_id']}").status_code == 403

    # --- Step 23 (15.3B-2a): an encounter is prepared in the session ----------------------
    encounters = f"/campaigns/{s.cid}/encounters"
    prepared = write(
        f"{encounters}/prepare", {"session_id": session["session_id"], "summary": "Ambush"}
    )
    assert prepared["status"] == "pending" and prepared["participants"] == []
    with_mira = write(
        f"{encounters}/{prepared['encounter_id']}/participants",
        {"participant_entity_id": npc["npc_id"], "side": "enemy", "initiative": 12},
    )
    assert [(p["name"], p["side"]) for p in with_mira["participants"]] == [("Mira", "enemy")]
    listed = s.gm.get(f"{authoring}/encounters", session_id=session["session_id"])
    assert [e["participant_count"] for e in listed.json()["items"]] == [1]
    assert s.player.get(f"{authoring}/encounters/{prepared['encounter_id']}").status_code == 403

    # --- Step 24 (15.3B-2b): the prepared encounter starts, a turn is taken, and it ends ----
    started = write(f"{encounters}/{prepared['encounter_id']}/start", {}, status=200)
    assert started["status"] == "active" and started["current_round"] == 1
    taken = write(
        f"{encounters}/{prepared['encounter_id']}/turns",
        {"actor_entity_id": npc["npc_id"], "action_kind": "dodge"},
    )
    assert taken["event_id"] is None
    ended = write(
        f"{encounters}/{prepared['encounter_id']}/end",
        {"outcomes": [{"participant_entity_id": npc["npc_id"], "outcome": "escaped"}]},
        status=200,
    )
    record = s.gm.get(f"{authoring}/encounters/{prepared['encounter_id']}").json()
    assert record["status"] == "completed" and record["resulting_event_id"] == ended["event_id"]
    assert [p["outcome"] for p in record["participants"]] == ["escaped"]
    assert len(record["rounds"][0]["turns"]) == 1

    # --- Step 25 (15.3C-1): a source is attached to the NPC and its provenance is read ----
    source = write(
        f"/campaigns/{s.cid}/sources",
        {"source_type": "session_notes", "title": "Session 3 notes", "reference": "The inn scene"},
    )
    linked = write(
        f"/campaigns/{s.cid}/entities/{npc['npc_id']}/sources/attach",
        {"source_id": source["source_id"]},
        status=200,
    )
    assert [link["title"] for link in linked["links"]] == ["Session 3 notes"]
    assert linked["origin"]["source_type"] == "gm_entry"
    assert "Published as canon" in [t["label"] for t in linked["transitions"]]
    assert (
        s.player.get(f"/campaigns/{s.cid}/entities/{npc['npc_id']}/provenance").status_code == 403
    )

    # --- Step 26 (15.3C-2): the review queue and an entity's revision history ----------------
    write(f"{authoring}/locations", {"category": "settlement", "name": "Waiting for review"})
    queue = s.gm.get(f"/campaigns/{s.cid}/review-queue", status="draft").json()
    assert queue["counts"]["draft"] >= 1 and queue["items"]
    history = s.gm.get(f"/campaigns/{s.cid}/entities/{npc['npc_id']}/revisions").json()
    versions = [r["row_version"] for r in history["revisions"]]
    assert (
        versions == sorted(versions, reverse=True) and history["revisions"][-1]["kind"] == "created"
    )
    compare = s.gm.get(
        f"/campaigns/{s.cid}/entities/{npc['npc_id']}/revisions/compare",
        **{"from": versions[-1], "to": versions[0]},
    )
    assert compare.status_code == 200 and compare.json()["to_version"] == versions[0]
    assert s.player.get(f"/campaigns/{s.cid}/review-queue").status_code == 403

    # --- Guard (15.2A-4): nothing the scenario wrote left prose in audit or replay storage ----
    import re as _re

    from sqlalchemy import text as _text

    from dnd_ai.domain.data_classification import AUDIT_STRUCTURAL_FIELDS as _STRUCTURAL

    # Ownership: the receipts this flow stored are exactly the scenario actors' receipts. Every stored receipt of a key
    # the scenario issued belongs to one of its actors, so scoping by actor drops none of the flow's receipts.
    scenario_users = [s.gm.user_id, s.player.user_id, s.stranger.user_id]
    owners = s.connection.execute(
        _text(
            "SELECT DISTINCT actor_user_id FROM security.idempotent_requests "
            "WHERE idempotency_key = ANY(:keys)"
        ),
        {"keys": issued},
    ).scalars()
    assert set(owners) <= set(scenario_users)
    checked = assert_scenario_receipts_hold_no_prose(
        s.connection, actor_user_ids=scenario_users, expected_keys=written
    )
    assert checked >= len(written) > 0

    def _prose(value: object) -> bool:
        if isinstance(value, str):
            # Ids, timestamps and short codes have no whitespace; a sentence does.
            return _re.search(r"\s", value) is not None
        if isinstance(value, dict):
            return any(_prose(v) for v in value.values())
        if isinstance(value, list):
            return any(_prose(v) for v in value)
        return False

    for command, changed in s.connection.execute(
        _text(
            "SELECT command_name, changed_fields FROM audit.change_log WHERE changed_fields IS NOT NULL"
        )
    ):
        # Structural fields (names, ids, codes) may hold any short value; the rest must not
        # carry a sentence.
        content = {k: v for k, v in changed.items() if k not in _STRUCTURAL}
        assert not _prose(content), (command, content)
