# ruff: noqa: F811 - the shared fixtures `x` and `fx` are imported by name, and the helpers take them as `x` and `fx` too.
"""Item state, possession and attunement are per campaign (P15-C19-S01-T02; plan section 6.2, I1-I9; ADR 0021 OD-1).

Campaigns A and B share one timeline, one world, one item and one character, each campaign pinned to the same explicit
dnd5e ruleset version by the shared two-campaign fixture (`x`). A third campaign C, for ED-12, is pinned to another
ruleset version made for the world, also explicitly. Nothing here relies on default version selection.

- I1 same-timeline independence: B's views show the item unheld with defaults and a null token; B writes without being
  stale; each campaign's rows are byte-identical after the other's writes; each event is attributed to its campaign.
- I2 legacy rows are inert: legacy state, possession and attunement rows are never read, and never written.
- I3 token independence: B's operations and a shared ownership change never make A's item token stale.
- I4 the attunement limit is per (campaign, character): the HTTP half here, the two races (one waiting on the other's
  advisory lock in one campaign; two campaigns not waiting on each other) on committed fixtures below.
- I5 containment is per campaign.
- I6 ED-12: attuning across ruleset versions is refused, every other operation is allowed.
- I7 corrections restore the origin campaign's rows only; the ADR R19-11 regression and its variant.
- I8 readers answer from the route campaign only; `origin_notes` follows R7; no access, no answer.
- I9 replay and audit; the development-data script is in tests/database/test_setup_phase13c_dev_data.py.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from dnd_ai.commands.item_operations import attune_item, award_item
from dnd_ai.domain.data_classification import replay_body
from dnd_ai.queries.inventory import get_inventory_view, restrict_inventory_view
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import make_authored_campaign
from tests.content_support import add_member
from tests.database.test_api_campaign_clock import Times
from tests.database.test_api_item_runtime import code, homebrew_definition, item, make_container
from tests.database.test_api_routes_travel import pc
from tests.database.test_event_origin_corrections import (  # noqa: F401 - helpers
    _attributions,
    assert_refused_like_missing,
)
from tests.database.test_event_origin_visibility import Two, x  # noqa: F401 - fixture
from tests.database.test_event_origin_visibility import (
    harness as _two_harness,  # noqa: F401 - fixture
)
from tests.database.test_item_runtime_concurrency import (  # noqa: F401 - fixture
    Fixture,
    fx,
)
from tests.factories import (
    make_campaign_item_attunement,
    make_inventory_entry,
    make_item_attunement,
    make_item_state,
    make_ruleset_version_for_world,
)
from tests.r01_support import fixture_plan

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


# --- helpers ----------------------------------------------------------------------------------------------


def _send(
    actor: Actor, cid: str, item_id: str, path: str, body: dict[str, Any], key: str | None = None
):  # type: ignore[no-untyped-def]
    return actor.post_raw(
        f"/campaigns/{cid}/items/{item_id}/{path}", body, key=key or actor.fresh_key()
    )


def award(
    actor: Actor,
    cid: str,
    item_id: str,
    holder: str,
    token: str | None = None,
    **extra: Any,
):  # type: ignore[no-untyped-def]
    return _send(
        actor,
        cid,
        item_id,
        "award",
        {
            "expected_last_event_id": token,
            "holder_entity_id": holder,
            "ownership": "unchanged",
            **extra,
        },
    )


def move(actor: Actor, cid: str, item_id: str, token: str | None, **extra: Any):  # type: ignore[no-untyped-def]
    return _send(
        actor,
        cid,
        item_id,
        "transfer",
        {"expected_last_event_id": token, "ownership": "unchanged", **extra},
    )


def op(actor: Actor, cid: str, item_id: str, name: str, token: str | None, **extra: Any):  # type: ignore[no-untyped-def]
    return _send(actor, cid, item_id, name, {"expected_last_event_id": token, **extra})


def view(actor: Actor, cid: str, item_id: str) -> dict[str, Any]:
    response = actor.get(f"/campaigns/{cid}/authoring/items/{item_id}")
    assert response.status_code == 200, response.text
    return dict(response.json())


def ok(response) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    assert response.status_code == 200, response.text
    return dict(response.json())


_CAMPAIGN_TABLES = (
    "campaign_item_state",
    "campaign_inventory_entries",
    "campaign_item_attunements",
)
_LEGACY_TABLES = ("item_state", "inventory_entries", "item_attunements")


def rows(x: Two, cid: str, item_id: str) -> tuple[Any, ...]:
    """One campaign's three mechanical rows of the item, whole (the byte-identity witness)."""
    return tuple(
        tuple(
            tuple(r)
            for r in x.c.execute(
                text(
                    f"SELECT * FROM campaign.{t} WHERE campaign_id = :c AND item_instance_id = :i ORDER BY 1"
                ),  # noqa: S608 - fixed names
                {"c": cid, "i": item_id},
            )
        )
        for t in _CAMPAIGN_TABLES
    )


