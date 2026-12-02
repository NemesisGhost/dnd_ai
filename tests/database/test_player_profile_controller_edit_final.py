# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""What the controller profile edit's final authorization statement judges (C12-S01-T02 review F2 and F3).

Each case parks a real HTTP request with `tests/http_race_support.py::StatementGate` (strict) at the plan's final
statement (`WITH clock AS MATERIALIZED (SELECT clock_timestamp() ...)`, the first statement of a request that matches
it), commits a change from the test, and only then releases the request. The change needs no lock the parked request
holds (the replay holds no account lock; the edit takes no clock lock), so it commits at once and the final statement
sees it under READ COMMITTED.

- F2: a keyed **replay** whose account is disabled after its pre-check is refused at the final check (404), and
  returns, writes and discloses nothing. The replay never runs the command, so the shared lock prefix's account check
  does not cover it: only the route's `account.active` requirement, registered before the idempotency lookup, does.
- F3: a **fresh** keyed edit whose dated assignment lapses (the campaign clock advances past its end) after the
  command's fresh lock-time judgement and after its writes is refused at the final check: the profile, its version,
  the audit row and the receipt all roll back. No clock lock is taken (plan 2.6); the change is committed *before*
  the final statement, which is the instant the documented contract promises to see.

Each has a control: the same gate released with no change succeeds, so the gate itself refuses nothing.
"""

import uuid
from collections.abc import Callable, Iterator
from typing import Any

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
from tests.database.test_player_profile_controller_edit import (  # noqa: F401 - the autouse fixture
    _tidy_assignments,
    assign,
    audit_rows,
    edit,
    person,
    receipts,
    versions,
    written,
)
from tests.database.test_player_profile_controller_edit_races import watching
from tests.database.test_r01_s2_profile_routes import FINAL
from tests.factories import make_world_time
from tests.http_race_support import StatementGate, new_key, run_in_thread
from tests.player_profile_support import markers

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]

PROFILE_WRITES = r"^(INSERT INTO|UPDATE) campaign\.character_player_profile(s|_versions)"


def gated(engine: Engine, request: Callable[[], Any], change: Callable[[], None] | None) -> Any:
    """Run `request` to the plan's final statement, commit `change` (if any), release, and return the response."""
    with StatementGate(engine, FINAL, strict=True) as final:
        running = final.track(run_in_thread("edit", request))
        final.wait_reached()
        if change is not None:
            change()
        final.release()
        return running.wait("the request finishes")


# --- F2: the active account is rechecked on a keyed replay ----------------------------------------------------------


def _first_write(
    factory: Factory, engine: Engine, g: Gate, npc: uuid.UUID, label: str
) -> tuple[uuid.UUID, str, str, Any]:
    user, membership = person(engine, g, label)
    assign(engine, g, membership, npc, "primary_controller")
    key = new_key()
    marker = markers(label)["personality"]
    first = edit(factory, user, g, npc, None, key=key, personality=marker)
    assert code(first) == 201, body(first)
    return user, key, marker, first


def test_f2_control_a_gated_replay_with_nothing_changed_returns_the_receipt(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID
) -> None:
    user, key, marker, first = _first_write(client_factory, postgres_engine, g, npc, "F2C")
    state = written(postgres_engine, g, npc)
    replay = gated(
        postgres_engine,
        lambda: edit(client_factory, user, g, npc, None, key=key, personality=marker),
        None,
    )
    assert code(replay) == 201 and body(replay) == body(first)
    assert written(postgres_engine, g, npc) == state


def test_f2_an_account_disabled_after_the_replays_precheck_is_refused_at_the_final_check(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID
) -> None:
    user, key, marker, first = _first_write(client_factory, postgres_engine, g, npc, "F2")
    state = written(postgres_engine, g, npc)
    stored = receipts(postgres_engine, key)

    def disable() -> None:
        with postgres_engine.begin() as connection:
            connection.execute(
                text("SET LOCAL lock_timeout = '5s'")
            )  # nothing the replay holds may block it
            moved = connection.execute(
                text(
                    "UPDATE security.users SET lifecycle_status_id = (SELECT lifecycle_status_id FROM "
                    "core.lifecycle_statuses WHERE code = 'inactive') WHERE user_id = :u"
                ),
                {"u": user},
            ).rowcount
            assert moved == 1

    replay = gated(
        postgres_engine,
        lambda: edit(client_factory, user, g, npc, None, key=key, personality=marker),
        disable,
    )
    assert code(replay) == 404, body(replay)
    # no part of the stored receipt leaves, and nothing is written or re-stored
    for value in body(first).values():
        if isinstance(value, str):
            assert value not in replay.text
    assert marker not in replay.text
    assert written(postgres_engine, g, npc) == state
    assert receipts(postgres_engine, key) == stored


