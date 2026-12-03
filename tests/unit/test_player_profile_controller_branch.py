"""The controller branch of the player-profile read rule and the controller edit rule (P15-C12-S01-T01, A1 and A2).

ADR 0021 section 2.5: a live, in-effect control assignment of the character confers `character.view_player_profile` and
`character.edit_player_profile` through the code-only matrix, unless the character carries a whole-character deny. The
branch is independent of `canon.edit`; only the assignment, the matrix and the whole-character deny decide it. No role
capability, relationship capability or `allow` grant of either code can confer it.
"""

import itertools
import uuid

import pytest

from dnd_ai.domain.access import (
    CONTROLLER_PROFILE_EDIT,
    CONTROLLER_PROFILE_READ,
    AccessContext,
    ControlAssignmentSource,
)
from dnd_ai.domain.player_profiles import (
    may_edit_player_profile_as_controller,
    may_read_player_profile,
    may_read_player_profile_as_controller,
    may_read_player_profile_as_gm,
)
from dnd_ai.domain.public_profiles import has_effective_character_canon_edit

pytestmark = pytest.mark.unit

_ASSIGNMENTS = (
    None,
    ("primary_controller", "K"),
    ("co_controller", "K"),
    ("primary_controller", "J"),
    ("co_controller", "J"),
)
_ROLES = (
    frozenset({"campaign.view"}),
    frozenset({"campaign.view", "canon.edit"}),
    frozenset({"canon.edit"}),
)


def _context(
    character: uuid.UUID,
    other: uuid.UUID,
    *,
    roles: frozenset[str],
    assignment: tuple[str, str] | None,
    whole_deny: bool,
    canon_edit_deny: bool,
) -> AccessContext:
    effects: dict[tuple[str, uuid.UUID], dict[str, str]] = {}
    if whole_deny:
        effects.setdefault(("entity_id", character), {})["campaign.view"] = "deny"
    if canon_edit_deny:
        effects.setdefault(("entity_id", character), {})["canon.edit"] = "deny"
    assignments: dict[uuid.UUID, ControlAssignmentSource] = {}
    if assignment is not None:
        role, which = assignment
        assignments[character if which == "K" else other] = ControlAssignmentSource(
            assignment_id=uuid.uuid4(), role=role, kind="ongoing"
        )
    return AccessContext(
        user_id=uuid.uuid4(),
        campaign_id=uuid.uuid4(),
        campaign_membership_id=uuid.uuid4(),
        timeline_id=uuid.uuid4(),
        role_capabilities=roles,
        character_capabilities={},
        grant_effects=effects,
        control_assignments=assignments,
    )


def test_the_controller_rules_follow_only_the_assignment_of_the_character_and_its_whole_deny() -> (
    None
):
    """A1 and A2. Over every combination of assignment (none, primary or co-controller, of K or of another
    character), role (with and without `canon.edit`), whole-character deny and `canon.edit` deny:

    - controller read = an assignment of K and no whole-character deny, whatever the role or `canon.edit` deny;
    - controller edit = the same;
    - the combined read rule = GM branch OR controller branch;
    - the GM branch and the design 9.3 implication (whoever may edit may GM-read) are unchanged."""
    character, other = uuid.uuid4(), uuid.uuid4()
    mismatches: list[str] = []
    for assignment, roles, whole, canon_deny in itertools.product(
        _ASSIGNMENTS, _ROLES, (False, True), (False, True)
    ):
        access = _context(
            character,
            other,
            roles=roles,
            assignment=assignment,
            whole_deny=whole,
            canon_edit_deny=canon_deny,
        )
        label = (
            f"assignment={assignment} roles={sorted(roles)} whole={whole} canon_deny={canon_deny}"
        )
        # `whole_character_denied` is also true for a caller without `campaign.view`, which the route requires anyway.
        unseen = whole or "campaign.view" not in roles
        controls = assignment is not None and assignment[1] == "K" and not unseen
        gm = ("canon.edit" in roles and "campaign.view" in roles) and not whole and not canon_deny
        observed = {
            "controller read": (may_read_player_profile_as_controller(access, character), controls),
            "controller edit": (may_edit_player_profile_as_controller(access, character), controls),
            "gm read": (may_read_player_profile_as_gm(access, character), gm),
            "combined read": (may_read_player_profile(access, character), gm or controls),
        }
        mismatches.extend(
            f"{name}: {got} != {want} ({label})"
            for name, (got, want) in observed.items()
            if got is not want
        )
        if has_effective_character_canon_edit(
            access, character
        ) and not may_read_player_profile_as_gm(access, character):
            mismatches.append(f"design 9.3 implication broken ({label})")
    assert mismatches == []


def test_a_controller_without_canon_edit_is_no_gm_and_cannot_pass_the_copy_pre_check() -> None:
    """The copy stays a GM operation (plan 2.9): its D8 edit rule and the GM read branch never see a controller."""
    character = uuid.uuid4()
    access = _context(
        character,
        uuid.uuid4(),
        roles=frozenset({"campaign.view"}),
        assignment=("primary_controller", "K"),
        whole_deny=False,
        canon_edit_deny=False,
    )
    assert may_read_player_profile(access, character) is True
    assert has_effective_character_canon_edit(access, character) is False
    assert may_read_player_profile_as_gm(access, character) is False


def test_no_role_relationship_or_allow_grant_confers_either_profile_code() -> None:
    """Without an in-effect assignment of K, neither controller rule passes, whichever other source holds the code:
    a role capability, a relationship-derived character capability, or an `allow` grant of the code."""
    character = uuid.uuid4()
    codes = {CONTROLLER_PROFILE_READ, CONTROLLER_PROFILE_EDIT}
    access = AccessContext(
        user_id=uuid.uuid4(),
        campaign_id=uuid.uuid4(),
        campaign_membership_id=uuid.uuid4(),
        timeline_id=uuid.uuid4(),
        role_capabilities=frozenset({"campaign.view"} | codes),
        character_capabilities={character: set(codes)},
        grant_effects={("character_id", character): dict.fromkeys(codes, "allow")},
    )
    assert may_read_player_profile_as_controller(access, character) is False
    assert may_edit_player_profile_as_controller(access, character) is False
    assert may_read_player_profile(access, character) is False