def legacy(x: Two, item_id: str) -> tuple[Any, ...]:
    """The retired timeline-keyed rows of the item, whole."""
    return tuple(
        tuple(
            tuple(r)
            for r in x.c.execute(
                text(f"SELECT * FROM campaign.{t} WHERE item_instance_id = :i ORDER BY 1"),  # noqa: S608 - fixed names
                {"i": item_id},
            )
        )
        for t in _LEGACY_TABLES
    )


def ring(x: Two, name: str, definition: str | None = None) -> str:
    """A published item whose definition requires attunement."""
    definition = definition or homebrew_definition(x.s, f"Ring of {name}", requires_attunement=True)
    return str(item(x.s, name, definition=definition)["item_instance_id"])


def inventory_ids(actor: Actor, cid: str, character: str) -> list[str]:
    response = actor.get(f"/campaigns/{cid}/characters/{character}/inventory")
    assert response.status_code == 200, response.text
    return [str(r["item_instance_id"]) for r in response.json()]


def audit_tables(x: Two, event: str) -> list[str]:
    return sorted(
        str(r[0])
        for r in x.c.execute(
            text("SELECT table_name FROM audit.change_log WHERE event_id = :e"), {"e": event}
        )
    )


def audit_rows(x: Two, event: str) -> list[tuple[str, str, Any]]:
    """(table, recorded row id, before/after diff) of every audit row of the event, by table."""
    return sorted(
        (str(r[0]), str(r[1]), r[2])
        for r in x.c.execute(
            text(
                "SELECT table_name, record_id, changed_fields FROM audit.change_log WHERE event_id = :e"
            ),
            {"e": event},
        )
    )


def possession_row_id(x: Two, cid: str, item_id: str) -> str:
    return str(
        x.c.execute(
            text(
                "SELECT campaign_inventory_entry_id FROM campaign.campaign_inventory_entries "
                "WHERE campaign_id = :c AND item_instance_id = :i"
            ),
            {"c": cid, "i": item_id},
        ).scalar_one()
    )


# --- I1 ---------------------------------------------------------------------------------------------------


