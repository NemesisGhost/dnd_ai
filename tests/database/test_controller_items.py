# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""A live controller equips, unequips, attunes and ends attunement for items its character holds (P15-C20-S03-T02;
plan §4.2.5, EQ1 to EQ9 and EQ12 to EQ14).

`POST /campaigns/{id}/characters/{cid}/controller/items/{item}/{equip|unequip|attune|end-attunement}` over real HTTP on
the Gate cast with a campaign clock. The items are built with factories in the campaign's explicitly pinned ruleset
version; the controllers are real control-assignment rows. Every refusal is judged by what it leaves behind: no event,
effect, attribution, audit row or receipt, and the campaign's item rows unchanged. The races (EQ10, EQ11) are in
`test_controller_items_races.py`; the structure pins (EQ15) in `tests/unit/test_controller_items_structure.py`.
"""

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

import dnd_ai.commands._controller_operations as scope_module
from dnd_ai.api.app import create_app
from dnd_ai.api.auth import get_authenticated_user_id
from dnd_ai.api.deps import get_engine
from dnd_ai.domain.access import FOUNDRY_ACCESS_AUTH_METHOD, AuthenticatedPrincipal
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
from tests.database.test_controller_hit_points import attributions_of, controller
from tests.database.test_player_profile_controller_edit import (  # noqa: F401 - the autouse fixture
    _tidy_assignments,
    assign,
    person,
)
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_inventory_entry,
    make_campaign_item_attunement,
    make_campaign_item_state,
    make_campaign_membership,
    make_character,
    make_control_assignment,
    make_item_container,
    make_item_definition,
    make_item_identification,
    make_item_instance,
    make_item_ownership,
    make_location,
    make_membership_character_relationship,
    make_membership_role,
    make_resource_grant,
    make_ruleset_for_world,
    make_ruleset_version_for_world,
    make_timeline,
    make_timeline_clock,
    make_world,
    make_world_time,
    relationship_type_id,
)
from tests.http_race_support import new_key

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]
EQUIP, UNEQUIP, ATTUNE, END = "equip", "unequip", "attune", "end-attunement"
ACTIONS = (EQUIP, UNEQUIP, ATTUNE, END)
INTENTS = {
    EQUIP: "controller_equip_item",
    UNEQUIP: "controller_unequip_item",
    ATTUNE: "controller_attune_item",
    END: "controller_end_item_attunement",
}


@dataclass
class Items:
    """The committed fixture. The NPC holds, directly in the gate's campaign: a plain `sword` and four attunement
    `rings`, all fully identified; a `veiled` and a `partial` attunement item (unidentified, partially identified); a
    `foreign` attunement item of another ruleset version; a destroyed `broken` attunement item. Elsewhere: an item held
    by `other_npc`, one inside a container the NPC carries, one at a location, one unplaced, one in another world and an
    unpublished one the NPC holds. The sword is legally owned by `other_npc`."""

    npc: uuid.UUID
    other_npc: uuid.UUID
    version: uuid.UUID
    now: uuid.UUID
    now_key: int
    sword: uuid.UUID
    rings: list[uuid.UUID]
    veiled: uuid.UUID
    partial: uuid.UUID
    foreign: uuid.UUID
    broken: uuid.UUID
    elsewhere: dict[str, uuid.UUID] = field(default_factory=dict)


def _definition(connection: Connection, version: uuid.UUID, attune: bool) -> uuid.UUID:
    return make_item_definition(
        connection,
        version,
        requires_attunement=attune,
        properties={"secret": "glows near dragons"},
    )


def _hold(
    connection: Connection,
    campaign: uuid.UUID,
    world: uuid.UUID,
    definition: uuid.UUID,
    holder: uuid.UUID,
    timeline: uuid.UUID,
    name: str,
    level: str | None = "fully_identified",
) -> uuid.UUID:
    item = make_item_instance(connection, world, definition, name=name)
    make_campaign_inventory_entry(connection, campaign, item, holder_entity_id=holder)
    if level is not None:
        make_item_identification(connection, timeline, item, holder, identification_level=level)
    return item


@pytest.fixture
def it(postgres_engine: Engine, g: Gate, npc: uuid.UUID) -> Iterator[Items]:
    extra_worlds: list[uuid.UUID] = []
    with postgres_engine.begin() as connection:
        now = make_world_time(connection, g.world_id, 50)
        make_timeline_clock(connection, g.timeline_id, now)
        version = connection.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": g.campaign_id},
        ).scalar_one()
        other_version = make_ruleset_version_for_world(connection, g.world_id)
        plain = _definition(connection, version, False)
        ring = _definition(connection, version, True)
        foreign_definition = _definition(connection, other_version, True)
        other_npc = make_character(connection, g.world_id, name="Other NPC", entity_type_code="npc")
        connection.execute(
            text("INSERT INTO character.npcs (npc_id) VALUES (:c)"), {"c": other_npc}
        )

        def hold(
            definition: uuid.UUID, name: str, level: str | None = "fully_identified"
        ) -> uuid.UUID:
            return _hold(
                connection, g.campaign_id, g.world_id, definition, npc, g.timeline_id, name, level
            )

        sword = hold(plain, "Sword")
        make_item_ownership(connection, g.timeline_id, sword, owner_entity_id=other_npc)
        rings = [hold(ring, f"Ring {n}") for n in range(4)]
        veiled = hold(ring, "Veiled Ring", None)
        partial = hold(ring, "Partial Ring", "partially_identified")
        foreign = hold(foreign_definition, "Foreign Ring")
        broken = hold(ring, "Broken Ring")
        make_campaign_item_state(connection, g.campaign_id, broken, is_destroyed=True)
        # elsewhere
        others = _hold(
            connection, g.campaign_id, g.world_id, ring, other_npc, g.timeline_id, "Their Ring"
        )
        bag = hold(plain, "Bag")
        make_item_container(connection, bag)
        inside = make_item_instance(connection, g.world_id, ring, name="Ring in a bag")
        make_campaign_inventory_entry(connection, g.campaign_id, inside, container_id=bag)
        place = make_location(connection, g.world_id, name="Altar")
        on_altar = make_item_instance(connection, g.world_id, ring, name="Ring on an altar")
        make_campaign_inventory_entry(connection, g.campaign_id, on_altar, location_id=place)
        unplaced = make_item_instance(connection, g.world_id, ring, name="Lost ring")
        far_world = make_world(connection, f"far-{uuid.uuid4().hex[:8]}")
        extra_worlds.append(far_world)
        make_timeline(connection, far_world, is_primary=True)
        far_ruleset = make_ruleset_for_world(connection, far_world)
        far_version = connection.execute(
            text(
                "SELECT ruleset_version_id FROM rules.ruleset_versions WHERE ruleset_id = :r AND is_current"
            ),
            {"r": far_ruleset},
        ).scalar_one()
        far = make_item_instance(
            connection, far_world, _definition(connection, far_version, True), name="Far ring"
        )
        draft = hold(ring, "Draft Ring")
        connection.execute(
            text(
                "UPDATE core.entities SET canon_status_id = "
                "(SELECT canon_status_id FROM core.canon_statuses WHERE code = 'draft') WHERE entity_id = :i"
            ),
            {"i": draft},
        )
    yield Items(
        npc=npc,
        other_npc=other_npc,
        version=version,
        now=now,
        now_key=50,
        sword=sword,
        rings=rings,
        veiled=veiled,
        partial=partial,
        foreign=foreign,
        broken=broken,
        elsewhere={
            "another holder": others,
            "in a container": inside,
            "at a location": on_altar,
            "unplaced": unplaced,
            "nonexistent": uuid.uuid4(),
            "another world": far,
            "unpublished": draft,
        },
    )
    drop_items(postgres_engine, g, extra_worlds)


def drop_items(engine: Engine, g: Gate, extra_worlds: list[uuid.UUID]) -> None:
    """Removes what the item fixtures and tests committed (the gate's own teardown removes the campaigns and roles)."""
    with engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        worlds = [g.world_id, *extra_worlds]
        params: dict[str, Any] = {"t": g.timeline_id, "worlds": worlds}
        campaigns = "SELECT campaign_id FROM campaign.campaigns WHERE timeline_id = :t"
        events = f"SELECT event_id FROM narrative.events WHERE campaign_id IN ({campaigns})"
        items = (
            "SELECT e.entity_id FROM core.entities e JOIN core.entity_types et "
            "ON et.entity_type_id = e.entity_type_id "
            "WHERE e.world_id = ANY(:worlds) AND et.code = 'item_instance'"
        )
        for sql in (
            f"DELETE FROM campaign.event_effect_attributions WHERE event_id IN ({events})",
            f"DELETE FROM narrative.event_participants WHERE event_id IN ({events})",
            f"DELETE FROM narrative.event_effects WHERE event_id IN ({events})",
            f"DELETE FROM narrative.events WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM security.idempotent_requests WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_item_attunements WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_item_state WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_inventory_entries WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.item_ownership WHERE item_instance_id IN ({items})",
            f"DELETE FROM knowledge.item_identification WHERE item_instance_id IN ({items})",
            f"DELETE FROM world.item_containers WHERE container_id IN ({items})",
            f"DELETE FROM world.item_instances WHERE item_instance_id IN ({items})",
            "DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t",
        ):
            cleanup.execute(text(sql), params)  # noqa: S608


# --- requests and probes -------------------------------------------------------------------------------------------


def url(
    g: Gate,
    character: uuid.UUID,
    item: uuid.UUID,
    action: str,
    campaign: uuid.UUID | None = None,
) -> str:
    return f"/campaigns/{campaign or g.campaign_id}/characters/{character}/controller/items/{item}/{action}"


def post(
    factory: Factory, user: uuid.UUID, target: str, payload: dict[str, Any], key: str | None = None
) -> Any:
    headers = {"Idempotency-Key": key} if key else {}
    with factory(user) as client:
        return client.post(target, json=payload, headers=headers)


def send(
    factory: Factory,
    user: uuid.UUID,
    g: Gate,
    it: Items,
    item: uuid.UUID,
    action: str,
    token: str | None = None,
    *,
    character: uuid.UUID | None = None,
    campaign: uuid.UUID | None = None,
    key: str | None = None,
    **extra: Any,
) -> Any:
    payload = {"expected_last_event_id": token, **extra}
    return post(factory, user, url(g, character or it.npc, item, action, campaign), payload, key)


def token_of(engine: Engine, campaign: uuid.UUID, item: uuid.UUID) -> str | None:
    with engine.connect() as connection:
        value = connection.execute(
            text(
                "SELECT last_event_id FROM campaign.campaign_item_state "
                "WHERE campaign_id = :c AND item_instance_id = :i"
            ),
            {"c": campaign, "i": item},
        ).scalar()
        return None if value is None else str(value)


def item_rows(engine: Engine, campaign: uuid.UUID) -> dict[str, str]:
    """The campaign's possession, item-state and attunement rows, as text (byte-identical comparisons)."""
    with engine.connect() as connection:

        def rows(table: str, order: str) -> str:
            return str(
                connection.execute(
                    text(
                        f"SELECT coalesce(json_agg(row_to_json(r) ORDER BY {order})::text, '') "  # noqa: S608
                        f"FROM campaign.{table} r WHERE campaign_id = :c"
                    ),
                    {"c": campaign},
                ).scalar_one()
            )

        return {
            "entries": rows("campaign_inventory_entries", "item_instance_id"),
            "state": rows("campaign_item_state", "item_instance_id"),
            "attunements": rows(
                "campaign_item_attunements", "item_instance_id, campaign_item_attunement_id"
            ),
        }


def ownership_rows(engine: Engine, g: Gate) -> str:
    with engine.connect() as connection:
        return str(
            connection.execute(
                text(
                    "SELECT coalesce(json_agg(row_to_json(o) ORDER BY item_instance_id)::text, '') "
                    "FROM campaign.item_ownership o WHERE timeline_id = :t"
                ),
                {"t": g.timeline_id},
            ).scalar_one()
        )


def footprint(engine: Engine, g: Gate, campaign: uuid.UUID | None = None) -> dict[str, Any]:
    """What a refused request must leave unchanged: the item rows, ownership, events, effects, attributions, audit and
    receipts."""
    target = campaign or g.campaign_id
    with engine.connect() as connection:

        def scalar(sql: str) -> Any:
            return connection.execute(text(sql), {"c": target, "w": g.world_id}).scalar_one()

        counts = {
            "events": scalar("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"),
            "effects": scalar(
                "SELECT count(*) FROM narrative.event_effects f JOIN narrative.events e "
                "ON e.event_id = f.event_id WHERE e.campaign_id = :c"
            ),
            "attributions": scalar(
                "SELECT count(*) FROM campaign.event_effect_attributions WHERE campaign_id = :c"
            ),
            "audit": scalar("SELECT count(*) FROM audit.change_log WHERE world_id = :w"),
            "receipts": scalar(
                "SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c"
            ),
        }
    return {**counts, **item_rows(engine, target), "ownership": ownership_rows(engine, g)}


def campaign_footprint(engine: Engine, g: Gate, campaign: uuid.UUID) -> dict[str, Any]:
    """Another campaign's footprint: its own rows, events, attributions and receipts (the audit log is per world, so
    the route campaign's own audit rows are not counted against it)."""
    return {k: v for k, v in footprint(engine, g, campaign).items() if k != "audit"}


def events_of(engine: Engine, g: Gate, item: uuid.UUID) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("""
                SELECT et.code AS event_type, f.target_component, e.world_time_id, e.campaign_id,
                       e.event_id
                FROM narrative.events e
                JOIN narrative.event_types et ON et.event_type_id = e.event_type_id
                JOIN narrative.event_effects f ON f.event_id = e.event_id
                WHERE e.campaign_id = :c AND f.target_entity_id = :i
                ORDER BY e.created_at, f.target_component
            """),
            {"c": g.campaign_id, "i": item},
        ).mappings()
        return [dict(r) for r in rows]


