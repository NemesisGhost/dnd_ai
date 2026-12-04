"""Isolation and discrimination controls for the completion scenario's replay guard (PR #84 CI run 47243537130).

The scenario's 15.2A-4 guard (`assert_scenario_receipts_hold_no_prose`) checks only the receipts its own actors stored.
Before PR #84's correction it scanned every receipt in the database, so a C12 player-profile receipt committed by
another test (its validated `changed_fields` codes are not part of `replay_body`) failed the scenario whenever the two
files shared a CI shard. These controls pin both sides: an unrelated valid player-profile receipt does not affect the
guard, and a scenario-owned receipt holding prose, or any string `replay_body` would drop, still fails it. The guard
also refuses an empty selection and a missing expected request.
"""

import json
import uuid
from typing import Any

import pytest
from sqlalchemy import Connection, text

from dnd_ai.domain.data_classification import replay_body
from dnd_ai.domain.player_profiles import player_profile_receipt_codes
from tests.factories import make_campaign, make_timeline, make_user, make_world
from tests.scenario.test_phase15_completion_flow import assert_scenario_receipts_hold_no_prose

pytestmark = pytest.mark.scenario


def _receipt(
    connection: Connection, user: uuid.UUID, campaign: uuid.UUID, key: str, body: dict[str, Any]
) -> None:
    connection.execute(
        text("""
            INSERT INTO security.idempotent_requests
                (actor_user_id, campaign_id, idempotency_key, request_fingerprint,
                 response_status_code, response_body, completed_at)
            VALUES (:u, :c, :k, :f, 200, CAST(:b AS jsonb), now())
        """),
        {"u": user, "c": campaign, "k": key, "f": "0" * 64, "b": json.dumps(body)},
    )


@pytest.fixture
def setting(db_connection: Connection) -> dict[str, Any]:
    world = make_world(db_connection, f"guard-{uuid.uuid4().hex[:8]}")
    campaign = make_campaign(db_connection, make_timeline(db_connection, world, is_primary=True))
    scenario_user = make_user(db_connection, "Scenario GM")
    outsider = make_user(db_connection, "Another Test's Controller")
    _receipt(
        db_connection,
        scenario_user,
        campaign,
        "scenario-1",
        {"session_id": str(uuid.uuid4()), "row_version": 2, "changed": True},
    )
    # A valid C12 controller-edit receipt (api/player_profiles.py): ids, flags and the validated field codes.
    codes = player_profile_receipt_codes(["goals"])
    assert codes == ["goals"]
    profile_receipt = {
        "changed": True,
        "created": True,
        "row_version": 1,
        "character_id": str(uuid.uuid4()),
        "character_player_profile_id": str(uuid.uuid4()),
        "changed_fields": codes,
    }
    # `replay_body` drops the codes, so the former database-wide guard rejected this receipt.
    assert profile_receipt != replay_body(profile_receipt)
    _receipt(db_connection, outsider, campaign, "other-test-1", profile_receipt)
    return {
        "campaign": campaign,
        "scenario_user": scenario_user,
        "outsider": outsider,
        "profile_receipt": profile_receipt,
    }


def test_an_unrelated_player_profile_receipt_does_not_affect_the_scenario_guard(
    db_connection: Connection, setting: dict[str, Any]
) -> None:
    checked = assert_scenario_receipts_hold_no_prose(
        db_connection, actor_user_ids=[setting["scenario_user"]], expected_keys=["scenario-1"]
    )
    assert checked == 1


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            {"session_id": str(uuid.uuid4()), "summary": "The party enters the crypt."}, id="prose"
        ),
        pytest.param(
            {"session_id": str(uuid.uuid4()), "name": "Keeper"}, id="a-name-without-whitespace"
        ),
        pytest.param({"character_id": "not a uuid"}, id="a-non-uuid-id"),
        pytest.param({"changed_fields": ["goals"]}, id="profile-codes-owned-by-the-scenario"),
    ],
)
def test_a_scenario_owned_receipt_with_any_string_replay_storage_drops_fails_the_guard(
    db_connection: Connection, setting: dict[str, Any], body: dict[str, Any]
) -> None:
    _receipt(db_connection, setting["scenario_user"], setting["campaign"], "scenario-2", body)
    with pytest.raises(AssertionError):
        assert_scenario_receipts_hold_no_prose(
            db_connection,
            actor_user_ids=[setting["scenario_user"]],
            expected_keys=["scenario-1", "scenario-2"],
        )


def test_the_guard_refuses_an_empty_selection_and_a_missing_expected_request(
    db_connection: Connection, setting: dict[str, Any]
) -> None:
    with pytest.raises(AssertionError):
        assert_scenario_receipts_hold_no_prose(
            db_connection, actor_user_ids=[uuid.uuid4()], expected_keys=[]
        )
    with pytest.raises(AssertionError):
        assert_scenario_receipts_hold_no_prose(
            db_connection,
            actor_user_ids=[setting["scenario_user"]],
            expected_keys=["scenario-1", "never-sent"],
        )
