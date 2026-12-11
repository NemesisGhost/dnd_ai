# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""A live controller changes hit points through the two named intents (P15-C20-S01-T02; plan §6.2, C1 to C12, C16, C18).

`POST /campaigns/{id}/characters/{cid}/controller/hit-points` and `.../controller/temporary-hit-points` over real HTTP,
on the Gate cast (an NPC, an owner, plain players) with a campaign clock and a state row. The controllers are real
control-assignment rows. Every refusal is judged by what it leaves behind: no event, effect, attribution, audit row or
receipt, and the state row unchanged. The races (C13 to C15) are in `test_controller_hit_points_races.py`; the
structure pins (C17) in `tests/unit/test_controller_hit_points_structure.py`.
"""

import re
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

import dnd_ai.commands._controller_operations as scope_module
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
from tests.database.test_player_profile_controller_edit import (  # noqa: F401 - the autouse fixture
    _tidy_assignments,
    assign,
    person,
)
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_character_state,
    make_control_assignment,
    make_membership_character_relationship,
    make_resource_grant,
    make_timeline_clock,
    make_world_time,
    relationship_type_id,
)
from tests.http_race_support import new_key

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]
_STATE = "campaign.campaign_character_state"
ADJUST = "controller_adjust_hit_points"
TEMP = "controller_set_temporary_hit_points"


@dataclass
class Table:
    """The committed fixture: the NPC has a state row (10 of 20, no temporary) in the gate's campaign."""

    npc: uuid.UUID
    now: uuid.UUID
    now_key: int


@pytest.fixture
def hp(postgres_engine: Engine, g: Gate, npc: uuid.UUID) -> Iterator[Table]:
    with postgres_engine.begin() as connection:
        now = make_world_time(connection, g.world_id, 50)
        make_timeline_clock(connection, g.timeline_id, now)
        make_campaign_character_state(
            connection, g.campaign_id, npc, current_hit_points=10, maximum_hit_points=20
        )
    yield Table(npc=npc, now=now, now_key=50)
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        params = {"t": g.timeline_id, "w": g.world_id}
        campaigns = "SELECT campaign_id FROM campaign.campaigns WHERE timeline_id = :t"
        events = f"SELECT event_id FROM narrative.events WHERE campaign_id IN ({campaigns})"
        for sql in (
            f"DELETE FROM campaign.event_effect_attributions WHERE event_id IN ({events})",
            f"DELETE FROM narrative.event_effects WHERE event_id IN ({events})",
            f"DELETE FROM narrative.events WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM {_STATE} WHERE campaign_id IN ({campaigns})",
            "DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t",
        ):
            cleanup.execute(text(sql), params)  # noqa: S608


# --- requests and probes -------------------------------------------------------------------------------------------


def adjust_url(g: Gate, character: uuid.UUID, campaign: uuid.UUID | None = None) -> str:
    return f"/campaigns/{campaign or g.campaign_id}/characters/{character}/controller/hit-points"


def temp_url(g: Gate, character: uuid.UUID, campaign: uuid.UUID | None = None) -> str:
    return f"/campaigns/{campaign or g.campaign_id}/characters/{character}/controller/temporary-hit-points"


def post(
    factory: Factory, user: uuid.UUID, url: str, payload: dict[str, Any], key: str | None = None
) -> Any:
    headers = {"Idempotency-Key": key} if key else {}
    with factory(user) as client:
        return client.post(url, json=payload, headers=headers)


def do_adjust(
    factory: Factory,
    user: uuid.UUID,
    g: Gate,
    character: uuid.UUID,
    delta: int,
    *,
    key: str | None = None,
    **extra: Any,
) -> Any:
    return post(factory, user, adjust_url(g, character), {"delta": delta, **extra}, key)


def do_temp(
    factory: Factory,
    user: uuid.UUID,
    g: Gate,
    character: uuid.UUID,
    value: int,
    expected: int,
    *,
    key: str | None = None,
    **extra: Any,
) -> Any:
    payload = {"temporary_hit_points": value, "expected_temporary_hit_points": expected, **extra}
    return post(factory, user, temp_url(g, character), payload, key)


