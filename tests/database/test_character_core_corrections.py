"""Owner-approved campaign-token correction rule (P15-C17-S02-T01, OD-C17-1 option (a))."""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.content_support import ContentSetup
from tests.database.test_api_knowledge_runtime import published_npc
from tests.database.test_api_routes_travel import clock_at
from tests.factories import make_event, make_event_effect

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> ContentSetup:
    return ContentSetup(harness, db_connection)


def _character(
    s: ContentSetup, name: str = "Token subject", *, maximum: int = 20
) -> tuple[str, str]:
    now = clock_at(s, 5)
    character = published_npc(s, name)
    response = s.gm.post_raw(
        s.url(f"characters/{character}/state/initialize"),
        {"maximum_hit_points": maximum},
        key=s.gm.fresh_key(),
    )
    assert response.status_code == 201, response.text
    return character, now


def _hp(s: ContentSetup, character: str, now: str, delta: int) -> str:
    response = s.gm.post_raw(
        f"/campaigns/{s.cid}/characters/{character}/hit-points",
        {"world_time_id": now, "delta": delta},
        key=s.gm.fresh_key(),
    )
    assert response.status_code == 200, response.text
    return str(response.json()["event_id"])


def _build(s: ContentSetup, character: str, label: str) -> str:
    response = s.gm.post_raw(
        s.url(f"characters/{character}/builds"), {"label": label}, key=s.gm.fresh_key()
    )
    assert response.status_code == 201, response.text
    return str(response.json()["character_build_id"])


def _activate(s: ContentSetup, character: str, build: str, expected: str | None) -> str | None:
    response = s.gm.post_raw(
        s.url(f"characters/{character}/builds/{build}/activate"),
        {"expected_active_build_id": expected},
        key=s.gm.fresh_key(),
    )
    assert response.status_code == 200, response.text
    value = response.json().get("event_id")
    return None if value is None else str(value)


def _preview(s: ContentSetup, event: str) -> dict[str, Any]:
    response = s.gm.get(f"/campaigns/{s.cid}/events/{event}/correction-preview")
    assert response.status_code == 200, response.text
    return dict(response.json())


def _correct(s: ContentSetup, event: str, *, void: bool = True):  # type: ignore[no-untyped-def]
    suffix = "void" if void else "correct"
    body: dict[str, object] = {"reason": "Recorded incorrectly"}
    if not void:
        body["replacement"] = {"event_type_code": "other", "name": "Corrected record"}
    return s.gm.post_raw(f"/campaigns/{s.cid}/events/{event}/{suffix}", body, key=s.gm.fresh_key())


def _core(s: ContentSetup, character: str) -> tuple[int, str | None, str | None]:
    row = s.connection.execute(
        text("""
            SELECT current_hit_points, last_event_id, character_build_id
            FROM campaign.campaign_character_state WHERE campaign_id=:c AND character_id=:k
        """),
        {"c": s.cid, "k": character},
    ).one()
    return (
        int(row.current_hit_points),
        None if row.last_event_id is None else str(row.last_event_id),
        None if row.character_build_id is None else str(row.character_build_id),
    )


def _durable_counts(s: ContentSetup) -> tuple[int, int, int, int, int]:
    row = s.connection.execute(
        text("""
        SELECT (SELECT count(*) FROM narrative.event_corrections),
               (SELECT count(*) FROM narrative.events),
               (SELECT count(*) FROM narrative.event_effects),
               (SELECT count(*) FROM campaign.event_effect_attributions),
               (SELECT count(*) FROM audit.change_log
                 WHERE command_name IN ('void_event', 'correct_event'))
    """)
    ).one()
    return tuple(int(value) for value in row)


def test_c1_hp_correction_requires_and_advances_the_campaign_event_token(s: ContentSetup) -> None:
    character, now = _character(s)
    event = _hp(s, character, now, -5)
    assert _core(s, character)[:2] == (15, event)

    corrected = _correct(s, event)
    assert corrected.status_code == 200, corrected.text
    correcting_event = str(corrected.json()["correcting_event_id"])
    assert _core(s, character)[:2] == (20, correcting_event)
    attribution = s.connection.execute(
        text("""
        SELECT count(*) FROM narrative.event_effects ee
        JOIN campaign.event_effect_attributions a USING (event_effect_id)
        WHERE ee.event_id=:e AND a.campaign_id=:c
    """),
        {"e": correcting_event, "c": s.cid},
    ).scalar_one()
    assert attribution == 1


