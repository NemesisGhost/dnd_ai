"""The controller edit rule and its R01 requirement over constructed snapshots (P15-C12-S01-T02, plan RC-3 and 2.5).

The route's pre-check, the command's fresh re-judgement and the plan's final check all use `controller_edit_refusal`,
so one decision table pins what each says: no access at all is the non-disclosing 404; a whole-character deny is a 404;
a live controller passes whatever the role and whatever a `canon.edit` deny says; a caller who can read the profile but
does not control the character is told 403 `player_profile_edit_denied`; anyone else gets the generic 404. The
requirement judges a snapshot the plan reads **after** the writes, so it never consults the profile tables.
"""

import uuid
from datetime import UTC, datetime

import pytest

from dnd_ai.commands.player_profiles import controller_edit_refusal, controller_edit_requirement
from dnd_ai.domain.access import AccessContext, AuthoritySnapshot, ControlAssignmentSource
from dnd_ai.domain.authoring import CampaignNotAuthorizedError
from dnd_ai.domain.player_profiles import PlayerProfileEditDeniedError
from dnd_ai.domain.public_profiles import PublicProfileNotFoundError

pytestmark = pytest.mark.unit

CHARACTER = uuid.uuid4()


def _access(
    *,
    roles: frozenset[str],
    assignment: str | None = None,
    whole_deny: bool = False,
    canon_deny: bool = False,
) -> AccessContext:
    effects: dict[tuple[str, uuid.UUID], dict[str, str]] = {}
    if whole_deny:
        effects.setdefault(("entity_id", CHARACTER), {})["campaign.view"] = "deny"
    if canon_deny:
        effects.setdefault(("entity_id", CHARACTER), {})["canon.edit"] = "deny"
    return AccessContext(
        user_id=uuid.uuid4(),
        campaign_id=uuid.uuid4(),
        campaign_membership_id=uuid.uuid4(),
        timeline_id=uuid.uuid4(),
        role_capabilities=roles,
        character_capabilities={},
        grant_effects=effects,
        control_assignments={}
        if assignment is None
        else {
            CHARACTER: ControlAssignmentSource(
                assignment_id=uuid.uuid4(), role=assignment, kind="ongoing"
            )
        },
    )


_PLAYER = frozenset({"campaign.view"})
_GM = frozenset({"campaign.view", "canon.edit"})

_TABLE = [
    # (label, access, expected refusal type or None)
    ("primary controller", _access(roles=_PLAYER, assignment="primary_controller"), None),
    ("co-controller", _access(roles=_PLAYER, assignment="co_controller"), None),
    (
        "controller with a canon.edit deny",
        _access(roles=_PLAYER, assignment="co_controller", canon_deny=True),
        None,
    ),
    ("a GM who controls the character", _access(roles=_GM, assignment="co_controller"), None),
    (
        "a GM who is not a controller",
        _access(roles=_GM),
        PlayerProfileEditDeniedError,
    ),
    ("a player who is not a controller", _access(roles=_PLAYER), PublicProfileNotFoundError),
    (
        "a controller under a whole-character deny",
        _access(roles=_PLAYER, assignment="primary_controller", whole_deny=True),
        PublicProfileNotFoundError,
    ),
    (
        "a GM under a whole-character deny",
        _access(roles=_GM, whole_deny=True),
        PublicProfileNotFoundError,
    ),
]


def test_the_edit_rule_is_the_assignment_alone_and_names_the_right_refusal() -> None:
    mismatches = []
    for label, access, expected in _TABLE:
        refusal = controller_edit_refusal(access, CHARACTER)
        ok = refusal is None if expected is None else type(refusal) is expected
        if not ok:
            mismatches.append(f"{label}: {refusal!r}, expected {expected}")
    assert mismatches == []


def test_the_requirement_judges_a_final_snapshot_and_refuses_what_the_early_check_refuses() -> None:
    """The plan's final check reads the snapshot after the writes: a revocation or a membership end that committed
    after the last wait is refused there, with the same errors, and a vanished access is the non-disclosing 404."""
    now = datetime.now(UTC)
    mismatches = []
    for label, access, expected in _TABLE:
        requirement = controller_edit_requirement(access.user_id, CHARACTER)
        snapshot = AuthoritySnapshot(t_auth=now, isolation="read committed", access=access)
        holds = requirement.predicate(snapshot)
        if (expected is None) is not holds:
            mismatches.append(f"{label}: predicate {holds}")
        elif expected is not None and type(requirement.refusal()) is not expected:
            mismatches.append(f"{label}: refusal {requirement.refusal()!r}")
    assert mismatches == []
    gone = controller_edit_requirement(uuid.uuid4(), CHARACTER)
    assert not gone.predicate(
        AuthoritySnapshot(t_auth=now, isolation="read committed", access=None)
    )
    assert type(gone.refusal()) is CampaignNotAuthorizedError
    assert gone.name == "player_profile.controller_edit"