def state(
    engine: Engine, g: Gate, character: uuid.UUID, campaign: uuid.UUID | None = None
) -> tuple[int, int, int]:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT current_hit_points, maximum_hit_points, temporary_hit_points "
                f"FROM {_STATE} WHERE campaign_id = :c AND character_id = :k"  # noqa: S608
            ),
            {"c": campaign or g.campaign_id, "k": character},
        ).one()
        return (row[0], row[1], row[2])


def footprint(engine: Engine, g: Gate, character: uuid.UUID) -> dict[str, Any]:
    """What a refused request must leave unchanged: the state row, events, effects, attributions, audit, receipts."""
    with engine.connect() as connection:

        def scalar(sql: str) -> Any:
            return connection.execute(
                text(sql), {"c": g.campaign_id, "k": character, "w": g.world_id}
            ).scalar_one()

        return {
            "state": scalar(
                f"SELECT row_to_json(s)::text FROM {_STATE} s WHERE campaign_id = :c AND character_id = :k"
            ),  # noqa: S608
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
                SELECT et.code AS event_type, e.world_time_id, e.campaign_id, f.previous_value, f.new_value
                FROM narrative.events e
                JOIN narrative.event_types et ON et.event_type_id = e.event_type_id
                JOIN narrative.event_effects f ON f.event_id = e.event_id
                WHERE e.campaign_id = :c AND f.target_entity_id = :k
                ORDER BY e.created_at
            """),
            {"c": g.campaign_id, "k": character},
        ).mappings()
        return [dict(r) for r in rows]


def attributions_of(
    engine: Engine, g: Gate, character: uuid.UUID, campaign: uuid.UUID | None = None
) -> list[dict[str, Any]]:
    """The persisted attribution rows of the character's effects, oldest event first: the effect's target and event,
    the attribution's campaign, basis code and authorizing user (read back from the tables, not counted)."""
    with engine.connect() as connection:
        rows = connection.execute(
            text("""
                SELECT f.target_entity_id AS effect_target, f.event_id AS effect_event,
                       e.campaign_id AS event_campaign, a.event_id AS attribution_event,
                       a.campaign_id AS attribution_campaign, b.code AS basis,
                       a.authorized_by_user_id AS actor
                FROM campaign.event_effect_attributions a
                JOIN narrative.event_effects f ON f.event_effect_id = a.event_effect_id
                JOIN narrative.events e ON e.event_id = f.event_id
                JOIN campaign.effect_attribution_bases b
                  ON b.effect_attribution_basis_id = a.effect_attribution_basis_id
                WHERE a.campaign_id = :c AND f.target_entity_id = :k
                ORDER BY e.created_at, a.recorded_at
            """),
            {"c": campaign or g.campaign_id, "k": character},
        ).mappings()
        return [dict(r) for r in rows]


def assert_attributed_to(
    engine: Engine,
    g: Gate,
    character: uuid.UUID,
    actors: list[uuid.UUID],
    *,
    others: set[uuid.UUID],
) -> None:
    """Exactly one `authorized_at_write` attribution per submitting controller, in order, on the route campaign's
    effect of the character: never the GM, the fixture's owners or any other user (`others`), never NULL."""
    rows = attributions_of(engine, g, character)
    assert [r["actor"] for r in rows] == actors
    for row in rows:
        assert row["actor"] is not None and row["actor"] not in others
        assert row["basis"] == "authorized_at_write"
        assert row["effect_target"] == character
        assert row["attribution_campaign"] == g.campaign_id
        assert row["event_campaign"] == g.campaign_id
        assert row["attribution_event"] == row["effect_event"]


# The documented refusal contract (ACCESS_CONTROL §3ac): a fixed-text error body of `code`, `message` and the
# correlation id, and nothing about the character's state.
_REFUSAL_KEYS = {"code", "message", "correlation_id"}


def assert_refusal_body(response: Any, status: int, state_values: tuple[int, int, int]) -> None:
    """The complete refusal body is the structured error only: no hit-point key anywhere, and no number at all in a
    position a value could occupy (the correlation id and message are strings; the deliberately distinct state
    values are also looked for as whole numbers inside the message)."""
    assert response.status_code == status, response.text
    data = response.json()
    assert set(data) == {"error"}, data
    error = data["error"]
    assert isinstance(error, dict) and set(error) <= _REFUSAL_KEYS, error
    assert all(isinstance(v, str) for v in error.values()), error

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                assert "hit_points" not in str(key) and "hitpoints" not in str(key).lower(), key
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        else:
            assert not isinstance(node, int | float) or isinstance(node, bool), node
            assert node not in state_values, node

    walk(data)
    assert not (
        set(re.findall(r"\b\d+\b", error.get("message", ""))) & {str(v) for v in state_values}
    )


def distinct_state(engine: Engine, g: Gate, character: uuid.UUID) -> tuple[int, int, int]:
    """Deliberately recognisable values (current 13, maximum 37, temporary 11) so a leak cannot be a coincidence."""
    values = (13, 37, 11)
    with engine.begin() as connection:
        connection.execute(
            text(
                f"UPDATE {_STATE} SET current_hit_points = :c, maximum_hit_points = :m, "  # noqa: S608
                "temporary_hit_points = :t WHERE campaign_id = :camp AND character_id = :k"
            ),
            {"c": values[0], "m": values[1], "t": values[2], "camp": g.campaign_id, "k": character},
        )
    assert state(engine, g, character) == values
    return values


def audit_commands(engine: Engine, g: Gate) -> list[str]:
    with engine.connect() as connection:
        return list(
            connection.execute(
                text(
                    "SELECT command_name FROM audit.change_log WHERE world_id = :w ORDER BY change_log_id"
                ),
                {"w": g.world_id},
            ).scalars()
        )


def controller(
    engine: Engine, g: Gate, npc_id: uuid.UUID, label: str, role: str = "primary_controller"
) -> tuple[uuid.UUID, uuid.UUID]:
    user, membership = person(engine, g, label)
    assign(engine, g, membership, npc_id, role)
    return user, membership


# --- C1, C2: the adjust intent ---------------------------------------------------------------------------------


def test_c1_a_primary_and_a_co_controller_adjust_and_the_event_is_attributed_at_the_clock(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    primary, _ = controller(postgres_engine, g, hp.npc, "C1p")
    co, _ = controller(postgres_engine, g, hp.npc, "C1c", "co_controller")
    assert {primary, co}.isdisjoint({g.o1_user_id, g.o2_user_id})
    before = footprint(postgres_engine, g, hp.npc)
    hurt = do_adjust(client_factory, primary, g, hp.npc, -3, key=new_key())
    assert code(hurt) == 200, body(hurt)
    assert (
        body(hurt)["previous_hit_points"],
        body(hurt)["new_hit_points"],
        body(hurt)["changed"],
    ) == (10, 7, True)
    healed = do_adjust(client_factory, co, g, hp.npc, 2)
    assert code(healed) == 200, body(healed)
    assert body(healed)["new_hit_points"] == 9
    assert state(postgres_engine, g, hp.npc) == (9, 20, 0)
    events = events_of(postgres_engine, g, hp.npc)
    assert len(events) == 2
    assert {e["world_time_id"] for e in events} == {hp.now}
    assert {e["campaign_id"] for e in events} == {g.campaign_id}
    after = footprint(postgres_engine, g, hp.npc)
    assert after["events"] == before["events"] + 2
    assert after["effects"] == before["effects"] + 2
    assert after["attributions"] == before["attributions"] + 2
    assert audit_commands(postgres_engine, g) == [ADJUST, ADJUST]
    # the persisted attribution: the submitting controller each time (primary, then co-controller), not the owners
    assert_attributed_to(
        postgres_engine, g, hp.npc, [primary, co], others={g.o1_user_id, g.o2_user_id}
    )


def test_c2_the_delta_is_clamped_and_a_no_op_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, _ = controller(postgres_engine, g, hp.npc, "C2")
    over = do_adjust(client_factory, user, g, hp.npc, 500)
    assert code(over) == 200
    assert (body(over)["new_hit_points"], body(over)["changed"]) == (
        20,
        True,
    )  # clamped at the maximum
    before = footprint(postgres_engine, g, hp.npc)
    same = do_adjust(client_factory, user, g, hp.npc, 5)
    assert code(same) == 200 and body(same)["changed"] is False
    assert footprint(postgres_engine, g, hp.npc) == before
    down = do_adjust(client_factory, user, g, hp.npc, -9999)
    assert (code(down), body(down)["new_hit_points"]) == (
        200,
        0,
    )  # floor, and nothing else happens at zero
    assert state(postgres_engine, g, hp.npc) == (0, 20, 0)
    # only hit-point events exist: nothing at zero writes a death, condition or lifecycle event
    assert {e["event_type"] for e in events_of(postgres_engine, g, hp.npc)} == {
        "hit_points_adjusted"
    }


# --- C3: the temporary-hit-points intent -----------------------------------------------------------------------


def test_c3_temporary_hit_points_are_exact_with_a_required_expected_value(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, _ = controller(postgres_engine, g, hp.npc, "C3")
    ok = do_temp(client_factory, user, g, hp.npc, 7, 0, key=new_key())
    assert code(ok) == 200, body(ok)
    assert state(postgres_engine, g, hp.npc) == (10, 20, 7)  # no absorption, no current change
    before = footprint(postgres_engine, g, hp.npc)
    stale = do_temp(
        client_factory, user, g, hp.npc, 7, 0
    )  # expected 0 but it is 7: refused even though 7 == 7
    assert (code(stale), error_code(stale)) == (409, "stale_write")
    assert footprint(postgres_engine, g, hp.npc) == before
    equal = do_temp(client_factory, user, g, hp.npc, 7, 7)
    assert code(equal) == 200 and body(equal)["changed"] is False
    assert footprint(postgres_engine, g, hp.npc) == before
    cleared = do_temp(client_factory, user, g, hp.npc, 0, 7)
    assert code(cleared) == 200 and state(postgres_engine, g, hp.npc) == (10, 20, 0)
    assert audit_commands(postgres_engine, g) == [TEMP, TEMP]
    # one attribution per change (the no-op and the refusal wrote none), each to this controller and not an owner
    assert_attributed_to(
        postgres_engine, g, hp.npc, [user, user], others={g.o1_user_id, g.o2_user_id}
    )


# --- C4: the clock ---------------------------------------------------------------------------------------------


def test_c4_no_clock_is_409_clock_required_and_a_moved_clock_is_409_stale_write(
    client_factory: Factory,
    postgres_engine: Engine,
    g: Gate,
    hp: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user, _ = controller(postgres_engine, g, hp.npc, "C4")
    before = footprint(postgres_engine, g, hp.npc)
    real = scope_module.resolve_effective_clock
    other = SimpleNamespace(world_time_id=uuid.uuid4(), sort_key=hp.now_key + 1)

    monkeypatch.setattr(scope_module, "resolve_effective_clock", lambda *a, **k: other)
    moved = do_adjust(client_factory, user, g, hp.npc, -1)
    assert (code(moved), error_code(moved)) == (409, "stale_write")
    monkeypatch.setattr(scope_module, "resolve_effective_clock", real)
    assert footprint(postgres_engine, g, hp.npc) == before

    with postgres_engine.begin() as connection:
        connection.execute(
            text("DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t"),
            {"t": g.timeline_id},
        )
    missing = do_adjust(client_factory, user, g, hp.npc, -1)
    assert (code(missing), error_code(missing)) == (409, "clock_required")
    assert footprint(postgres_engine, g, hp.npc) == before


def test_c4_a_caller_world_time_is_rejected(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, _ = controller(postgres_engine, g, hp.npc, "C4b")
    before = footprint(postgres_engine, g, hp.npc)
    for response in (
        do_adjust(client_factory, user, g, hp.npc, -1, world_time_id=str(hp.now)),
        do_temp(client_factory, user, g, hp.npc, 1, 0, world_time_id=str(hp.now)),
    ):
        assert code(response) == 422
    assert footprint(postgres_engine, g, hp.npc) == before


# --- C5, C18: bounds, unknown fields ---------------------------------------------------------------------------


def test_c18_bounds_unknown_fields_and_missing_expected_are_422_and_write_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, _ = controller(postgres_engine, g, hp.npc, "C18")
    before = footprint(postgres_engine, g, hp.npc)
    cases = [
        post(client_factory, user, adjust_url(g, hp.npc), {"delta": 10001}),
        post(client_factory, user, adjust_url(g, hp.npc), {"delta": -10001}),
        post(client_factory, user, adjust_url(g, hp.npc), {}),
        post(client_factory, user, adjust_url(g, hp.npc), {"delta": 1, "maximum_hit_points": 99}),
        post(client_factory, user, adjust_url(g, hp.npc), {"delta": 1, "details": "x" * 1001}),
        post(client_factory, user, temp_url(g, hp.npc), {"temporary_hit_points": 3}),
        post(
            client_factory,
            user,
            temp_url(g, hp.npc),
            {"temporary_hit_points": -1, "expected_temporary_hit_points": 0},
        ),
        post(
            client_factory,
            user,
            temp_url(g, hp.npc),
            {
                "temporary_hit_points": 3,
                "expected_temporary_hit_points": 0,
                "current_hit_points": 1,
            },
        ),
    ]
    assert [code(c) for c in cases] == [422] * len(cases)
    assert footprint(postgres_engine, g, hp.npc) == before


# --- C6, C7: isolation -----------------------------------------------------------------------------------------


def test_c6_a_controller_of_one_campaign_changes_nothing_in_another_and_c7_nothing_on_another_character(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    with postgres_engine.begin() as connection:
        # F-S03-3 (plan §8): both campaigns' ruleset versions are explicit. Campaign A's is the pin the shared `Gate`
        # fixture gave it in its fresh world, before any other ruleset existed there. The world now also holds the NPC's
        # species ruleset (`make_character` provisions one), so an unpinned campaign B could take either; B is pinned to
        # A's version, as the scenario intends (the same rules in both campaigns, only the campaign differs).
        version = connection.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": g.campaign_id},
        ).scalar_one()
        species_version = connection.execute(
            text("""
                SELECT s.ruleset_version_id FROM character.characters c
                JOIN rules.species s ON s.species_id = c.species_id
                WHERE c.character_id = :n
            """),
            {"n": hp.npc},
        ).scalar_one()
        assert (
            version != species_version
        )  # A is on the world's original ruleset, not the species one
        other = make_campaign(
            connection,
            g.timeline_id,
            "Campaign B",
            ruleset_version_id=version,
            lifecycle_status_code="pending",
        )
        assert (
            connection.execute(
                text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
                {"c": other},
            ).scalar_one()
            == version
        )
        make_campaign_character_state(
            connection, other, hp.npc, current_hit_points=10, maximum_hit_points=20
        )
        second = hp.npc  # placeholder name for readability below
    user, _ = controller(postgres_engine, g, hp.npc, "C6")
    assert code(do_adjust(client_factory, user, g, hp.npc, -4)) == 200
    assert state(postgres_engine, g, second, other) == (10, 20, 0)
    assert attributions_of(postgres_engine, g, hp.npc, other) == []
    # the same user has no standing in campaign B
    refused = post(client_factory, user, adjust_url(g, hp.npc, other), {"delta": -4})
    assert code(refused) in (403, 404)
    assert_refusal_body(refused, code(refused), (10, 20, 0))
    assert state(postgres_engine, g, hp.npc, other) == (10, 20, 0)
    # and no standing on any other character of campaign A
    with postgres_engine.begin() as connection:
        from tests.factories import make_character

        elsewhere = make_character(
            connection, g.world_id, name="Someone else", entity_type_code="npc"
        )
        connection.execute(
            text("INSERT INTO character.npcs (npc_id) VALUES (:c)"), {"c": elsewhere}
        )
        make_campaign_character_state(
            connection, g.campaign_id, elsewhere, current_hit_points=10, maximum_hit_points=20
        )
    nobody = do_adjust(client_factory, user, g, elsewhere, -4)
    assert code(nobody) in (403, 404)
    assert_refusal_body(nobody, code(nobody), (10, 20, 0))
    assert state(postgres_engine, g, elsewhere) == (10, 20, 0)


# --- C8: what confers nothing ----------------------------------------------------------------------------------


def test_c8_roles_legacy_relationships_grants_and_canon_edit_confer_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table, m: Members
) -> None:
    values = distinct_state(postgres_engine, g, hp.npc)
    before = footprint(postgres_engine, g, hp.npc)
    # a plain player with no assignment
    plain, plain_membership = person(postgres_engine, g, "C8plain")
    # a legacy (non-assignment) controller relationship
    legacy, legacy_membership = person(postgres_engine, g, "C8legacy")
    with postgres_engine.begin() as connection:
        make_membership_character_relationship(
            connection,
            legacy_membership,
            hp.npc,
            relationship_type_id(connection, "primary_controller"),
        )
    # an explicit allow of the matrix capability on the character
    granted, granted_membership = person(postgres_engine, g, "C8grant")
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
            character_id=hp.npc,
            granted_by_membership_id=g.o1,
        )
    # a revoked assignment and a dated one not in effect
    revoked, revoked_membership = person(postgres_engine, g, "C8revoked")
    with postgres_engine.begin() as connection:
        make_control_assignment(
            connection,
            revoked_membership,
            hp.npc,
            "primary_controller",
            "ongoing",
            campaign_id=g.campaign_id,
            revoked=True,
        )
    future, future_membership = person(postgres_engine, g, "C8future")
    with postgres_engine.begin() as connection:
        later = make_world_time(connection, g.world_id, 90)
        make_control_assignment(
            connection,
            future_membership,
            hp.npc,
            "primary_controller",
            "dated",
            campaign_id=g.campaign_id,
            from_time=later,
        )
    for who in (plain, legacy, granted, revoked, future, g.o1_user_id, m.gm_user_id):
        for response in (
            do_adjust(client_factory, who, g, hp.npc, -1),
            do_temp(client_factory, who, g, hp.npc, 1, 0),
        ):
            assert code(response) in (403, 404), (who, body(response))
            assert_refusal_body(response, code(response), values)
    assert footprint(postgres_engine, g, hp.npc) == before


# --- C9: denies ------------------------------------------------------------------------------------------------


def test_c9_a_capability_deny_is_403_and_a_whole_character_deny_is_404(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, membership = controller(postgres_engine, g, hp.npc, "C9")
    assert code(do_adjust(client_factory, user, g, hp.npc, -1)) == 200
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
            character_id=hp.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    values = distinct_state(postgres_engine, g, hp.npc)
    before = footprint(postgres_engine, g, hp.npc)
    denied = do_adjust(client_factory, user, g, hp.npc, -1)
    assert (code(denied), error_code(denied)) == (403, "controller_operation_denied")
    assert_refusal_body(denied, 403, values)
    assert_refusal_body(do_temp(client_factory, user, g, hp.npc, 1, values[2]), 403, values)
    assert footprint(postgres_engine, g, hp.npc) == before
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
            entity_id=hp.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    hidden = do_adjust(client_factory, user, g, hp.npc, -1)
    assert_refusal_body(hidden, 404, values)
    assert_refusal_body(do_temp(client_factory, user, g, hp.npc, 1, values[2]), 404, values)
    assert footprint(postgres_engine, g, hp.npc) == before


# --- C10, C11: lifecycle and missing state ---------------------------------------------------------------------


def test_c10_an_archived_or_non_canon_character_is_refused_and_c11_missing_state_is_409(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, _ = controller(postgres_engine, g, hp.npc, "C10")
    before = footprint(postgres_engine, g, hp.npc)
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE core.entities SET lifecycle_status_id = (SELECT lifecycle_status_id FROM core.lifecycle_statuses "
                "WHERE code = 'archived') WHERE entity_id = :c"
            ),
            {"c": hp.npc},
        )
    archived = do_adjust(client_factory, user, g, hp.npc, -1)
    assert code(archived) in (404, 409)
    assert footprint(postgres_engine, g, hp.npc) == before
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE core.entities SET lifecycle_status_id = (SELECT lifecycle_status_id FROM core.lifecycle_statuses "
                "WHERE code = 'active') WHERE entity_id = :c"
            ),
            {"c": hp.npc},
        )
        connection.execute(
            text(f"DELETE FROM {_STATE} WHERE campaign_id = :c AND character_id = :k"),
            {"c": g.campaign_id, "k": hp.npc},
        )  # noqa: S608
    missing = do_adjust(client_factory, user, g, hp.npc, -1)
    assert (code(missing), error_code(missing)) == (409, "character_state_not_initialized")
    with postgres_engine.connect() as connection:
        assert (
            connection.execute(
                text(f"SELECT count(*) FROM {_STATE} WHERE character_id = :k"), {"k": hp.npc}
            ).scalar_one()
            == 0
        )  # noqa: S608


# --- C12: replay -----------------------------------------------------------------------------------------------


def test_c12_a_replay_while_in_control_is_the_stored_receipt_and_after_revocation_is_refused(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, membership = person(postgres_engine, g, "C12")
    assignment = assign(postgres_engine, g, membership, hp.npc, "primary_controller")
    key = new_key()
    first = do_adjust(client_factory, user, g, hp.npc, -2, key=key)
    assert code(first) == 200, body(first)
    before = footprint(postgres_engine, g, hp.npc)
    again = do_adjust(client_factory, user, g, hp.npc, -2, key=key)
    assert code(again) == 200 and body(again) == body(first)
    assert footprint(postgres_engine, g, hp.npc) == before
    values = distinct_state(postgres_engine, g, hp.npc)
    before = footprint(postgres_engine, g, hp.npc)
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.membership_character_relationships SET revoked_at = now() "
                "WHERE membership_character_relationship_id = :a"
            ),
            {"a": assignment},
        )
    refused = do_adjust(client_factory, user, g, hp.npc, -2, key=key)
    assert code(refused) in (403, 404)
    assert_refusal_body(refused, code(refused), values)
    assert "event_id" not in refused.text
    assert footprint(postgres_engine, g, hp.npc) == before


# --- C16: the read affordance ----------------------------------------------------------------------------------


def test_c16_the_character_read_names_the_controller_operations_only_for_a_live_controller(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table, m: Members
) -> None:
    user, membership = controller(postgres_engine, g, hp.npc, "C16")
    plain, _ = person(postgres_engine, g, "C16plain")

    def read(who: uuid.UUID) -> Any:
        with client_factory(who) as client:
            return client.get(f"/campaigns/{g.campaign_id}/characters/{hp.npc}")

    mine = read(user)
    assert code(mine) == 200, body(mine)
    assert body(mine)["controller_operations"] == [
        "adjust_character_resource",  # P15-C20-S02-T01 added the resource code
        "adjust_hit_points",
        "apply_character_condition",  # P15-C20-S02-T02 added the two condition codes
        "attune_item",  # P15-C20-S03-T02 added the four item codes
        "end_item_attunement",
        "equip_item",
        "remove_character_condition",
        "set_temporary_hit_points",
        "unequip_item",
    ]
    for who in (g.o1_user_id, m.gm_user_id, plain):
        response = read(who)
        if code(response) == 200 and "controller_operations" in body(response):
            assert body(response)["controller_operations"] == [], who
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
            character_id=hp.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    denied = read(user)
    assert code(denied) == 200 and body(denied)["controller_operations"] == []


# keep an unused-name guard honest for the linter
_ = relationship_type_id
