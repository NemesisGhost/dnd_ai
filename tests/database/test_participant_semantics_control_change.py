"""P15-C14-S03-T01: participant eligibility by lifecycle, the GM's chosen role, and recorded semantics across a control
change (plan §3.4 and §6.5; OD-C14-2, owner-approved 2026-12-03, plan §4.5).

- **S1:** any published, active character of the session's world takes part, whatever its kind (a bare `character`
  included); a draft, an archived or another world's character is refused as before.
- **S2:** the GM's chosen role is recorded as chosen: a player character as `npc`, an NPC as `player_character`, either
  as `guest`. The catalog lists all three roles for each of `npc`, `player_character` and `character`, the kind's own
  role first (a bare `character`: `npc` first).
- **S3:** assigning and revoking control (the C11 routes) creates no entity or character row, keeps the character's id
  and kind, and rewrites no participant row (session, encounter, event, quest, party); the session roster, encounter
  view and event view report the same roles. A later session records its own chosen role; the first keeps `npc`.
- **S4:** the catalog is published only to `canon.edit` holders (unchanged).
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.content_support import ContentSetup
from tests.database.test_api_campaign_clock import Times
from tests.database.test_api_encounter_preparation import add as add_to_encounter
from tests.database.test_api_encounter_preparation import prepare
from tests.database.test_api_encounter_preparation import view as encounter_view
from tests.database.test_api_routes_travel import clock_at
from tests.database.test_api_session_play import (
    detail,
    new_session,
    post,
    published_npc,
    published_pc,
)
from tests.factories import (
    make_campaign_party,
    make_character,
    make_party,
    make_party_membership,
    make_quest,
    make_quest_participant,
)

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> ContentSetup:
    return ContentSetup(harness, db_connection)


def join(s: ContentSetup, sid: str, character: str, role: str) -> Any:
    return post(s, sid, "/participants", {"character_id": character, "participation_role": role})


def roster(s: ContentSetup, sid: str) -> list[tuple[str, str, str]]:
    return [
        (p["character_id"], p["character_kind"], p["participation_role"])
        for p in detail(s, sid)["participants"]
    ]


# --- S1, S2, S4 ------------------------------------------------------------------------------------------------------


def test_s1_s2_s4_any_published_character_takes_the_gm_chosen_role_and_the_catalog_offers_all_three(
    s: ContentSetup,
) -> None:
    sid = new_session(s)["session_id"]
    pc_as_npc, npc_as_pc = published_pc(s, "Aldric"), published_npc(s, "Mira")
    pc_as_guest, npc_as_guest = published_pc(s, "Bryn"), published_npc(s, "Corin")
    bare = str(make_character(s.connection, s.world_id, name="Bare"))  # canon and active

    chosen = [
        (pc_as_npc, "player_character", "npc"),
        (npc_as_pc, "npc", "player_character"),
        (pc_as_guest, "player_character", "guest"),
        (npc_as_guest, "npc", "guest"),
        (bare, "character", "npc"),
    ]
    for character, _, role in chosen:
        added = join(s, sid, character, role)
        assert added.status_code == 201, added.text
    # The recorded role is the chosen one; the kind is the character's own.
    assert sorted(roster(s, sid)) == sorted(chosen)
    audited = [
        row.changed_fields["participation_role"] for row in s.audit("add_session_participant")
    ]
    assert audited == [role for _, _, role in chosen]

    # S2 catalog: every role for every character kind, the kind's own role first.
    assert detail(s, sid)["participant_role_options"] == {
        "player_character": ["player_character", "npc", "guest"],
        "npc": ["npc", "player_character", "guest"],
        "character": ["npc", "player_character", "guest"],
    }
    # S4: no catalog for a member without canon.edit.
    assert detail(s, sid, "player")["participant_role_options"] is None

    # S1 refusals, unchanged: a draft, an archived and another world's character; nothing is written.
    before = detail(s, sid)
    species = s.gm.get(s.url("player-characters/options")).json()["species"][0]["species_id"]
    draft = s.gm.post(
        s.url("player-characters"),
        {"name": "Draft", "species_id": species, "size_category": "medium"},
        key=s.gm.fresh_key(),
    ).json()["player_character_id"]
    archived = published_npc(s, "Gone")
    archived_version = s.connection.execute(
        text("SELECT row_version FROM core.entities WHERE entity_id = :e"), {"e": archived}
    ).scalar_one()
    s.transition(archived, "archive", int(archived_version))
    elsewhere = str(make_character(s.connection, s.other_world_id, name="Elsewhere"))
    for character in (draft, archived, elsewhere):
        for role in ("player_character", "npc", "guest"):
            refused = join(s, sid, character, role)
            assert refused.status_code == 400, refused.text
            assert refused.json()["error"]["code"] == "session_participant_invalid"
    after = detail(s, sid)
    assert after["participants"] == before["participants"]
    assert after["row_version"] == before["row_version"]


# --- S3 --------------------------------------------------------------------------------------------------------------


def _snapshot(s: ContentSetup, character: str) -> dict[str, Any]:
    """Every participant row of the character (all columns), and its identity rows."""

    def rows(sql: str) -> list[tuple[Any, ...]]:
        return [tuple(r) for r in s.connection.execute(text(sql), {"c": character}).all()]

    return {
        "session": rows(
            "SELECT * FROM campaign.session_participants WHERE character_id = :c "
            "ORDER BY session_participant_id"
        ),
        "encounter": rows(
            "SELECT * FROM narrative.encounter_participants WHERE participant_entity_id = :c "
            "ORDER BY encounter_participant_id"
        ),
        "event": rows(
            "SELECT * FROM narrative.event_participants WHERE participant_entity_id = :c "
            "ORDER BY event_id"
        ),
        "quest": rows(
            "SELECT * FROM narrative.quest_participants WHERE participant_entity_id = :c "
            "ORDER BY quest_participant_id"
        ),
        "party": rows(
            "SELECT * FROM campaign.party_memberships WHERE member_entity_id = :c "
            "ORDER BY party_membership_id"
        ),
        "identity": rows(
            "SELECT e.entity_id, t.code FROM core.entities e "
            "JOIN core.entity_types t ON t.entity_type_id = e.entity_type_id WHERE e.entity_id = :c"
        ),
        "entities": s.count("core.entities"),
        "characters": s.count("character.characters"),
    }


def test_s3_a_control_change_recreates_no_actor_and_rewrites_no_recorded_role(
    s: ContentSetup,
) -> None:
    times = Times(s)
    clock = clock_at(s, 5, times)
    k = published_npc(s, "Keeper")
    first = new_session(s)["session_id"]
    assert join(s, first, k, "npc").status_code == 201

    encounter = prepare(s, first)
    assert encounter.status_code == 201, encounter.text
    encounter_id = encounter.json()["encounter_id"]
    assert add_to_encounter(s, encounter_id, k, side="enemy").status_code == 201

    assert post(s, first, "/start", {}).status_code == 200
    logged = post(
        s,
        first,
        "/log",
        {"entry": "The keeper bars the way.", "character_ids": [k]},
        versioned=False,
    )
    assert logged.status_code == 201, logged.text
    event_id = logged.json()["event_id"]

    quest = make_quest(s.connection, uuid.UUID(str(s.world_id)))
    make_quest_participant(s.connection, quest, uuid.UUID(k), participant_role="involved")
    party = make_party(s.connection, uuid.UUID(str(s.world_id)))
    make_campaign_party(s.connection, uuid.UUID(str(s.cid)), party)
    timeline = s.connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    make_party_membership(s.connection, timeline, party, uuid.UUID(k), uuid.UUID(clock))

    def readers() -> tuple[Any, ...]:
        event = s.gm.get(f"/campaigns/{s.cid}/events/{event_id}")
        assert event.status_code == 200, event.text
        return (
            roster(s, first),
            [
                (p["participant_entity_id"], p["side"])
                for p in encounter_view(s, encounter_id)["participants"]
            ],
            [(p["entity_id"], p["role"]) for p in event.json()["participants"]],
        )

    expected_readers = (
        [(k, "npc", "npc")],
        [(k, "enemy")],
        [(k, "actor")],
    )
    snapshot = _snapshot(s, k)
    assert all(snapshot[part] for part in ("session", "encounter", "event", "quest", "party"))
    assert snapshot["identity"] == [(uuid.UUID(k), "npc")]
    assert readers() == expected_readers

    # Control is assigned to the player through the C11 route, then revoked.
    membership = s.connection.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": s.cid, "u": s.player.user_id},
    ).scalar_one()
    assigned = s.gm.post_raw(
        f"/campaigns/{s.cid}/characters/{k}/control-assignments",
        {
            "campaign_membership_id": str(membership),
            "role": "primary_controller",
            "assignment_period_kind": "ongoing",
        },
        key=s.gm.fresh_key(),
    )
    assert assigned.status_code == 201, assigned.text
    controller = s.gm.get(f"/campaigns/{s.cid}/characters/{k}/control-assignments").json()[
        "controller"
    ]
    assert controller is not None and controller["campaign_membership_id"] == str(membership)
    assert _snapshot(s, k) == snapshot
    assert readers() == expected_readers

    revoked = s.gm.post_raw(
        f"/campaigns/{s.cid}/control-assignments/{assigned.json()['control_assignment_id']}/revoke",
        {"reason": "back to the GM"},
        key=s.gm.fresh_key(),
    )
    assert revoked.status_code == 200 and revoked.json()["revoked"] is True, revoked.text
    assert _snapshot(s, k) == snapshot
    assert readers() == expected_readers

    # A later session records its own choice; the first session still records `npc`.
    assert post(s, first, "/end", {"end_world_time_id": times.at(9)}).status_code == 200
    second = new_session(s)["session_id"]
    assert join(s, second, k, "player_character").status_code == 201
    assert roster(s, second) == [(k, "npc", "player_character")]
    assert roster(s, first) == [(k, "npc", "npc")]
    (first_row,) = snapshot["session"]
    assert first_row in _snapshot(s, k)["session"]