def test_i1_b_sees_the_item_unheld_with_defaults_and_both_campaigns_write_independently(
    x: Two,
) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = ring(x, "Dawn")
    a_awarded = ok(award(x.a_gm, x.a, item_id, k, quantity=2))
    a_equipped = ok(op(x.a_gm, x.a, item_id, "equip", a_awarded["last_event_id"]))
    a_used = ok(op(x.a_gm, x.a, item_id, "consume", a_equipped["last_event_id"], amount=1))
    a_hurt = ok(op(x.a_gm, x.a, item_id, "damage", a_used["last_event_id"], amount=30))
    a_attuned = ok(op(x.a_gm, x.a, item_id, "attune", a_hurt["last_event_id"], character_id=k))
    a_view = view(x.a_gm, x.a, item_id)
    assert (a_view["quantity"], a_view["is_equipped"], a_view["condition_percentage"]) == (
        1,
        True,
        70,
    )
    assert a_view["holder"]["entity_id"] == k and a_view["attuned_to"]["entity_id"] == k

    # B's surfaces: unheld, defaults, no attunement, a null campaign token.
    b_view = view(x.b_gm, x.b, item_id)
    assert (b_view["holder"], b_view["attuned_to"], b_view["last_event_id"]) == (None, None, None)
    assert (b_view["quantity"], b_view["is_equipped"], b_view["is_destroyed"]) == (1, False, False)
    assert b_view["condition_percentage"] is None
    assert item_id not in inventory_ids(x.b_gm, x.b, k) and item_id in inventory_ids(x.a_gm, x.a, k)
    world = x.b_gm.get(f"/campaigns/{x.b}/world/items/{item_id}")
    assert world.status_code == 200, world.text
    assert [world.json()[f] for f in ("quantity", "condition_percentage", "is_equipped")] == [
        None,
        None,
        None,
    ]
    restricted = restrict_inventory_view(
        get_inventory_view(
            x.c,
            holder_entity_id=uuid.UUID(k),
            campaign_id=uuid.UUID(x.b),
            expected_world_id=x.s.world_id,
            reveal_all_properties=False,
        ),
        holder_entity_id=uuid.UUID(k),
    )
    assert restricted == ()  # the inventory_only projection answers from B's rows too

    # B writes from its own null token: not stale, and A's rows are byte-identical after it.
    a_rows = rows(x, x.a, item_id)
    assert rows(x, x.b, item_id) == ((), (), ())
    b_awarded = ok(award(x.b_gm, x.b, item_id, j))
    assert rows(x, x.a, item_id) == a_rows
    b_rows = rows(x, x.b, item_id)
    assert b_rows[0] and b_rows[1] and not b_rows[2]
    # ... and the reverse: A's next write leaves B's rows byte-identical.
    ok(op(x.a_gm, x.a, item_id, "damage", a_attuned["last_event_id"], amount=10))
    assert rows(x, x.b, item_id) == b_rows
    assert view(x.b_gm, x.b, item_id)["holder"]["entity_id"] == j

    # Each event is attributed to its own campaign (the mechanical effects; ownership is shared and unattributed).
    for event, campaign in (
        (a_awarded["event_id"], x.a),
        (a_attuned["event_id"], x.a),
        (b_awarded["event_id"], x.b),
    ):
        attributed = [r for r in _attributions(x, event) if r[1] is not None]
        assert attributed and {str(r[1]) for r in attributed} == {campaign}


# --- I2 ---------------------------------------------------------------------------------------------------


def test_i2_legacy_rows_are_never_read_and_never_written(x: Two) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = ring(x, "Dawn")
    timeline, item_uuid = x.timeline, uuid.UUID(item_id)
    make_item_state(x.c, timeline, item_uuid, quantity=9, condition_percentage=10, is_equipped=True)
    make_inventory_entry(x.c, timeline, item_uuid, holder_entity_id=uuid.UUID(j))
    make_item_attunement(x.c, timeline, item_uuid, uuid.UUID(j), attuned_world_time_id=x.now)
    before = legacy(x, item_id)
    assert all(before)  # the three legacy rows exist

    for actor, cid in ((x.a_gm, x.a), (x.b_gm, x.b)):
        seen = view(actor, cid, item_id)
        assert (seen["holder"], seen["attuned_to"], seen["last_event_id"]) == (None, None, None)
        assert (seen["quantity"], seen["is_equipped"], seen["condition_percentage"]) == (
            1,
            False,
            None,
        )
        assert item_id not in inventory_ids(actor, cid, j)

    # A's first operation is a real change from the defaults (an already-placed legacy row would refuse it).
    awarded = ok(award(x.a_gm, x.a, item_id, k))
    equipped = ok(op(x.a_gm, x.a, item_id, "equip", awarded["last_event_id"]))
    attuned = ok(op(x.a_gm, x.a, item_id, "attune", equipped["last_event_id"], character_id=k))
    assert (attuned["quantity"], attuned["is_equipped"]) == (1, True)
    ok(award(x.b_gm, x.b, item_id, j))
    voided = x.a_gm.post_raw(
        f"/campaigns/{x.a}/events/{attuned['event_id']}/void",
        {"reason": "Recorded by mistake"},
        key=x.a_gm.fresh_key(),
    )
    assert voided.status_code == 200, voided.text
    assert legacy(x, item_id) == before  # byte-identical after every operation and correction


