# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C13-S02-T02/T03: concurrency and the R01 final check for authoring delegations and delegated authoring.

Plan: docs/delivery/p15-c13-s02-fresh-authoring-plan.md §4.2-§4.3. Committed fixtures on the per-session database,
reusing the R01 S3 harness (`tests/database/test_r01_s3_authoring_routes.py`: its committed world `w`, whose GM holds
the built-in `gm` role, `world_editor` and `world_reviewer`), the guarded pools and the statement gates. No new harness,
sleep or deadline machinery.

Since the T03 cutover the grant and revoke routes are **unkeyed pre-write** plans
(`dnd_ai.commands.authoring_delegation_plans`).

- **D3.** Two grants of the same (character, campaign, operation): the second waits on the character's entity anchor
  the first holds, then sees the committed live row and is a no-op. One live row, never two. Named by the INSERT step's
  `UniqueWait` on `character.ux_character_authoring_delegations_live`.
- **D5.** A granter whose campaign role lapses after every early check but before the final authority statement is
  refused by `finalize`, which precedes every write: no delegation, no audit row.
- **E3 (across waits).** A delegated identity edit that waits on the anchor a revocation holds is refused once the
  revocation commits, and writes nothing.
- **Catalogue.** Both declarations hold against the live catalogue (triggers by function-source hash, unique waits,
  foreign keys).
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, text

from dnd_ai.api.r01_route_plans import begin_route_plan
from dnd_ai.commands import authoring_delegation_plans as plans
from tests.database.test_r01_s2_profile_routes import (  # noqa: F401 - fixtures used by name
    FINAL,
    idle_in_transaction,
    pooled,
    pooled_factory,
    wait_lapsed,
)
from tests.database.test_r01_s3_authoring_routes import (  # noqa: F401 - fixture used by name
    Factory,
    World,
    code,
    error_of,
    w,
)
from tests.database.test_r01_s5e2_membership_routes import (  # noqa: F401 - fixtures used by name
    pooled2,
    pooled2_factory,
    waiting_statement,
)
from tests.factories import (
    make_campaign_membership,
    make_character,
    make_membership_role,
    make_user,
)
from tests.http_race_support import StatementGate, run_in_thread, wait_until_pid_blocks
from tests.lock_race_support import LockRace

pytestmark = pytest.mark.database

_GRANT_PATH = "/campaigns/{campaign_id}/characters/{character_id}/authoring-delegations"
#: The first statement of the authoring prefix: it takes no lock, and the request holds no row lock yet.
_PREFIX_RE = r"SELECT t\.world_id FROM campaign\.campaigns c"


@pytest.fixture
def pc(w: World) -> Iterator[uuid.UUID]:
    """A committed, published player character on the S3 world (stewardship-created: no origin). Its delegations and
    their audit rows are removed first at teardown (the world purge does not know the delegation table, whose key is
    RESTRICT)."""
    with w.engine.begin() as connection:
        character = make_character(
            connection,
            w.world_id,
            name="Race Hero",
            entity_type_code="player_character",
        )
        connection.execute(
            text("INSERT INTO character.player_characters (player_character_id) VALUES (:c)"),
            {"c": character},
        )
    try:
        yield character
    finally:
        with w.engine.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM character.character_authoring_delegations WHERE character_id = :c"
                ),
                {"c": character},
            )


def _live(w: World, character: uuid.UUID) -> int:
    with w.engine.connect() as connection:
        return int(
            connection.execute(
                text(
                    "SELECT count(*) FROM character.character_authoring_delegations "
                    "WHERE character_id = :c AND revoked_at IS NULL"
                ),
                {"c": character},
            ).scalar_one()
        )


def _grant_on(connection: Any, w: World, character: uuid.UUID) -> tuple[plans.DelegationRow, ...]:
    """The grant route's plan path on `connection` (a guarded pool's): open the registered pre-write plan, prepare,
    finalize, write. The caller owns the transaction."""
    plan = begin_route_plan(
        connection,
        method="POST",
        route_path=_GRANT_PATH,
        actor_user_id=w.gm_user,
        campaign_id=w.campaign_id,
    )
    # a keyed-optional route's plan (correction F-1) is bound to its unkeyed declaration first, as the route does
    plan.bind_unkeyed(connection)
    prepared = plans.prepare_grant(
        connection,
        plan,
        campaign_id=w.campaign_id,
        character_id=character,
        actor_user_id=w.gm_user,
        operations=["identity_edit"],
        reason="Race",
    )
    plan.finalize(connection)
    return plans.write_grant(
        connection,
        plan,
        prepared,
        campaign_id=w.campaign_id,
        character_id=character,
        actor_user_id=w.gm_user,
        correlation_id=None,
    )


