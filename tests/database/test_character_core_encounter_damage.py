"""Encounter damage writes the encounter campaign's row and its token (P15-C17-S01-T02, acceptance case S4).

Plan: docs/delivery/p15-c17-character-core-cutover-plan.md §3.5, §4.3 R4-R5 and §6.2; rules foundations X13.

- Damage in A's encounter writes A's `campaign_character_state` row and sets its `last_event_id` to the damage event
  (the X13 repair); B's row and the legacy timeline row are byte-identical.
- A target uninitialized in A is an untracked target: the turn is recorded with `null` hit points and no event, and
  its row in B is untouched.
- Unscoped damage (`campaign_id=None`) is refused with `encounter_campaign_required` and writes nothing, not even the
  turn; an unscoped turn without damage still works.
- A scoped Foundry combat sync with damage writes A's row only, and its replay returns the original receipt without a
  second write.
"""

import uuid
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from dnd_ai.commands.encounters import EncounterCampaignRequiredError, _resolve_combat_turn_impl
from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.content_support import ContentSetup
from tests.database.test_api_encounter_operations import make, start, turn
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
from tests.database.test_api_routes_travel import clock_at
from tests.factories import make_campaign, make_campaign_character_state, make_character_state

pytestmark = pytest.mark.database

_CAMPAIGN = "campaign.campaign_character_state"


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> ContentSetup:
    setup = ContentSetup(harness, db_connection)
    clock_at(setup, 5)
    return setup


def _campaign_b(s: ContentSetup) -> str:
    timeline = _timeline(s)
    _ruleset, version = dnd5e_ids(s.connection)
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
    return str(created.json()["campaign_id"])


def _timeline(s: ContentSetup) -> uuid.UUID:
    value = s.connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


def _initialize(s: ContentSetup, cid: str, character: str, maximum: int) -> None:
    response = s.gm.post_raw(
        f"/campaigns/{cid}/authoring/characters/{character}/state/initialize",
        {"maximum_hit_points": maximum},
        key=s.gm.fresh_key(),
    )
    assert response.status_code == 201, response.text


def _row(c: Connection, cid: str, character: str) -> tuple | None:
    found = c.execute(
        text(f"SELECT * FROM {_CAMPAIGN} WHERE campaign_id = :c AND character_id = :k"),
        {"c": cid, "k": character},
    ).one_or_none()
    return None if found is None else tuple(found)


def _token(c: Connection, cid: str, character: str) -> tuple[int, str | None]:
    hp, token = c.execute(
        text(
            f"SELECT current_hit_points, last_event_id FROM {_CAMPAIGN} "
            "WHERE campaign_id = :c AND character_id = :k"
        ),
        {"c": cid, "k": character},
    ).one()
    return int(hp), None if token is None else str(token)


def _counts(c: Connection, encounter: str) -> tuple[int, int, int]:
    return tuple(  # type: ignore[return-value]
        c.execute(
            text("""
                SELECT
                  (SELECT count(*) FROM narrative.encounter_rounds WHERE encounter_id = :e),
                  (SELECT count(*) FROM narrative.encounter_turns t
                     JOIN narrative.encounter_rounds r ON r.encounter_round_id = t.encounter_round_id
                     WHERE r.encounter_id = :e),
                  (SELECT count(*) FROM narrative.event_causes WHERE cause_encounter_id = :e)
            """),
            {"e": encounter},
        ).one()
    )


