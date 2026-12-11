# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C20 cross-slice acceptance (plan §5, X1 to X6): one controller across hit points, temporary hit points,
resources, designated conditions, equipment and attunement.

The slice suites (`tests/database/test_controller_hit_points.py`, `test_controller_resources.py`,
`test_controller_conditions.py`, `test_self_manageable_conditions.py`, `test_controller_items.py` and their race files)
prove each intent in depth. This module proves only the handoffs and the combined invariants. It uses one composed
fixture: one clock; the NPC's hit points and a tracked resource in campaign A. It also holds a condition that the
campaign GM (who lacks `access.manage`) designated through the real route, and a plain sword and a fully identified
attunement ring that the NPC holds directly. Campaign B is on the same timeline and pinned explicitly at creation to A's
ruleset version. It has its own rows for the same NPC. Every request is real HTTP; controllers are real
control-assignment rows; revocation goes through the real revoke route.
"""

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from dnd_ai.api.app import create_app
from dnd_ai.domain.controller_operations import CONTROLLER_OPERATIONS
from tests.database.test_campaign_owner_gate import (  # noqa: F401 - fixtures used by name
    Gate,
    client_factory,
    g,
)
from tests.database.test_character_public_profile_api import body, code, error_code
from tests.database.test_character_public_profile_restrictions import npc  # noqa: F401 - fixture
from tests.database.test_character_reveal_delegation import (  # noqa: F401 - fixtures used by name
    Members,
    m,
)
from tests.database.test_controller_hit_points import assert_refusal_body, controller
from tests.database.test_controller_items import item_rows, ownership_rows, token_of
from tests.database.test_player_profile_controller_edit import (  # noqa: F401 - the autouse fixture
    _tidy_assignments,
    assign,
    person,
)
from tests.database.test_self_manageable_conditions import designate
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_character_resource,
    make_campaign_character_state,
    make_campaign_inventory_entry,
    make_campaign_membership,
    make_condition,
    make_item_definition,
    make_item_identification,
    make_item_instance,
    make_membership_role,
    make_resource_definition,
    make_resource_grant,
    make_timeline_clock,
    make_world_time,
)
from tests.http_race_support import new_key
from tests.scenario.phase15_route_manifest import C20_CONTROLLER_ROUTES

pytestmark = pytest.mark.scenario

Factory = Callable[[uuid.UUID], TestClient]

# The nine intents in the order X1 makes them, with the audit command each writes.
NINE = (
    ("adjust_hit_points", "controller_adjust_hit_points"),
    ("set_temporary_hit_points", "controller_set_temporary_hit_points"),
    ("adjust_character_resource", "controller_adjust_character_resource"),
    ("apply_character_condition", "controller_apply_character_condition"),
    ("remove_character_condition", "controller_remove_character_condition"),
    ("equip_item", "controller_equip_item"),
    ("unequip_item", "controller_unequip_item"),
    ("attune_item", "controller_attune_item"),
    ("end_item_attunement", "controller_end_item_attunement"),
)


@dataclass
class Cross:
    npc: uuid.UUID
    version: uuid.UUID
    now: uuid.UUID
    ki: uuid.UUID
    prone: uuid.UUID
    sword: uuid.UUID
    ring: uuid.UUID
    partial_ring: uuid.UUID
    other: uuid.UUID  # campaign B


@pytest.fixture
def cx(
    postgres_engine: Engine, client_factory: Factory, g: Gate, m: Members, npc: uuid.UUID
) -> Iterator[Cross]:
    tag = uuid.uuid4().hex[:6]
    with postgres_engine.begin() as connection:
        version = g.ruleset_version_id
        assert (
            connection.execute(
                text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
                {"c": g.campaign_id},
            ).scalar_one()
            == version
        )  # campaign A was created with this version (Gate pins it at creation)
        now = make_world_time(connection, g.world_id, 50)
        make_timeline_clock(connection, g.timeline_id, now)
        ki = make_resource_definition(connection, version, f"ki_{tag}")
        prone = make_condition(connection, version, f"prone_{tag}")
        plain = make_item_definition(connection, version, requires_attunement=False)
        attunable = make_item_definition(
            connection, version, requires_attunement=True, properties={"secret": "hums"}
        )

        def hold(campaign: uuid.UUID, item: uuid.UUID) -> None:
            make_campaign_inventory_entry(connection, campaign, item, holder_entity_id=npc)

        sword = make_item_instance(connection, g.world_id, plain, name="Sword")
        ring = make_item_instance(connection, g.world_id, attunable, name="Ring")
        partial_ring = make_item_instance(connection, g.world_id, attunable, name="Dim Ring")
        for item in (sword, ring, partial_ring):
            hold(g.campaign_id, item)
        for item, level in (
            (sword, "fully_identified"),
            (ring, "fully_identified"),
            (partial_ring, "partially_identified"),
        ):
            make_item_identification(
                connection, g.timeline_id, item, npc, identification_level=level
            )
        make_campaign_character_state(
            connection, g.campaign_id, npc, current_hit_points=10, maximum_hit_points=20
        )
        make_campaign_character_resource(
            connection, g.campaign_id, npc, ki, current_amount=3, maximum_amount=7
        )
        # Campaign B: same timeline, pinned explicitly at creation, then made active with its owners.
        other = make_campaign(
            connection,
            g.timeline_id,
            "C20 Campaign B",
            ruleset_version_id=version,
            lifecycle_status_code="pending",
        )
        for owner in (g.o1_user_id, g.o2_user_id):
            make_membership_role(
                connection, make_campaign_membership(connection, other, owner), g.owner_role_id
            )
        connection.execute(
            text(
                "UPDATE campaign.campaigns SET lifecycle_status_id = "
                "(SELECT lifecycle_status_id FROM core.lifecycle_statuses WHERE code = 'active') "
                "WHERE campaign_id = :c"
            ),
            {"c": other},
        )
        make_campaign_character_state(
            connection, other, npc, current_hit_points=10, maximum_hit_points=20
        )
        make_campaign_character_resource(
            connection, other, npc, ki, current_amount=3, maximum_amount=7
        )
        hold(other, ring)
        # The designating GM holds canon.edit through the template role but not access.manage.
        held = set(
            connection.execute(
                text(
                    "SELECT c.code FROM security.role_capabilities rc "
                    "JOIN security.capabilities c ON c.capability_id = rc.capability_id "
                    "WHERE rc.role_id = :r"
                ),
                {"r": m.gm_template_id},
            ).scalars()
        )
        assert "canon.edit" in held and "access.manage" not in held, held
    designated = designate(client_factory, g, prone, user=m.gm_user_id)
    assert code(designated) == 200, designated.text
    yield Cross(
        npc=npc,
        version=version,
        now=now,
        ki=ki,
        prone=prone,
        sword=sword,
        ring=ring,
        partial_ring=partial_ring,
        other=other,
    )
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        params: dict[str, Any] = {"t": g.timeline_id, "items": [sword, ring, partial_ring]}
        campaigns = "SELECT campaign_id FROM campaign.campaigns WHERE timeline_id = :t"
        events = f"SELECT event_id FROM narrative.events WHERE campaign_id IN ({campaigns})"
        for sql in (
            f"DELETE FROM campaign.event_effect_attributions WHERE event_id IN ({events})",
            f"DELETE FROM narrative.event_participants WHERE event_id IN ({events})",
            f"DELETE FROM narrative.event_effects WHERE event_id IN ({events})",
            f"DELETE FROM narrative.events WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM security.idempotent_requests WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM security.membership_character_relationships WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_item_attunements WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_item_state WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_inventory_entries WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_character_conditions WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_self_manageable_conditions WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_character_resources WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_character_state WHERE campaign_id IN ({campaigns})",
            "DELETE FROM campaign.item_ownership WHERE item_instance_id = ANY(:items)",
            "DELETE FROM knowledge.item_identification WHERE item_instance_id = ANY(:items)",
            "DELETE FROM world.item_instances WHERE item_instance_id = ANY(:items)",
            "DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t",
        ):
            cleanup.execute(text(sql), params)  # noqa: S608
        cleanup.execute(
            text("DELETE FROM rules.resource_definitions WHERE resource_definition_id = :k"),
            {"k": ki},
        )
        cleanup.execute(text("DELETE FROM rules.conditions WHERE condition_id = :c"), {"c": prone})


# --- requests --------------------------------------------------------------------------------------------------------


def _post(
    factory: Factory, user: uuid.UUID, target: str, payload: dict[str, Any], key: str | None
) -> Any:
    headers = {"Idempotency-Key": key} if key else {}
    with factory(user) as client:
        return client.post(target, json=payload, headers=headers)


def _base(g: Gate, cx: Cross, campaign: uuid.UUID | None) -> str:
    return f"/campaigns/{campaign or g.campaign_id}/characters/{cx.npc}/controller"


def intent(
    factory: Factory,
    engine: Engine,
    user: uuid.UUID,
    g: Gate,
    cx: Cross,
    operation: str,
    *,
    campaign: uuid.UUID | None = None,
    key: str | None = None,
    expected_temporary: int = 0,
) -> Any:
    """One controller intent with the payload a fresh read would give (item tokens are read from the route campaign)."""
    base = _base(g, cx, campaign)
    route_campaign = campaign or g.campaign_id
    item_action = {
        "equip_item": (cx.sword, "equip"),
        "unequip_item": (cx.sword, "unequip"),
        "attune_item": (cx.ring, "attune"),
        "end_item_attunement": (cx.ring, "end-attunement"),
    }
    if operation in item_action:
        item, action = item_action[operation]
        token = token_of(engine, route_campaign, item)
        return _post(
            factory, user, f"{base}/items/{item}/{action}", {"expected_last_event_id": token}, key
        )
    target, payload = {
        "adjust_hit_points": ("hit-points", {"delta": -3}),
        "set_temporary_hit_points": (
            "temporary-hit-points",
            {"temporary_hit_points": 5, "expected_temporary_hit_points": expected_temporary},
        ),
        "adjust_character_resource": (
            "resources",
            {"resource_definition_id": str(cx.ki), "delta": -1},
        ),
        "apply_character_condition": ("conditions", {"condition_id": str(cx.prone)}),
        "remove_character_condition": (f"conditions/{cx.prone}/remove", {}),
    }[operation]
    return _post(factory, user, f"{base}/{target}", payload, key)


def move_clock(engine: Engine, g: Gate, key: int) -> uuid.UUID:
    with engine.begin() as connection:
        later = make_world_time(connection, g.world_id, key)
        connection.execute(
            text(
                "UPDATE campaign.timeline_clocks SET current_world_time_id = :w WHERE timeline_id = :t"
            ),
            {"w": later, "t": g.timeline_id},
        )
    return later


def all_nine(
    factory: Factory, engine: Engine, user: uuid.UUID, g: Gate, cx: Cross
) -> dict[str, Any]:
    """The nine changes in order. Ending attunement needs a later clock than the attunement (EQ3)."""
    responses: dict[str, Any] = {}
    for operation, _ in NINE:
        if operation == "end_item_attunement":
            move_clock(engine, g, 51)
        responses[operation] = intent(factory, engine, user, g, cx, operation, key=new_key())
        assert code(responses[operation]) == 200, (operation, responses[operation].text)
    return responses


def read(
    factory: Factory, user: uuid.UUID, g: Gate, cx: Cross, campaign: uuid.UUID | None = None
) -> Any:
    with factory(user) as client:
        return client.get(f"/campaigns/{campaign or g.campaign_id}/characters/{cx.npc}")


def inventory(
    factory: Factory, user: uuid.UUID, g: Gate, cx: Cross, campaign: uuid.UUID | None = None
) -> Any:
    with factory(user) as client:
        return client.get(f"/campaigns/{campaign or g.campaign_id}/characters/{cx.npc}/inventory")


def mechanics(data: dict[str, Any]) -> dict[str, Any]:
    """The mechanical part of a character read, for before/after comparisons."""
    return {
        "hp": (
            data["current_hit_points"],
            data["maximum_hit_points"],
            data["temporary_hit_points"],
        ),
        "death": (
            data["death_save_successes"],
            data["death_save_failures"],
            data["exhaustion_level"],
        ),
        "location": data["current_location_id"],
        "lifecycle": (data["canon_status"], data["lifecycle_status"]),
        "conditions": sorted(c["condition_id"] for c in data["conditions"] or []),
        "resources": sorted(
            (r["resource_definition_id"], r["current_amount"], r["maximum_amount"])
            for r in data["resources"] or []
        ),
    }


def campaign_rows(engine: Engine, campaign: uuid.UUID, character: uuid.UUID) -> dict[str, Any]:
    """Everything a controller intent could write in one campaign, as text: the character's state, resource and
    condition rows, the item rows, and the campaign's events, effects, attributions and receipts."""
    with engine.connect() as connection:

        def scalar(sql: str) -> Any:
            return connection.execute(text(sql), {"c": campaign, "k": character}).scalar_one()

        def rows(table: str, order: str) -> str:
            return str(
                scalar(
                    f"SELECT coalesce(json_agg(row_to_json(r) ORDER BY {order})::text, '') "  # noqa: S608
                    f"FROM campaign.{table} r WHERE campaign_id = :c AND character_id = :k"
                )
            )

        counts = {
            "events": scalar("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"),
            "effects": scalar(
                "SELECT count(*) FROM narrative.event_effects f JOIN narrative.events e "
                "ON e.event_id = f.event_id WHERE e.campaign_id = :c"
            ),
            "attributions": scalar(
                "SELECT count(*) FROM campaign.event_effect_attributions WHERE campaign_id = :c"
            ),
            "receipts": scalar(
                "SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c"
            ),
            "state": rows("campaign_character_state", "character_id"),
            "resources": rows("campaign_character_resources", "resource_definition_id"),
            "conditions": rows("campaign_character_conditions", "condition_id"),
        }
    return {**counts, **item_rows(engine, campaign)}


