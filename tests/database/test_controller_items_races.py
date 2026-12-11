# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""Races of the controller item intents, over real HTTP (P15-C20-S03-T02; plan §4.2.5, EQ10 and EQ11).

Every request runs through `TestClient` and the real routes on its own thread and connection. `StatementGate` stops the
*first* request at a named statement, before it executes, so it holds every lock it took earlier; `run_gated` then
proves through `pg_blocking_pids` that the second request is genuinely waiting on that session before releasing it.
No sleeps. Each case asserts the status codes, the committed rows and that the database's deadlock counter did not move.

- EQ10: a controller attunement and a GM attunement of the same character's third and fourth slots serialize on the
  per-(campaign, character) advisory lock, in both orders, and the three-item limit holds. Revocation first and
  operation first for an equip.
- EQ11: a controller equip and a GM transfer of the same item serialize on the item row, in both orders: whichever
  commits second is refused (the GM's concurrent transfer by its now stale token, and `item_equipped` once it rereads;
  the controller's equip by the 404 of an item its character no longer holds).
- F-S03-1: a controller attunement and a GM identification downgrade of the same item serialize on the item instance
  row, which the identification writer locks before its identification row and the attunement's protected recheck
  reads under. Downgrade first: the controller passed its early check, waits on the item row, re-reads the downgraded
  level and is refused `attunement_not_allowed` with no footprint and a still-current token. Controller first: the GM
  downgrade waits on the item row until the attunement commits, then applies.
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
from tests.database.test_controller_hit_points import controller
from tests.database.test_controller_items import (  # noqa: F401 - fixture used by name
    ATTUNE,
    EQUIP,
    Items,
    audit_rows,
    events_of,
    it,
    item_rows,
    open_attunements,
    send,
    token_of,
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
from tests.factories import make_campaign_item_attunement
from tests.http_race_support import (
    StatementGate,
    deadlock_count,
    run_in_thread,
    wait_until_blocked,
    wait_until_pid_blocks,
)

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]

# The possession pre-check, after the scope's locks (assignment rows included) and before any item lock: a controller
# request stopped here holds the character `FOR SHARE` and its assignment rows, and nothing of the item.
POSSESSION_CHECK = r"FROM campaign\.campaign_inventory_entries ie JOIN core\.entities e"
WRITES = (
    r"^(INSERT INTO narrative\.events|UPDATE campaign\.campaign_item_state|"
    r"INSERT INTO campaign\.campaign_item_state|INSERT INTO campaign\.campaign_item_attunements)"
)


def gm_attune(
    factory: Factory, g: Gate, it: Items, item: uuid.UUID, token: str | None
) -> Callable[[], Any]:
    def run() -> Any:
        with factory(g.o1_user_id) as client:
            return client.post(
                f"/campaigns/{g.campaign_id}/items/{item}/attune",
                json={"expected_last_event_id": token, "character_id": str(it.npc)},
            )

    return run


def gm_transfer(
    factory: Factory, g: Gate, item: uuid.UUID, token: str | None, holder: uuid.UUID
) -> Callable[[], Any]:
    def run() -> Any:
        with factory(g.o1_user_id) as client:
            return client.post(
                f"/campaigns/{g.campaign_id}/items/{item}/transfer",
                json={
                    "expected_last_event_id": token,
                    "holder_entity_id": str(holder),
                    "ownership": "unchanged",
                },
            )

    return run


def _two_slots_taken(postgres_engine: Engine, g: Gate, it: Items) -> None:
    """The NPC is attuned to two of its rings already: the third and fourth slots are the contested ones."""
    with postgres_engine.begin() as connection:
        for ring in it.rings[2:]:
            make_campaign_item_attunement(
                connection, g.campaign_id, ring, it.npc, attuned_world_time_id=it.now
            )


# --- EQ10: the attunement limit ----------------------------------------------------------------------------------------


def test_eq10_controller_first_the_gm_attunement_waits_on_the_advisory_lock_and_the_limit_holds(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    _two_slots_taken(postgres_engine, g, it)
    user, _ = controller(postgres_engine, g, it.npc, "EQ10a")
    mine, gms, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the controller holds the advisory lock and its new attunement and has not audited
        lambda: send(client_factory, user, g, it, it.rings[0], ATTUNE, None),
        gm_attune(client_factory, g, it, it.rings[1], None),
    )
    assert code(mine) == 200, body(mine)
    assert (code(gms), error_code(gms)) == (409, "attunement_not_allowed")  # type: ignore[arg-type]
    assert open_attunements(postgres_engine, g.campaign_id, it.npc) == 3
    assert events_of(postgres_engine, g, it.rings[1]) == []
    assert deadlock_count(postgres_engine) == baseline


def test_eq10_gm_first_the_controller_attunement_waits_on_the_advisory_lock_and_is_refused(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    _two_slots_taken(postgres_engine, g, it)
    user, _ = controller(postgres_engine, g, it.npc, "EQ10b")
    gms, mine, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the GM holds the advisory lock and its new attunement and has not audited
        gm_attune(client_factory, g, it, it.rings[1], None),
        lambda: send(client_factory, user, g, it, it.rings[0], ATTUNE, None),
    )
    assert code(gms) == 200, body(gms)
    assert (code(mine), error_code(mine)) == (409, "attunement_not_allowed")  # type: ignore[arg-type]
    assert open_attunements(postgres_engine, g.campaign_id, it.npc) == 3
    assert events_of(postgres_engine, g, it.rings[0]) == []
    assert deadlock_count(postgres_engine) == baseline


def test_eq10_revocation_first_the_equip_waits_is_refused_and_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, membership = person(postgres_engine, g, "EQ10r1")
    assignment = assign(postgres_engine, g, membership, it.npc, "primary_controller")
    before = item_rows(postgres_engine, g.campaign_id)
    with watching(postgres_engine, WRITES) as writes:
        revoked, refused, baseline = run_gated(
            postgres_engine,
            AUDIT_INSERT,  # the revocation holds the character and the assignment row and has not audited
            revoke_assignment(client_factory, g, assignment),
            lambda: send(client_factory, user, g, it, it.sword, EQUIP, None),
        )
    assert code(revoked) == 200, body(revoked)
    assert code(refused) in (403, 404), body(refused)  # type: ignore[arg-type]
    assert writes == []
    assert assignment_revoked(postgres_engine, assignment)
    assert item_rows(postgres_engine, g.campaign_id) == before
    assert deadlock_count(postgres_engine) == baseline


def test_eq10_operation_first_the_revocation_waits_and_both_commit(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, membership = person(postgres_engine, g, "EQ10r2")
    assignment = assign(postgres_engine, g, membership, it.npc, "primary_controller")
    done, revoked, baseline = run_gated(
        postgres_engine,
        POSSESSION_CHECK,  # the equip holds the character and its assignment rows `FOR SHARE`, no item lock yet
        lambda: send(client_factory, user, g, it, it.sword, EQUIP, None),
        revoke_assignment(client_factory, g, assignment),
    )
    assert code(done) == 200, body(done)
    assert code(revoked) == 200, body(revoked)
    assert assignment_revoked(postgres_engine, assignment)
    assert audit_rows(postgres_engine, g)[0][0] == "controller_equip_item"
    assert deadlock_count(postgres_engine) == baseline
    after = send(client_factory, user, g, it, it.sword, "unequip", body(done)["last_event_id"])
    assert code(after) in (403, 404)


def test_eq10_the_equip_waits_on_the_live_assignment_row_and_is_refused_when_it_was_revoked(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    """The wait is on the assignment row itself (probe 3 removes the row's `FOR SHARE`; the revocation races above also
    block on the character's entity row, so they cannot tell): a session holding only that row `FOR UPDATE`, as a
    revocation does, makes the equip wait, observed through `pg_blocking_pids` and never a sleep; once the revocation
    commits the equip judges afresh, is refused and writes nothing."""
    user, membership = person(postgres_engine, g, "EQ10r3")
    assignment = assign(postgres_engine, g, membership, it.npc, "primary_controller")
    before = item_rows(postgres_engine, g.campaign_id)
    baseline = deadlock_count(postgres_engine)
    with watching(postgres_engine, WRITES) as writes:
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
                "controller", lambda: send(client_factory, user, g, it, it.sword, EQUIP, None)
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
    assert item_rows(postgres_engine, g.campaign_id) == before
    assert deadlock_count(postgres_engine) == baseline


# --- EQ11: equip against a GM transfer of the same item ----------------------------------------------------------------


def test_eq11_equip_first_the_gm_transfer_waits_on_the_item_and_is_refused(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ11a")
    equipped, moved, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the equip holds the item row `FOR UPDATE` and has not audited
        lambda: send(client_factory, user, g, it, it.sword, EQUIP, None),
        gm_transfer(client_factory, g, it.sword, None, it.other_npc),
    )
    assert code(equipped) == 200, body(equipped)
    # the GM read the token before the equip: its transfer is refused under the item lock, by the stale token
    assert (code(moved), error_code(moved)) == (409, "stale_write")  # type: ignore[arg-type]
    assert deadlock_count(postgres_engine) == baseline
    # rereading, the GM is refused because the item is equipped
    reread = gm_transfer(
        client_factory,
        g,
        it.sword,
        token_of(postgres_engine, g.campaign_id, it.sword),
        it.other_npc,
    )()
    assert (code(reread), error_code(reread)) == (409, "item_equipped")
    rows = item_rows(postgres_engine, g.campaign_id)
    assert f'"holder_entity_id":"{it.npc}"' in rows["entries"]


def test_eq11_transfer_first_the_equip_waits_on_the_item_and_is_the_404(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    user, _ = controller(postgres_engine, g, it.npc, "EQ11b")
    moved, refused, baseline = run_gated(
        postgres_engine,
        AUDIT_INSERT,  # the transfer holds the item row `FOR UPDATE` and has not audited
        gm_transfer(client_factory, g, it.sword, None, it.other_npc),
        lambda: send(client_factory, user, g, it, it.sword, EQUIP, None),
    )
    assert code(moved) == 200, body(moved)
    # the item moved away while the controller waited: the 404 of an item it does not hold, before the token compare
    assert (code(refused), error_code(refused)) == (404, "not_found")  # type: ignore[arg-type]
    assert [e["event_type"] for e in events_of(postgres_engine, g, it.sword)] == [
        "item_transferred",
        "item_transferred",
    ]  # the transfer's possession and token effects; no equip event
    rows = item_rows(postgres_engine, g.campaign_id)
    assert f'"holder_entity_id":"{it.other_npc}"' in rows["entries"]
    assert '"is_equipped":true' not in rows["state"]
    assert [r[0] for r in audit_rows(postgres_engine, g)] == [
        "transfer_item_possession"
    ]  # the GM transfer only
    assert deadlock_count(postgres_engine) == baseline


# --- F-S03-1: identification and attunement --------------------------------------------------------------------------

# The controller's identification read (the early pre-check and the protected recheck share this exact query); the GM
# writer's own lock read selects `item_identification_id` first and does not match.
IDENTIFICATION_READ = r"^SELECT identification_level FROM knowledge\.item_identification"


def gm_identify(
    factory: Factory, g: Gate, it: Items, item: uuid.UUID, level: str
) -> Callable[[], Any]:
    def run() -> Any:
        with factory(g.o1_user_id) as client:
            return client.post(
                f"/campaigns/{g.campaign_id}/items/{item}/identify",
                json={
                    "world_time_id": str(it.now),
                    "knower_entity_id": str(it.npc),
                    "new_level": level,
                },
            )

    return run


def identification_level(engine: Engine, g: Gate, it: Items, item: uuid.UUID) -> str | None:
    with engine.connect() as connection:
        value = connection.execute(
            text(
                "SELECT identification_level FROM knowledge.item_identification "
                "WHERE timeline_id = :t AND item_instance_id = :i AND knower_entity_id = :k"
            ),
            {"t": g.timeline_id, "i": item, "k": it.npc},
        ).scalar()
        return None if value is None else str(value)


def waiting_statements(engine: Engine, holder_pid: int) -> list[str]:
    """The statements of the sessions that wait on `holder_pid`'s locks, whitespace-normalised."""
    with engine.connect() as connection:
        return [
            " ".join(str(q).split())
            for q in connection.execute(
                text(
                    "SELECT query FROM pg_stat_activity WHERE datname = current_database() "
                    "AND wait_event_type = 'Lock' AND :holder = ANY(pg_blocking_pids(pid))"
                ),
                {"holder": holder_pid},
            ).scalars()
        ]


def gated_with_waiter(
    engine: Engine, pattern: str, first: Callable[[], Any], second: Callable[[], Any]
) -> tuple[Any, Any, list[str], int]:
    """As `run_gated`, and also returns the statement(s) the second request was observed waiting in."""
    baseline = deadlock_count(engine)
    with StatementGate(engine, pattern) as gate:
        a = run_in_thread("first", first)
        gate.wait_reached()
        b = run_in_thread("second", second)
        try:
            wait_until_blocked(engine, gate)
        except AssertionError as missed:
            raise AssertionError(f"{missed}\n{a.describe()}\n{b.describe()}") from None
        assert gate.pid is not None
        waiting = waiting_statements(engine, gate.pid)
        assert not b.finished()
        gate.release()
        ra, rb = a.wait("first"), b.wait("second")
    return ra, rb, waiting, baseline


def _on_the_item_row(waiting: list[str]) -> bool:
    return any("FROM world.item_instances" in q and "FOR UPDATE" in q for q in waiting)


def test_f_s03_1_downgrade_first_the_controller_rereads_identification_under_the_item_lock_and_is_refused(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    ring = it.rings[0]
    user, _ = controller(postgres_engine, g, it.npc, "FS031a")
    token = token_of(postgres_engine, g.campaign_id, ring)
    rows = item_rows(postgres_engine, g.campaign_id)
    attuned = open_attunements(postgres_engine, g.campaign_id, it.npc)
    audited = audit_rows(postgres_engine, g)
    assert identification_level(postgres_engine, g, it, ring) == "fully_identified"
    with watching(postgres_engine, IDENTIFICATION_READ) as reads:
        gms, mine, waiting, baseline = gated_with_waiter(
            postgres_engine,
            AUDIT_INSERT,  # the GM has downgraded under the item lock and not yet committed
            gm_identify(client_factory, g, it, ring, "partially_identified"),
            lambda: send(client_factory, user, g, it, ring, ATTUNE, token),
        )
    assert code(gms) == 200, body(gms)
    # C20-R13 holds against the committed downgrade: the attunement is refused, by the attunement refusal (not
    # `stale_write`: the downgrade does not move the item's token, which is still the one the controller sent).
    assert code(mine) == 409, body(mine)
    assert error_code(mine) == "attunement_not_allowed"  # type: ignore[arg-type]
    assert token_of(postgres_engine, g.campaign_id, ring) == token
    # The controller passed the early check against the committed level, then waited on the item row, not elsewhere,
    # and re-read the identification after the wait.
    assert _on_the_item_row(waiting), waiting
    assert len(reads) == 2, reads  # the early check and the protected recheck
    assert identification_level(postgres_engine, g, it, ring) == "partially_identified"
    assert item_rows(postgres_engine, g.campaign_id) == rows
    assert open_attunements(postgres_engine, g.campaign_id, it.npc) == attuned
    assert [r[0] for r in audit_rows(postgres_engine, g)[len(audited) :]] == ["identify_item"]
    assert deadlock_count(postgres_engine) == baseline


def test_f_s03_1_controller_first_the_gm_downgrade_waits_on_the_item_lock_then_applies(
    client_factory: Factory, postgres_engine: Engine, g: Gate, it: Items
) -> None:
    ring = it.rings[0]
    user, _ = controller(postgres_engine, g, it.npc, "FS031b")
    token = token_of(postgres_engine, g.campaign_id, ring)
    attuned = open_attunements(postgres_engine, g.campaign_id, it.npc)
    with watching(postgres_engine, IDENTIFICATION_READ) as reads:
        mine, gms, waiting, baseline = gated_with_waiter(
            postgres_engine,
            AUDIT_INSERT,  # the controller has rechecked, attuned and holds the item lock; it has not audited
            lambda: send(client_factory, user, g, it, ring, ATTUNE, token),
            gm_identify(client_factory, g, it, ring, "unidentified"),
        )
    assert len(reads) == 2, reads  # both of the controller's reads ran before the GM could write
    assert _on_the_item_row(waiting), waiting  # the GM waited on the item row the recheck ran under
    assert code(mine) == 200, body(mine)
    assert code(gms) == 200, body(
        gms
    )  # the GM's downgrade authority is unchanged: it applies after the attunement
    assert open_attunements(postgres_engine, g.campaign_id, it.npc) == attuned + 1
    assert identification_level(postgres_engine, g, it, ring) == "unidentified"
    assert deadlock_count(postgres_engine) == baseline
