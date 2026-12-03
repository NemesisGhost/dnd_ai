# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C13-S02-T02: concurrent grants (D3) and the R01 final check (D5) for authoring delegations.

Plan: docs/delivery/p15-c13-s02-fresh-authoring-plan.md §4.2. Committed fixtures on the per-session database, reusing
the R01 S3 harness unchanged (`tests/database/test_r01_s3_authoring_routes.py`: its committed world `w`, whose GM holds
the built-in `gm` role, `world_editor` and `world_reviewer`, the one-connection guarded pool, and
`run_with_role_expiring_before_final`). No new harness, sleep or deadline machinery.

- **D3.** Two grants of the same (character, campaign, operation): the second waits on the character's entity anchor
  the first holds, then sees the committed live row and is a no-op. One live row, never two.
- **D5.** A granter whose campaign role lapses after every early check but before the final statement is refused by
  the final check, and nothing persists: no delegation, no audit row, no receipt.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, text

from dnd_ai.commands.authoring_delegations import grant_character_authoring_delegation
from tests.database.test_r01_s2_profile_routes import (  # noqa: F401 - fixtures used by name
    idle_in_transaction,
    pooled,
    pooled_factory,
)
from tests.database.test_r01_s3_authoring_routes import (  # noqa: F401 - fixture used by name
    Factory,
    World,
    code,
    error_of,
    run_with_role_expiring_before_final,
    w,
)
from tests.factories import make_character
from tests.http_race_support import new_key, run_in_thread, wait_until_pid_blocks
from tests.r01_support import fixture_plan

pytestmark = pytest.mark.database


@pytest.fixture
def pc(w: World) -> Iterator[uuid.UUID]:
    """A committed player character on the S3 world. Its delegations and their audit rows are removed first at
    teardown (the world purge does not know the delegation table, whose key is RESTRICT)."""
    with w.engine.begin() as connection:
        character = make_character(
            connection, w.world_id, name="Race Hero", entity_type_code="player_character"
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


def test_d3_two_concurrent_grants_of_one_triple_leave_one_live_row(w: World, pc: uuid.UUID) -> None:
    def grant(connection: Any) -> Any:
        return grant_character_authoring_delegation(
            connection,
            campaign_id=w.campaign_id,
            character_id=pc,
            actor_user_id=w.gm_user,
            operations=["identity_edit"],
            reason="Race",
            plan=fixture_plan(connection, w.campaign_id),
        )

    with w.engine.connect() as first:
        transaction = first.begin()
        holder = int(first.execute(text("SELECT pg_backend_pid()")).scalar_one())
        first_result = grant(first)
        assert first_result.granted

        def second_grant() -> Any:
            with w.engine.begin() as second:
                return grant(second)

        second = run_in_thread("delegation-grant-2", second_grant)
        wait_until_pid_blocks(w.engine, holder)  # the second waits on the character anchor
        transaction.commit()
    second.done.wait(30)
    assert second.error is None, second.error
    assert second.result.granted is False
    assert [row.created for row in second.result.delegations] == [False]
    assert (
        second.result.delegations[0].character_authoring_delegation_id
        == first_result.delegations[0].character_authoring_delegation_id
    )
    assert _live(w, pc) == 1


def _state(w: World, character: uuid.UUID, key: str) -> tuple[int, int, int]:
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
            int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM security.idempotent_requests WHERE idempotency_key = :k"
                    ),
                    {"k": key},
                ).scalar_one()
            ),
        )


def test_d5_a_granter_whose_role_lapses_before_the_final_check_is_refused_and_nothing_persists(
    w: World, pc: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    path = f"{w.base}/characters/{pc}/authoring-delegations"
    body = {"operations": ["identity_edit", "lifecycle_publish"], "reason": "Delegate"}

    def call(key: str) -> Any:
        with pooled_factory(w.gm_user) as client:
            return client.post(path, json=body, headers={"Idempotency-Key": key})

    key = new_key()
    assert _state(w, pc, key) == (0, 0, 0)
    refused = run_with_role_expiring_before_final(w, pooled, lambda: call(key))
    assert code(refused) in (403, 404), refused.text
    assert _state(w, pc, key) == (0, 0, 0)
    assert idle_in_transaction(w.engine) == 0
    # The early refusal of the same caller (role revoked before the request) is the same refusal.
    with w.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.membership_roles SET revoked_at = now() WHERE membership_role_id = :r"
            ),
            {"r": w.gm_role},
        )
    early = call(new_key())
    assert (code(early), error_of(early)) == (code(refused), error_of(refused))
    assert _live(w, pc) == 0