def audit_count(engine: Engine, g: Gate) -> int:
    with engine.connect() as connection:
        return int(
            connection.execute(
                text("SELECT count(*) FROM audit.change_log WHERE world_id = :w"), {"w": g.world_id}
            ).scalar_one()
        )


def controller_audit(engine: Engine, g: Gate) -> list[str]:
    """The controller intents' audit command names, each listed once, in first-write order."""
    with engine.connect() as connection:
        names = connection.execute(
            text(
                "SELECT command_name FROM audit.change_log WHERE world_id = :w "
                "AND command_name LIKE 'controller\\_%' ORDER BY change_log_id"
            ),
            {"w": g.world_id},
        ).scalars()
        return list(dict.fromkeys(str(n) for n in names))


def attributions_in(
    engine: Engine, campaign: uuid.UUID
) -> list[tuple[uuid.UUID, str, uuid.UUID, uuid.UUID]]:
    """(effect target, basis, authorizing user, event campaign) of every attribution stored in `campaign`."""
    with engine.connect() as connection:
        return [
            (r[0], str(r[1]), r[2], r[3])
            for r in connection.execute(
                text("""
                    SELECT f.target_entity_id, b.code, a.authorized_by_user_id, e.campaign_id
                    FROM campaign.event_effect_attributions a
                    JOIN narrative.event_effects f ON f.event_effect_id = a.event_effect_id
                    JOIN narrative.events e ON e.event_id = f.event_id
                    JOIN campaign.effect_attribution_bases b
                      ON b.effect_attribution_basis_id = a.effect_attribution_basis_id
                    WHERE a.campaign_id = :c
                    ORDER BY e.created_at, a.recorded_at
                """),
                {"c": campaign},
            )
        ]


