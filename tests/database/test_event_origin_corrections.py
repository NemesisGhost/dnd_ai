# ruff: noqa: F811 - the shared fixture `x` is imported by name, and the helpers take it as `x` too.
"""Corrections authorize origin visibility before any diagnostic (P15-C16-S02-T03; plan §3.6, §6.5, Amendment K).

Preview, void and correct first require the event to be *fully* visible to the route campaign: every effect visible
to it, so every protected (mechanical or knowledge) effect attributed to it. Otherwise the answer is the same 404 a
missing event gets, with no status, type, effect or reversibility, ahead of every 409, and nothing is written.
Campaigns A and B share one timeline (the fixture of `test_event_origin_visibility`).

- X1 B's preview, void and correct of A's mechanical-only and mixed events are the missing-event 404 and write
  nothing; an already-voided event of A is still the 404 to B, never the 409.
- X2 an event with a withheld (unattributed) effect is the 404 to every caller, A's GM included; nothing is reversed.
- X3 A corrects its mixed award atomically: narrative and mechanical reversals in one correcting event, the
  compensating mechanical effects attributed to A, the original attributions unchanged.
- X4 one irreversible part still means nothing is reversed (unchanged rule, A's own event).
- X5 an already-corrected event of A answers A with the 409 and B with the 404.
- X7 (Amendment K) B's preview, void and correct of A's knowledge-only and narrative-plus-knowledge events are the 404;
  A voids its knowledge reveal, the shared knowledge rows are reversed and the compensating knowledge effects are
  attributed to A.
- Controls: a narrative-only event of another campaign stays correctable (it is fully visible, unchanged); replay of
  a void returns the stored receipt and writes one correction.
"""

import uuid

import pytest
from sqlalchemy import text

from tests.authoring_support import Actor
from tests.database.test_api_event_corrections import character_with_hp
from tests.database.test_api_item_runtime import award, item, op
from tests.database.test_api_knowledge_runtime import learn, published_claim
from tests.database.test_event_origin_visibility import (  # noqa: F401 - fixtures
    Two,
    harness,
    published_pc,
    x,
)

pytestmark = pytest.mark.database

REPLACEMENT = {"event_type_code": "other", "name": "What really happened"}


def preview(x: Two, actor: Actor, campaign: str, event: str):  # type: ignore[no-untyped-def]
    return actor.get(f"/campaigns/{campaign}/events/{event}/correction-preview")


def void(x: Two, actor: Actor, campaign: str, event: str, key: str | None = None):  # type: ignore[no-untyped-def]
    return actor.post_raw(
        f"/campaigns/{campaign}/events/{event}/void",
        {"reason": "Recorded by mistake"},
        key=key or actor.fresh_key(),
    )


def correct(x: Two, actor: Actor, campaign: str, event: str):  # type: ignore[no-untyped-def]
    return actor.post_raw(
        f"/campaigns/{campaign}/events/{event}/correct",
        {"reason": "Wrong detail", "replacement": REPLACEMENT},
        key=actor.fresh_key(),
    )


def snapshot(x: Two, event: str) -> tuple[object, ...]:
    """Everything a refused correction must leave untouched."""
    one = x.c.execute(
        text("""
            SELECT es.code,
                   (SELECT count(*) FROM narrative.event_corrections),
                   (SELECT count(*) FROM narrative.events),
                   (SELECT count(*) FROM narrative.event_effects),
                   (SELECT count(*) FROM campaign.event_effect_attributions),
                   (SELECT count(*) FROM audit.change_log)
            FROM narrative.events e JOIN narrative.event_statuses es ON es.event_status_id = e.event_status_id
            WHERE e.event_id = :e
        """),
        {"e": event},
    ).one()
    return tuple(one)


def missing_answer(x: Two, actor: Actor, campaign: str) -> list[tuple[int, object]]:
    """What the three routes answer for an id that does not exist: the reference refusal."""
    ghost = str(uuid.uuid4())
    return [
        (r.status_code, r.json())
        for r in (
            preview(x, actor, campaign, ghost),
            void(x, actor, campaign, ghost),
            correct(x, actor, campaign, ghost),
        )
    ]