def test_d3_two_concurrent_grants_of_one_triple_leave_one_live_row(
    w: World, pc: uuid.UUID, pooled2: Engine
) -> None:
    with pooled2.connect() as first:
        transaction = first.begin()
        holder = int(first.execute(text("SELECT pg_backend_pid()")).scalar_one())
        (first_row,) = _grant_on(first, w, pc)
        assert first_row.created

        def second_grant() -> Any:
            with pooled2.connect() as second, second.begin():
                return _grant_on(second, w, pc)

        second = run_in_thread("delegation-grant-2", second_grant)
        wait_until_pid_blocks(w.engine, holder)  # the second waits on the character anchor
        transaction.commit()
    (second_row,) = second.wait("the second grant finishes")
    assert second_row.created is False
    assert (
        second_row.character_authoring_delegation_id == first_row.character_authoring_delegation_id
    )
    assert _live(w, pc) == 1


def _state(w: World, character: uuid.UUID) -> tuple[int, int]:
    with w.engine.connect() as connection:
        return (
            int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM character.character_authoring_delegations "
                        "WHERE character_id = :c"
                    ),
                    {"c": character},
                ).scalar_one()
            ),
            int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM audit.change_log "
                        "WHERE table_name = 'character_authoring_delegations' AND entity_id = :c"
                    ),
                    {"c": character},
                ).scalar_one()
            ),
        )


def test_d5_a_granter_whose_role_lapses_before_the_final_check_is_refused_and_nothing_persists(
    w: World, pc: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    """Paused at the authoring prefix's first statement (no row lock held yet), the role's expiry is set to the
    request's own transaction start plus one second: every early check judges at that start and passes; `finalize`
    judges at `clock_timestamp()` after the second has gone, before any write."""
    path = f"{w.base}/characters/{pc}/authoring-delegations"
    body = {"operations": ["identity_edit", "lifecycle_publish"], "reason": "Delegate"}

    def call() -> Any:
        with pooled_factory(w.gm_user) as client:
            return client.post(path, json=body)

    assert _state(w, pc) == (0, 0)
    with (
        StatementGate(pooled, _PREFIX_RE) as first,
        StatementGate(pooled, FINAL) as final,
    ):
        request = run_in_thread("delegation-grant", call)
        first.wait_reached()
        with w.engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            moved = connection.execute(
                text("""
                    UPDATE security.membership_roles
                    SET expires_at = (
                        SELECT xact_start FROM pg_stat_activity WHERE pid = :pid
                    ) + interval '1 second'
                    WHERE membership_role_id = :r AND revoked_at IS NULL
                """),
                {"pid": first.pid, "r": w.gm_role},
            ).rowcount
            assert moved == 1
        first.release()
        final.wait_reached()
        wait_lapsed(w.engine, w.gm_role)
        final.release()
        refused = request.wait("the gated grant finishes")
    assert code(refused) in (403, 404), refused.text
    assert _state(w, pc) == (0, 0)
    assert idle_in_transaction(w.engine) == 0
    # The early refusal of the same caller (role revoked before the request) is the same refusal.
    with w.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.membership_roles SET revoked_at = now() WHERE membership_role_id = :r"
            ),
            {"r": w.gm_role},
        )
    early = call()
    assert (code(early), error_of(early)) == (code(refused), error_of(refused))
    assert _live(w, pc) == 0


_AUDIT_INSERT = r"^INSERT INTO audit\.change_log"