def revoke(factory: Factory, g: Gate, assignment: uuid.UUID) -> None:
    with factory(g.o1_user_id) as client:
        response = client.post(
            f"/campaigns/{g.campaign_id}/control-assignments/{assignment}/revoke",
            json={"reason": "the table changed"},
        )
    assert code(response) == 200 and body(response)["revoked"] is True, response.text


def refuse_all(
    factory: Factory,
    engine: Engine,
    user: uuid.UUID,
    g: Gate,
    cx: Cross,
    expected: tuple[int, str] | None,
) -> None:
    """Every intent is refused with a structured, non-disclosing body and leaves no trace in either campaign."""
    before = (campaign_rows(engine, g.campaign_id, cx.npc), campaign_rows(engine, cx.other, cx.npc))
    audit = audit_count(engine, g)
    with engine.connect() as connection:
        values = connection.execute(
            text(
                "SELECT current_hit_points, maximum_hit_points, temporary_hit_points "
                "FROM campaign.campaign_character_state WHERE campaign_id = :c AND character_id = :k"
            ),
            {"c": g.campaign_id, "k": cx.npc},
        ).one()
    for operation, _ in NINE:
        response = intent(factory, engine, user, g, cx, operation, key=new_key())
        if expected is None:
            assert code(response) in (403, 404), (operation, response.text)
        else:
            assert (code(response), error_code(response)) == expected, (operation, response.text)
        assert_refusal_body(response, code(response), (values[0], values[1], values[2]))
    assert (
        campaign_rows(engine, g.campaign_id, cx.npc),
        campaign_rows(engine, cx.other, cx.npc),
    ) == before
    assert audit_count(engine, g) == audit