# --- I3 ---------------------------------------------------------------------------------------------------


def test_i3_b_and_a_shared_ownership_change_never_make_a_token_stale(x: Two) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = item(x.s)["item_instance_id"]
    a_awarded = ok(award(x.a_gm, x.a, item_id, k))
    a_token = a_awarded["last_event_id"]
    b_awarded = ok(award(x.b_gm, x.b, item_id, j))
    changed = _send(
        x.b_gm,
        x.b,
        item_id,
        "ownership",
        {"owner_entity_id": j, "expected_ownership_event_id": None},
    )
    assert changed.status_code == 200, changed.text
    # A's token is untouched by B's operations and by the shared ownership change.
    assert view(x.a_gm, x.a, item_id)["last_event_id"] == a_token
    assert view(x.b_gm, x.b, item_id)["last_event_id"] == b_awarded["last_event_id"]
    equipped = op(x.a_gm, x.a, item_id, "equip", a_token)
    assert equipped.status_code == 200, equipped.text
    # The tokens are still campaign-specific: B's token is stale in A, and A's in B.
    stale = op(x.b_gm, x.b, item_id, "equip", a_token)
    assert stale.status_code == 409 and code(stale) == "stale_write"
    assert stale.json()["error"]["detail"] == {"side": "campaign_item"}


# --- I4 (HTTP half) ---------------------------------------------------------------------------------------


def test_i4_the_attunement_limit_is_per_campaign_and_character(x: Two) -> None:
    k = pc(x.s, "Kestrel")
    definition = homebrew_definition(x.s, "Ring of Limits", requires_attunement=True)
    rings = [ring(x, f"Limit {n}", definition) for n in range(4)]
    for item_id in rings[:3]:
        awarded = ok(award(x.a_gm, x.a, item_id, k))
        ok(op(x.a_gm, x.a, item_id, "attune", awarded["last_event_id"], character_id=k))
    fourth = ok(award(x.a_gm, x.a, rings[3], k))
    refused = op(x.a_gm, x.a, rings[3], "attune", fourth["last_event_id"], character_id=k)
    assert refused.status_code == 409 and code(refused) == "attunement_not_allowed"
    # In B the same character holds and attunes the same item: B counts its own rows.
    b_award = ok(award(x.b_gm, x.b, rings[3], k))
    attuned = op(x.b_gm, x.b, rings[3], "attune", b_award["last_event_id"], character_id=k)
    assert attuned.status_code == 200, attuned.text
    assert rows(x, x.a, rings[3])[2] == ()


# --- I5 ---------------------------------------------------------------------------------------------------


def test_i5_containment_is_per_campaign_and_a_loop_within_one_is_refused(x: Two) -> None:
    sack, box = item(x.s, "Sack")["item_instance_id"], item(x.s, "Box")["item_instance_id"]
    make_container(x.s, sack)
    make_container(x.s, box)
    # A: the sack goes into the box. B: the box goes into the sack, which is allowed because B holds no such row.
    assert move(x.a_gm, x.a, sack, None, container_id=box).status_code == 200
    assert move(x.b_gm, x.b, box, None, container_id=sack).status_code == 200
    # Within one campaign a loop is refused, as before.
    a_box = view(x.a_gm, x.a, box)["last_event_id"]
    loop_a = move(x.a_gm, x.a, box, a_box, container_id=sack)
    assert loop_a.status_code == 400 and code(loop_a) == "item_container_invalid"
    b_sack = view(x.b_gm, x.b, sack)["last_event_id"]
    loop_b = move(x.b_gm, x.b, sack, b_sack, container_id=box)
    assert loop_b.status_code == 400 and code(loop_b) == "item_container_invalid"


