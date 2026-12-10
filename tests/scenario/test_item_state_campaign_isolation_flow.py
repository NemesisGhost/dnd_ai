# ruff: noqa: F811 - the shared fixtures `x` and `harness` are imported by name, and the tests take them as arguments.
"""Cross-surface acceptance of campaign item mechanics and shared ownership, through the API (P15-C19-S02-T02).

Plan: docs/delivery/p15-c19-item-state-cutover-plan.md section 6.4 (A1-A4) and section 10.14 (criteria-to-evidence map);
rules foundations T36-T39; ADR 0021 OD-1/OD-20. Test-only: this file changes no production behavior.

Campaigns A and B share timeline T, one world, one character K and the items X and Y, each campaign pinned to the same
explicit ruleset version by the shared two-campaign fixture. Campaign C sits on a branch of T. Item mechanics (state,
possession, attunement) are per campaign; legal ownership is shared and timeline-keyed (T37).

Only behaviors that the earlier suites do not assert across surfaces are added here. Per-rule evidence stays where it is
(`tests/database/test_item_state_campaign_isolation.py`, `test_item_ownership_decoupling.py`,
`test_item_ownership_acquisition_and_destruction.py`, `test_item_ownership_token_ordering.py`):

- A1 routine campaign differences and scope: the detail, inventory, party-inventory and world reads of one journey, in A
  and in B, with A's restricted projection and a non-member's refusal.
- A2 shared ownership: the GM's change shows in B's authoring view with B's possession untouched, and a player is
  refused ownership, award and transfer with no event, row, audit or receipt written.
- A3 mixed correction and replay, plus the OD-C19-2 and DEF-023 behavior across two campaigns.
- A4 a campaign on a branch timeline writes its own ownership and mechanics without touching T's.

Material-history boundary. Acceptance here does not rely on, and does not claim, a shared material history between the
campaigns: B's missing placement of an item that A holds, and C's lack of inherited item mechanics, are the Phase 15
interim behavior documented for P16. No assertion makes an incompatible second award or an operation on a destroyed item
the intended contract.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from dnd_ai.queries.inventory import get_inventory_view, restrict_inventory_view
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.database.test_api_item_runtime import code, item
from tests.database.test_api_routes_travel import pc
from tests.database.test_event_origin_corrections import _attributions
from tests.database.test_event_origin_visibility import Two, x  # noqa: F401 - fixture
from tests.database.test_item_state_campaign_isolation import _send as send
from tests.database.test_item_state_campaign_isolation import _void as void
from tests.database.test_item_state_campaign_isolation import (
    award,
    inventory_ids,
    move,
    ok,
    op,
    ring,
    rows,
    view,
)
from tests.factories import make_timeline, make_timeline_clock

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


# --- helpers ----------------------------------------------------------------------------------------------


def ownership(x: Two, item_id: str, timeline: uuid.UUID | None = None) -> tuple[Any, ...] | None:
    """The shared ownership row of the item on one timeline, whole (the byte-identity witness)."""
    row = x.c.execute(
        text(
            "SELECT * FROM campaign.item_ownership WHERE item_instance_id = :i AND timeline_id = :t"
        ),
        {"i": item_id, "t": timeline or x.timeline},
    ).one_or_none()
    return None if row is None else tuple(row)


def footprint(x: Two, cid: str, item_id: str) -> tuple[Any, ...]:
    """What a refused request must leave alone: events, effects, mechanics, ownership, audit and receipts."""
    one = lambda sql, **p: x.c.execute(text(sql), p).scalar()  # noqa: E731
    return (
        one("SELECT count(*) FROM narrative.events WHERE campaign_id IN (:a, :b)", a=x.a, b=x.b),
        one(
            "SELECT count(*) FROM narrative.event_effects WHERE target_entity_id = :i",
            i=item_id,
        ),
        rows(x, x.a, item_id),
        rows(x, x.b, item_id),
        ownership(x, item_id),
        one("SELECT count(*) FROM audit.change_log WHERE entity_id = :i", i=item_id),
        one("SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c", c=cid),
    )


def party_items(actor: Actor, cid: str, party_id: str) -> dict[str, list[str]]:
    response = actor.get(f"/campaigns/{cid}/parties/{party_id}/inventory")
    assert response.status_code == 200, response.text
    return {
        m["character_name"]: [i["name"] for i in m["items"]] for m in response.json()["members"]
    }


def party_in(actor: Actor, cid: str, name: str) -> str:
    response = actor.post_raw(f"/campaigns/{cid}/parties", {"name": name}, key=actor.fresh_key())
    assert response.status_code == 201, response.text
    return str(response.json()["party_id"])


def put_in_party(x: Two, actor: Actor, cid: str, party_id: str, character: str) -> None:
    """Membership is timeline-keyed and the party is attached to its campaign; the member is shared."""
    version = x.c.execute(
        text("SELECT row_version FROM campaign.parties WHERE party_id = :p"), {"p": party_id}
    ).scalar_one()
    response = actor.post_raw(
        f"/campaigns/{cid}/parties/{party_id}/members",
        {
            "character_id": character,
            "effective_from_world_time_id": str(x.now),
            "expected_party_row_version": int(version),
        },
        key=actor.fresh_key(),
    )
    assert response.status_code == 201, response.text


# --- A1 ---------------------------------------------------------------------------------------------------


def test_a1_routine_mechanics_differ_by_campaign_and_every_read_answers_from_the_route_campaign(
    x: Two,
) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    shared_ring, plain = ring(x, "Dawn"), item(x.s, "Plain")["item_instance_id"]
    # The retired relations are gone: this journey runs on the campaign-keyed tables alone.
    for relation in (
        "character_state",
        "character_conditions",
        "character_resources",
        "item_state",
        "inventory_entries",
        "item_attunements",
        "character_inventory",
    ):
        assert (
            x.c.execute(text("SELECT to_regclass(:r)"), {"r": f"campaign.{relation}"}).scalar()
            is None
        )

    a_awarded = ok(award(x.a_gm, x.a, shared_ring, k, quantity=3))
    a_equipped = ok(op(x.a_gm, x.a, shared_ring, "equip", a_awarded["last_event_id"]))
    a_attuned = ok(
        op(x.a_gm, x.a, shared_ring, "attune", a_equipped["last_event_id"], character_id=k)
    )
    a_used = ok(op(x.a_gm, x.a, shared_ring, "consume", a_attuned["last_event_id"], amount=1))
    assert a_used["is_destroyed"] is False  # quantity 2 is left: the item stays live
    ok(award(x.a_gm, x.a, plain, k))
    a_view = view(x.a_gm, x.a, shared_ring)
    assert (a_view["quantity"], a_view["is_equipped"], a_view["holder"]["entity_id"]) == (
        2,
        True,
        k,
    )
    assert a_view["attuned_to"]["entity_id"] == k and a_view["owner"] is None

    # B has no placement of its own: the interim, documented limitation (P16 owns a shared material history).
    b_view = view(x.b_gm, x.b, shared_ring)
    assert (b_view["holder"], b_view["attuned_to"], b_view["last_event_id"]) == (None, None, None)
    assert (b_view["quantity"], b_view["is_equipped"]) == (1, False)

    # B routinely holds the same item differently: a permitted campaign difference, not asserted as a final contract.
    b_awarded = ok(award(x.b_gm, x.b, shared_ring, j, quantity=7))
    assert view(x.b_gm, x.b, shared_ring)["quantity"] == 7
    assert view(x.a_gm, x.a, shared_ring)["quantity"] == 2

    # Character inventories and the party inventory answer from the route campaign.
    assert shared_ring in inventory_ids(x.a_gm, x.a, k) and shared_ring not in inventory_ids(
        x.b_gm, x.b, k
    )
    assert shared_ring in inventory_ids(x.b_gm, x.b, j) and shared_ring not in inventory_ids(
        x.a_gm, x.a, j
    )
    party_a, party_b = party_in(x.a_gm, x.a, "A's company"), party_in(x.b_gm, x.b, "B's company")
    for party, actor, cid in ((party_a, x.a_gm, x.a), (party_b, x.b_gm, x.b)):
        put_in_party(x, actor, cid, party, k)
        put_in_party(x, actor, cid, party, j)
    assert party_items(x.a_gm, x.a, party_a) == {"Kestrel": ["Dawn", "Plain"], "Jory": []}
    assert party_items(x.b_gm, x.b, party_b) == {"Kestrel": [], "Jory": ["Dawn"]}
    # A's party is not readable from B's route (parties belong to a campaign).
    assert x.b_gm.get(f"/campaigns/{x.b}/parties/{party_a}/inventory").status_code == 404

    # The restricted projection is campaign-scoped too: the same holder reads A's rows in A and B's in B.
    for cid, holder, expected in ((x.a, k, 2), (x.b, j, 7)):
        restricted = restrict_inventory_view(
            get_inventory_view(
                x.c,
                holder_entity_id=uuid.UUID(holder),
                campaign_id=uuid.UUID(cid),
                expected_world_id=x.s.world_id,
                reveal_all_properties=False,
            ),
            holder_entity_id=uuid.UUID(holder),
        )
        assert [i.quantity for i in restricted if i.item_instance_id == uuid.UUID(shared_ring)] == [
            expected
        ]
    assert (
        restrict_inventory_view(
            get_inventory_view(
                x.c,
                holder_entity_id=uuid.UUID(k),
                campaign_id=uuid.UUID(x.b),
                expected_world_id=x.s.world_id,
                reveal_all_properties=False,
            ),
            holder_entity_id=uuid.UUID(k),
        )
        == ()
    )

    # Stale mechanical tokens are campaign-specific: B's token does not work in A and A's does not work in B.
    stale = op(x.a_gm, x.a, shared_ring, "unequip", b_awarded["last_event_id"])
    assert stale.status_code == 409 and code(stale) == "stale_write"
    assert stale.json()["error"]["detail"] == {"side": "campaign_item"}

    # Authorization and disclosure: a non-member is refused A's authoring detail, the same as an unknown item.
    stranger = x.s.stranger
    unknown = stranger.get(f"/campaigns/{x.a}/authoring/items/{uuid.uuid4()}").status_code
    assert stranger.get(f"/campaigns/{x.a}/authoring/items/{shared_ring}").status_code == unknown
    # A's player cannot read the editing views or A's party inventory, and gets nothing B-side.
    assert x.s.player.get(f"/campaigns/{x.a}/authoring/items/{shared_ring}").status_code == 403
    assert x.s.player.get(f"/campaigns/{x.a}/parties/{party_a}/inventory").status_code == 403
    assert x.s.player.get(f"/campaigns/{x.b}/parties/{party_b}/inventory").status_code in (403, 404)

    # Attribution: each mechanical effect carries its own campaign; B's rows are whole after A's later writes.
    b_rows = rows(x, x.b, shared_ring)
    ok(op(x.a_gm, x.a, shared_ring, "damage", a_used["last_event_id"], amount=20))
    assert rows(x, x.b, shared_ring) == b_rows
    for event, campaign in ((a_awarded["event_id"], x.a), (b_awarded["event_id"], x.b)):
        attributed = {str(r[1]) for r in _attributions(x, event) if r[1] is not None}
        assert attributed == {campaign}


# --- A2 ---------------------------------------------------------------------------------------------------


def test_a2_a_gm_ownership_change_is_shared_and_a_player_cannot_change_title(x: Two) -> None:
    k = pc(x.s, "Kestrel")
    item_id = item(x.s, "Heirloom")["item_instance_id"]
    held = ok(award(x.a_gm, x.a, item_id, k))
    b_before = (rows(x, x.b, item_id), view(x.b_gm, x.b, item_id)["owner"])
    assert b_before[1] is None
    a_rows = rows(x, x.a, item_id)

    changed = send(
        x.a_gm,
        x.a,
        item_id,
        "ownership",
        {"owner_entity_id": k, "expected_ownership_event_id": None},
    )
    assert changed.status_code == 200, changed.text
    # B's authorized authoring view shows the new owner; its own mechanical rows are untouched, so are A's.
    assert view(x.b_gm, x.b, item_id)["owner"]["entity_id"] == k
    assert rows(x, x.b, item_id) == b_before[0] and rows(x, x.a, item_id) == a_rows
    assert view(x.a_gm, x.a, item_id)["last_event_id"] == held["last_event_id"]

    # A's player, who may read nothing editable, is refused the three title-bearing writes and nothing is written.
    j = pc(x.s, "Jory")
    owner_token = view(x.a_gm, x.a, item_id)["ownership_last_event_id"]
    before = footprint(x, x.a, item_id)
    token = held["last_event_id"]
    refusals = (
        send(
            x.s.player,
            x.a,
            item_id,
            "ownership",
            {"owner_entity_id": j, "expected_ownership_event_id": owner_token},
        ),
        award(
            x.s.player,
            x.a,
            item_id,
            j,
            token,
            ownership="assign_to_holder",
            expected_ownership_event_id=owner_token,
        ),
        move(
            x.s.player,
            x.a,
            item_id,
            token,
            holder_entity_id=j,
            ownership="assign_to_holder",
            expected_ownership_event_id=owner_token,
        ),
    )
    for refused in refusals:
        assert refused.status_code in (403, 404), refused.text
    assert footprint(x, x.a, item_id) == before
    assert view(x.a_gm, x.a, item_id)["owner"]["entity_id"] == k


# --- A3 ---------------------------------------------------------------------------------------------------


def test_a3_a_sibling_routine_write_does_not_stale_the_origin_and_a_shared_change_makes_it_atomic(
    x: Two,
) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = ring(x, "Dusk")
    key = x.a_gm.fresh_key()
    body = {
        "expected_last_event_id": None,
        "holder_entity_id": k,
        "ownership": "assign_to_holder",
        "expected_ownership_event_id": None,
    }
    mixed = send(x.a_gm, x.a, item_id, "award", body, key=key)
    assert mixed.status_code == 200, mixed.text
    event = mixed.json()["event_id"]
    # Keyed replay: the receipt returns and nothing more is written.
    after = footprint(x, x.a, item_id)
    again = send(x.a_gm, x.a, item_id, "award", body, key=key)
    assert again.status_code == 200 and again.json()["event_id"] == event
    assert footprint(x, x.a, item_id) == after

    # A sibling campaign's routine mechanical writes do not stale A's origin token or the correction.
    ok(award(x.b_gm, x.b, item_id, j, quantity=4))
    ok(op(x.b_gm, x.b, item_id, "equip", view(x.b_gm, x.b, item_id)["last_event_id"]))
    assert view(x.a_gm, x.a, item_id)["last_event_id"] == mixed.json()["last_event_id"]
    preview = x.a_gm.get(f"/campaigns/{x.a}/events/{event}/correction-preview").json()
    assert preview["can_correct"] is True

    # Correcting A's mixed award restores A's possession and the shared title; B's rows are whole.
    b_rows = rows(x, x.b, item_id)
    voided = void(x.a_gm, x.a, event)
    assert voided.status_code == 200, voided.text
    restored = view(x.a_gm, x.a, item_id)
    assert restored["holder"] is None and restored["owner"] is None
    assert rows(x, x.b, item_id) == b_rows


def test_a3_destroyed_item_keeps_its_legal_owner_across_campaigns_and_the_title_stays_changeable(
    x: Two,
) -> None:
    """OD-C19-2: destruction is campaign-local mechanics and never changes shared legal ownership."""
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = item(x.s, "Doomed")["item_instance_id"]
    awarded = ok(
        award(
            x.a_gm, x.a, item_id, k, ownership="assign_to_holder", expected_ownership_event_id=None
        )
    )
    destroyed = ok(op(x.a_gm, x.a, item_id, "destroy", awarded["last_event_id"]))
    assert destroyed["is_destroyed"] is True and destroyed["owner"]["entity_id"] == k
    # Destruction in A does not mark B's view destroyed, and does not move the shared owner.
    b_view = view(x.b_gm, x.b, item_id)
    assert b_view["is_destroyed"] is False and b_view["owner"]["entity_id"] == k
    # Ordinary mechanical operations on A's destroyed item are refused; nothing is written.
    before = footprint(x, x.a, item_id)
    refused = op(x.a_gm, x.a, item_id, "equip", destroyed["last_event_id"])
    assert refused.status_code == 409 and code(refused) == "item_destroyed"
    assert footprint(x, x.a, item_id) == before
    # An explicit ownership change is still legal, from either campaign, and the item stays destroyed.
    changed = send(
        x.b_gm,
        x.b,
        item_id,
        "ownership",
        {
            "owner_entity_id": j,
            "expected_ownership_event_id": view(x.b_gm, x.b, item_id)["ownership_last_event_id"],
        },
    )
    assert changed.status_code == 200, changed.text
    now = view(x.a_gm, x.a, item_id)
    assert now["is_destroyed"] is True and now["owner"]["entity_id"] == j
    assert now["last_event_id"] == destroyed["last_event_id"]


def test_a3_correcting_an_award_restores_the_previous_acquisition_time_including_null(
    x: Two,
) -> None:
    """DEF-023 across campaigns: the restored time is the prior time (null stays null), B's change staling it refuses."""
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = item(x.s, "Keepsake")["item_instance_id"]
    ok(
        send(
            x.a_gm,
            x.a,
            item_id,
            "ownership",
            {"owner_entity_id": k, "expected_ownership_event_id": None},
        )
    )
    previous = ownership(x, item_id)
    assert previous is not None
    reassign = ok(
        award(
            x.a_gm,
            x.a,
            item_id,
            j,
            ownership="assign_to_holder",
            expected_ownership_event_id=view(x.a_gm, x.a, item_id)["ownership_last_event_id"],
        )
    )
    assert view(x.a_gm, x.a, item_id)["owner"]["entity_id"] == j
    voided = void(x.a_gm, x.a, reassign["event_id"])
    assert voided.status_code == 200, voided.text
    restored = ownership(x, item_id)
    # Owner and acquisition time are the prior values (the row's own update stamps legitimately move).
    assert restored is not None and restored[1:3] == previous[1:3]
    assert view(x.b_gm, x.b, item_id)["owner"]["entity_id"] == k