def audit_rows(engine: Engine, g: Gate) -> list[tuple[str, str, str | None]]:
    with engine.connect() as connection:
        return [
            (str(r[0]), str(r[1]), None if r[2] is None else str(r[2]))
            for r in connection.execute(
                text(
                    "SELECT command_name, table_name, entity_id FROM audit.change_log "
                    "WHERE world_id = :w ORDER BY change_log_id"
                ),
                {"w": g.world_id},
            )
        ]


def open_attunements(engine: Engine, campaign: uuid.UUID, character: uuid.UUID) -> int:
    with engine.connect() as connection:
        return int(
            connection.execute(
                text(
                    "SELECT count(*) FROM campaign.campaign_item_attunements WHERE campaign_id = :c "
                    "AND character_id = :k AND broken_world_time_id IS NULL"
                ),
                {"c": campaign, "k": character},
            ).scalar_one()
        )


def without_correlation(response: Any) -> dict[str, Any]:
    """The refusal body with its per-request correlation id removed; it is the structured error and nothing else."""
    data = response.json()
    assert set(data) == {"error"}, data
    error = dict(data["error"])
    assert set(error) <= {"code", "message", "correlation_id"}, error
    assert all(isinstance(v, str) for v in error.values()), error
    error.pop("correlation_id", None)
    return error


