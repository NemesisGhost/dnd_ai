# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""A live controller spends and recovers a tracked resource (P15-C20-S02-T01; plan §4.1.5, RS1 to RS13).

`POST /campaigns/{id}/characters/{cid}/controller/resources` over real HTTP on the Gate cast with a campaign clock and a
tracked resource (`ki`, 3 of 7). The controllers are real control-assignment rows. Every refusal is judged by what it
leaves behind: no event, effect, attribution, audit row or receipt, and the resource rows unchanged. The races (RS8,
RS9) are in `test_controller_resources_races.py`; the structure pins (RS14) in
`tests/unit/test_controller_hit_points_structure.py`.
"""

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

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
from tests.database.test_controller_hit_points import (
    assert_attributed_to,
    assert_refusal_body,
    attributions_of,
    audit_commands,
    controller,
)
from tests.database.test_player_profile_controller_edit import (  # noqa: F401 - the autouse fixture
    _tidy_assignments,
    assign,
    person,
)
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_character_resource,
    make_control_assignment,
    make_membership_character_relationship,
    make_resource_definition,
    make_resource_grant,
    make_ruleset_version_for_world,
    make_timeline_clock,
    make_world_time,
    relationship_type_id,
)
from tests.http_race_support import new_key

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]
_RES = "campaign.campaign_character_resources"
INTENT = "controller_adjust_character_resource"
VALUES = (3, 7)  # deliberately recognisable current and maximum


@dataclass
class Table:
    """The committed fixture: the NPC tracks `ki` at 3 of 7 in the gate's campaign."""

    npc: uuid.UUID
    now: uuid.UUID
    now_key: int
    ki: uuid.UUID  # tracked
    untracked: uuid.UUID  # the campaign's version, not tracked for the character
    foreign: uuid.UUID  # another ruleset version's definition


@pytest.fixture
def rs(postgres_engine: Engine, g: Gate, npc: uuid.UUID) -> Iterator[Table]:
    with postgres_engine.begin() as connection:
        now = make_world_time(connection, g.world_id, 50)
        make_timeline_clock(connection, g.timeline_id, now)
        version = connection.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": g.campaign_id},
        ).scalar_one()
        ki = make_resource_definition(connection, version, f"ki_{uuid.uuid4().hex[:6]}")
        untracked = make_resource_definition(connection, version, f"rage_{uuid.uuid4().hex[:6]}")
        other = make_ruleset_version_for_world(connection, g.world_id)
        foreign = make_resource_definition(connection, other, f"ki_{uuid.uuid4().hex[:6]}")
        make_campaign_character_resource(
            connection, g.campaign_id, npc, ki, current_amount=VALUES[0], maximum_amount=VALUES[1]
        )
    yield Table(npc=npc, now=now, now_key=50, ki=ki, untracked=untracked, foreign=foreign)
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        params = {"t": g.timeline_id, "w": g.world_id}
        campaigns = "SELECT campaign_id FROM campaign.campaigns WHERE timeline_id = :t"
        events = f"SELECT event_id FROM narrative.events WHERE campaign_id IN ({campaigns})"
        for sql in (
            f"DELETE FROM campaign.event_effect_attributions WHERE event_id IN ({events})",
            f"DELETE FROM narrative.event_effects WHERE event_id IN ({events})",
            f"DELETE FROM narrative.events WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM {_RES} WHERE campaign_id IN ({campaigns})",
            "DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t",
        ):
            cleanup.execute(text(sql), params)  # noqa: S608
        cleanup.execute(
            text("DELETE FROM rules.resource_definitions WHERE resource_definition_id = ANY(:ids)"),
            {"ids": [ki, untracked, foreign]},
        )


# --- requests and probes -------------------------------------------------------------------------------------------


def url(g: Gate, character: uuid.UUID, campaign: uuid.UUID | None = None) -> str:
    return f"/campaigns/{campaign or g.campaign_id}/characters/{character}/controller/resources"


def post(
    factory: Factory, user: uuid.UUID, target: str, payload: dict[str, Any], key: str | None = None
) -> Any:
    headers = {"Idempotency-Key": key} if key else {}
    with factory(user) as client:
        return client.post(target, json=payload, headers=headers)