def test_c2_build_activation_correction_restores_only_the_campaign_build(s: ContentSetup) -> None:
    character, _now = _character(s, "Build token subject")
    first, second = _build(s, character, "First"), _build(s, character, "Second")
    assert _activate(s, character, first, None) is None  # administrative baseline
    event = _activate(s, character, second, first)
    assert event is not None and _core(s, character)[2] == second

    corrected = _correct(s, event)
    assert corrected.status_code == 200, corrected.text
    assert _core(s, character)[2] == first
    assert _core(s, character)[1] == corrected.json()["correcting_event_id"]


def test_c3_later_hp_write_makes_prior_build_activation_nonreversible(s: ContentSetup) -> None:
    character, now = _character(s, "Cross component token subject")
    first, second = _build(s, character, "Before"), _build(s, character, "After")
    assert _activate(s, character, first, None) is None
    activation = _activate(s, character, second, first)
    assert activation is not None
    later_hp = _hp(s, character, now, -1)
    assert _core(s, character)[2] == second and _core(s, character)[1] == later_hp

    before, counts = _core(s, character), _durable_counts(s)
    preview = _preview(s, activation)
    assert preview["can_correct"] is False
    assert preview["effects"][0]["reason"] == "state_changed"
    for refusal in (_correct(s, activation), _correct(s, activation, void=False)):
        assert refusal.status_code == 409
        assert refusal.json()["error"]["code"] == "correction_not_reversible"
        assert _core(s, character) == before
        assert _durable_counts(s) == counts


def test_c3_aba_sequence_is_not_reversible(s: ContentSetup) -> None:
    character, now = _character(s, "ABA token subject")
    first = _hp(s, character, now, -5)  # 20 -> 15
    _hp(s, character, now, 5)  # 15 -> 20
    third = _hp(s, character, now, -5)  # 20 -> 15, matching the first event's new value
    assert _core(s, character)[:2] == (15, third)
    before, counts = _core(s, character), _durable_counts(s)
    assert _preview(s, first)["effects"][0]["reason"] == "state_changed"
    refusal = _correct(s, first)
    assert refusal.status_code == 409
    assert refusal.json()["error"]["code"] == "correction_not_reversible"
    assert _core(s, character) == before and _durable_counts(s) == counts


def test_c4_pre_switch_event_cannot_match_reinitialized_campaign_value(s: ContentSetup) -> None:
    now = clock_at(s, 5)
    character = published_npc(s, "Pre-switch event subject")
    timeline = s.connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id=:c"), {"c": s.cid}
    ).scalar_one()
    event = make_event(
        s.connection,
        s.world_id,
        timeline,
        uuid.UUID(now),
        campaign_id=uuid.UUID(s.cid),
    )
    make_event_effect(
        s.connection,
        event,
        target_entity_id=uuid.UUID(character),
        target_component="current_hit_points",
        previous_value=20,
        new_value=15,
        attribute_to_campaign_id=uuid.UUID(s.cid),
    )
    initialized = s.gm.post_raw(
        s.url(f"characters/{character}/state/initialize"),
        {"maximum_hit_points": 15},
        key=s.gm.fresh_key(),
    )
    assert initialized.status_code == 201, initialized.text
    assert _core(s, character) == (15, None, None)

    before, counts = _core(s, character), _durable_counts(s)
    preview = _preview(s, str(event))
    assert preview["can_correct"] is False
    assert preview["effects"][0]["reason"] == "state_changed"
    for refusal in (_correct(s, str(event)), _correct(s, str(event), void=False)):
        assert refusal.status_code == 409
        assert refusal.json()["error"]["code"] == "correction_not_reversible"
        assert _core(s, character) == before
        assert _durable_counts(s) == counts