def test_s4_damage_writes_the_encounter_campaigns_row_and_sets_its_token(s: ContentSetup) -> None:
    c = s.connection
    b = _campaign_b(s)
    attacker, victim, untracked = (
        published_npc(s, "Attacker"),
        published_npc(s, "Victim"),
        published_npc(s, "Untracked"),
    )
    make_character_state(
        c, _timeline(s), uuid.UUID(victim), current_hit_points=4, maximum_hit_points=40
    )
    legacy = tuple(
        c.execute(
            text("SELECT * FROM campaign.character_state WHERE character_id = :k"), {"k": victim}
        ).one()
    )
    _initialize(s, s.cid, victim, 20)
    _initialize(s, b, victim, 30)
    _initialize(s, b, untracked, 25)
    b_victim, b_untracked = _row(c, b, victim), _row(c, b, untracked)

    encounter = make(s, attacker, victim, untracked)
    assert start(s, encounter).status_code == 200
    hit = turn(s, encounter, attacker, target_entity_id=victim, damage_amount=7, hit=True)
    assert hit.status_code == 201, hit.text
    body = hit.json()
    assert (body["previous_hit_points"], body["new_hit_points"]) == (20, 13)
    assert body["event_id"] is not None
    # X13: the damage event is A's row's token.
    assert _token(c, s.cid, victim) == (13, body["event_id"])
    assert c.execute(
        text("SELECT campaign_id FROM narrative.events WHERE event_id = :e"),
        {"e": body["event_id"]},
    ).scalar_one() == uuid.UUID(s.cid)

    # An uninitialized target in A: the turn only, no event, null HP; its row in B is untouched.
    miss_rows = _counts(c, encounter)
    untracked_hit = turn(
        s, encounter, victim, target_entity_id=untracked, damage_amount=5, hit=True
    )
    assert untracked_hit.status_code == 201, untracked_hit.text
    shown = untracked_hit.json()
    assert (shown["previous_hit_points"], shown["new_hit_points"], shown["event_id"]) == (
        None,
        None,
        None,
    )
    after = _counts(c, encounter)
    assert after[1] == miss_rows[1] + 1 and after[2] == miss_rows[2]
    assert _row(c, s.cid, untracked) is None

    assert _row(c, b, victim) == b_victim and _row(c, b, untracked) == b_untracked
    assert (
        tuple(
            c.execute(
                text("SELECT * FROM campaign.character_state WHERE character_id = :k"),
                {"k": victim},
            ).one()
        )
        == legacy
    )


def test_s4_unscoped_damage_is_refused_before_any_write(s: ContentSetup) -> None:
    c = s.connection
    attacker, victim = published_npc(s, "Attacker"), published_npc(s, "Victim")
    _initialize(s, s.cid, victim, 20)
    encounter = make(s, attacker, victim)
    assert start(s, encounter).status_code == 200
    now = c.execute(
        text("SELECT world_time_id FROM narrative.encounters WHERE encounter_id = :e"),
        {"e": encounter},
    ).scalar_one()
    before, row = _counts(c, encounter), _row(c, s.cid, victim)
    interactions = c.execute(text("SELECT count(*) FROM interaction.interactions")).scalar_one()

    def unscoped(**damage: object):  # type: ignore[no-untyped-def]
        return _resolve_combat_turn_impl(
            c,
            encounter_id=uuid.UUID(encounter),
            round_number=None,
            turn_order=None,
            actor_entity_id=uuid.UUID(attacker),
            world_time_id=now,
            campaign_id=None,
            **damage,  # type: ignore[arg-type]
        )

    with pytest.raises(EncounterCampaignRequiredError) as refused:
        unscoped(target_entity_id=uuid.UUID(victim), damage_amount=6, hit=True)
    assert refused.value.safe_error_code == "encounter_campaign_required"
    assert refused.value.safe_status_code == 409
    assert _counts(c, encounter) == before  # not even the turn or the round
    assert _row(c, s.cid, victim) == row
    assert (
        c.execute(text("SELECT count(*) FROM interaction.interactions")).scalar_one()
        == interactions
    )
    # A turn without damage still works unscoped.
    plain = unscoped(target_entity_id=uuid.UUID(victim), damage_amount=None, hit=None)
    assert plain.event_id is None and plain.previous_hit_points is None
    assert _counts(c, encounter)[1] == before[1] + 1


def test_s4_a_scoped_foundry_sync_writes_its_campaigns_row_only_and_replays_without_a_second_write(
    integration: Fixture,  # noqa: F811
    integration_clients: Callable[[uuid.UUID], TestClient],  # noqa: F811
    postgres_engine: Engine,
) -> None:
    f = integration
    with postgres_engine.begin() as setup:
        b = make_campaign(setup, f.timeline_id, "Sync B", lifecycle_status_code="pending")
        make_campaign_character_state(
            setup, b, f.defender_id, current_hit_points=11, maximum_hit_points=11
        )

    def rows() -> dict:
        with postgres_engine.connect() as verify:
            return {
                r.campaign_id: (r.current_hit_points, r.last_event_id)
                for r in verify.execute(
                    text(f"SELECT * FROM {_CAMPAIGN} WHERE character_id = :k"),
                    {"k": f.defender_id},
                )
            }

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
        applied = rows()
        replay = client.post(_combat_sync_url(f.campaign_id), json=body)
    assert first.json()["new_hit_points"] == 13
    event = uuid.UUID(first.json()["event_id"])
    assert applied == {f.campaign_id: (13, event), b: (11, None)}
    assert replay.status_code == 201 and replay.json()["replayed"] is True
    assert {k: v for k, v in replay.json().items() if k != "replayed"} == {
        k: v for k, v in first.json().items() if k != "replayed"
    }
    assert rows() == applied