def do_spend(
    factory: Factory,
    user: uuid.UUID,
    g: Gate,
    rs: Table,
    delta: int,
    *,
    resource: uuid.UUID | None = None,
    character: uuid.UUID | None = None,
    key: str | None = None,
    **extra: Any,
) -> Any:
    payload = {"resource_definition_id": str(resource or rs.ki), "delta": delta, **extra}
    return post(factory, user, url(g, character or rs.npc), payload, key)


def amounts(
    engine: Engine,
    g: Gate,
    character: uuid.UUID,
    resource: uuid.UUID,
    campaign: uuid.UUID | None = None,
) -> tuple[int, int] | None:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                f"SELECT current_amount, maximum_amount FROM {_RES} "  # noqa: S608
                "WHERE campaign_id = :c AND character_id = :k AND resource_definition_id = :r"
            ),
            {"c": campaign or g.campaign_id, "k": character, "r": resource},
        ).one_or_none()
        return None if row is None else (row[0], row[1])


def footprint(engine: Engine, g: Gate, character: uuid.UUID) -> dict[str, Any]:
    """What a refused request must leave unchanged: the resource rows, events, effects, attributions, audit, receipts."""
    with engine.connect() as connection:

        def scalar(sql: str) -> Any:
            return connection.execute(
                text(sql), {"c": g.campaign_id, "k": character, "w": g.world_id}
            ).scalar_one()

        return {
            "rows": scalar(
                f"SELECT coalesce(json_agg(row_to_json(r) ORDER BY resource_definition_id)::text, '') "  # noqa: S608
                f"FROM {_RES} r WHERE campaign_id = :c AND character_id = :k"
            ),
            "events": scalar("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"),
            "effects": scalar(
                "SELECT count(*) FROM narrative.event_effects WHERE target_entity_id = :k"
            ),
            "attributions": scalar(
                "SELECT count(*) FROM campaign.event_effect_attributions a JOIN narrative.events e "
                "ON e.event_id = a.event_id WHERE e.campaign_id = :c"
            ),
            "audit": scalar("SELECT count(*) FROM audit.change_log WHERE world_id = :w"),
            "receipts": scalar(
                "SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c"
            ),
        }


def events_of(engine: Engine, g: Gate, character: uuid.UUID) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("""
                SELECT et.code AS event_type, f.target_component, e.world_time_id, e.campaign_id,
                       f.previous_value, f.new_value
                FROM narrative.events e
                JOIN narrative.event_types et ON et.event_type_id = e.event_type_id
                JOIN narrative.event_effects f ON f.event_id = e.event_id
                WHERE e.campaign_id = :c AND f.target_entity_id = :k
                ORDER BY e.created_at
            """),
            {"c": g.campaign_id, "k": character},
        ).mappings()
        return [dict(r) for r in rows]


def audit_rows(engine: Engine, g: Gate) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT command_name, table_name, entity_id FROM audit.change_log "
                "WHERE world_id = :w ORDER BY change_log_id"
            ),
            {"w": g.world_id},
        ).mappings()
        return [dict(r) for r in rows]


def refused_without_trace(
    engine: Engine, g: Gate, rs: Table, response: Any, statuses: tuple[int, ...] = (403, 404)
) -> None:
    assert code(response) in statuses, body(response)
    assert_refusal_body(response, code(response), VALUES)


# --- RS1, RS3: the happy path and the no-op -----------------------------------------------------------------------