# --- F3: the final controller check sees a clock advance committed before it ---------------------------------------


@pytest.fixture
def clock(postgres_engine: Engine, g: Gate) -> Iterator[dict[int, uuid.UUID]]:
    """World times 10, 15, 20 and 25 in the Gate world, and the Gate timeline's campaign clock at 15."""
    with postgres_engine.begin() as connection:
        times = {sort: make_world_time(connection, g.world_id, sort) for sort in (10, 15, 20, 25)}
        connection.execute(
            text(
                "INSERT INTO campaign.timeline_clocks (timeline_id, current_world_time_id) VALUES (:t, :w)"
            ),
            {"t": g.timeline_id, "w": times[15]},
        )
    yield times
    with postgres_engine.begin() as connection:
        connection.execute(
            text("DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t"),
            {"t": g.timeline_id},
        )


def _dated_controller(
    engine: Engine, g: Gate, npc: uuid.UUID, times: dict[int, uuid.UUID], label: str
) -> uuid.UUID:
    """A co-controller whose dated assignment runs from 10 to 20: live at the clock's 15, lapsed at 25."""
    user, membership = person(engine, g, label)
    assign(
        engine, g, membership, npc, "co_controller", "dated", from_time=times[10], to_time=times[20]
    )
    return user


def _advance(engine: Engine, g: Gate, to: uuid.UUID) -> Callable[[], None]:
    def run() -> None:
        with engine.begin() as connection:
            connection.execute(
                text("SET LOCAL lock_timeout = '5s'")
            )  # the edit takes no clock lock
            moved = connection.execute(
                text(
                    "UPDATE campaign.timeline_clocks SET current_world_time_id = :w WHERE timeline_id = :t"
                ),
                {"w": to, "t": g.timeline_id},
            ).rowcount
            assert moved == 1

    return run


def test_f3_control_a_gated_dated_controller_edit_with_the_clock_unchanged_commits(
    client_factory: Factory,
    postgres_engine: Engine,
    g: Gate,
    npc: uuid.UUID,
    clock: dict[int, uuid.UUID],
) -> None:
    user = _dated_controller(postgres_engine, g, npc, clock, "F3C")
    key = new_key()
    with watching(postgres_engine, PROFILE_WRITES) as writes:
        response = gated(
            postgres_engine,
            lambda: edit(client_factory, user, g, npc, None, key=key, personality="F3 control"),
            None,
        )
    assert code(response) == 201, body(response)
    assert writes, "the gated statement came after the profile writes"
    assert [v["personality"] for v in versions(postgres_engine, g, npc)] == ["F3 control"]
    assert len(audit_rows(postgres_engine, g)) == 1
    assert [r["completed"] for r in receipts(postgres_engine, key)] == [True]


def test_f3_a_clock_advance_after_the_fresh_judgement_is_refused_at_the_final_check_and_rolls_back(
    client_factory: Factory,
    postgres_engine: Engine,
    g: Gate,
    npc: uuid.UUID,
    clock: dict[int, uuid.UUID],
) -> None:
    user = _dated_controller(postgres_engine, g, npc, clock, "F3")
    key = new_key()
    marker = markers("F3")["personality"]
    seen_at_gate: list[str] = []

    def advance_after_the_writes() -> None:
        # the request is parked at the final statement, and has already judged afresh and written
        seen_at_gate.extend(writes)
        _advance(postgres_engine, g, clock[25])()

    with watching(postgres_engine, PROFILE_WRITES) as writes:
        response = gated(
            postgres_engine,
            lambda: edit(client_factory, user, g, npc, None, key=key, personality=marker),
            advance_after_the_writes,
        )
    assert any("character_player_profile_versions" in w for w in seen_at_gate), seen_at_gate
    assert code(response) == 404, body(response)
    assert marker not in response.text
    assert written(postgres_engine, g, npc) == (None, 0, 0)  # no head, no audit row, no version
    assert receipts(postgres_engine, key) == []