def answers(x: Two, actor: Actor, campaign: str, event: str) -> list[tuple[int, object]]:
    return [
        (r.status_code, r.json())
        for r in (
            preview(x, actor, campaign, event),
            void(x, actor, campaign, event),
            correct(x, actor, campaign, event),
        )
    ]


def _without_correlation(items: list[tuple[int, object]]) -> list[tuple[int, object]]:
    out = []
    for status, body in items:
        if isinstance(body, dict) and isinstance(body.get("error"), dict):
            body = {
                **body,
                "error": {k: v for k, v in body["error"].items() if k != "correlation_id"},
            }
        out.append((status, body))
    return out


def assert_refused_like_missing(x: Two, actor: Actor, campaign: str, event: str) -> None:
    before = snapshot(x, event)
    got = _without_correlation(answers(x, actor, campaign, event))
    assert got == _without_correlation(missing_answer(x, actor, campaign))
    assert {status for status, _ in got} == {404}
    assert snapshot(x, event) == before  # nothing durable


# --- X1, X5: another campaign's events ------------------------------------------------------------


def test_x1_b_cannot_preview_void_or_correct_as_mechanical_only_or_mixed_events(x: Two) -> None:
    mechanical = x.event("Hurt", (("current_hit_points", True),))
    mixed = x.event("Award", (("item_ownership", False), ("item_state", True)))
    for event in (mechanical, mixed):
        assert_refused_like_missing(x, x.b_gm, x.b, event)
        # Authorized control: A, the origin campaign, still reaches the diagnostics.
        assert preview(x, x.a_gm, x.a, event).status_code == 200


def test_x1_x5_an_already_corrected_event_is_409_to_its_campaign_and_404_to_another(x: Two) -> None:
    character = character_with_hp(x.s)
    hurt = x.a_gm.post_raw(
        f"/campaigns/{x.a}/characters/{character}/hit-points",
        {"world_time_id": str(x.now), "delta": -3},
        key=x.a_gm.fresh_key(),
    )
    assert hurt.status_code == 200, hurt.text
    event = hurt.json()["event_id"]
    assert void(x, x.a_gm, x.a, event).status_code == 200
    again = void(x, x.a_gm, x.a, event)
    assert again.status_code == 409 and again.json()["error"]["code"] == "event_already_corrected"
    assert preview(x, x.a_gm, x.a, event).json()["status"] == "voided"
    # B never learns that the event exists, let alone that it was corrected.
    assert_refused_like_missing(x, x.b_gm, x.b, event)


# --- X2: withheld history ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "code", ["current_hit_points", "awareness_level", "retired_unregistered_code"]
)
def test_x2_an_event_with_a_withheld_effect_is_404_to_every_caller(x: Two, code: str) -> None:
    alone = x.event("Old", ((code, False),))
    mixed = x.event("Old walk", (("current_location_id", False), (code, False)))
    for event in (alone, mixed):
        assert_refused_like_missing(x, x.a_gm, x.a, event)  # A's own GM included
        assert_refused_like_missing(x, x.b_gm, x.b, event)


# --- X3, X4: A corrects its own mixed award ------------------------------------------------------------


def _attributions(x: Two, event: str) -> list[tuple[object, ...]]:
    return [
        tuple(r)
        for r in x.c.execute(
            text("""
                SELECT ee.target_component, a.campaign_id, a.authorized_by_user_id, a.event_effect_attribution_id
                FROM narrative.event_effects ee
                LEFT JOIN campaign.event_effect_attributions a ON a.event_effect_id = ee.event_effect_id
                WHERE ee.event_id = :e ORDER BY ee.target_component
            """),
            {"e": event},
        )
    ]