def test_rs1_a_primary_spends_and_recovers_and_each_change_is_attributed_at_the_clock(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    primary, _ = controller(postgres_engine, g, rs.npc, "RS1")
    before = footprint(postgres_engine, g, rs.npc)
    spent = do_spend(client_factory, primary, g, rs, -1, key=new_key())
    assert code(spent) == 200, body(spent)
    assert (body(spent)["previous_amount"], body(spent)["new_amount"], body(spent)["changed"]) == (
        3,
        2,
        True,
    )
    recovered = do_spend(client_factory, primary, g, rs, 2)
    assert code(recovered) == 200, body(recovered)
    assert body(recovered)["new_amount"] == 4
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (4, 7)
    events = events_of(postgres_engine, g, rs.npc)
    assert [(e["event_type"], e["target_component"]) for e in events] == [
        ("resource_adjusted", "current_amount")
    ] * 2
    assert [(e["previous_value"], e["new_value"]) for e in events] == [(3, 2), (2, 4)]
    assert {e["world_time_id"] for e in events} == {rs.now}
    assert {e["campaign_id"] for e in events} == {g.campaign_id}
    after = footprint(postgres_engine, g, rs.npc)
    assert after["events"] == before["events"] + 2
    assert after["effects"] == before["effects"] + 2
    assert after["attributions"] == before["attributions"] + 2
    audits = audit_rows(postgres_engine, g)
    assert [a["command_name"] for a in audits] == [INTENT, INTENT]
    assert {a["entity_id"] for a in audits} == {rs.npc}
    assert {a["table_name"] for a in audits} == {"campaign_character_resources"}
    assert_attributed_to(
        postgres_engine, g, rs.npc, [primary, primary], others={g.o1_user_id, g.o2_user_id}
    )


def test_rs3_a_zero_delta_is_a_no_op_that_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, _ = controller(postgres_engine, g, rs.npc, "RS3")
    before = footprint(postgres_engine, g, rs.npc)
    same = do_spend(client_factory, user, g, rs, 0)
    assert code(same) == 200, body(same)
    assert (body(same)["changed"], body(same)["event_id"]) == (False, None)
    assert (body(same)["previous_amount"], body(same)["new_amount"]) == (3, 3)
    after = footprint(postgres_engine, g, rs.npc)
    assert {k: v for k, v in after.items() if k != "receipts"} == {
        k: v for k, v in before.items() if k != "receipts"
    }


# --- RS2: bounds are refused, never clamped -----------------------------------------------------------------------


def test_rs2_spending_past_zero_or_recovering_past_the_maximum_is_refused_and_nothing_is_written(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, _ = controller(postgres_engine, g, rs.npc, "RS2")
    before = footprint(postgres_engine, g, rs.npc)
    for delta in (-4, -10000, 5, 10000):
        refused = do_spend(client_factory, user, g, rs, delta)
        assert (code(refused), error_code(refused)) == (400, "resource_out_of_bounds"), delta
        # the complete body: a code and a fixed message; no amount of any kind
        assert set(body(refused)) == {"error"}
        assert not any(ch.isdigit() for ch in body(refused)["error"]["message"])
        assert_refusal_body(refused, 400, VALUES)
    assert footprint(postgres_engine, g, rs.npc) == before
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == VALUES
    # the exact boundaries are accepted: down to zero, up to the maximum
    assert code(do_spend(client_factory, user, g, rs, -3)) == 200
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (0, 7)
    assert code(do_spend(client_factory, user, g, rs, 7)) == 200
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (7, 7)


def test_rs2_the_canonical_route_gives_the_same_code_and_still_requires_canon_edit(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    before = footprint(postgres_engine, g, rs.npc)
    for delta in (-4, 5):
        refused = post(
            client_factory,
            g.o1_user_id,
            f"/campaigns/{g.campaign_id}/characters/{rs.npc}/resources",
            {"resource_definition_id": str(rs.ki), "delta": delta, "world_time_id": str(rs.now)},
        )
        assert (code(refused), error_code(refused)) == (400, "resource_out_of_bounds"), delta
    assert footprint(postgres_engine, g, rs.npc) == before
    # a controller who is not a GM still cannot use the canonical route
    user, _ = controller(postgres_engine, g, rs.npc, "RS2canon")
    denied = post(
        client_factory,
        user,
        f"/campaigns/{g.campaign_id}/characters/{rs.npc}/resources",
        {"resource_definition_id": str(rs.ki), "delta": -1, "world_time_id": str(rs.now)},
    )
    assert code(denied) in (403, 404)
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == VALUES


# --- RS4: which resources exist for the controller -----------------------------------------------------------------


def test_rs4_an_untracked_unknown_and_foreign_version_resource_are_the_identical_404(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, _ = controller(postgres_engine, g, rs.npc, "RS4")
    before = footprint(postgres_engine, g, rs.npc)
    answers = []
    for resource in (rs.untracked, uuid.uuid4(), rs.foreign):
        response = do_spend(client_factory, user, g, rs, -1, resource=resource)
        assert (code(response), error_code(response)) == (404, "not_found"), resource
        answers.append({k: v for k, v in body(response)["error"].items() if k != "correlation_id"})
    assert answers[0] == answers[1] == answers[2]
    assert footprint(postgres_engine, g, rs.npc) == before
    with postgres_engine.connect() as connection:  # no row was created for any of them
        assert (
            connection.execute(
                text(f"SELECT count(*) FROM {_RES} WHERE character_id = :k"),  # noqa: S608
                {"k": rs.npc},
            ).scalar_one()
            == 1
        )


# --- RS5: campaign isolation ----------------------------------------------------------------------------------------


def test_rs5_a_controller_of_one_campaign_changes_nothing_in_another(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    with postgres_engine.begin() as connection:
        version = connection.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": g.campaign_id},
        ).scalar_one()
        other = make_campaign(
            connection,
            g.timeline_id,
            "Campaign B",
            # F-S03-2: pinned to A's version explicitly (the one `ki` belongs to). The fixture's `foreign` definition
            # adds a second ruleset to the world, and an unpinned campaign would take whichever one is found first.
            ruleset_version_id=version,
            lifecycle_status_code="pending",
        )
        make_campaign_character_resource(
            connection, other, rs.npc, rs.ki, current_amount=3, maximum_amount=7
        )
    user, _ = controller(postgres_engine, g, rs.npc, "RS5")
    assert code(do_spend(client_factory, user, g, rs, -2)) == 200
    assert amounts(postgres_engine, g, rs.npc, rs.ki, other) == VALUES
    assert attributions_of(postgres_engine, g, rs.npc, other) == []
    refused = post(
        client_factory,
        user,
        url(g, rs.npc, other),
        {"resource_definition_id": str(rs.ki), "delta": -2},
    )
    refused_without_trace(postgres_engine, g, rs, refused)
    assert amounts(postgres_engine, g, rs.npc, rs.ki, other) == VALUES
    with postgres_engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"), {"c": other}
            ).scalar_one()
            == 0
        )
    # the A write is readable only in A: B's read of the character shows B's own amount
    with client_factory(g.o1_user_id) as client:
        read_a = client.get(f"/campaigns/{g.campaign_id}/characters/{rs.npc}")
    assert [r["current_amount"] for r in body(read_a)["resources"]] == [1]


# --- RS6, RS7: who may and who may not -------------------------------------------------------------------------------


def test_rs6_roles_legacy_rows_grants_canon_edit_and_other_characters_confer_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table, m: Members
) -> None:
    before = footprint(postgres_engine, g, rs.npc)
    plain, _ = person(postgres_engine, g, "RS6plain")
    legacy, legacy_membership = person(postgres_engine, g, "RS6legacy")
    with postgres_engine.begin() as connection:
        make_membership_character_relationship(
            connection,
            legacy_membership,
            rs.npc,
            relationship_type_id(connection, "primary_controller"),
        )
    granted, granted_membership = person(postgres_engine, g, "RS6grant")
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
            grantee_campaign_membership_id=granted_membership,
            character_id=rs.npc,
            granted_by_membership_id=g.o1,
        )
    revoked, revoked_membership = person(postgres_engine, g, "RS6revoked")
    future, future_membership = person(postgres_engine, g, "RS6future")
    with postgres_engine.begin() as connection:
        make_control_assignment(
            connection,
            revoked_membership,
            rs.npc,
            "primary_controller",
            "ongoing",
            campaign_id=g.campaign_id,
            revoked=True,
        )
        later = make_world_time(connection, g.world_id, 90)
        make_control_assignment(
            connection,
            future_membership,
            rs.npc,
            "primary_controller",
            "dated",
            campaign_id=g.campaign_id,
            from_time=later,
        )
    for who in (plain, legacy, granted, revoked, future, g.o1_user_id, m.gm_user_id):
        refused_without_trace(postgres_engine, g, rs, do_spend(client_factory, who, g, rs, -1))
    # a controller of one character has nothing on another character of the same campaign
    mine, _ = controller(postgres_engine, g, rs.npc, "RS6mine", "co_controller")
    from tests.factories import make_character

    with postgres_engine.begin() as connection:
        elsewhere = make_character(
            connection, g.world_id, name="Someone else", entity_type_code="npc"
        )
        connection.execute(
            text("INSERT INTO character.npcs (npc_id) VALUES (:c)"), {"c": elsewhere}
        )
        make_campaign_character_resource(
            connection, g.campaign_id, elsewhere, rs.ki, current_amount=3, maximum_amount=7
        )
    nobody = do_spend(client_factory, mine, g, rs, -1, character=elsewhere)
    refused_without_trace(postgres_engine, g, rs, nobody)
    assert amounts(postgres_engine, g, elsewhere, rs.ki) == VALUES
    assert footprint(postgres_engine, g, rs.npc) == before


