# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""Races of the designation writers and the controller condition intents, over real HTTP (P15-C20-S02-T02; plan §4.1.5,
CD3, CD9 and the CD10 revocation race).

Every request runs through `TestClient` and the real routes on its own thread and connection. `StatementGate` stops the
*first* request at a named statement, before it executes, so it holds every lock it took earlier; `run_gated` then
proves through `pg_blocking_pids` that the second request is genuinely waiting on that session before releasing it.
No sleeps. Each case asserts the status codes, the committed rows and that the database's deadlock counter did not move.

- CD3: two concurrent designations of one condition serialize on the advisory lock; the second returns `changed=false`.
- CD9: a controller application holds the designation row `FOR SHARE`, so a concurrent end waits for it; and an end that
  commits first refuses the controller, which writes nothing.
- CD10: revocation first and operation first for a condition intent.
"""

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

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
from tests.database.test_controller_conditions import (
    APPLY,
    applied,
    audit_commands,
    do_apply,
    events_of,
)
from tests.database.test_controller_hit_points import controller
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
from tests.database.test_self_manageable_conditions import (  # noqa: F401 - fixtures used by name
    Conditions,
    audits,
    cd,
    designate,
    end,
    rows,
)
from tests.http_race_support import deadlock_count

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]

# The designation row's share lock, taken after the scope's locks (assignment rows included) and before the clock and
# the write: a controller request stopped here holds the assignment rows and nothing of the designation.
DESIGNATION_READ = (
    r"FROM campaign\.campaign_self_manageable_conditions WHERE campaign_id = .* FOR SHARE"
)
WRITES = r"^(INSERT INTO narrative\.events|INSERT INTO campaign\.campaign_character_conditions)"


def test_cd3_two_designations_of_one_condition_serialize_on_the_advisory_lock(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    first, second, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the first holds the advisory lock and its new row and has not audited
        lambda: designate(client_factory, g, cd.prone),
        lambda: designate(client_factory, g, cd.prone, user=g.o2_user_id),
    )
    assert code(first) == 200 and body(first)["changed"] is True, body(first)
    assert code(second) == 200 and body(second)["changed"] is False, body(second)  # type: ignore[arg-type]
    current = [r for r in rows(postgres_engine, g) if not r["ended"]]
    assert len(current) == 1 and current[0]["designated_by_user_id"] == g.o1_user_id
    assert len(audits(postgres_engine, g)) == 1  # the second changed nothing
    assert deadlock_count(postgres_engine) == baseline


def test_cd9_a_controller_application_holds_the_designation_and_a_concurrent_end_waits_for_it(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    user, _ = controller(postgres_engine, g, cd.npc, "CD9a")
    applied_response, ended, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the controller holds the designation `FOR SHARE` and has not audited
        lambda: do_apply(client_factory, user, g, cd, cd.prone),
        lambda: end(client_factory, g, cd.prone),
    )
    assert code(applied_response) == 200, body(applied_response)
    assert code(ended) == 200 and body(ended)["changed"] is True, body(ended)  # type: ignore[arg-type]
    assert applied(postgres_engine, g, cd.npc) == [
        cd.prone
    ]  # the application committed first, whole
    assert [r["ended"] for r in rows(postgres_engine, g)] == [True]
    assert deadlock_count(postgres_engine) == baseline


def test_cd9_an_end_that_commits_first_refuses_the_waiting_controller_which_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    user, _ = controller(postgres_engine, g, cd.npc, "CD9b")
    with watching(postgres_engine, WRITES) as writes:
        ended, refused, baseline = run_gated(
            postgres_engine,
            AUDIT_INSERT,  # the end holds the designation row `FOR UPDATE` (already ended in its transaction)
            lambda: end(client_factory, g, cd.prone),
            lambda: do_apply(client_factory, user, g, cd, cd.prone),
        )
    assert code(ended) == 200, body(ended)
    assert (code(refused), error_code(refused)) == (403, "condition_not_self_manageable")  # type: ignore[arg-type]
    assert writes == []  # refused before any write
    assert applied(postgres_engine, g, cd.npc) == []
    assert events_of(postgres_engine, g, cd.npc) == []
    assert deadlock_count(postgres_engine) == baseline


def test_cd10_revocation_first_the_condition_intent_waits_is_refused_and_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    user, membership = person(postgres_engine, g, "CD10a")
    assignment = assign(postgres_engine, g, membership, cd.npc, "primary_controller")
    with watching(postgres_engine, WRITES) as writes:
        revoked, refused, baseline = run_gated(
            postgres_engine,
            AUDIT_INSERT,  # the revocation holds the assignment row and has not audited
            revoke_assignment(client_factory, g, assignment),
            lambda: do_apply(client_factory, user, g, cd, cd.prone),
        )
    assert code(revoked) == 200, body(revoked)
    assert code(refused) in (403, 404), body(refused)  # type: ignore[arg-type]
    assert writes == []
    assert assignment_revoked(postgres_engine, assignment)
    assert applied(postgres_engine, g, cd.npc) == []
    assert deadlock_count(postgres_engine) == baseline


def test_cd10_operation_first_the_revocation_waits_on_the_assignment_row_and_both_commit(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    user, membership = person(postgres_engine, g, "CD10b")
    assignment = assign(postgres_engine, g, membership, cd.npc, "primary_controller")
    done, revoked, baseline = run_gated(
        postgres_engine,
        DESIGNATION_READ,  # the operation holds the assignment rows `FOR SHARE`, not yet the designation
        lambda: do_apply(client_factory, user, g, cd, cd.prone),
        revoke_assignment(client_factory, g, assignment),
    )
    assert code(done) == 200, body(done)
    assert code(revoked) == 200, body(revoked)
    assert assignment_revoked(postgres_engine, assignment)
    assert applied(postgres_engine, g, cd.npc) == [cd.prone]
    assert audit_commands(postgres_engine, g)[0][0] == APPLY
    assert deadlock_count(postgres_engine) == baseline
    after = do_apply(client_factory, user, g, cd, cd.prone)
    assert code(after) in (403, 404)