# --- I6 ---------------------------------------------------------------------------------------------------


def test_i6_attuning_across_ruleset_versions_is_refused_and_everything_else_is_allowed(
    x: Two, harness: AuthoringHarness
) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = ring(x, "Dawn")  # defined under A's (and B's) pinned version
    other_version = make_ruleset_version_for_world(x.c, x.s.world_id)
    c = x.s.gm.post(
        "/campaigns",
        {
            "timeline_id": str(x.timeline),
            "ruleset_version_id": str(other_version),
            "name": "Campaign C",
            "description": None,
        },
        key=x.s.gm.fresh_key(),
    ).json()["campaign_id"]
    c_gm = harness.new_actor("C GM")
    add_member(x.c, c, c_gm.user_id, "gm")

    awarded = ok(award(c_gm, c, item_id, k, quantity=3))
    held = rows(x, c, item_id)
    refused = op(c_gm, c, item_id, "attune", awarded["last_event_id"], character_id=k)
    assert refused.status_code == 400 and code(refused) == "item_definition_version_mismatch"
    assert str(c) not in refused.text and x.a not in refused.text  # names no campaign
    assert rows(x, c, item_id) == held and not held[2]  # nothing written

    token = awarded["last_event_id"]
    for name, extra in (
        ("equip", {}),
        ("unequip", {}),
        ("damage", {"amount": 20}),
        ("repair", {"amount": 10}),
        ("consume", {"amount": 1}),
    ):
        done = ok(op(c_gm, c, item_id, name, token, **extra))
        token = done["last_event_id"]
    ok(move(c_gm, c, item_id, token, holder_entity_id=j))
    token = view(c_gm, c, item_id)[
        "last_event_id"
    ]  # the transfer route answers with its receipt only
    # An attunement row of C (seeded: C cannot attune to this item) can still be ended.
    make_campaign_item_attunement(
        x.c, uuid.UUID(c), uuid.UUID(item_id), uuid.UUID(j), attuned_world_time_id=x.now
    )
    ended = ok(op(c_gm, c, item_id, "end-attunement", token, world_time_id=Times(x.s).at(9)))
    gone = op(c_gm, c, item_id, "destroy", ended["last_event_id"])
    assert gone.status_code == 200, gone.text


# --- I7 ---------------------------------------------------------------------------------------------------


def _void(actor: Actor, cid: str, event: str):  # type: ignore[no-untyped-def]
    return actor.post_raw(
        f"/campaigns/{cid}/events/{event}/void",
        {"reason": "Recorded by mistake"},
        key=actor.fresh_key(),
    )


def test_i7_correcting_a_mixed_award_restores_a_only_and_b_cannot_correct_it(x: Two) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = item(x.s)["item_instance_id"]
    e1 = ok(
        award(
            x.a_gm,
            x.a,
            item_id,
            k,
            ownership="assign_to_holder",
            expected_ownership_event_id=None,
        )
    )
    ok(award(x.b_gm, x.b, item_id, j))  # E2: B's possession
    b_rows = rows(x, x.b, item_id)
    assert_refused_like_missing(
        x, x.b_gm, x.b, e1["event_id"]
    )  # B: preview, void and correct are 404
    assert rows(x, x.b, item_id) == b_rows

    voided = _void(x.a_gm, x.a, e1["event_id"])
    assert voided.status_code == 200, voided.text
    a_after = view(x.a_gm, x.a, item_id)
    assert (
        a_after["holder"] is None and a_after["owner"] is None
    )  # A's possession and the shared owner reverted
    assert a_after["last_event_id"] is None
    assert rows(x, x.b, item_id) == b_rows  # B untouched
    assert view(x.b_gm, x.b, item_id)["holder"]["entity_id"] == j