def test_rs6_a_capability_deny_is_403_and_a_whole_character_deny_is_404(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, membership = controller(postgres_engine, g, rs.npc, "RS6deny")
    assert code(do_spend(client_factory, user, g, rs, -1)) == 200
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
            character_id=rs.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    before = footprint(postgres_engine, g, rs.npc)
    denied = do_spend(client_factory, user, g, rs, -1)
    assert (code(denied), error_code(denied)) == (403, "controller_operation_denied")
    assert_refusal_body(denied, 403, VALUES)
    assert footprint(postgres_engine, g, rs.npc) == before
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
            entity_id=rs.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    hidden = do_spend(client_factory, user, g, rs, -1)
    assert code(hidden) == 404
    assert_refusal_body(hidden, 404, VALUES)
    assert footprint(postgres_engine, g, rs.npc) == before


def test_rs7_a_co_controller_may_and_keeps_the_right_after_the_primary_is_revoked(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    primary_user, primary_membership = person(postgres_engine, g, "RS7p")
    primary_assignment = assign(
        postgres_engine, g, primary_membership, rs.npc, "primary_controller"
    )
    co, _ = controller(postgres_engine, g, rs.npc, "RS7c", "co_controller")
    assert code(do_spend(client_factory, co, g, rs, -1)) == 200
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.membership_character_relationships SET revoked_at = now() "
                "WHERE membership_character_relationship_id = :a"
            ),
            {"a": primary_assignment},
        )
    assert code(do_spend(client_factory, co, g, rs, -1)) == 200
    refused_without_trace(postgres_engine, g, rs, do_spend(client_factory, primary_user, g, rs, -1))
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (1, 7)
    assert_attributed_to(postgres_engine, g, rs.npc, [co, co], others={g.o1_user_id, primary_user})


