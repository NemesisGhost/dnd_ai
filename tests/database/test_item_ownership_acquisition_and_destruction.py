# ruff: noqa: F811 - the shared fixture `s` is imported by name, and the helpers take it as `s` too.
"""Ownership corrections restore the whole prior row (DEF-023) and legal title survives destruction (P15-C19 S01).

DEF-023: correcting a still-reversible ownership change restores the previous owner and also the previous
acquisition world time, including a null one. An absent prior row is still deleted. An effect written before the
fix does not carry the prior time, and an omitted field is not a null, so it is not reversible (`unsupported_effect`).

Owner decision (2026-12-08, plan section 4.2 OD-C19-2): destruction keeps identity, history and the legal owner; an
explicit ownership change stays permitted afterwards and does not restore the item; ordinary award, equip and
attune refuse a destroyed item; transfer keeps refusing it.
"""

from typing import Any

import pytest
from sqlalchemy import text

from tests.content_support import ContentSetup
from tests.database.test_api_campaign_clock import Times
from tests.database.test_api_event_corrections import events_url, status_of, void
from tests.database.test_api_item_runtime import code, homebrew_definition, item, op, view
from tests.database.test_api_routes_travel import pc
from tests.database.test_item_ownership_decoupling import (  # noqa: F401 - fixtures
    assign_award,
    award_body,
    change_owner,
    footprint,
    harness,
    ownership_row,
    post,
    s,
    transfer_body,
)

pytestmark = pytest.mark.database


def _effect(s: ContentSetup, event_id: str) -> Any:
    return s.connection.execute(
        text(
            "SELECT previous_value, new_value FROM narrative.event_effects "
            "WHERE event_id = :e AND target_component = 'item_ownership'"
        ),
        {"e": event_id},
    ).one()


def _acquired(s: ContentSetup, item_id: str) -> str | None:
    row = ownership_row(s, item_id)
    assert row is not None
    return None if row[2] is None else str(row[2])


def _two_owners(s: ContentSetup) -> tuple[str, str, str, dict[str, Any], dict[str, Any], str, str]:
    """Aldric acquires at time 3, then Bryn at time 6. Returns the ids, both receipts and both times."""
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    times = Times(s)
    t3, t6 = times.at(3), times.at(6)
    first = change_owner(s, item_id, aldric, None, world_time_id=t3).json()
    second = change_owner(s, item_id, bryn, first["event_id"], world_time_id=t6).json()
    return item_id, aldric, bryn, first, second, t3, t6


def test_def023_voiding_an_ownership_change_restores_the_owner_and_the_previous_time(
    s: ContentSetup,
) -> None:
    item_id, aldric, _, first, second, t3, t6 = _two_owners(s)
    assert _acquired(s, item_id) == t6
    assert _effect(s, second["event_id"]).previous_value == {
        "owner_entity_id": aldric,
        "acquired_world_time_id": t3,
    }
    voided = void(s, second["event_id"])
    assert voided.status_code == 200, voided.text
    row = ownership_row(s, item_id)
    assert row is not None and str(row[1]) == aldric
    assert _acquired(s, item_id) == t3  # not the later time
    assert str(row[3]) == voided.json()["correcting_event_id"]  # the token is the correcting event


def test_def023_a_previously_null_acquisition_time_is_restored_as_null(s: ContentSetup) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    first = change_owner(s, item_id, aldric, None).json()
    s.connection.execute(  # an existing row whose time is null (the column is nullable)
        text(
            "UPDATE campaign.item_ownership SET acquired_world_time_id = NULL WHERE item_instance_id = :i"
        ),
        {"i": item_id},
    )
    second = change_owner(s, item_id, bryn, first["event_id"], world_time_id=Times(s).at(6)).json()
    assert _acquired(s, item_id) is not None
    # The key is present with a null value: that is a recorded null, not an omission.
    assert _effect(s, second["event_id"]).previous_value == {
        "owner_entity_id": aldric,
        "acquired_world_time_id": None,
    }
    assert void(s, second["event_id"]).status_code == 200
    row = ownership_row(s, item_id)
    assert row is not None and str(row[1]) == aldric and row[2] is None


def test_def023_an_absent_prior_row_is_still_deleted(s: ContentSetup) -> None:
    aldric = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    created = change_owner(s, item_id, aldric, None).json()
    assert _effect(s, created["event_id"]).previous_value is None  # no prior row, no prior time
    assert void(s, created["event_id"]).status_code == 200
    assert ownership_row(s, item_id) is None


def test_def023_a_mixed_award_correction_restores_title_time_and_possession(
    s: ContentSetup,
) -> None:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    times = Times(s)
    t3, t6 = times.at(3), times.at(6)
    first = change_owner(s, item_id, aldric, None, world_time_id=t3).json()
    awarded = post(
        s,
        item_id,
        "award",
        award_body(
            bryn,
            None,
            ownership="assign_to_holder",
            expected_ownership_event_id=first["event_id"],
            world_time_id=t6,
        ),
    )
    assert awarded.status_code == 200, awarded.text
    assert _acquired(s, item_id) == t6
    voided = void(s, awarded.json()["event_id"])
    assert voided.status_code == 200, voided.text
    row = ownership_row(s, item_id)
    assert row is not None and str(row[1]) == aldric and _acquired(s, item_id) == t3
    now = view(s, item_id)
    assert (
        now["holder"] is None and now["owner"]["entity_id"] == aldric
    )  # the placement is undone too