# --- A4 ---------------------------------------------------------------------------------------------------


def test_a4_a_branch_campaign_writes_its_own_ownership_and_mechanics_without_touching_the_parent(
    x: Two,
) -> None:
    k, j = pc(x.s, "Kestrel"), pc(x.s, "Jory")
    item_id = item(x.s, "Banner")["item_instance_id"]
    ok(
        award(
            x.a_gm, x.a, item_id, k, ownership="assign_to_holder", expected_ownership_event_id=None
        )
    )
    branch = make_timeline(
        x.c,
        x.s.world_id,
        "Branch",
        parent_timeline_id=x.timeline,
        branch_world_time_id=x.now,
    )
    make_timeline_clock(
        x.c, branch, x.now
    )  # the branch's own effective clock, as a running campaign has
    _ruleset, version = dnd5e_ids(x.c)
    created = x.a_gm.post_raw(
        "/campaigns",
        {
            "timeline_id": str(branch),
            "ruleset_version_id": str(version),
            "name": "Campaign C",
            "description": None,
        },
        key=x.a_gm.fresh_key(),
    )
    assert created.status_code == 201, created.text
    cid, c_gm = str(created.json()["campaign_id"]), x.a_gm  # the creator holds the owner role in C

    parent_snapshot = (rows(x, x.a, item_id), rows(x, x.b, item_id), ownership(x, item_id))
    # No inherited item mechanics: C reads defaults (the Phase 15 implementation; material inheritance is P16's).
    c_view = view(c_gm, cid, item_id)
    assert c_view["holder"] is None and c_view["last_event_id"] is None

    c_awarded = ok(award(c_gm, cid, item_id, j, quantity=5))
    ok(op(c_gm, cid, item_id, "equip", c_awarded["last_event_id"]))
    changed = send(
        c_gm, cid, item_id, "ownership", {"owner_entity_id": j, "expected_ownership_event_id": None}
    )
    assert changed.status_code == 200, changed.text
    # T's rows, T's ownership and A's and B's views are exactly as before; C's own writes are real.
    assert (rows(x, x.a, item_id), rows(x, x.b, item_id), ownership(x, item_id)) == parent_snapshot
    assert view(x.a_gm, x.a, item_id)["owner"]["entity_id"] == k
    assert view(x.b_gm, x.b, item_id)["owner"]["entity_id"] == k
    own = view(c_gm, cid, item_id)
    assert (own["quantity"], own["is_equipped"], own["owner"]["entity_id"]) == (5, True, j)
    assert ownership(x, item_id, branch) is not None
