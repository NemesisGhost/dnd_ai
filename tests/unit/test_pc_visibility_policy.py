"""P15-C13-S02-T03 correction F-3/C-3: the in-statement player-character gate adds no second authority policy.

`dnd_ai.queries.pc_visibility` reads the viewer's world `world.canon.read_private` in SQL from role sets derived from
`capabilities_for_roles` / `capabilities_for_system_roles`. This pins that the derivation is exact for every combination
(so the SQL decomposition equals the Python policy), and that the gate and `lifecycle_hidden_entity_ids` share the one
player-character visibility text.
"""

import inspect
from itertools import chain, combinations

import pytest

from dnd_ai.domain.system_authority import (
    SYSTEM_ROLE_CODES,
    WORLD_ADMINISTER,
    capabilities_for_system_roles,
)
from dnd_ai.domain.world_authority import (
    WORLD_CANON_READ_PRIVATE,
    WORLD_ROLE_CODES,
    capabilities_for_roles,
)
from dnd_ai.queries import entity_lifecycle, pc_visibility

pytestmark = pytest.mark.unit


def _subsets(items: frozenset[str]) -> list[frozenset[str]]:
    ordered = sorted(items)
    return [
        frozenset(c)
        for c in chain.from_iterable(combinations(ordered, n) for n in range(len(ordered) + 1))
    ]


@pytest.mark.parametrize("use_grant", (False, True))
@pytest.mark.parametrize("administer", (False, True))
def test_the_sql_role_sets_equal_the_world_capability_policy(
    use_grant: bool, administer: bool
) -> None:
    for roles in _subsets(WORLD_ROLE_CODES):
        policy = WORLD_CANON_READ_PRIVATE in capabilities_for_roles(
            roles, has_use_grant=use_grant, may_administer=administer
        )
        sql = (
            bool(roles & set(pc_visibility.READ_PRIVATE_WORLD_ROLES))
            or (use_grant and pc_visibility.READ_PRIVATE_BY_USE_GRANT)
            or (administer and pc_visibility.READ_PRIVATE_BY_ADMINISTRATION)
        )
        assert sql == policy, (roles, use_grant, administer)


def test_the_administering_system_roles_equal_the_system_policy() -> None:
    for roles in _subsets(SYSTEM_ROLE_CODES):
        policy = WORLD_ADMINISTER in capabilities_for_system_roles(
            roles, allow_in_app_admin_grant=False
        )
        assert bool(roles & set(pc_visibility.ADMINISTERING_SYSTEM_ROLES)) == policy, roles


def test_the_gate_and_the_hidden_id_query_share_one_visibility_text() -> None:
    source = inspect.getsource(entity_lifecycle.lifecycle_hidden_entity_ids)
    assert "character_ok_sql(" in source and "hidden_sql(" in source
    assert (
        "character_authoring_delegations" not in source
    )  # the rule's text lives in pc_visibility only
    gate = pc_visibility.build_pc_gate(
        user_id=pc_visibility._NOBODY,
        campaign_id=pc_visibility._NOBODY,
        world_id=pc_visibility._NOBODY,
        capability="canon.edit",
        mode="browse",
    )
    hidden = gate.hidden(e="e", et="et")
    assert "character.character_authoring_delegations" in hidden
    assert gate.authority_sql in hidden  # the established authority statement, embedded
    assert "FOR UPDATE" not in hidden and "FOR SHARE" not in hidden  # no lock


def test_the_gate_judges_expiry_at_one_disclosing_statement_instant() -> None:
    """Correction F-3, D-5: every embedded copy of the authority statement judges expiry at `statement_timestamp()`,
    one value per statement; never the transaction's start (`now()`) and never a per-copy `clock_timestamp()`."""
    gate = pc_visibility.build_pc_gate(
        user_id=pc_visibility._NOBODY,
        campaign_id=pc_visibility._NOBODY,
        world_id=pc_visibility._NOBODY,
        capability="canon.edit",
        mode="reference",
    )
    hidden = gate.hidden(e="e", et="et")
    copies = hidden.count(gate.authority_sql)
    assert copies >= 2  # the viewer facts embed the statement more than once
    assert "statement_timestamp()" in gate.authority_sql
    assert "clock_timestamp()" not in hidden
    assert "now()" not in gate.authority_sql