# --- X1: one controller, all nine, attributed to A; B unchanged -----------------------------------------------------


def test_x1_one_controller_makes_all_nine_changes_attributed_to_a_and_campaign_b_is_untouched(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cx: Cross
) -> None:
    user, _ = controller(postgres_engine, g, cx.npc, "X1")
    b_before = campaign_rows(postgres_engine, cx.other, cx.npc)
    b_read_before = mechanics(body(read(client_factory, g.o1_user_id, g, cx, cx.other)))
    all_nine(client_factory, postgres_engine, user, g, cx)
    # A: the combined end state
    after = mechanics(body(read(client_factory, user, g, cx)))
    assert after["hp"] == (7, 20, 5)
    assert after["resources"] == [(str(cx.ki), 2, 7)]
    assert after["conditions"] == []  # applied, then removed
    rows = {r["item_instance_id"]: r for r in body(inventory(client_factory, user, g, cx))}
    assert rows[str(cx.sword)]["is_equipped"] is False and rows[str(cx.ring)]["is_attuned"] is False
    # every change is attributed to the submitting controller in A, authorized at write, never to the GM or an owner
    attributions = attributions_in(postgres_engine, g.campaign_id)
    assert {a[2] for a in attributions} == {user}
    assert {a[1] for a in attributions} == {"authorized_at_write"}
    assert {a[3] for a in attributions} == {g.campaign_id}
    assert {a[0] for a in attributions} == {cx.npc, cx.sword, cx.ring}
    assert controller_audit(postgres_engine, g) == [audit for _, audit in NINE]
    # B, on the same timeline: no row, event, attribution or receipt changed, and its read is the same
    assert campaign_rows(postgres_engine, cx.other, cx.npc) == b_before
    assert attributions_in(postgres_engine, cx.other) == []
    assert mechanics(body(read(client_factory, g.o1_user_id, g, cx, cx.other))) == b_read_before
    # replay while in control: the stored receipt, and nothing new in either campaign
    a_before = campaign_rows(postgres_engine, g.campaign_id, cx.npc)
    key = new_key()
    first = intent(client_factory, postgres_engine, user, g, cx, "adjust_hit_points", key=key)
    assert code(first) == 200, first.text
    a_after_first = campaign_rows(postgres_engine, g.campaign_id, cx.npc)
    again = intent(client_factory, postgres_engine, user, g, cx, "adjust_hit_points", key=key)
    assert code(again) == 200 and body(again) == body(first)
    assert campaign_rows(postgres_engine, g.campaign_id, cx.npc) == a_after_first != a_before
    assert campaign_rows(postgres_engine, cx.other, cx.npc) == b_before


