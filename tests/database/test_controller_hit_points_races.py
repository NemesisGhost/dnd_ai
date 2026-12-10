# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""Races of the controller hit-point intents, over real HTTP (P15-C20-S01-T02; plan §6.2, C13 to C15).

Every request runs through `TestClient` and the real routes on its own thread and connection.
`StatementGate` stops the *first* request at a named statement, before it executes, so it holds every lock it took
earlier; `run_gated` then proves through `pg_blocking_pids` that the second request is genuinely waiting on that
session before releasing it. No sleeps. Each case asserts the status codes, the committed rows, the audit rows and
that the database's deadlock counter did not move.

- C13: revocation first (the controller request waits, re-reads its authority and writes nothing).
- C14: operation first (the revocation waits on the assignment row the operation holds `FOR SHARE`; both commit).
- C15: a controller delta against a GM canonical delta serialize in one valid order.
"""

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.database.test_campaign_owner_gate import (  # noqa: F401 - fixtures used by name
    Gate,
    client_factory,
    g,
)
from tests.database.test_character_public_profile_api import body, code
from tests.database.test_character_public_profile_restrictions import npc  # noqa: F401 - fixture
from tests.database.test_character_reveal_delegation import (  # noqa: F401 - fixtures used by name
    Members,
    m,
)
from tests.database.test_controller_hit_points import (  # noqa: F401 - fixtures used by name
    Table,
    audit_commands,
    controller,
    do_adjust,
    events_of,
    hp,
    state,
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
from tests.http_race_support import (
    deadlock_count,
    run_in_thread,
    wait_until_pid_blocks,
)

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]

# The state row's lock, taken after the scope's locks (assignment rows included) and before the write.
STATE_LOCK = r"FROM campaign\.campaign_character_state WHERE campaign_id = .* FOR UPDATE"
EVENT_INSERT = r"^INSERT INTO narrative\.events"


def test_c13_revocation_first_the_controller_waits_is_refused_and_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, membership = person(postgres_engine, g, "C13")
    assignment = assign(postgres_engine, g, membership, hp.npc, "primary_controller")
    with watching(
        postgres_engine, EVENT_INSERT + "|^UPDATE campaign\\.campaign_character_state"
    ) as writes:
        revoked, adjusted, baseline = run_gated(
            postgres_engine,
            AUDIT_INSERT,  # the revocation holds the assignment row and has not audited
            revoke_assignment(client_factory, g, assignment),
            # unkeyed, so its first wait is the command scope's own lock on the assignment rows
            lambda: do_adjust(client_factory, user, g, hp.npc, -3),
        )
    assert code(revoked) == 200, body(revoked)
    assert code(adjusted) in (403, 404), body(adjusted)
    assert writes == []  # refused before any write, not rolled back after one
    assert assignment_revoked(postgres_engine, assignment)
    assert state(postgres_engine, g, hp.npc) == (10, 20, 0)
    assert events_of(postgres_engine, g, hp.npc) == []
    assert deadlock_count(postgres_engine) == baseline


def test_c14_operation_first_the_revocation_waits_on_the_assignment_row_and_both_commit(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, membership = person(postgres_engine, g, "C14")
    assignment = assign(postgres_engine, g, membership, hp.npc, "primary_controller")
    adjusted, revoked, baseline = run_gated(
        postgres_engine,
        STATE_LOCK,  # the operation holds the assignment rows `FOR SHARE` and has not taken the state row
        lambda: do_adjust(client_factory, user, g, hp.npc, -3),
        revoke_assignment(client_factory, g, assignment),
    )
    assert code(adjusted) == 200, body(adjusted)
    assert code(revoked) == 200, body(revoked)
    assert assignment_revoked(postgres_engine, assignment)
    assert state(postgres_engine, g, hp.npc) == (7, 20, 0)
    assert audit_commands(postgres_engine, g)[0] == "controller_adjust_hit_points"
    assert deadlock_count(postgres_engine) == baseline
    # and afterwards the same person is refused
    after = do_adjust(client_factory, user, g, hp.npc, -1)
    assert code(after) in (403, 404)
    assert state(postgres_engine, g, hp.npc) == (7, 20, 0)


def test_c15_a_controller_delta_and_a_gm_delta_serialize_in_one_valid_order(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    user, _ = controller(postgres_engine, g, hp.npc, "C15")

    def gm_adjust() -> object:
        with client_factory(g.o1_user_id) as client:
            return client.post(
                f"/campaigns/{g.campaign_id}/characters/{hp.npc}/hit-points",
                json={"world_time_id": str(hp.now), "delta": -5},
            )

    controller_first, gm, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the controller holds the state row and has not audited
        lambda: do_adjust(client_factory, user, g, hp.npc, 15),  # 10 -> 20 (clamped)
        gm_adjust,
    )
    assert code(controller_first) == 200, body(controller_first)
    assert code(gm) == 200, body(gm)  # type: ignore[arg-type]
    # the GM waited on the state row, so the valid serialization is controller then GM: 20 - 5. A GM-first order
    # would give 5 then +15 = 20; the clamp makes the two orders differ, so this pins the order that happened.
    assert state(postgres_engine, g, hp.npc) == (15, 20, 0)
    values = [(e["previous_value"], e["new_value"]) for e in events_of(postgres_engine, g, hp.npc)]
    assert len(values) == 2
    assert deadlock_count(postgres_engine) == baseline


def test_c14_the_operation_waits_on_the_live_assignment_row_and_is_refused_when_it_was_revoked(
    client_factory: Factory, postgres_engine: Engine, g: Gate, hp: Table
) -> None:
    """The wait is on the assignment row itself (probe 1 of plan §6.2 removes the row's `FOR SHARE`): a session
    holding that row `FOR UPDATE`, as a revocation does, makes the request wait, observed through `pg_blocking_pids`
    and never a sleep; once the revocation commits the request judges afresh, is refused and writes nothing."""
    user, membership = person(postgres_engine, g, "C14b")
    assignment = assign(postgres_engine, g, membership, hp.npc, "primary_controller")
    baseline = deadlock_count(postgres_engine)
    with watching(
        postgres_engine,
        r"^(INSERT INTO narrative\.events|UPDATE campaign\.campaign_character_state)",
    ) as writes:
        with postgres_engine.connect() as holder:
            transaction = holder.begin()
            holder_pid = holder.execute(text("SELECT pg_backend_pid()")).scalar_one()
            holder.execute(
                text(
                    "SELECT 1 FROM security.membership_character_relationships "
                    "WHERE membership_character_relationship_id = :a FOR UPDATE"
                ),
                {"a": assignment},
            )
            request = run_in_thread(
                "controller", lambda: do_adjust(client_factory, user, g, hp.npc, -3)
            )
            wait_until_pid_blocks(postgres_engine, holder_pid)
            assert not request.finished()
            holder.execute(
                text(
                    "UPDATE security.membership_character_relationships SET revoked_at = now() "
                    "WHERE membership_character_relationship_id = :a"
                ),
                {"a": assignment},
            )
            transaction.commit()
        response = request.wait("controller")
    assert code(response) in (403, 404), body(response)
    assert writes == []
    assert state(postgres_engine, g, hp.npc) == (10, 20, 0)
    assert deadlock_count(postgres_engine) == baseline