def test_i7_variant_a_shared_ownership_change_by_b_refuses_the_correction(x: Two) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = item(x.s)["item_instance_id"]
    e1 = ok(
        award(
            x.a_gm,
            x.a,
            item_id,
            k,
            ownership="assign_to_holder",
            expected_ownership_event_id=None,
        )
    )
    changed = _send(
        x.b_gm,
        x.b,
        item_id,
        "ownership",
        {"owner_entity_id": j, "expected_ownership_event_id": e1["ownership_last_event_id"]},
    )
    assert changed.status_code == 200, changed.text
    b_rows, a_rows = rows(x, x.b, item_id), rows(x, x.a, item_id)
    preview = x.a_gm.get(f"/campaigns/{x.a}/events/{e1['event_id']}/correction-preview").json()
    assert preview["can_correct"] is False
    reasons = {e["component"]: e["reason"] for e in preview["effects"]}
    assert reasons["item_ownership"] == "state_changed"
    assert reasons["item_state"] is None and reasons["inventory_entries.location"] is None
    refused = _void(x.a_gm, x.a, e1["event_id"])
    assert refused.status_code == 409 and code(refused) == "correction_not_reversible"
    assert rows(x, x.a, item_id) == a_rows and rows(x, x.b, item_id) == b_rows


def test_i7_ending_a_attunement_leaves_b_attunement_limit_count_and_events_unchanged(
    x: Two,
) -> None:
    k = pc(x.s, "Kestrel")
    item_id = ring(x, "Dawn")
    a_awarded = ok(award(x.a_gm, x.a, item_id, k))
    a_attuned = ok(op(x.a_gm, x.a, item_id, "attune", a_awarded["last_event_id"], character_id=k))
    b_awarded = ok(award(x.b_gm, x.b, item_id, k))
    ok(op(x.b_gm, x.b, item_id, "attune", b_awarded["last_event_id"], character_id=k))
    b_rows = rows(x, x.b, item_id)
    events_before = x.c.execute(
        text("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"), {"c": x.b}
    ).scalar_one()
    later = Times(x.s).at(9)  # an attunement ends strictly after it began (clock year 5)
    ended = ok(
        op(x.a_gm, x.a, item_id, "end-attunement", a_attuned["last_event_id"], world_time_id=later)
    )
    assert ended["attuned_to"] is None
    assert rows(x, x.b, item_id) == b_rows and b_rows[2]  # B's open attunement row, whole
    assert view(x.b_gm, x.b, item_id)["attuned_to"]["entity_id"] == k
    assert (
        x.c.execute(
            text("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"), {"c": x.b}
        ).scalar_one()
        == events_before
    )
    open_rows = x.c.execute(
        text(
            "SELECT campaign_id, count(*) FROM campaign.campaign_item_attunements "
            "WHERE character_id = :k AND broken_world_time_id IS NULL GROUP BY campaign_id"
        ),
        {"k": k},
    ).all()
    assert [(str(r[0]), r[1]) for r in open_rows] == [
        (x.b, 1)
    ]  # the limit count: A's is gone, B's is one


# --- I8 ---------------------------------------------------------------------------------------------------


def test_i8_every_reader_answers_from_the_route_campaign_only(x: Two) -> None:
    k = pc(x.s, "Kestrel")
    item_id = ring(x, "Dawn")
    awarded = ok(award(x.a_gm, x.a, item_id, k))
    ok(op(x.a_gm, x.a, item_id, "attune", awarded["last_event_id"], character_id=k))
    listed_a = x.a_gm.get(f"/campaigns/{x.a}/authoring/items").json()["items"]
    listed_b = x.b_gm.get(f"/campaigns/{x.b}/authoring/items").json()["items"]
    row_a = next(i for i in listed_a if i["item_instance_id"] == item_id)
    row_b = next(i for i in listed_b if i["item_instance_id"] == item_id)
    assert row_a["holder_name"] == "Kestrel" and row_b["holder_name"] is None
    assert x.a_gm.get(f"/campaigns/{x.a}/world/items/{item_id}").json()["quantity"] == 1
    assert x.b_gm.get(f"/campaigns/{x.b}/world/items/{item_id}").json()["quantity"] is None