# --- X2: revocation refuses every intent and empties the read -------------------------------------------------------


def test_x2_after_revocation_every_intent_is_refused_and_the_read_lists_none(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cx: Cross
) -> None:
    user, membership = person(postgres_engine, g, "X2")
    assignment = assign(postgres_engine, g, membership, cx.npc, "primary_controller")
    key = new_key()
    first = intent(client_factory, postgres_engine, user, g, cx, "adjust_hit_points", key=key)
    assert code(first) == 200, first.text
    assert body(read(client_factory, user, g, cx))["controller_operations"] == sorted(
        CONTROLLER_OPERATIONS
    )
    revoke(client_factory, g, assignment)
    refuse_all(client_factory, postgres_engine, user, g, cx, None)
    after = read(client_factory, user, g, cx)
    if code(after) == 200:
        assert body(after)["controller_operations"] == []
    # the receipt stored while in control is not replayed after revocation
    before = campaign_rows(postgres_engine, g.campaign_id, cx.npc)
    replay = intent(client_factory, postgres_engine, user, g, cx, "adjust_hit_points", key=key)
    assert code(replay) in (403, 404) and "event_id" not in replay.text, replay.text
    assert campaign_rows(postgres_engine, g.campaign_id, cx.npc) == before


# --- X3: a co-controller keeps all nine after the primary is revoked ------------------------------------------------