def test_x3_a_corrects_its_mixed_award_atomically_and_attributes_the_compensations(x: Two) -> None:
    holder = published_pc(x, "Aldric")
    item_id = item(x.s)["item_instance_id"]
    awarded = award(x.s, item_id, holder)
    assert awarded.status_code == 200, awarded.text
    event = awarded.json()["event_id"]
    assert_refused_like_missing(x, x.b_gm, x.b, event)  # B first: nothing happens
    original = _attributions(x, event)
    voided = void(x, x.a_gm, x.a, event)
    assert voided.status_code == 200, voided.text
    correcting = voided.json()["correcting_event_id"]
    rows = _attributions(x, correcting)
    assert {r[0] for r in rows} == {"inventory_entries.location", "item_ownership", "item_state"}
    for component, campaign, user, _ in rows:
        if component == "item_ownership":
            assert campaign is None  # narrative: no attribution
        else:
            assert (str(campaign), user) == (x.a, x.a_gm.user_id)
    assert _attributions(x, event) == original  # never moved or rewritten (A4)


def test_x4_one_irreversible_part_still_reverses_nothing(x: Two) -> None:
    holder = published_pc(x, "Aldric")
    item_id = item(x.s)["item_instance_id"]
    first = award(x.s, item_id, holder).json()
    assert op(x.s, item_id, "equip", first["last_event_id"]).status_code == 200
    before = snapshot(x, first["event_id"])
    refused = void(x, x.a_gm, x.a, first["event_id"])
    assert (
        refused.status_code == 409
        and refused.json()["error"]["code"] == "correction_not_reversible"
    )
    assert snapshot(x, first["event_id"]) == before


# --- X7: knowledge (Amendment K) ----------------------------------------------------------------------


def test_x7_knowledge_events_are_correctable_only_by_their_campaign(x: Two) -> None:
    claim = published_claim(x.s)
    knower = published_pc(x)
    learned = learn(x.s, claim, knower)
    assert learned.status_code == 201, learned.text
    knowledge_only = learned.json()["event_id"]
    narrative_plus_knowledge = x.event(
        "Disarm and discover", (("hazard_status_id", False), ("discovered", True))
    )
    for event in (knowledge_only, narrative_plus_knowledge):
        assert_refused_like_missing(x, x.b_gm, x.b, event)
    # A voids its own learning: the shared knowledge row goes, and the compensation is A's.
    assert preview(x, x.a_gm, x.a, knowledge_only).json()["can_correct"] is True
    voided = void(x, x.a_gm, x.a, knowledge_only)
    assert voided.status_code == 200, voided.text
    knowers = x.c.execute(
        text("SELECT count(*) FROM knowledge.entity_knowledge WHERE knowledge_item_id = :k"),
        {"k": claim},
    ).scalar()
    assert knowers == 0
    rows = _attributions(x, voided.json()["correcting_event_id"])
    assert [r[0] for r in rows] == ["knowledge_learned"]
    assert (str(rows[0][1]), rows[0][2]) == (x.a, x.a_gm.user_id)


# --- controls -----------------------------------------------------------------------------------------


def test_a_narrative_only_event_of_another_campaign_stays_correctable(x: Two) -> None:
    """Unchanged behavior: a fully visible event (narrative effects only) is not origin-gated."""
    event = x.event("B walked", (("current_location_id", False),), campaign="b")
    shown = preview(x, x.a_gm, x.a, event)
    assert shown.status_code == 200, shown.text
    assert [e["component"] for e in shown.json()["effects"]] == ["current_location_id"]


def test_a_replayed_void_returns_its_receipt_and_corrects_once(x: Two) -> None:
    character = character_with_hp(x.s)
    event = x.a_gm.post_raw(
        f"/campaigns/{x.a}/characters/{character}/hit-points",
        {"world_time_id": str(x.now), "delta": -2},
        key=x.a_gm.fresh_key(),
    ).json()["event_id"]
    key = x.a_gm.fresh_key()
    first = void(x, x.a_gm, x.a, event, key=key)
    assert first.status_code == 200, first.text
    counted = snapshot(x, event)
    replay = void(x, x.a_gm, x.a, event, key=key)
    assert replay.status_code == 200 and replay.json() == first.json()
    assert snapshot(x, event) == counted
