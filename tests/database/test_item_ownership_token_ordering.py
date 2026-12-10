# ruff: noqa: F811 - the shared fixture `s` is imported by name, and the helpers take it as `s` too.
"""The ownership token is validated before any idempotency lookup or reservation (P15-C19-S01-T01 correction, F1).

Plan section 3.3 and 6.1 O3: `ownership="assign_to_holder"` without `expected_ownership_event_id` is 422
`ownership_token_required`, whether the request is unkeyed, carries a fresh key or reuses a key that already holds a
receipt. A refusal reserves nothing, replays nothing and writes nothing. A field sent as an explicit `null` is a
supplied token (a first placement has no ownership row yet) and is not refused.
"""

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import text

from dnd_ai.domain.data_classification import replay_body
from tests.content_support import ContentSetup
from tests.database.test_api_item_runtime import code, item
from tests.database.test_api_routes_travel import pc
from tests.database.test_item_ownership_decoupling import (  # noqa: F401 - fixtures
    award_body,
    footprint,
    harness,
    post,
    s,
    transfer_body,
)

pytestmark = pytest.mark.database

_ASSIGN = {"ownership": "assign_to_holder"}


def _receipts(s: ContentSetup) -> int:
    return int(
        s.connection.execute(
            text("SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c"),
            {"c": s.cid},
        ).scalar_one()
    )


def _award_case(
    s: ContentSetup,
) -> tuple[str, str, Callable[..., Any], dict[str, Any], dict[str, Any]]:
    """(item, path, sender, body missing the token, the same body with the token as an explicit null)."""
    holder = pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    missing = award_body(holder, None, **_ASSIGN)
    return (
        item_id,
        "award",
        s.gm.post_raw,
        missing,
        {**missing, "expected_ownership_event_id": None},
    )


def _transfer_case(
    s: ContentSetup,
) -> tuple[str, str, Callable[..., Any], dict[str, Any], dict[str, Any]]:
    aldric, bryn = pc(s, "Aldric"), pc(s, "Bryn")
    item_id = item(s)["item_instance_id"]
    placed = post(s, item_id, "award", award_body(aldric, None, ownership="unchanged")).json()
    missing = transfer_body(placed["last_event_id"], holder_entity_id=bryn, **_ASSIGN)
    return (
        item_id,
        "transfer",
        s.gm.post_raw,
        missing,
        {**missing, "expected_ownership_event_id": None},
    )


_CASES = pytest.mark.parametrize("case", [_award_case, _transfer_case], ids=["award", "transfer"])


def _send(s: ContentSetup, item_id: str, path: str, body: dict[str, Any], key: str | None) -> Any:
    return s.gm.post_raw(f"/campaigns/{s.cid}/items/{item_id}/{path}", body, key=key)


@_CASES
def test_a_missing_token_is_422_unkeyed_and_with_a_fresh_key_and_writes_nothing(
    s: ContentSetup, case: Callable[[ContentSetup], Any]
) -> None:
    item_id, path, _, missing, _ = case(s)
    before = footprint(s, item_id)
    unkeyed = _send(s, item_id, path, missing, None)
    fresh = _send(s, item_id, path, missing, s.gm.fresh_key())
    for refused in (unkeyed, fresh):
        assert refused.status_code == 422 and code(refused) == "ownership_token_required"
    assert footprint(s, item_id) == before  # no receipt, event, effect, row or audit row


@_CASES
def test_a_missing_token_is_422_on_a_key_that_already_holds_a_receipt(
    s: ContentSetup, case: Callable[[ContentSetup], Any]
) -> None:
    item_id, path, _, missing, with_null = case(s)
    key = s.gm.fresh_key()
    first = _send(s, item_id, path, with_null, key)  # an explicit null is a supplied token
    assert first.status_code == 200
    after_first = footprint(s, item_id)
    receipts = _receipts(s)
    replay_missing = _send(s, item_id, path, missing, key)
    assert replay_missing.status_code == 422 and code(replay_missing) == "ownership_token_required"
    assert footprint(s, item_id) == after_first and _receipts(s) == receipts


@_CASES
def test_a_valid_keyed_request_succeeds_and_replays_without_further_effects(
    s: ContentSetup, case: Callable[[ContentSetup], Any]
) -> None:
    item_id, path, _, _, with_null = case(s)
    key = s.gm.fresh_key()
    first = _send(s, item_id, path, with_null, key)
    assert first.status_code == 200
    after_first = footprint(s, item_id)
    replay = _send(s, item_id, path, with_null, key)
    assert replay.status_code == 200 and replay.json() == replay_body(first.json())
    assert footprint(s, item_id) == after_first


@_CASES
def test_the_same_key_with_a_different_valid_body_is_still_a_key_reuse_refusal(
    s: ContentSetup, case: Callable[[ContentSetup], Any]
) -> None:
    item_id, path, _, _, with_null = case(s)
    key = s.gm.fresh_key()
    assert _send(s, item_id, path, with_null, key).status_code == 200
    after = footprint(s, item_id)
    other = _send(s, item_id, path, {**with_null, "ownership": "unchanged"}, key)
    assert other.status_code == 409 and code(other) != "stale_write"
    assert footprint(s, item_id) == after