def test_x3_a_co_controller_keeps_all_nine_after_the_primary_is_revoked(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cx: Cross
) -> None:
    primary_user, primary_membership = person(postgres_engine, g, "X3p")
    primary = assign(postgres_engine, g, primary_membership, cx.npc, "primary_controller")
    co, _ = controller(postgres_engine, g, cx.npc, "X3c", "co_controller")
    revoke(client_factory, g, primary)
    refuse_all(client_factory, postgres_engine, primary_user, g, cx, None)
    all_nine(client_factory, postgres_engine, co, g, cx)
    assert {a[2] for a in attributions_in(postgres_engine, g.campaign_id)} == {co}
    assert body(read(client_factory, co, g, cx))["controller_operations"] == sorted(
        CONTROLLER_OPERATIONS
    )


# --- X4: a deny of character.edit_mechanical_state blocks all nine, not the reads -----------------------------------


def test_x4_a_mechanical_state_deny_blocks_all_nine_and_leaves_the_reads(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cx: Cross
) -> None:
    user, membership = controller(postgres_engine, g, cx.npc, "X4")
    read_before = body(read(client_factory, user, g, cx))
    inventory_before = body(inventory(client_factory, user, g, cx))
    with postgres_engine.begin() as connection:
        make_resource_grant(
            connection,
            g.campaign_id,
            lookup_id(
                connection,
                "security",
                "capabilities",
                "capability_id",
                "character.edit_mechanical_state",
            ),
            grantee_campaign_membership_id=membership,
            character_id=cx.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    refuse_all(client_factory, postgres_engine, user, g, cx, (403, "controller_operation_denied"))
    denied_read = read(client_factory, user, g, cx)
    assert code(denied_read) == 200
    assert mechanics(body(denied_read)) == mechanics(read_before)
    assert body(denied_read)["controller_operations"] == []
    assert body(inventory(client_factory, user, g, cx)) == inventory_before


# --- X5: the operation inventory and the affordances -----------------------------------------------------------------


def test_x5_the_read_lists_exactly_the_nine_codes_and_the_inventory_matches_the_routes(
    client_factory: Factory, postgres_engine: Engine, g: Gate, m: Members, cx: Cross
) -> None:
    # The inventory, derived rather than assumed: the allow-list, the intents this module drives, the app's
    # controller routes and the phase-15 route manifest all agree.
    assert {op for op, _ in NINE} == CONTROLLER_OPERATIONS
    app_routes = {
        (method.upper(), path)
        for path, operations in create_app().openapi()["paths"].items()
        if "/controller/" in path
        for method in operations
    }
    assert app_routes == C20_CONTROLLER_ROUTES
    assert len(C20_CONTROLLER_ROUTES) == len(CONTROLLER_OPERATIONS) == 9
    user, _ = controller(postgres_engine, g, cx.npc, "X5")
    plain, _ = person(postgres_engine, g, "X5plain")
    assert body(read(client_factory, user, g, cx))["controller_operations"] == sorted(
        CONTROLLER_OPERATIONS
    )
    for who in (g.o1_user_id, m.gm_user_id, plain):
        response = read(client_factory, who, g, cx)
        if code(response) == 200:
            assert body(response)["controller_operations"] == [], who
    # Not a controller in B: nothing offered there, even to the A controller's user if B ever admits them.
    b_read = read(client_factory, g.o1_user_id, g, cx, cx.other)
    assert code(b_read) == 200 and body(b_read)["controller_operations"] == []
    # The attunement affordance: shown for the directly held, fully identified ring only.
    rows = {r["item_instance_id"]: r for r in body(inventory(client_factory, user, g, cx))}
    assert rows[str(cx.ring)]["requires_attunement"] is True
    assert rows[str(cx.sword)]["requires_attunement"] is False
    assert rows[str(cx.partial_ring)]["requires_attunement"] is None
    before = campaign_rows(postgres_engine, g.campaign_id, cx.npc)
    partial = _post(
        client_factory,
        user,
        f"{_base(g, cx, None)}/items/{cx.partial_ring}/attune",
        {"expected_last_event_id": None},
        None,
    )
    sword = _post(
        client_factory,
        user,
        f"{_base(g, cx, None)}/items/{cx.sword}/attune",
        {"expected_last_event_id": None},
        None,
    )
    assert (code(partial), error_code(partial)) == (409, "attunement_not_allowed")
    assert {k: v for k, v in body(partial)["error"].items() if k != "correlation_id"} == {
        k: v for k, v in body(sword)["error"].items() if k != "correlation_id"
    }  # an unidentified attunement item is indistinguishable from a non-attunable one
    assert campaign_rows(postgres_engine, g.campaign_id, cx.npc) == before


# --- X6: no controller intent writes ownership, location, lifecycle, maxima or death fields -------------------------


def test_x6_the_nine_changes_write_no_ownership_location_lifecycle_maximum_or_death_field(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cx: Cross
) -> None:
    user, _ = controller(postgres_engine, g, cx.npc, "X6")

    def fixed() -> dict[str, Any]:
        with postgres_engine.connect() as connection:

            def one(sql: str) -> Any:
                return connection.execute(
                    text(sql),
                    {
                        "c": g.campaign_id,
                        "k": cx.npc,
                        "items": [cx.sword, cx.ring, cx.partial_ring],
                    },
                ).scalar_one()

            return {
                "ownership": ownership_rows(postgres_engine, g),
                "entities": one(
                    "SELECT json_agg(json_build_array(entity_id, canon_status_id, lifecycle_status_id) "
                    "ORDER BY entity_id)::text FROM core.entities WHERE entity_id = :k OR entity_id = ANY(:items)"
                ),
                "placement": one(
                    "SELECT json_agg(json_build_array(item_instance_id, holder_entity_id, location_id, "
                    "container_id) ORDER BY item_instance_id)::text FROM campaign.campaign_inventory_entries "
                    "WHERE campaign_id = :c"
                ),
                "state": one(
                    "SELECT (to_jsonb(s) - 'current_hit_points' - 'temporary_hit_points' - 'last_event_id' "
                    "- 'updated_at' - 'row_version')::text "
                    "FROM campaign.campaign_character_state s WHERE campaign_id = :c AND character_id = :k"
                ),
                "resource_maximum": one(
                    "SELECT maximum_amount FROM campaign.campaign_character_resources "
                    "WHERE campaign_id = :c AND character_id = :k"
                ),
            }

    before = fixed()
    read_before = mechanics(body(read(client_factory, user, g, cx)))
    all_nine(client_factory, postgres_engine, user, g, cx)
    assert fixed() == before
    read_after = mechanics(body(read(client_factory, user, g, cx)))
    for field in ("death", "location", "lifecycle"):
        assert read_after[field] == read_before[field], field
    assert read_after["hp"][1] == read_before["hp"][1]  # the maximum


# --- stale state and refresh across the GM/controller handoff ---------------------------------------------------------


def test_stale_state_after_a_gm_or_own_change_is_409_and_a_fresh_read_recovers(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cx: Cross
) -> None:
    user, _ = controller(postgres_engine, g, cx.npc, "Xstale")
    # The GM sets temporary hit points canonically (S01-T01); the controller's view (0) is now stale.
    with client_factory(g.o1_user_id) as client:
        gm = client.post(
            f"/campaigns/{g.campaign_id}/characters/{cx.npc}/temporary-hit-points",
            json={
                "world_time_id": str(cx.now),
                "temporary_hit_points": 4,
                "expected_temporary_hit_points": 0,
            },
        )
    assert code(gm) == 200, gm.text
    before = campaign_rows(postgres_engine, g.campaign_id, cx.npc)
    stale = intent(
        client_factory,
        postgres_engine,
        user,
        g,
        cx,
        "set_temporary_hit_points",
        expected_temporary=0,
    )
    assert (code(stale), error_code(stale)) == (409, "stale_write")
    assert_refusal_body(stale, 409, (10, 20, 4))
    assert campaign_rows(postgres_engine, g.campaign_id, cx.npc) == before
    fresh = body(read(client_factory, user, g, cx))["temporary_hit_points"]
    assert fresh == 4
    retried = intent(
        client_factory,
        postgres_engine,
        user,
        g,
        cx,
        "set_temporary_hit_points",
        expected_temporary=fresh,
    )
    assert code(retried) == 200, retried.text
    # An item token taken before the controller's own equip is stale; the inventory read's token recovers.
    equipped = intent(client_factory, postgres_engine, user, g, cx, "equip_item")
    assert code(equipped) == 200, equipped.text
    before = campaign_rows(postgres_engine, g.campaign_id, cx.npc)
    old = _post(
        client_factory,
        user,
        f"{_base(g, cx, None)}/items/{cx.sword}/unequip",
        {"expected_last_event_id": None},
        None,
    )
    assert (code(old), error_code(old)) == (409, "stale_write")
    assert campaign_rows(postgres_engine, g.campaign_id, cx.npc) == before
    rows = {r["item_instance_id"]: r for r in body(inventory(client_factory, user, g, cx))}
    token = rows[str(cx.sword)]["last_event_id"]
    assert token == token_of(postgres_engine, g.campaign_id, cx.sword)
    recovered = _post(
        client_factory,
        user,
        f"{_base(g, cx, None)}/items/{cx.sword}/unequip",
        {"expected_last_event_id": token},
        None,
    )
    assert code(recovered) == 200 and body(recovered)["is_equipped"] is False


# --- campaign binding: an A assignment gives nothing in B, and a B assignment nothing in A ----------------------------


def test_assignments_are_bound_to_their_campaign_for_all_nine(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cx: Cross
) -> None:
    user, _ = controller(postgres_engine, g, cx.npc, "Xbind")
    with postgres_engine.begin() as connection:
        b_membership = make_campaign_membership(connection, cx.other, user)
        make_membership_role(connection, b_membership, g.player_role_id)
    b_before = campaign_rows(postgres_engine, cx.other, cx.npc)
    for operation, _ in NINE:
        response = intent(
            client_factory,
            postgres_engine,
            user,
            g,
            cx,
            operation,
            campaign=cx.other,
            key=new_key(),
        )
        assert code(response) in (403, 404), (operation, response.text)
    assert campaign_rows(postgres_engine, cx.other, cx.npc) == b_before
    b_read = read(client_factory, user, g, cx, cx.other)
    if code(b_read) == 200:
        assert body(b_read)["controller_operations"] == []
