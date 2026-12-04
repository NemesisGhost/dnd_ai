"""The session participant role catalog (domain/session_participation.py).

P15-C14-S03-T01 (plan §3.4; OD-C14-2): eligibility is by lifecycle, not kind, and any character may take any
participation role. The kind decides only the order the catalog offers them in (its own role first).
"""

import pytest

from dnd_ai.domain.session_authoring import PARTICIPATION_ROLES, ParticipantRoleMismatchError
from dnd_ai.domain.session_participation import (
    PARTICIPANT_KINDS,
    participant_role_options,
    participant_roles_for_kind,
)


@pytest.mark.parametrize(
    ("kind", "roles"),
    [
        ("player_character", ("player_character", "npc", "guest")),
        ("npc", ("npc", "player_character", "guest")),
        ("character", ("npc", "player_character", "guest")),
    ],
)
def test_every_character_kind_takes_every_role_its_own_first(
    kind: str, roles: tuple[str, ...]
) -> None:
    assert participant_roles_for_kind(kind) == roles
    assert sorted(roles) == sorted(PARTICIPATION_ROLES)


@pytest.mark.parametrize("kind", [None, "", "location", "organization", "monster"])
def test_non_character_kinds_have_no_roles(kind: str | None) -> None:
    assert participant_roles_for_kind(kind) == ()


def test_catalog_matches_the_policy_and_lists_every_character_kind() -> None:
    catalog = participant_role_options()
    assert set(catalog) == set(PARTICIPANT_KINDS) == {"player_character", "npc", "character"}
    for kind, roles in catalog.items():
        assert tuple(roles) == participant_roles_for_kind(kind)


def test_mismatch_is_distinct_from_an_unusable_character() -> None:
    assert ParticipantRoleMismatchError.safe_error_code == "session_participant_role_mismatch"
    assert ParticipantRoleMismatchError.safe_status_code == 400