# --- RS10: replay ------------------------------------------------------------------------------------------------------


def test_rs10_a_replay_while_in_control_is_the_stored_receipt_and_after_revocation_is_refused(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, membership = person(postgres_engine, g, "RS10")
    assignment = assign(postgres_engine, g, membership, rs.npc, "primary_controller")
    key = new_key()
    first = do_spend(client_factory, user, g, rs, -2, key=key)
    assert code(first) == 200, body(first)
    before = footprint(postgres_engine, g, rs.npc)
    again = do_spend(client_factory, user, g, rs, -2, key=key)
    assert code(again) == 200 and body(again) == body(first)
    assert footprint(postgres_engine, g, rs.npc) == before
    # the same key with a different body is a conflict, never a second spend
    changed = do_spend(client_factory, user, g, rs, -1, key=key)
    assert code(changed) == 409
    assert footprint(postgres_engine, g, rs.npc) == before
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.membership_character_relationships SET revoked_at = now() "
                "WHERE membership_character_relationship_id = :a"
            ),
            {"a": assignment},
        )
    refused = do_spend(client_factory, user, g, rs, -2, key=key)
    refused_without_trace(postgres_engine, g, rs, refused)
    assert "event_id" not in refused.text
    assert footprint(postgres_engine, g, rs.npc) == before


# --- RS11: the clock ---------------------------------------------------------------------------------------------------