def refused_without_trace(engine: Engine, g: Gate, before: dict[str, Any], response: Any) -> None:
    assert code(response) in (403, 404), response.text
    without_correlation(response)
    assert footprint(engine, g) == before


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


# --- EQ1: equip and unequip -------------------------------------------------------------------------------------------


def test_eq1_equip_then_unequip_toggles_advances_the_token_and_is_attributed_and_audited(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ1")
    owners = ownership_rows(postgres_engine, g)
    equipped = send(client_factory, user, g, it, it.sword, EQUIP, None, key=new_key())
    assert code(equipped) == 200, body(equipped)
    receipt = body(equipped)
    assert set(receipt) == {
        "event_id",
        "item_instance_id",
        "last_event_id",
        "is_equipped",
        "is_attuned",
    }
    assert receipt["is_equipped"] is True and receipt["is_attuned"] is False
    assert receipt["item_instance_id"] == str(it.sword)
    assert (
        receipt["last_event_id"]
        == receipt["event_id"]
        == token_of(postgres_engine, g.campaign_id, it.sword)
    )
    unequipped = send(client_factory, user, g, it, it.sword, UNEQUIP, receipt["last_event_id"])
    assert code(unequipped) == 200, body(unequipped)
    assert body(unequipped)["is_equipped"] is False
    assert body(unequipped)["last_event_id"] != receipt["last_event_id"]
    events = events_of(postgres_engine, g, it.sword)
    assert [(e["event_type"], e["target_component"]) for e in events] == [
        ("item_equipped", "item_state"),
        ("item_unequipped", "item_state"),
    ]
    assert {e["world_time_id"] for e in events} == {it.now}  # EQ13: the effective clock
    assert {e["campaign_id"] for e in events} == {g.campaign_id}
    attributions = attributions_of(postgres_engine, g, it.sword)
    assert [a["actor"] for a in attributions] == [user, user]
    assert {a["attribution_campaign"] for a in attributions} == {g.campaign_id}
    assert {a["basis"] for a in attributions} == {"authorized_at_write"}
    assert audit_rows(postgres_engine, g) == [
        ("controller_equip_item", "campaign_item_state", str(it.sword)),
        ("controller_unequip_item", "campaign_item_state", str(it.sword)),
    ]
    assert (
        ownership_rows(postgres_engine, g) == owners
    )  # possession is not ownership: byte-identical


# --- EQ2: attunement and its limits ------------------------------------------------------------------------------------


def test_eq2_attune_fully_identified_items_up_to_three_and_refuse_the_fourth_and_another_version(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ2")
    for ring in it.rings[:3]:
        done = send(client_factory, user, g, it, ring, ATTUNE, None)
        assert code(done) == 200, body(done)
        assert body(done)["is_attuned"] is True and body(done)["is_equipped"] is False
    assert open_attunements(postgres_engine, g.campaign_id, it.npc) == 3
    before = footprint(postgres_engine, g)
    fourth = send(client_factory, user, g, it, it.rings[3], ATTUNE, None)
    assert (code(fourth), error_code(fourth)) == (409, "attunement_not_allowed")
    foreign = send(client_factory, user, g, it, it.foreign, ATTUNE, None)
    assert (code(foreign), error_code(foreign)) == (400, "item_definition_version_mismatch")
    plain = send(client_factory, user, g, it, it.sword, ATTUNE, None)
    assert (code(plain), error_code(plain)) == (409, "attunement_not_allowed")
    assert footprint(postgres_engine, g) == before
    assert [e["event_type"] for e in events_of(postgres_engine, g, it.rings[0])] == [
        "item_attuned",
        "item_attuned",
    ]  # the attunement effect and the item-state token effect of one event


# --- EQ3: ending attunement --------------------------------------------------------------------------------------------


def test_eq3_end_attunement_at_the_clock_refuses_the_same_time_and_an_item_not_attuned(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ3")
    ring = it.rings[0]
    attuned = send(client_factory, user, g, it, ring, ATTUNE, None)
    assert code(attuned) == 200, body(attuned)
    token = body(attuned)["last_event_id"]
    before = footprint(postgres_engine, g)
    same_time = send(client_factory, user, g, it, ring, END, token)
    assert (code(same_time), error_code(same_time)) == (409, "item_operation_invalid")
    assert footprint(postgres_engine, g) == before
    later = move_clock(postgres_engine, g, 60)
    ended = send(client_factory, user, g, it, ring, END, token)
    assert code(ended) == 200, body(ended)
    assert body(ended)["is_attuned"] is False
    with postgres_engine.connect() as connection:
        broken = connection.execute(
            text(
                "SELECT broken_world_time_id FROM campaign.campaign_item_attunements "
                "WHERE campaign_id = :c AND item_instance_id = :i"
            ),
            {"c": g.campaign_id, "i": ring},
        ).scalar_one()
    assert broken == later
    before = footprint(postgres_engine, g)
    again = send(client_factory, user, g, it, ring, END, body(ended)["last_event_id"])
    assert (code(again), error_code(again)) == (409, "attunement_not_allowed")
    never = send(client_factory, user, g, it, it.rings[1], END, None)
    assert (code(never), error_code(never)) == (409, "attunement_not_allowed")
    # an open attunement of another character on an item this one holds is not this character's to end
    with postgres_engine.begin() as connection:
        make_campaign_item_attunement(
            connection, g.campaign_id, it.rings[2], it.other_npc, attuned_world_time_id=it.now
        )
    before = footprint(postgres_engine, g)
    theirs = send(client_factory, user, g, it, it.rings[2], END, None)
    assert (code(theirs), error_code(theirs)) == (409, "attunement_not_allowed")
    assert footprint(postgres_engine, g) == before


# --- EQ4: possession first, and the identical 404 ----------------------------------------------------------------------


def test_eq4_an_item_the_character_does_not_hold_directly_is_the_identical_404_for_every_intent(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ4")
    reference = without_correlation(
        send(client_factory, user, g, it, it.elsewhere["nonexistent"], EQUIP, None)
    )
    assert reference["code"] == "not_found"
    before = footprint(postgres_engine, g)
    for label, item in it.elsewhere.items():
        for action in ACTIONS:
            for token in (None, str(uuid.uuid4())):  # also with a stale token: never `stale_write`
                response = send(client_factory, user, g, it, item, action, token)
                assert code(response) == 404, (label, action, token, response.text)
                assert without_correlation(response) == reference, (label, action)
    assert footprint(postgres_engine, g) == before


# --- EQ5: the token ----------------------------------------------------------------------------------------------------


def test_eq5_a_stale_token_on_a_held_item_is_409_stale_write_and_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ5")
    first = send(client_factory, user, g, it, it.sword, EQUIP, None)
    assert code(first) == 200, body(first)
    before = footprint(postgres_engine, g)
    for action, token in ((UNEQUIP, None), (UNEQUIP, str(uuid.uuid4()))):
        stale = send(client_factory, user, g, it, it.sword, action, token)
        assert (code(stale), error_code(stale)) == (409, "stale_write"), stale.text
    assert footprint(postgres_engine, g) == before


# --- EQ6: identification gates attunement and its affordance ----------------------------------------------------------


def test_eq6_attunement_needs_full_identification_and_the_read_reveals_requires_attunement_only_then(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ6")
    not_attunable = without_correlation(send(client_factory, user, g, it, it.sword, ATTUNE, None))
    assert not_attunable["code"] == "attunement_not_allowed"
    before = footprint(postgres_engine, g)
    for item in (it.veiled, it.partial):
        response = send(client_factory, user, g, it, item, ATTUNE, None)
        assert code(response) == 409
        assert (
            without_correlation(response) == not_attunable
        )  # the same body as a non-attunable item
    assert footprint(postgres_engine, g) == before

    def inventory(who: uuid.UUID) -> dict[str, Any]:
        with client_factory(who) as client:
            response = client.get(f"/campaigns/{g.campaign_id}/characters/{it.npc}/inventory")
        assert code(response) == 200, response.text
        return {row["item_instance_id"]: row for row in response.json()}

    mine = inventory(user)
    assert mine[str(it.veiled)]["requires_attunement"] is None
    assert mine[str(it.partial)]["requires_attunement"] is None
    assert mine[str(it.rings[0])]["requires_attunement"] is True
    assert mine[str(it.sword)]["requires_attunement"] is False
    gm = inventory(g.o1_user_id)
    assert gm[str(it.veiled)]["requires_attunement"] is True
    assert gm[str(it.sword)]["requires_attunement"] is False


# --- EQ7: destroyed items ----------------------------------------------------------------------------------------------


def test_eq7_a_held_destroyed_item_cannot_be_equipped_or_attuned(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ7")
    before = footprint(postgres_engine, g)
    for action in (EQUIP, ATTUNE):
        refused = send(client_factory, user, g, it, it.broken, action, None)
        assert (code(refused), error_code(refused)) == (409, "item_destroyed"), (
            action,
            refused.text,
        )
    assert footprint(postgres_engine, g) == before


# --- EQ8: campaign isolation -------------------------------------------------------------------------------------------


def test_eq8_one_campaigns_controller_changes_nothing_in_another_and_gets_nothing_there(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ8")
    ring, b_attuned = it.rings[0], it.rings[1]
    with postgres_engine.begin() as connection:
        other = make_campaign(
            connection,
            g.timeline_id,
            "Campaign B",
            ruleset_version_id=it.version,  # pinned explicitly, the same version as A
            lifecycle_status_code="pending",
        )
        other_membership = make_campaign_membership(connection, other, user)
        make_membership_role(connection, other_membership, g.player_role_id)
        for owner in (g.o1_user_id, g.o2_user_id):
            owner_membership = make_campaign_membership(connection, other, owner)
            make_membership_role(connection, owner_membership, g.owner_role_id)
        connection.execute(
            text(
                "UPDATE campaign.campaigns SET lifecycle_status_id = "
                "(SELECT lifecycle_status_id FROM core.lifecycle_statuses WHERE code = 'active') "
                "WHERE campaign_id = :c"
            ),
            {"c": other},
        )
        # In B the NPC holds the ring and another ring it is attuned to; it does not hold the sword there.
        make_campaign_inventory_entry(connection, other, ring, holder_entity_id=it.npc)
        make_campaign_inventory_entry(connection, other, b_attuned, holder_entity_id=it.npc)
        make_campaign_item_attunement(
            connection, other, b_attuned, it.npc, attuned_world_time_id=it.now
        )
    b_before = campaign_footprint(postgres_engine, g, other)
    assert code(send(client_factory, user, g, it, it.sword, EQUIP, None)) == 200
    assert code(send(client_factory, user, g, it, ring, ATTUNE, None)) == 200
    assert (
        campaign_footprint(postgres_engine, g, other) == b_before
    )  # B's rows, events and receipts untouched
    assert open_attunements(postgres_engine, other, it.npc) == 1
    assert attributions_of(postgres_engine, g, it.sword, other) == []
    with client_factory(g.o1_user_id) as client:
        b_read = client.get(f"/campaigns/{other}/characters/{it.npc}/inventory").json()
    b_rows = {row["item_instance_id"]: row for row in b_read}
    assert str(it.sword) not in b_rows
    assert b_rows[str(ring)]["is_attuned"] is False and b_rows[str(ring)]["is_equipped"] is False
    # an assignment in A gives nothing in B
    refused = send(client_factory, user, g, it, ring, EQUIP, None, campaign=other)
    assert code(refused) in (403, 404), refused.text
    assert campaign_footprint(postgres_engine, g, other) == b_before
    # a B controller: an item the NPC holds in A but not in B is the 404; B's own item works and A is untouched
    with postgres_engine.begin() as connection:
        make_control_assignment(
            connection, other_membership, it.npc, "primary_controller", "ongoing", campaign_id=other
        )
    a_before = campaign_footprint(postgres_engine, g, g.campaign_id)
    missing = send(client_factory, user, g, it, it.sword, EQUIP, None, campaign=other)
    assert (code(missing), error_code(missing)) == (404, "not_found")
    assert campaign_footprint(postgres_engine, g, other) == b_before
    assert code(send(client_factory, user, g, it, ring, EQUIP, None, campaign=other)) == 200
    assert campaign_footprint(postgres_engine, g, g.campaign_id) == a_before


# --- EQ9: who may and who may not ---------------------------------------------------------------------------------------


def test_eq9_roles_legacy_rows_grants_canon_edit_and_other_characters_confer_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items, m: Members
) -> None:
    plain, _ = person(postgres_engine, g, "EQ9plain")
    legacy, legacy_membership = person(postgres_engine, g, "EQ9legacy")
    granted, granted_membership = person(postgres_engine, g, "EQ9grant")
    revoked, revoked_membership = person(postgres_engine, g, "EQ9revoked")
    future, future_membership = person(postgres_engine, g, "EQ9future")
    with postgres_engine.begin() as connection:
        make_membership_character_relationship(
            connection,
            legacy_membership,
            it.npc,
            relationship_type_id(connection, "primary_controller"),
        )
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
            grantee_campaign_membership_id=granted_membership,
            character_id=it.npc,
            granted_by_membership_id=g.o1,
        )
        make_control_assignment(
            connection,
            revoked_membership,
            it.npc,
            "primary_controller",
            "ongoing",
            campaign_id=g.campaign_id,
            revoked=True,
        )
        make_control_assignment(
            connection,
            future_membership,
            it.npc,
            "primary_controller",
            "dated",
            campaign_id=g.campaign_id,
            from_time=make_world_time(connection, g.world_id, 90),
        )
    before = footprint(postgres_engine, g)
    for who in (plain, legacy, granted, revoked, future, g.o1_user_id, m.gm_user_id):
        for item, action in ((it.sword, EQUIP), (it.rings[0], ATTUNE)):
            refused_without_trace(
                postgres_engine, g, before, send(client_factory, who, g, it, item, action, None)
            )
    # a co-controller may; a controller of one character has nothing on another character
    co, _ = controller(postgres_engine, g, it.npc, "EQ9co", "co_controller")
    assert code(send(client_factory, co, g, it, it.sword, EQUIP, None)) == 200
    theirs, _ = controller(postgres_engine, g, it.other_npc, "EQ9theirs")
    before = footprint(postgres_engine, g)
    refused_without_trace(
        postgres_engine,
        g,
        before,
        send(client_factory, theirs, g, it, it.rings[0], ATTUNE, None),
    )
    # and on its own character, an item the other character holds is still possession-checked: the item is not its own
    not_held = send(client_factory, theirs, g, it, it.sword, UNEQUIP, None, character=it.other_npc)
    assert (code(not_held), error_code(not_held)) == (404, "not_found")
    assert footprint(postgres_engine, g) == before


def test_eq9_a_capability_deny_is_403_and_a_whole_character_deny_is_404(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, membership = controller(postgres_engine, g, it.npc, "EQ9deny")
    with postgres_engine.begin() as connection:
        deny = make_resource_grant(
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
            character_id=it.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    before = footprint(postgres_engine, g)
    for item, action in ((it.sword, EQUIP), (it.rings[0], ATTUNE)):
        denied = send(client_factory, user, g, it, item, action, None)
        assert (code(denied), error_code(denied)) == (403, "controller_operation_denied")
    assert footprint(postgres_engine, g) == before
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.resource_grants SET revoked_at = now() WHERE resource_grant_id = :d"
            ),
            {"d": deny},
        )
        make_resource_grant(
            connection,
            g.campaign_id,
            lookup_id(connection, "security", "capabilities", "capability_id", "campaign.view"),
            grantee_campaign_membership_id=membership,
            entity_id=it.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    hidden = send(client_factory, user, g, it, it.sword, EQUIP, None)
    assert (code(hidden), error_code(hidden)) == (404, "not_found")
    assert footprint(postgres_engine, g) == before


def test_eq9_the_read_offers_the_four_item_operations_only_to_a_controller(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items, m: Members
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ9read")
    plain, _ = person(postgres_engine, g, "EQ9readplain")

    def read(who: uuid.UUID) -> Any:
        with client_factory(who) as client:
            return client.get(f"/campaigns/{g.campaign_id}/characters/{it.npc}")

    mine = body(read(user))["controller_operations"]
    assert {"equip_item", "unequip_item", "attune_item", "end_item_attunement"} <= set(mine)
    assert len(mine) == 9 and mine == sorted(mine)
    for who in (g.o1_user_id, m.gm_user_id, plain):
        response = read(who)
        if code(response) == 200 and "controller_operations" in body(response):
            assert body(response)["controller_operations"] == [], who


# --- EQ12: replay ------------------------------------------------------------------------------------------------------


def test_eq12_a_replay_while_in_control_is_the_stored_receipt_and_after_revocation_is_refused(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, membership = person(postgres_engine, g, "EQ12")
    assignment = assign(postgres_engine, g, membership, it.npc, "primary_controller")
    key = new_key()
    first = send(client_factory, user, g, it, it.sword, EQUIP, None, key=key)
    assert code(first) == 200, body(first)
    before = footprint(postgres_engine, g)
    again = send(client_factory, user, g, it, it.sword, EQUIP, None, key=key)
    assert code(again) == 200 and body(again) == body(first)
    assert footprint(postgres_engine, g) == before
    changed = send(client_factory, user, g, it, it.sword, EQUIP, None, key=key, note="other")
    assert code(changed) == 409
    assert footprint(postgres_engine, g) == before
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.membership_character_relationships SET revoked_at = now() "
                "WHERE membership_character_relationship_id = :a"
            ),
            {"a": assignment},
        )
    refused = send(client_factory, user, g, it, it.sword, EQUIP, None, key=key)
    refused_without_trace(postgres_engine, g, before, refused)
    assert "event_id" not in refused.text


# --- EQ13: the clock ---------------------------------------------------------------------------------------------------


def test_eq13_no_clock_is_409_clock_required_and_a_moved_clock_is_409_stale_write(
    client_factory: Factory,
    postgres_engine: Engine,
    g: Gate,
    it: Items,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ13")
    before = footprint(postgres_engine, g)
    real = scope_module.resolve_effective_clock
    moved_clock = SimpleNamespace(world_time_id=uuid.uuid4(), sort_key=it.now_key + 1)
    monkeypatch.setattr(scope_module, "resolve_effective_clock", lambda *a, **k: moved_clock)
    moved = send(client_factory, user, g, it, it.sword, EQUIP, None)
    assert (code(moved), error_code(moved)) == (409, "stale_write")
    monkeypatch.setattr(scope_module, "resolve_effective_clock", real)
    assert footprint(postgres_engine, g) == before
    with postgres_engine.begin() as connection:
        connection.execute(
            text("DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t"),
            {"t": g.timeline_id},
        )
    for action in ACTIONS:
        missing = send(client_factory, user, g, it, it.rings[0], action, None)
        assert (code(missing), error_code(missing)) == (409, "clock_required")
    assert footprint(postgres_engine, g) == before


# --- EQ14: the body and Foundry ----------------------------------------------------------------------------------------


def test_eq14_unknown_fields_bounds_and_a_foundry_principal_are_refused_and_write_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ14")
    before = footprint(postgres_engine, g)
    bad: list[dict[str, Any]] = [
        {},  # the token key is required, even when null
        {"expected_last_event_id": None, "character_id": str(it.other_npc)},
        {"expected_last_event_id": None, "ownership": "assign_to_holder"},
        {"expected_last_event_id": None, "world_time_id": str(it.now)},
        {"expected_last_event_id": None, "holder_entity_id": str(it.npc)},
        {"expected_last_event_id": None, "quantity": 1},
        {"expected_last_event_id": None, "note": "x" * 1001},
        {"expected_last_event_id": "not-a-uuid"},
    ]
    for action in ACTIONS:
        for payload in bad:
            response = post(client_factory, user, url(g, it.npc, it.sword, action), payload)
            assert code(response) == 422, (action, payload, response.text)
    principal = AuthenticatedPrincipal(
        user_id=user,
        auth_method=FOUNDRY_ACCESS_AUTH_METHOD,
        foundry_external_system_id=uuid.uuid4(),
        foundry_world_id=uuid.uuid4(),
        campaign_id=g.campaign_id,
        foundry_connection_id=uuid.uuid4(),
        foundry_device_id=uuid.uuid4(),
        foundry_scopes=frozenset({"character_state_sync"}),
    )
    app = create_app()
    app.dependency_overrides[get_engine] = lambda: postgres_engine
    app.dependency_overrides[get_authenticated_user_id] = lambda: principal
    with TestClient(app, raise_server_exceptions=False) as client:
        for action in ACTIONS:
            refused = client.post(
                url(g, it.npc, it.sword, action), json={"expected_last_event_id": None}
            )
            assert code(refused) in (401, 403, 404), refused.text
    assert footprint(postgres_engine, g) == before
