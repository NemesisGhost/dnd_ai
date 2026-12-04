# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C14-S02-T02, acceptance case P8: a revoked identity delegation refuses a waiting portrayal write.

Plan: docs/delivery/p15-c14-actor-consumers-plan.md §6.4 (P8); OD-C14-3. Reuses C13's delegation race harness unchanged
(`tests/database/test_character_authoring_delegation_races.py`, test E3): the committed R01 S3 world `w`, its published
player character `pc`, the guarded pool and the statement gate. No new harness, sleep or deadline machinery.

The write takes the character's entity row `FOR UPDATE`, and a revocation holds it `FOR UPDATE` until it commits, so a
revocation cannot commit between the write's early check and its final check: the ordering that can occur is the write
queued behind a revocation paused at its final check. Once the revocation commits, the write's check under the lock
reads the revoked delegation and refuses (403), writing no profile version.
"""

import uuid
from typing import Any

import pytest
from sqlalchemy import Engine, text

from tests.database.test_character_authoring_delegation_races import pc  # noqa: F401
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
from tests.factories import make_campaign_membership, make_membership_role, make_user
from tests.http_race_support import StatementGate, run_in_thread, wait_until_pid_blocks

pytestmark = pytest.mark.database


def _versions(w: World, character: uuid.UUID) -> int:
    with w.engine.connect() as connection:
        return int(
            connection.execute(
                text(
                    "SELECT count(*) FROM character.npc_portrayal_profiles WHERE character_id = :c"
                ),
                {"c": character},
            ).scalar_one()
        )


def test_p8_a_portrayal_write_waiting_on_a_revocation_is_refused_once_it_commits(
    w: World, pc: uuid.UUID, pooled2: Engine, pooled2_factory: Factory
) -> None:
    with w.engine.begin() as connection:
        delegate = make_user(connection, "Portrayal Delegate GM")
        membership = make_campaign_membership(connection, w.campaign_id, delegate)
        gm_role = connection.execute(
            text("SELECT role_id FROM security.roles WHERE code = 'gm' AND campaign_id IS NULL")
        ).scalar_one()
        make_membership_role(connection, membership, gm_role)
    with pooled2_factory(w.gm_user) as client:
        granted = client.post(
            f"{w.base}/characters/{pc}/authoring-delegations",
            json={"operations": ["identity_edit"], "reason": "Delegate portrayal"},
        )
    assert code(granted) == 201, granted.text
    (delegation,) = granted.json()["created_delegation_ids"]

    def write(expected: int) -> Any:
        with pooled2_factory(delegate) as client:
            return client.post(
                f"{w.base}/authoring/characters/{pc}/portrayal",
                json={"expected_version": expected, "voice": f"Delegated {expected}"},
            )

    control = write(0)  # the delegation authorizes the write while it is live
    assert code(control) == 200, control.text
    before = _versions(w, pc)

    def revoke() -> Any:
        with pooled2_factory(w.gm_user) as client:
            return client.post(
                f"{w.base}/characters/{pc}/authoring-delegations/{delegation}/revoke",
                json={"reason": "Revoke"},
            )

    with StatementGate(pooled2, FINAL) as gate:
        revoking = run_in_thread("revoke", revoke)
        gate.wait_reached()
        assert gate.pid is not None
        writing = run_in_thread("write", lambda: write(1))
        wait_until_pid_blocks(w.engine, gate.pid)
        gate.release()
        revoked = revoking.wait("the revocation finishes")
        refused = writing.wait("the write finishes after the revocation")
    assert code(revoked) == 200 and revoked.json()["revoked"] is True, revoked.text
    assert (code(refused), error_of(refused)) == (403, "world_authority_required"), refused.text
    assert _versions(w, pc) == before
    assert idle_in_transaction(w.engine) == 0