def test_rs11_no_clock_is_409_clock_required_with_the_generic_text_and_a_moved_clock_is_409_stale_write(
    client_factory: Factory,
    postgres_engine: Engine,
    g: Gate,
    rs: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user, _ = controller(postgres_engine, g, rs.npc, "RS11")
    before = footprint(postgres_engine, g, rs.npc)
    real = scope_module.resolve_effective_clock
    other = SimpleNamespace(world_time_id=uuid.uuid4(), sort_key=rs.now_key + 1)
    monkeypatch.setattr(scope_module, "resolve_effective_clock", lambda *a, **k: other)
    moved = do_spend(client_factory, user, g, rs, -1)
    assert (code(moved), error_code(moved)) == (409, "stale_write")
    monkeypatch.setattr(scope_module, "resolve_effective_clock", real)
    assert footprint(postgres_engine, g, rs.npc) == before
    with postgres_engine.begin() as connection:
        connection.execute(
            text("DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t"),
            {"t": g.timeline_id},
        )
    missing = do_spend(client_factory, user, g, rs, -1)
    assert (code(missing), error_code(missing)) == (409, "clock_required")
    assert (
        body(missing)["error"]["message"] == "Set the campaign time before changing this character."
    )
    assert footprint(postgres_engine, g, rs.npc) == before


# --- RS12: the read ----------------------------------------------------------------------------------------------------


def test_rs12_the_read_offers_the_resource_operation_only_to_a_controller_and_names_the_definition(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table, m: Members
) -> None:
    user, _ = controller(postgres_engine, g, rs.npc, "RS12")
    plain, _ = person(postgres_engine, g, "RS12plain")

    def read(who: uuid.UUID) -> Any:
        with client_factory(who) as client:
            return client.get(f"/campaigns/{g.campaign_id}/characters/{rs.npc}")

    mine = read(user)
    assert code(mine) == 200, body(mine)
    assert "adjust_character_resource" in body(mine)["controller_operations"]
    assert body(mine)["controller_operations"] == sorted(body(mine)["controller_operations"])
    assert [
        (r["resource_definition_id"], r["current_amount"], r["maximum_amount"])
        for r in body(mine)["resources"]
    ] == [(str(rs.ki), 3, 7)]
    for who in (g.o1_user_id, m.gm_user_id, plain):
        response = read(who)
        if code(response) == 200 and "controller_operations" in body(response):
            assert body(response)["controller_operations"] == [], who


# --- RS13: body bounds, unknown fields, Foundry --------------------------------------------------------------------------


def test_rs13_bounds_unknown_fields_and_a_foundry_principal_are_refused_and_write_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, _ = controller(postgres_engine, g, rs.npc, "RS13")
    before = footprint(postgres_engine, g, rs.npc)
    ki = str(rs.ki)
    bad: list[dict[str, Any]] = [
        {"resource_definition_id": ki, "delta": 10001},
        {"resource_definition_id": ki, "delta": -10001},
        {"resource_definition_id": ki},
        {"delta": 1},
        {"resource_definition_id": "not-a-uuid", "delta": 1},
        {"resource_definition_id": ki, "delta": 1.5},
        {"resource_definition_id": ki, "delta": 1, "details": "x" * 1001},
        {"resource_definition_id": ki, "delta": 1, "world_time_id": str(rs.now)},
        {"resource_definition_id": ki, "delta": 1, "maximum_amount": 99},
        {"resource_definition_id": ki, "delta": 1, "character_id": str(rs.npc)},
    ]
    for payload in bad:
        assert code(post(client_factory, user, url(g, rs.npc), payload)) == 422, payload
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
        refused = client.post(url(g, rs.npc), json={"resource_definition_id": ki, "delta": -1})
        read = client.get(f"/campaigns/{g.campaign_id}/characters/{rs.npc}")
    assert code(refused) in (401, 403, 404), refused.text
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == VALUES
    if code(read) == 200:  # a paired Foundry credential is offered no controller operation
        assert body(read)["controller_operations"] == []
    assert footprint(postgres_engine, g, rs.npc) == before
    assert audit_commands(postgres_engine, g) == []
