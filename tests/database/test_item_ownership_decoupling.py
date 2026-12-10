# ruff: noqa: F811 - the shared fixture `x` is imported by name, and the helpers take it as `x` too.
"""Shared ownership is decoupled from mechanical item operations (P15-C19-S01-T01; plan section 6.1, O1-O7, O9).

ADR 0021 section 3.1.1: award and transfer take an explicit `ownership` intent with no default (R19-12), shared
ownership has its own token (R19-11), `change_item_ownership` changes the owner and nothing else (T37), and an
ownership effect is corrected on the ownership token alone. Mechanical rows are still timeline-keyed in this task.

- O1 intent required; the command keywords have no default (the signature half is in tests/unit).
- O2 `unchanged` leaves the ownership row and its token byte-identical and writes no ownership effect.
- O3 mixed operations check both tokens, name the stale side, and audit once per state family.
- O4 `change_item_ownership` writes ownership only; the item token and every mechanical row are untouched.
- O5 ownership corrections are keyed on the ownership token; mixed events are corrected atomically.
- O6 keyed replay returns the receipt and writes nothing.
- O7 (C16) an ownership change and a mixed award are visible to a second campaign on the timeline, with only the
  shared effect, and that campaign cannot preview the mixed event. Campaign B is pinned to an explicit ruleset
  version by the shared two-campaign fixture, so nothing here relies on default version selection.
- O9 the authoring view and the full inventory row carry `ownership_last_event_id`; `inventory_only` withholds it
  (the withheld-key list in `test_api_characters_inventory_only`).
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from dnd_ai.domain.data_classification import replay_body
from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.content_support import ContentSetup
from tests.database.test_api_event_corrections import events_url, status_of, void
from tests.database.test_api_item_runtime import code, event_types, item, op, view
from tests.database.test_api_routes_travel import clock_at, pc, place
from tests.database.test_event_origin_corrections import _attributions, assert_refused_like_missing
from tests.database.test_event_origin_visibility import Two, x  # noqa: F401 - fixture
from tests.database.test_event_origin_visibility import (
    harness as _two_harness,  # noqa: F401 - fixture
)

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> ContentSetup:
    setup = ContentSetup(harness, db_connection)
    clock_at(setup, 5)
    return setup


# --- helpers ----------------------------------------------------------------------------------------------


def post(s: ContentSetup, item_id: str, path: str, body: dict, key: str | None = None):  # type: ignore[no-untyped-def,type-arg]
    return s.gm.post_raw(
        f"/campaigns/{s.cid}/items/{item_id}/{path}", body, key=key or s.gm.fresh_key()
    )


def award_body(holder: str, token: str | None = None, **extra: object) -> dict:  # type: ignore[type-arg]
    return {"expected_last_event_id": token, "holder_entity_id": holder, **extra}


def transfer_body(token: str | None, **extra: object) -> dict:  # type: ignore[type-arg]
    return {"expected_last_event_id": token, **extra}


def assign_award(s: ContentSetup, item_id: str, holder: str):  # type: ignore[no-untyped-def]
    return post(
        s,
        item_id,
        "award",
        award_body(holder, None, ownership="assign_to_holder", expected_ownership_event_id=None),
    )


def change_owner(
    s: ContentSetup, item_id: str, owner: str | None, token: str | None, **extra: object
):  # type: ignore[no-untyped-def]
    return post(
        s,
        item_id,
        "ownership",
        {"owner_entity_id": owner, "expected_ownership_event_id": token, **extra},
    )


def ownership_row(s: ContentSetup, item_id: str) -> tuple[object, ...] | None:
    row = s.connection.execute(
        text("""
            SELECT item_ownership_id, owner_entity_id, acquired_world_time_id, last_event_id,
                   created_at, updated_at
            FROM campaign.item_ownership WHERE item_instance_id = :i
        """),
        {"i": item_id},
    ).one_or_none()
    return None if row is None else tuple(row)


def mechanics(s: ContentSetup, item_id: str) -> tuple[object, ...]:
    """Every mechanical row of the item, whole: state, possession and attunements."""
    tables = ("campaign_item_state", "campaign_inventory_entries", "campaign_item_attunements")
    return tuple(
        tuple(
            tuple(r)
            for r in s.connection.execute(
                text(f"SELECT * FROM campaign.{t} WHERE item_instance_id = :i ORDER BY 1"),  # noqa: S608 - fixed names
                {"i": item_id},
            )
        )
        for t in tables
    )


def footprint(s: ContentSetup, item_id: str) -> tuple[object, ...]:
    """What a refused request must leave unchanged: events, effects, rows, audit and receipts."""
    scalar = lambda sql, **p: s.connection.execute(text(sql), p).scalar()  # noqa: E731
    return (
        scalar(
            "SELECT count(*) FROM narrative.event_effects WHERE target_entity_id = :i", i=item_id
        ),
        mechanics(s, item_id),
        ownership_row(s, item_id),
        scalar("SELECT count(*) FROM audit.change_log WHERE entity_id = :i", i=item_id),
        scalar("SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c", c=s.cid),
    )


def effect_components(s: ContentSetup, event_id: str) -> list[str]:
    return sorted(
        str(r[0])
        for r in s.connection.execute(
            text("SELECT target_component FROM narrative.event_effects WHERE event_id = :e"),
            {"e": event_id},
        )
    )


def audit_tables(s: ContentSetup, event_id: str) -> list[str]:
    return sorted(
        str(r[0])
        for r in s.connection.execute(
            text("SELECT table_name FROM audit.change_log WHERE event_id = :e"), {"e": event_id}
        )
    )


def audit_rows(s: ContentSetup, event_id: str) -> dict[str, tuple[str, Any]]:
    """{table: (recorded row id, before/after diff)} of every audit row of the event."""
    return {
        str(r[0]): (str(r[1]), r[2])
        for r in s.connection.execute(
            text(
                "SELECT table_name, record_id, changed_fields FROM audit.change_log WHERE event_id = :e"
            ),
            {"e": event_id},
        )
    }


# --- O1 ---------------------------------------------------------------------------------------------------


def test_o1_award_and_transfer_without_an_intent_are_refused_and_write_nothing(
    s: ContentSetup,
) -> None:
    holder = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    before = footprint(s, item_id)
    missing = post(s, item_id, "award", award_body(holder))
    assert missing.status_code == 422 and code(missing) == "ownership_intent_required"
    assert footprint(s, item_id) == before
    placed = post(s, item_id, "award", award_body(holder, None, ownership="unchanged")).json()[
        "last_event_id"
    ]
    bryn = pc(s, "Bryn")  # authored first: creating it writes receipts of its own
    before = footprint(s, item_id)
    moved = post(s, item_id, "transfer", transfer_body(placed, holder_entity_id=bryn))
    assert moved.status_code == 422 and code(moved) == "ownership_intent_required"
    assert footprint(s, item_id) == before


def test_o1_an_unknown_intent_and_a_missing_transfer_token_are_422(s: ContentSetup) -> None:
    holder = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    before = footprint(s, item_id)
    unknown = post(s, item_id, "award", award_body(holder, None, ownership="everything"))
    assert unknown.status_code == 422
    untokened = post(s, item_id, "transfer", {"holder_entity_id": holder, "ownership": "unchanged"})
    assert untokened.status_code == 422  # R2: the transfer token is required
    assert footprint(s, item_id) == before


def test_o1_assigning_needs_the_ownership_token_and_a_character_holder(s: ContentSetup) -> None:
    holder, town = pc(s, "Aldric"), place(s, "Stonebridge")
    item_id = item(s)["item_instance_id"]
    before = footprint(s, item_id)
    no_token = post(s, item_id, "award", award_body(holder, None, ownership="assign_to_holder"))
    assert no_token.status_code == 422 and code(no_token) == "ownership_token_required"
    placed = post(s, item_id, "award", award_body(holder, None, ownership="unchanged")).json()
    after_place = footprint(s, item_id)
    no_holder = post(
        s,
        item_id,
        "transfer",
        transfer_body(
            placed["last_event_id"],
            location_id=town,
            ownership="assign_to_holder",
            expected_ownership_event_id=None,
        ),
    )
    assert no_holder.status_code == 422 and code(no_holder) == "validation_failed"
    assert footprint(s, item_id) == after_place
    assert before != after_place  # the placement itself did write


# --- O2 ---------------------------------------------------------------------------------------------------


def test_o2_unchanged_leaves_the_ownership_row_and_token_byte_identical(s: ContentSetup) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    # Absent row: an `unchanged` award creates none.
    awarded = post(s, item_id, "award", award_body(aldric, None, ownership="unchanged")).json()
    assert ownership_row(s, item_id) is None
    assert "item_ownership" not in effect_components(s, awarded["event_id"])
    assert view(s, item_id)["ownership_last_event_id"] is None
    # Present row: an `unchanged` transfer between holders leaves it whole.
    owned = change_owner(s, item_id, aldric, None).json()
    row = ownership_row(s, item_id)
    moved = post(
        s,
        item_id,
        "transfer",
        transfer_body(awarded["last_event_id"], holder_entity_id=bryn, ownership="unchanged"),
    ).json()
    assert ownership_row(s, item_id) == row
    assert view(s, item_id)["ownership_last_event_id"] == owned["event_id"]
    assert "item_ownership" not in effect_components(s, moved["event_id"])
    assert view(s, item_id)["holder"]["entity_id"] == bryn
    assert view(s, item_id)["owner"]["entity_id"] == aldric


# --- O3 ---------------------------------------------------------------------------------------------------


def test_o3_a_stale_ownership_token_names_its_side_and_writes_nothing(s: ContentSetup) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    first = assign_award(s, item_id, aldric).json()
    stale_token = first["event_id"]
    assert change_owner(s, item_id, bryn, stale_token).status_code == 200
    before = footprint(s, item_id)
    stale = post(
        s,
        item_id,
        "transfer",
        transfer_body(
            view(s, item_id)["last_event_id"],
            holder_entity_id=aldric,
            ownership="assign_to_holder",
            expected_ownership_event_id=stale_token,
        ),
    )
    assert stale.status_code == 409 and code(stale) == "stale_write"
    assert stale.json()["error"]["detail"] == {"side": "ownership"}
    assert footprint(s, item_id) == before


def test_o3_a_stale_item_token_names_its_side_even_with_a_fresh_ownership_token(
    s: ContentSetup,
) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    first = assign_award(s, item_id, aldric).json()
    assert op(s, item_id, "equip", first["last_event_id"]).status_code == 200
    before = footprint(s, item_id)
    stale = post(
        s,
        item_id,
        "transfer",
        transfer_body(
            first["last_event_id"],  # stale: the equip moved the item token on
            holder_entity_id=bryn,
            ownership="assign_to_holder",
            expected_ownership_event_id=view(s, item_id)["ownership_last_event_id"],
        ),
    )
    assert stale.status_code == 409 and code(stale) == "stale_write"
    assert stale.json()["error"]["detail"] == {"side": "campaign_item"}
    assert footprint(s, item_id) == before


def test_o3_an_assigning_holder_who_already_owns_still_checks_the_ownership_token(
    s: ContentSetup,
) -> None:
    aldric = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    assign_award(s, item_id, aldric)
    token = view(s, item_id)["last_event_id"]
    town = place(s, "Stonebridge")
    dropped = post(
        s, item_id, "transfer", transfer_body(token, location_id=town, ownership="unchanged")
    ).json()
    before = footprint(s, item_id)
    stale = post(
        s,
        item_id,
        "transfer",
        transfer_body(
            dropped["event_id"],
            holder_entity_id=aldric,
            ownership="assign_to_holder",
            expected_ownership_event_id=None,  # the owner row exists, so None is stale
        ),
    )
    assert stale.status_code == 409 and stale.json()["error"]["detail"] == {"side": "ownership"}
    assert footprint(s, item_id) == before
    fresh = post(
        s,
        item_id,
        "transfer",
        transfer_body(
            dropped["event_id"],
            holder_entity_id=aldric,
            ownership="assign_to_holder",
            expected_ownership_event_id=view(s, item_id)["ownership_last_event_id"],
        ),
    )
    assert fresh.status_code == 200, fresh.text
    # The holder already owns it: no ownership effect, and the token is unchanged.
    assert "item_ownership" not in effect_components(s, fresh.json()["event_id"])


def test_o3_fresh_tokens_write_one_event_with_both_effects_and_two_audit_rows(
    s: ContentSetup,
) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    first = post(s, item_id, "award", award_body(aldric, None, ownership="unchanged")).json()
    moved = post(
        s,
        item_id,
        "transfer",
        transfer_body(
            first["last_event_id"],
            holder_entity_id=bryn,
            ownership="assign_to_holder",
            expected_ownership_event_id=None,
        ),
    )
    assert moved.status_code == 200, moved.text
    event = moved.json()["event_id"]
    assert effect_components(s, event) == [
        "inventory_entries.location",
        "item_ownership",
        "item_state",
    ]
    assert audit_tables(s, event) == ["campaign_inventory_entries", "item_ownership"]
    assert view(s, item_id)["ownership_last_event_id"] == event
    assert view(s, item_id)["owner"]["entity_id"] == bryn
    assert event_types(s, item_id) == ["item_acquired", "item_transferred"]


# --- O4 ---------------------------------------------------------------------------------------------------


def test_o4_change_item_ownership_writes_ownership_only(s: ContentSetup) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    first = post(s, item_id, "award", award_body(aldric, None, ownership="unchanged")).json()
    equipped = op(s, item_id, "equip", first["last_event_id"]).json()
    item_token = equipped["last_event_id"]
    mech_before = mechanics(s, item_id)
    changed = change_owner(s, item_id, bryn, None, note="Gifted in the night")
    assert changed.status_code == 200, changed.text
    event = changed.json()["event_id"]
    assert changed.json()["operation"] == "change_ownership"
    assert event_types(s, item_id)[-1] == "item_ownership_changed"
    assert effect_components(s, event) == ["item_ownership"]
    assert audit_tables(s, event) == ["item_ownership"]
    assert mechanics(s, item_id) == mech_before  # state, possession, attunement and the item token
    now = view(s, item_id)
    assert now["last_event_id"] == item_token and now["ownership_last_event_id"] == event
    assert now["owner"]["entity_id"] == bryn and now["holder"]["entity_id"] == aldric
    # A later mechanical operation with the earlier item token still succeeds.
    assert op(s, item_id, "unequip", item_token).status_code == 200


def test_o4_values_null_same_owner_stale_token_and_invalid_owner(s: ContentSetup) -> None:
    aldric, bryn, town = pc(s, "Aldric"), pc(s, "Bryn"), place(s, "Stonebridge")
    item_id = item(s)["item_instance_id"]
    first = change_owner(s, item_id, aldric, None)
    assert first.status_code == 200, first.text
    same = change_owner(s, item_id, aldric, first.json()["event_id"])
    assert same.status_code == 409 and code(same) == "item_operation_invalid"
    before = footprint(s, item_id)
    stale = change_owner(s, item_id, bryn, None)
    assert stale.status_code == 409 and stale.json()["error"]["detail"] == {"side": "ownership"}
    invalid = change_owner(s, item_id, town, first.json()["event_id"])
    assert invalid.status_code == 400 and code(invalid) == "item_destination_invalid"
    assert footprint(s, item_id) == before
    unowned = change_owner(s, item_id, None, first.json()["event_id"])
    assert unowned.status_code == 200, unowned.text
    assert view(s, item_id)["owner"] is None
    row = ownership_row(s, item_id)
    assert row is not None and row[1] is None and str(row[3]) == unowned.json()["event_id"]


def test_o4_the_event_is_at_the_explicit_time_or_the_clock(s: ContentSetup) -> None:
    aldric = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    clock = s.connection.execute(
        text(
            "SELECT current_world_time_id FROM campaign.timeline_clocks tc "
            "JOIN campaign.campaigns c ON c.timeline_id = tc.timeline_id WHERE c.campaign_id = :c"
        ),
        {"c": s.cid},
    ).scalar()
    default = change_owner(s, item_id, aldric, None)
    assert default.status_code == 200, default.text
    stored = s.connection.execute(
        text("SELECT world_time_id FROM narrative.events WHERE event_id = :e"),
        {"e": default.json()["event_id"]},
    ).scalar()
    assert stored == clock
    bryn = pc(s, "Bryn")
    earlier = clock_at(s, 6)
    explicit = change_owner(s, item_id, bryn, default.json()["event_id"], world_time_id=earlier)
    assert explicit.status_code == 200, explicit.text
    stored = s.connection.execute(
        text("SELECT world_time_id FROM narrative.events WHERE event_id = :e"),
        {"e": explicit.json()["event_id"]},
    ).scalar()
    assert str(stored) == earlier


def test_o4_a_member_without_canon_edit_and_a_stranger_are_refused_with_no_effect(
    s: ContentSetup,
) -> None:
    aldric = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    before = footprint(s, item_id)
    body = {"owner_entity_id": aldric, "expected_ownership_event_id": None}
    player = s.player.post_raw(
        f"/campaigns/{s.cid}/items/{item_id}/ownership", body, key=s.player.fresh_key()
    )
    stranger = s.stranger.post_raw(
        f"/campaigns/{s.cid}/items/{item_id}/ownership", body, key=s.stranger.fresh_key()
    )
    assert player.status_code == 403 and stranger.status_code == 404
    assert footprint(s, item_id) == before


# --- O5 ---------------------------------------------------------------------------------------------------


def test_o5_an_award_is_refused_atomically_after_a_later_ownership_change(s: ContentSetup) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    awarded = assign_award(s, item_id, aldric).json()
    assert change_owner(s, item_id, bryn, awarded["event_id"]).status_code == 200
    preview = s.gm.get(events_url(s, awarded["event_id"], "/correction-preview")).json()
    assert preview["can_correct"] is False
    reasons = {e["component"]: e["reason"] for e in preview["effects"]}
    assert reasons["item_ownership"] == "state_changed"
    # The mechanical parts are still individually reversible, but nothing is reversed.
    assert reasons["item_state"] is None and reasons["inventory_entries.location"] is None
    before = footprint(s, item_id)
    refused = void(s, awarded["event_id"])
    assert refused.status_code == 409 and code(refused) == "correction_not_reversible"
    assert footprint(s, item_id) == before
    assert status_of(s, awarded["event_id"]) == "recorded"


def test_o5_correcting_an_ownership_change_restores_the_owner_or_deletes_the_row(
    s: ContentSetup,
) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    created = change_owner(s, item_id, aldric, None).json()
    assert void(s, created["event_id"]).status_code == 200
    assert ownership_row(s, item_id) is None  # the event created the row; the correction deletes it
    again = change_owner(s, item_id, aldric, None).json()
    second = change_owner(s, item_id, bryn, again["event_id"]).json()
    voided = void(s, second["event_id"])
    assert voided.status_code == 200, voided.text
    row = ownership_row(s, item_id)
    assert row is not None and str(row[1]) == aldric
    assert str(row[3]) == voided.json()["correcting_event_id"]  # the token is the correcting event
    assert view(s, item_id)["ownership_last_event_id"] == voided.json()["correcting_event_id"]


def test_o5_a_mechanical_event_stays_correctable_after_an_ownership_change(
    s: ContentSetup,
) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    first = post(s, item_id, "award", award_body(aldric, None, ownership="unchanged")).json()
    equipped = op(s, item_id, "equip", first["last_event_id"]).json()
    assert change_owner(s, item_id, bryn, None).status_code == 200
    owner_before = ownership_row(s, item_id)
    assert void(s, equipped["event_id"]).status_code == 200
    assert view(s, item_id)["is_equipped"] is False
    assert (
        ownership_row(s, item_id) == owner_before
    )  # the mechanical correction left ownership alone


# --- O6 ---------------------------------------------------------------------------------------------------


def test_o6_a_keyed_replay_returns_the_receipt_and_writes_nothing(s: ContentSetup) -> None:
    aldric = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    key = s.gm.fresh_key()
    body = award_body(aldric, None, ownership="assign_to_holder", expected_ownership_event_id=None)
    first = post(s, item_id, "award", body, key=key)
    after_first = footprint(s, item_id)
    replay = post(s, item_id, "award", body, key=key)
    assert first.status_code == replay.status_code == 200
    assert replay.json() == replay_body(first.json())
    assert footprint(s, item_id) == after_first
    event = first.json()["event_id"]
    assert audit_tables(s, event) == ["campaign_inventory_entries", "item_ownership"]
    # R9: each row names the row actually written and its before/after values.
    audited = audit_rows(s, event)
    entry_id = s.connection.execute(
        text(
            "SELECT campaign_inventory_entry_id FROM campaign.campaign_inventory_entries "
            "WHERE campaign_id = :c AND item_instance_id = :i"
        ),
        {"c": s.cid, "i": item_id},
    ).scalar_one()
    ownership_id = s.connection.execute(
        text("SELECT item_ownership_id FROM campaign.item_ownership WHERE item_instance_id = :i"),
        {"i": item_id},
    ).scalar_one()
    assert audited["campaign_inventory_entries"] == (
        str(entry_id),
        {"holder_entity_id": {"from": None, "to": aldric}},
    )
    assert audited["item_ownership"] == (
        str(ownership_id),
        {"owner_entity_id": {"from": None, "to": aldric}},
    )


def test_o6_the_same_key_with_another_intent_or_token_is_a_key_reuse_refusal(
    s: ContentSetup,
) -> None:
    aldric = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    key = s.gm.fresh_key()
    body = award_body(aldric, None, ownership="assign_to_holder", expected_ownership_event_id=None)
    assert post(s, item_id, "award", body, key=key).status_code == 200
    after = footprint(s, item_id)
    other_intent = post(
        s, item_id, "award", award_body(aldric, None, ownership="unchanged"), key=key
    )
    other_token = post(
        s,
        item_id,
        "award",
        award_body(
            aldric,
            None,
            ownership="assign_to_holder",
            expected_ownership_event_id=view(s, item_id)["ownership_last_event_id"],
        ),
        key=key,
    )
    assert other_intent.status_code == other_token.status_code == 409
    assert code(other_intent) == code(other_token) != "stale_write"
    assert footprint(s, item_id) == after


# --- O7 ---------------------------------------------------------------------------------------------------


def test_o7_an_ownership_change_is_visible_to_b_and_carries_no_attribution(x: Two) -> None:
    holder = pc(x.s, "Aldric")
    item_id = item(x.s)["item_instance_id"]
    changed = change_owner(x.s, item_id, holder, None)
    assert changed.status_code == 200, changed.text
    event = changed.json()["event_id"]
    assert event in x.search(x.b_gm, x.b)
    assert x.gm_components(x.b_gm, x.b, event) == ["item_ownership"]
    rows = _attributions(x, event)
    assert [r[0] for r in rows] == ["item_ownership"] and rows[0][1] is None


def test_o7_a_mixed_award_shows_b_only_its_ownership_effect_and_b_cannot_preview_it(
    x: Two,
) -> None:
    holder = pc(x.s, "Aldric")
    item_id = item(x.s)["item_instance_id"]
    awarded = assign_award(x.s, item_id, holder)
    assert awarded.status_code == 200, awarded.text
    event = awarded.json()["event_id"]
    assert event in x.search(x.b_gm, x.b)
    assert x.gm_components(x.b_gm, x.b, event) == ["item_ownership"]
    assert_refused_like_missing(x, x.b_gm, x.b, event)
