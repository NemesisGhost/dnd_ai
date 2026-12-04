"""P15-C13-S02-T03: the per-character authoring rule, as a table (ADR 0021 §4.2-§4.4, §4.9; OD-C13-2, OD-C13-7).

`dnd_ai.domain.authoring_responsibility.decide_player_character_action` is pure; every caller holds the route campaign's
`canon.edit`. The database tests (`tests/database/test_character_authoring_cutover.py`) prove the wiring.
"""

import uuid

import pytest

from dnd_ai.domain import authoring_responsibility as rule
from dnd_ai.domain.authoring_responsibility import (
    ACTIONS,
    OPERATION_ACTIONS,
    READ_PRIVATE,
    Decision,
    allowed_actions,
    decide_across,
    decide_player_character_action,
)
from dnd_ai.domain.world_authority import (
    WORLD_CANON_EDIT,
    WORLD_CANON_READ_PRIVATE,
    WORLD_CANON_REVIEW,
)

pytestmark = pytest.mark.unit

A, B = uuid.uuid4(), uuid.uuid4()
NONE: frozenset[str] = frozenset()
STEWARD = frozenset({WORLD_CANON_READ_PRIVATE, WORLD_CANON_EDIT, WORLD_CANON_REVIEW})
REVIEWER = frozenset({WORLD_CANON_READ_PRIVATE, WORLD_CANON_REVIEW})


def _allowed(
    *,
    route: uuid.UUID = A,
    caps: frozenset[str] = NONE,
    ops: frozenset[str] = NONE,
    origin: uuid.UUID | None = None,
    status: str | None = "canon",
) -> frozenset[str]:
    return allowed_actions(
        route_campaign_id=route,
        world_capabilities=caps,
        live_operations=ops,
        origin_campaign_id=origin,
        canon_status=status,
    )


def test_the_decided_mapping_is_od_c13_2() -> None:
    assert dict(OPERATION_ACTIONS) == {
        "identity_edit": {"update"},
        "lifecycle_submit": {"submit_for_review", "return_to_draft"},
        "lifecycle_publish": {"approve", "reject", "publish"},
        "lifecycle_archive_restore": {"archive", "restore"},
        "build_create_campaign_scoped": {"create_build_campaign"},  # P15-C14-S01-T02
    }
    assert set(OPERATION_ACTIONS) == set(rule.AUTHORING_OPERATIONS)
    delegable = set().union(*OPERATION_ACTIONS.values())
    assert {"supersede", "delete_draft"} & delegable == set()


@pytest.mark.parametrize("operation", sorted(OPERATION_ACTIONS))
@pytest.mark.parametrize("status", ("draft", "proposed", "approved", "canon", "superseded"))
def test_a_delegation_allows_exactly_its_actions_plus_the_private_read_to_its_campaign(
    operation: str, status: str
) -> None:
    """A character without an origin (a steward's, or pre-release): the delegation applies in every status."""
    ops = frozenset({operation})
    assert _allowed(ops=ops, status=status) == OPERATION_ACTIONS[operation] | {READ_PRIVATE}
    assert _allowed(route=B, status=status) == NONE  # the other campaign holds no delegation


def test_no_origin_and_no_delegation_is_stewardship_only() -> None:
    """A-1 (E8): nothing for a campaign GM without a world role; stewardship by capability."""
    assert _allowed() == NONE
    assert _allowed(caps=STEWARD) == ACTIONS
    assert _allowed(caps=REVIEWER) == {
        READ_PRIVATE,
        "approve",
        "reject",
        "publish",
        "supersede",
        "archive",
        "restore",
    }


@pytest.mark.parametrize("status", ("draft", "proposed", "approved", "rejected", None))
def test_before_first_publication_the_origin_campaign_holds_the_origin_set(
    status: str | None,
) -> None:
    held = _allowed(origin=A, status=status)
    # P15-C14-S01-T02 (OD-C14-1): a campaign build at every never-published status
    expected = {
        READ_PRIVATE,
        "submit_for_review",
        "return_to_draft",
        "delete_draft",
        "create_build_campaign",
    }
    if status == "draft":
        expected.add("update")
    assert held == expected
    # a delegation to the origin campaign is inert (publication stays stewardship)
    assert _allowed(origin=A, status=status, ops=frozenset({"lifecycle_publish"})) == expected


@pytest.mark.parametrize("status", ("draft", "proposed", "approved", "rejected"))
def test_before_first_publication_another_campaign_sees_nothing_until_submitted(
    status: str,
) -> None:
    # a GM without a world role: refused as for any id; a delegation to B is inert
    assert _allowed(route=B, origin=A, status=status, ops=frozenset({"identity_edit"})) == NONE
    for action in ACTIONS:
        decision = decide_player_character_action(
            action,
            route_campaign_id=B,
            world_capabilities=STEWARD,
            live_operations=NONE,
            origin_campaign_id=A,
            canon_status=status,
        )
        if status == "draft":
            assert decision is Decision.HIDDEN, action  # the steward's not-found
        elif action in rule.SUBMITTED_REVIEW_ACTIONS:
            assert decision is Decision.ALLOW, action
        else:
            assert decision is Decision.DENY, action


@pytest.mark.parametrize("status", ("canon", "superseded"))
def test_origin_rights_end_at_first_publication(status: str) -> None:
    assert _allowed(origin=A, status=status) == NONE
    assert _allowed(origin=A, status=status, ops=frozenset({"identity_edit"})) == {
        READ_PRIVATE,
        "update",
    }


def test_a_later_status_only_narrows_the_decision() -> None:
    """`decide_across`: the locked status, then the final instant's. A request's own write never authorizes it."""
    publish = frozenset({"lifecycle_publish"})
    # publishing an originated draft through a publish delegation: refused at the locked `approved`, though the
    # final instant would read `canon`
    assert (
        decide_across(
            "publish",
            route_campaign_id=A,
            world_capabilities=NONE,
            live_operations=publish,
            origin_campaign_id=A,
            statuses=("approved", "canon"),
        )
        is Decision.DENY
    )
    # the origin campaign's own delete: the row is gone at the final instant, which is still "never published"
    assert (
        decide_across(
            "delete_draft",
            route_campaign_id=A,
            world_capabilities=NONE,
            live_operations=NONE,
            origin_campaign_id=A,
            statuses=("draft", None),
        )
        is Decision.ALLOW
    )
    # an origin update whose character was published in between is refused at the final instant
    assert (
        decide_across(
            "update",
            route_campaign_id=A,
            world_capabilities=NONE,
            live_operations=NONE,
            origin_campaign_id=A,
            statuses=("draft", "canon"),
        )
        is Decision.DENY
    )


def test_an_unknown_action_is_refused_loudly() -> None:
    with pytest.raises(KeyError):
        decide_player_character_action(
            "bulk_delete",
            route_campaign_id=A,
            world_capabilities=STEWARD,
            live_operations=NONE,
            origin_campaign_id=None,
            canon_status="canon",
        )