def test_i8_origin_notes_follow_the_campaign_that_holds_the_item(x: Two) -> None:
    k = pc(x.s, "Kestrel")
    created = item(x.s, "Moonblade")
    item_id = created["item_instance_id"]
    x.c.execute(
        text(
            "UPDATE world.item_instances SET origin_notes = 'Cursed by the duke' WHERE item_instance_id = :i"
        ),
        {"i": item_id},
    )
    # Nobody holds it yet and A's GM authored it: A reads its notes, B does not.
    assert x.a_gm.get(f"/campaigns/{x.a}/world/items/{item_id}").json()["origin_notes"] == (
        "Cursed by the duke"
    )
    assert x.b_gm.get(f"/campaigns/{x.b}/world/items/{item_id}").json()["origin_notes"] is None
    ok(award(x.a_gm, x.a, item_id, k))
    # A holds it: A reads; B still has no row of its own, so B still does not (R7).
    assert x.a_gm.get(f"/campaigns/{x.a}/world/items/{item_id}").json()["origin_notes"] is not None
    assert x.b_gm.get(f"/campaigns/{x.b}/world/items/{item_id}").json()["origin_notes"] is None
    # Once B holds its own row, B's context includes it.
    ok(award(x.b_gm, x.b, item_id, k))
    assert x.b_gm.get(f"/campaigns/{x.b}/world/items/{item_id}").json()["origin_notes"] == (
        "Cursed by the duke"
    )


def test_i8_a_caller_without_access_gets_the_same_answer_whether_or_not_a_has_state(
    x: Two,
) -> None:
    k = pc(x.s, "Kestrel")
    held, loose = (item(x.s, n)["item_instance_id"] for n in ("Held", "Loose"))
    ok(award(x.a_gm, x.a, held, k))
    stranger = x.s.stranger
    answers = [
        stranger.get(f"/campaigns/{x.a}/authoring/items/{i}").status_code for i in (held, loose)
    ]
    assert answers[0] == answers[1] and answers[0] in (403, 404)


# --- I9 ---------------------------------------------------------------------------------------------------


def test_i9_a_keyed_replay_writes_nothing_and_the_audit_names_the_campaign_tables(x: Two) -> None:
    k = pc(x.s, "Kestrel")
    item_id = item(x.s)["item_instance_id"]
    key = x.a_gm.fresh_key()
    body = {"expected_last_event_id": None, "holder_entity_id": k, "ownership": "unchanged"}
    first = _send(x.a_gm, x.a, item_id, "award", body, key=key)
    assert first.status_code == 200, first.text
    after = (rows(x, x.a, item_id), rows(x, x.b, item_id))
    replay = _send(x.a_gm, x.a, item_id, "award", body, key=key)
    assert replay.status_code == 200 and replay.json() == replay_body(first.json())
    assert (rows(x, x.a, item_id), rows(x, x.b, item_id)) == after
    # R9: the award audits the possession row it wrote, by that row's id, with its before/after holder.
    assert audit_rows(x, first.json()["event_id"]) == [
        (
            "campaign_inventory_entries",
            possession_row_id(x, x.a, item_id),
            {"holder_entity_id": {"from": None, "to": k}},
        )
    ]
    equipped = ok(op(x.a_gm, x.a, item_id, "equip", first.json()["last_event_id"]))
    assert [t for t, _, _ in audit_rows(x, equipped["event_id"])] == ["campaign_item_state"]
    unequipped = ok(op(x.a_gm, x.a, item_id, "unequip", equipped["last_event_id"]))
    j = pc(x.s, "Jory")
    moved = ok(move(x.a_gm, x.a, item_id, unequipped["last_event_id"], holder_entity_id=j))
    assert audit_tables(x, moved["event_id"]) == ["campaign_inventory_entries"]


# --- I4 (races, committed fixtures) ------------------------------------------------------------------------