def test_a_revocation_leaving_the_live_index_never_waits_for_a_competing_insert(
    w: World, pc: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    """*race*, `character.ux_character_authoring_delegations_live`: revoking leaves the partial index. A competitor
    inserting a live delegation of the same triple (outside the protocol, so without the anchor) queues behind the
    revocation at its audit insert (the UPDATE done, uncommitted) and completes after it commits."""
    with pooled_factory(w.gm_user) as client:
        granted = client.post(
            f"{w.base}/characters/{pc}/authoring-delegations",
            json={"operations": ["identity_edit"], "reason": "Grant"},
        )
    assert code(granted) == 201, granted.text
    (delegation,) = granted.json()["created_delegation_ids"]

    def revoke() -> Any:
        with pooled_factory(w.gm_user) as client:
            return client.post(
                f"{w.base}/characters/{pc}/authoring-delegations/{delegation}/revoke",
                json={"reason": "Revoke"},
            )

    with StatementGate(pooled, _AUDIT_INSERT) as gate:
        request = run_in_thread("revoke", revoke)
        gate.wait_reached()
        assert gate.pid is not None
        with LockRace(w.engine) as race:
            competitor = race.start(
                "insert",
                lambda c: c.execute(
                    text("""
                        INSERT INTO character.character_authoring_delegations
                            (character_id, campaign_id, authoring_operation_id, granted_by_user_id, reason)
                        VALUES (:c, :a,
                                (SELECT authoring_operation_id FROM character.authoring_operations
                                 WHERE code = 'identity_edit'),
                                :u, 'competitor')
                    """),
                    {"c": pc, "a": w.campaign_id, "u": w.gm_user},
                ),
            )
            race.wait_blocked_by(gate, expected=1)
            assert "character_authoring_delegations" in waiting_statement(w.engine, gate.pid)
            gate.release()
            response = request.wait("the revoke finishes while the competitor is queued")
            race.join_all()
    assert code(response) == 200 and response.json()["revoked"] is True, response.text
    assert competitor.error is None
    assert _live(w, pc) == 1


def test_e3_a_delegated_edit_waiting_on_a_revocation_is_refused_once_it_commits(
    w: World, pc: uuid.UUID, pooled2: Engine, pooled2_factory: Factory
) -> None:
    """*race*: the revocation is paused at its final check, holding the character's anchor `FOR UPDATE`. A delegated
    identity edit by a campaign GM without a world role queues on that anchor (observed); once the revocation commits,
    the edit's early check under the lock reads the revoked delegation and refuses (403), writing nothing."""
    with w.engine.begin() as connection:
        delegate = make_user(connection, "Delegate GM")
        membership = make_campaign_membership(connection, w.campaign_id, delegate)
        gm_role = connection.execute(
            text("SELECT role_id FROM security.roles WHERE code = 'gm' AND campaign_id IS NULL")
        ).scalar_one()
        make_membership_role(connection, membership, gm_role)
        species = connection.execute(
            text("SELECT species_id FROM character.characters WHERE character_id = :c"), {"c": pc}
        ).scalar_one()
    with pooled2_factory(w.gm_user) as client:
        granted = client.post(
            f"{w.base}/characters/{pc}/authoring-delegations",
            json={"operations": ["identity_edit"], "reason": "Delegate"},
        )
    assert code(granted) == 201, granted.text
    (delegation,) = granted.json()["created_delegation_ids"]

    def version() -> int:
        with w.engine.connect() as connection:
            return int(
                connection.execute(
                    text("SELECT row_version FROM core.entities WHERE entity_id = :c"), {"c": pc}
                ).scalar_one()
            )

    before = version()

    def revoke() -> Any:
        with pooled2_factory(w.gm_user) as client:
            return client.post(
                f"{w.base}/characters/{pc}/authoring-delegations/{delegation}/revoke",
                json={"reason": "Revoke"},
            )

    def edit() -> Any:
        with pooled2_factory(delegate) as client:
            return client.post(
                f"{w.base}/authoring/player-characters/{pc}/update",
                json={
                    "expected_row_version": before,
                    "name": "Edited while revoked",
                    "species_id": str(species),
                    "size_category": "medium",
                },
            )

    with StatementGate(pooled2, FINAL) as gate:
        revoking = run_in_thread("revoke", revoke)
        gate.wait_reached()
        assert gate.pid is not None
        editing = run_in_thread("edit", edit)
        wait_until_pid_blocks(w.engine, gate.pid)
        gate.release()
        revoked = revoking.wait("the revocation finishes")
        refused = editing.wait("the edit finishes after the revocation")
    assert code(revoked) == 200 and revoked.json()["revoked"] is True, revoked.text
    assert (code(refused), error_of(refused)) == (403, "world_authority_required"), refused.text
    assert version() == before
    assert idle_in_transaction(w.engine) == 0


@pytest.mark.parametrize(
    "which",
    (
        "GRANT_DECLARATION",
        "REVOKE_DECLARATION",
        "GRANT_DECLARATIONS.reserved",  # correction F-1: the keyed declarations with the receipt
        "REVOKE_DECLARATIONS.reserved",
    ),
)
def test_the_declaration_holds_against_the_live_catalogue(which: str, w: World) -> None:
    from tests.r01_pre_write_catalogue import check_declaration

    declaration: object = plans
    for name in which.split("."):
        declaration = getattr(declaration, name)
    with w.engine.connect() as connection:
        assert check_declaration(connection, declaration) == []  # type: ignore[arg-type]