def test_def023_a_stale_ownership_revision_still_refuses_and_writes_nothing(
    s: ContentSetup,
) -> None:
    item_id, aldric, bryn, _, second, _, t6 = _two_owners(s)
    third = change_owner(s, item_id, aldric, second["event_id"], world_time_id=Times(s).at(9))
    assert third.status_code == 200, third.text
    before = footprint(s, item_id)
    refused = void(s, second["event_id"])
    assert refused.status_code == 409 and code(refused) == "correction_not_reversible"
    assert footprint(s, item_id) == before
    assert status_of(s, second["event_id"]) == "recorded"
    assert bryn != aldric


def test_def023_an_effect_without_the_prior_time_is_not_reversible_and_nothing_is_guessed(
    s: ContentSetup,
) -> None:
    """A payload from before the fix omits the prior time. Omitted is not null, so the correction is refused."""
    item_id, _, _, _, second, _, t6 = _two_owners(s)
    s.connection.execute(
        text(
            "UPDATE narrative.event_effects SET previous_value = previous_value - 'acquired_world_time_id' "
            "WHERE event_id = :e AND target_component = 'item_ownership'"
        ),
        {"e": second["event_id"]},
    )
    preview = s.gm.get(events_url(s, second["event_id"], "/correction-preview")).json()
    assert preview["can_correct"] is False
    assert {e["component"]: e["reason"] for e in preview["effects"]}["item_ownership"] == (
        "unsupported_effect"
    )
    before = footprint(s, item_id)
    refused = void(s, second["event_id"])
    assert refused.status_code == 409 and code(refused) == "correction_not_reversible"
    assert footprint(s, item_id) == before and _acquired(s, item_id) == t6
    assert status_of(s, second["event_id"]) == "recorded"


# --- destroyed items: legal ownership ----------------------------------------------------------------------


def _destroyed(
    s: ContentSetup, *, definition: dict[str, Any] | None = None
) -> tuple[str, str, str]:
    """An item awarded to Aldric with title, then destroyed. Returns (item, Aldric, destroy receipt token)."""
    aldric = pc(s, "Aldric")
    made = item(s, "Ruin", definition=definition) if definition else item(s)
    item_id = made["item_instance_id"]
    awarded = assign_award(s, item_id, aldric).json()
    destroyed = op(s, item_id, "destroy", awarded["last_event_id"])
    assert destroyed.status_code == 200, destroyed.text
    return item_id, aldric, destroyed.json()["last_event_id"]


def test_destruction_preserves_the_legal_owner(s: ContentSetup) -> None:
    item_id, aldric, _ = _destroyed(s)
    now = view(s, item_id)
    assert now["is_destroyed"] is True and now["owner"]["entity_id"] == aldric
    row = ownership_row(s, item_id)
    assert row is not None and str(row[1]) == aldric


def test_an_explicit_ownership_change_after_destruction_succeeds_without_restoring_the_item(
    s: ContentSetup,
) -> None:
    item_id, aldric, item_token = _destroyed(s)
    bryn = pc(s, "Bryn")
    before = view(s, item_id)
    changed = change_owner(s, item_id, bryn, before["ownership_last_event_id"])
    assert changed.status_code == 200, changed.text
    now = view(s, item_id)
    assert now["owner"]["entity_id"] == bryn
    assert (
        now["is_destroyed"] is True and now["last_event_id"] == item_token
    )  # still destroyed, same token
    assert now["holder"] == before["holder"]
    # An unowned destroyed item is legal too, and the change can be corrected.
    cleared = change_owner(s, item_id, None, changed.json()["event_id"])
    assert cleared.status_code == 200, cleared.text
    assert void(s, cleared.json()["event_id"]).status_code == 200
    final = view(s, item_id)
    assert final["owner"]["entity_id"] == bryn and final["is_destroyed"] is True
    assert aldric != bryn


def test_ordinary_equip_award_transfer_and_attune_refuse_a_destroyed_item(s: ContentSetup) -> None:
    required = homebrew_definition(s, "Ring of Ruin", requires_attunement=True)
    item_id, aldric, token = _destroyed(s, definition=required)
    bryn = pc(s, "Bryn")
    own = view(s, item_id)["ownership_last_event_id"]
    refusals = {
        "equip": op(s, item_id, "equip", token),
        "attune": op(s, item_id, "attune", token, character_id=aldric),
        "award": post(
            s,
            item_id,
            "award",
            award_body(bryn, token, ownership="assign_to_holder", expected_ownership_event_id=own),
        ),
        "transfer": post(
            s,
            item_id,
            "transfer",
            transfer_body(
                token,
                holder_entity_id=bryn,
                ownership="assign_to_holder",
                expected_ownership_event_id=own,
            ),
        ),
    }
    for name, refused in refusals.items():
        assert refused.status_code == 409 and code(refused) == "item_destroyed", (
            name,
            refused.text,
        )
    assert view(s, item_id)["owner"]["entity_id"] == aldric  # no refused attempt touched title
