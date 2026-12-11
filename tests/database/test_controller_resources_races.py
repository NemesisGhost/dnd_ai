# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""Races of the controller resource intent, over real HTTP (P15-C20-S02-T01; plan §4.1.5, RS8 and RS9).

Every request runs through `TestClient` and the real routes on its own thread and connection. `StatementGate` stops the
*first* request at a named statement, before it executes, so it holds every lock it took earlier; `run_gated` then
proves through `pg_blocking_pids` that the second request is genuinely waiting on that session before releasing it.
No sleeps. Each case asserts the status codes, the committed rows and that the database's deadlock counter did not move.

- RS8: two spends of the last unit (controller and GM) serialize on the resource row, in both orders; one succeeds, the
  other is refused `resource_out_of_bounds`.
- RS9: revocation first (the controller request waits, re-reads its authority and writes nothing) and operation first
  (the revocation waits on the assignment row the operation holds `FOR SHARE`; both commit).
"""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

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
from tests.database.test_controller_hit_points import audit_commands, controller
from tests.database.test_controller_resources import (  # noqa: F401 - fixtures used by name
    INTENT,
    Table,
    amounts,
    do_spend,
    events_of,
    rs,
)
from tests.database.test_player_profile_controller_edit import (  # noqa: F401 - the autouse fixture
    _tidy_assignments,
    assign,
    person,
)
from tests.database.test_player_profile_controller_edit_races import (
    AUDIT_INSERT,
    assignment_revoked,
    revoke_assignment,
    watching,
)
from tests.database.test_player_profile_copy_races import run_gated
from tests.http_race_support import deadlock_count

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]

# The resource row's lock, taken after the scope's locks (assignment rows included) and before the write.
RESOURCE_LOCK = r"FROM campaign\.campaign_character_resources WHERE campaign_id = .* FOR UPDATE"
WRITES = r"^(INSERT INTO narrative\.events|UPDATE campaign\.campaign_character_resources)"


def last_unit(engine: Engine, g: Gate, rs: Table) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE campaign.campaign_character_resources SET current_amount = 1 "
                "WHERE campaign_id = :c AND character_id = :k AND resource_definition_id = :r"
            ),
            {"c": g.campaign_id, "k": rs.npc, "r": rs.ki},
        )


def gm_spend(factory: Factory, g: Gate, rs: Table, delta: int) -> Callable[[], Any]:
    def run() -> Any:
        with factory(g.o1_user_id) as client:
            return client.post(
                f"/campaigns/{g.campaign_id}/characters/{rs.npc}/resources",
                json={
                    "resource_definition_id": str(rs.ki),
                    "delta": delta,
                    "world_time_id": str(rs.now),
                },
            )

    return run


def test_rs8_the_controller_holds_the_last_unit_and_the_gm_waits_then_is_refused(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, _ = controller(postgres_engine, g, rs.npc, "RS8a")
    last_unit(postgres_engine, g, rs)
    spent, gm, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the controller holds the resource row and has not audited
        lambda: do_spend(client_factory, user, g, rs, -1),
        gm_spend(client_factory, g, rs, -1),
    )
    assert code(spent) == 200, body(spent)
    assert (code(gm), error_code(gm)) == (400, "resource_out_of_bounds")  # type: ignore[arg-type]
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (0, 7)
    assert len(events_of(postgres_engine, g, rs.npc)) == 1  # one write, not two
    assert deadlock_count(postgres_engine) == baseline


def test_rs8_the_gm_holds_the_last_unit_and_the_controller_waits_then_is_refused(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, _ = controller(postgres_engine, g, rs.npc, "RS8b")
    last_unit(postgres_engine, g, rs)
    gm, refused, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the GM's canonical write holds the resource row and has not audited
        gm_spend(client_factory, g, rs, -1),
        lambda: do_spend(client_factory, user, g, rs, -1),
    )
    assert code(gm) == 200, body(gm)
    assert (code(refused), error_code(refused)) == (400, "resource_out_of_bounds")
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (0, 7)
    assert len(events_of(postgres_engine, g, rs.npc)) == 1
    assert deadlock_count(postgres_engine) == baseline


def test_rs9_revocation_first_the_controller_waits_is_refused_and_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, membership = person(postgres_engine, g, "RS9a")
    assignment = assign(postgres_engine, g, membership, rs.npc, "primary_controller")
    with watching(postgres_engine, WRITES) as writes:
        revoked, spent, baseline = run_gated(
            postgres_engine,
            AUDIT_INSERT,  # the revocation holds the assignment row and has not audited
            revoke_assignment(client_factory, g, assignment),
            lambda: do_spend(client_factory, user, g, rs, -1),
        )
    assert code(revoked) == 200, body(revoked)
    assert code(spent) in (403, 404), body(spent)
    assert writes == []  # refused before any write, not rolled back after one
    assert assignment_revoked(postgres_engine, assignment)
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (3, 7)
    assert events_of(postgres_engine, g, rs.npc) == []
    assert deadlock_count(postgres_engine) == baseline


def test_rs9_operation_first_the_revocation_waits_on_the_assignment_row_and_both_commit(
    client_factory: Factory, postgres_engine: Engine, g: Gate, rs: Table
) -> None:
    user, membership = person(postgres_engine, g, "RS9b")
    assignment = assign(postgres_engine, g, membership, rs.npc, "primary_controller")
    spent, revoked, baseline = run_gated(
        postgres_engine,
        RESOURCE_LOCK,  # the operation holds the assignment rows `FOR SHARE` and has not taken the resource row
        lambda: do_spend(client_factory, user, g, rs, -1),
        revoke_assignment(client_factory, g, assignment),
    )
    assert code(spent) == 200, body(spent)
    assert code(revoked) == 200, body(revoked)
    assert assignment_revoked(postgres_engine, assignment)
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (2, 7)
    assert audit_commands(postgres_engine, g)[0] == INTENT
    assert deadlock_count(postgres_engine) == baseline
    after = do_spend(client_factory, user, g, rs, -1)
    assert code(after) in (403, 404)
    assert amounts(postgres_engine, g, rs.npc, rs.ki) == (2, 7)