def _second_campaign(fx: Fixture, name: str) -> uuid.UUID:
    """Campaign B on A's timeline, pinned to A's ruleset version explicitly."""
    with fx.engine.begin() as setup:
        version = setup.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": fx.campaign_id},
        ).scalar_one()

        class _World:
            world_id = fx.world_id
            primary_timeline_id = fx.timeline_id
            ruleset_version_id = version
            owner_user_id = fx.owner

        return make_authored_campaign(setup, _World, timeline_id=fx.timeline_id, name=name)  # type: ignore[arg-type,return-value]


def _award(connection: Connection, fx: Fixture, campaign: uuid.UUID, item: uuid.UUID) -> None:
    award_item(
        connection,
        campaign_id=campaign,
        actor_user_id=fx.owner,
        item_instance_id=item,
        holder_entity_id=fx.holder,
        expected_last_event_id=None,
        ownership="unchanged",
        plan=fixture_plan(connection, campaign),
    )


def _attune(connection: Connection, fx: Fixture, campaign: uuid.UUID, item: uuid.UUID) -> None:
    attune_item(
        connection,
        campaign_id=campaign,
        actor_user_id=fx.owner,
        item_instance_id=item,
        character_id=fx.holder,
        expected_last_event_id=connection.execute(
            text(
                "SELECT last_event_id FROM campaign.campaign_item_state "
                "WHERE campaign_id = :c AND item_instance_id = :i"
            ),
            {"c": campaign, "i": item},
        ).scalar(),
        plan=fixture_plan(connection, campaign),
    )


def test_i4_two_concurrent_attunes_in_one_campaign_wait_on_the_advisory_lock_and_one_is_refused(
    fx: Fixture,
) -> None:
    from dnd_ai.domain.item_runtime import AttunementNotAllowedError  # noqa: PLC0415
    from tests.database.test_content_authoring_concurrency import observed_race  # noqa: PLC0415

    with fx.engine.begin() as setup:
        definition = fx.definition(setup, "Ring", attunement=True)
        rings = [fx.item(setup, f"Ring {n}", definition) for n in range(4)]
        for item in rings:
            _award(setup, fx, fx.campaign_id, item)
        for item in rings[:2]:
            _attune(setup, fx, fx.campaign_id, item)
    # The holder takes the campaign's advisory lock and holds it; the racer is observed blocked by that session.
    out = observed_race(
        fx.engine,
        lambda c: _attune(c, fx, fx.campaign_id, rings[2]),
        lambda c: _attune(c, fx, fx.campaign_id, rings[3]),
    )
    assert isinstance(out.get("error"), AttunementNotAllowedError), out
    assert (
        fx.count(
            "SELECT count(*) FROM campaign.campaign_item_attunements "
            "WHERE campaign_id = :camp AND character_id = :c AND broken_world_time_id IS NULL",
            camp=fx.campaign_id,
            c=fx.holder,
        )
        == 3
    )


def test_i4_concurrent_attunes_of_one_character_in_two_campaigns_never_wait_on_each_other(
    fx: Fixture,
) -> None:
    b = _second_campaign(fx, "Race B")
    with fx.engine.begin() as setup:
        definition = fx.definition(setup, "Ring", attunement=True)
        a_ring = fx.item(setup, "A Ring", definition)
        b_ring = fx.item(setup, "B Ring", definition)
        _award(setup, fx, fx.campaign_id, a_ring)
        _award(setup, fx, b, b_ring)
    with fx.engine.connect() as holder, fx.engine.connect() as other:
        held = holder.begin()
        _attune(holder, fx, fx.campaign_id, a_ring)  # A's advisory lock and rows, uncommitted
        racing = other.begin()
        other.execute(text("SET LOCAL lock_timeout = '2s'"))  # B must not wait at all
        _attune(other, fx, b, b_ring)
        racing.commit()
        held.commit()
    assert (
        fx.count(
            "SELECT count(*) FROM campaign.campaign_item_attunements WHERE character_id = :c",
            c=fx.holder,
        )
        == 2
    )
