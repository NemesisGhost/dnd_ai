"""R01 shape of the P15-C13-S02 authoring-delegation grant and revoke routes.

T02 shipped them as keyed-optional post-write authoring-scope routes. At the T03 cutover the final-check snapshot reads
`character.character_authoring_delegations` (`AUTHORITY_READER_TABLES`), which these routes write, so they are
**pre-write**, with no reviewed post-write exemption: every lock and refusal precedes `plan.finalize`, and every write
after it is a declared step (`plan.execute`). Correction F-1 keeps T02's receipt contract: they are **keyed-optional**
(`R01_KEYED_PRE_WRITE_ROUTES`; the reserved declaration completes the receipt, a replay runs no step). These checks pin
that classification, the declarations' lock order and cardinalities, and the handlers' order (authority registered
before the key is reserved, a replay returned before any effect).
"""

import ast
import inspect
import textwrap
from typing import Any

import pytest
from fastapi.routing import APIRoute

from dnd_ai.api.app import create_app
from dnd_ai.api.r01_pending_routes import (
    R01_DEFERRED_RESERVATION_ROUTES,
    R01_FINALIZED_ROUTES,
    R01_PENDING_ROUTES,
)
from dnd_ai.api.r01_pre_write_routes import (
    R01_KEYED_PRE_WRITE_ROUTES,
    R01_UNKEYED_PRE_WRITE_ROUTES,
)
from dnd_ai.commands import authoring_delegation_plans as plans
from dnd_ai.domain.access import AUTHORITY_READER_TABLES, REVIEWED_POST_WRITE_TABLES
from dnd_ai.domain.authorization import ReservationDeclarations
from dnd_ai.domain.authorization_steps import (
    EachLockedRow,
    PerConfirmedRow,
    PerEvidence,
    PerEvidenceRow,
)
from tests.r01_manifest import _C13S02T02_ROUTES, _iter_api_routes

pytestmark = pytest.mark.unit

GRANT = ("POST", "/campaigns/{campaign_id}/characters/{character_id}/authoring-delegations")
REVOKE = (
    "POST",
    "/campaigns/{campaign_id}/characters/{character_id}/authoring-delegations/"
    "{character_authoring_delegation_id}/revoke",
)
TABLE = "character.character_authoring_delegations"


def _handlers() -> dict[tuple[str, str], Any]:
    found: dict[tuple[str, str], Any] = {}
    for route in _iter_api_routes(list(create_app().routes)):
        assert isinstance(route, APIRoute)
        for method in route.methods:
            if (method, route.path) in _C13S02T02_ROUTES:
                found[(method, route.path)] = route.endpoint
    return found


def _name(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def test_the_two_routes_are_keyed_optional_pre_write_registrations_and_not_deferred() -> None:
    assert {GRANT, REVOKE} == _C13S02T02_ROUTES
    assert set(_handlers()) == {GRANT, REVOKE}
    assert R01_KEYED_PRE_WRITE_ROUTES[GRANT] is plans.GRANT_DECLARATIONS
    assert R01_KEYED_PRE_WRITE_ROUTES[REVOKE] is plans.REVOKE_DECLARATIONS
    for declarations, unkeyed in (
        (plans.GRANT_DECLARATIONS, plans.GRANT_DECLARATION),
        (plans.REVOKE_DECLARATIONS, plans.REVOKE_DECLARATION),
    ):
        assert isinstance(declarations, ReservationDeclarations)
        assert declarations.unkeyed is unkeyed
        assert declarations.reserved.locks[-1].name == "receipt_row"
        assert declarations.reserved.steps[-1].name == "receipt"
        assert declarations.reserved.steps[:-1] == unkeyed.steps
    assert not {GRANT, REVOKE} & set(R01_UNKEYED_PRE_WRITE_ROUTES)
    assert frozenset(R01_FINALIZED_ROUTES) >= _C13S02T02_ROUTES
    assert not _C13S02T02_ROUTES & set(R01_DEFERRED_RESERVATION_ROUTES)
    assert not _C13S02T02_ROUTES & set(R01_PENDING_ROUTES)


def test_the_delegation_table_is_an_authority_reader_with_no_post_write_exemption() -> None:
    assert TABLE in AUTHORITY_READER_TABLES
    assert "character.authoring_operations" in AUTHORITY_READER_TABLES
    assert TABLE not in REVIEWED_POST_WRITE_TABLES
    assert "character.character_authoring_origins" not in AUTHORITY_READER_TABLES


def test_the_locks_follow_the_anchor_then_the_delegation_class_then_the_campaign() -> None:
    assert [lock.name for lock in plans.GRANT_DECLARATION.locks] == [
        "authoring_delegation_character_anchor",
        "authoring_delegation_character_row",
        "authoring_delegation_live_rows",
        "authoring_delegation_operation",
        "campaign_key_share",
    ]
    assert [lock.name for lock in plans.REVOKE_DECLARATION.locks] == [
        "authoring_delegation_character_anchor",
        "authoring_delegation_character_row",
        "authoring_delegation_revoke_row",
        "campaign_key_share",
    ]


def test_the_writes_are_declared_with_lock_evidence_cardinalities() -> None:
    grant = {s.name: s for s in plans.GRANT_DECLARATION.steps}
    assert isinstance(grant["insert_authoring_delegation"].cardinality, PerEvidenceRow)
    assert grant["insert_authoring_delegation"].cardinality.lock is plans.OPERATION_LOCK
    assert isinstance(grant["audit_authoring_delegation_granted"].cardinality, PerConfirmedRow)
    revoke = {s.name: s for s in plans.REVOKE_DECLARATION.steps}
    assert isinstance(revoke["revoke_authoring_delegation"].cardinality, EachLockedRow)
    assert revoke["revoke_authoring_delegation"].cardinality.complete is True
    assert isinstance(revoke["audit_authoring_delegation_revoked"].cardinality, PerEvidence)
    for step in (plans.INSERT_DELEGATION, plans.REVOKE_DELEGATION):
        (wait,) = step.unique_waits
        assert wait.index == "character.ux_character_authoring_delegations_live"
        assert wait.competitor_test.startswith(
            "tests/database/test_character_authoring_delegation_races.py::test_"
        )


@pytest.mark.parametrize("route", (GRANT, REVOKE))
def test_the_handler_registers_reserves_prepares_finalizes_then_only_writes(
    route: tuple[str, str],
) -> None:
    function_source = inspect.getsource(_handlers()[route])
    tree = ast.parse(textwrap.dedent(function_source))
    function = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))
    assert {"plan", "idempotency_key"} <= {a.arg for a in function.args.args}
    verb = "grant" if route == GRANT else "revoke"
    names = [
        "require_authoring_decisions",
        "_begin_lifecycle_request",
        f"prepare_{verb}",
        "finalize",
        f"write_{verb}",
        "complete_receipt",
    ]
    calls = sorted(
        (n for n in ast.walk(function) if isinstance(n, ast.Call) and _name(n) in names),
        key=lambda n: (n.lineno, n.col_offset),
    )
    assert [_name(c) for c in calls] == names
    # the replay is returned before any lock or effect
    replay_return = min(
        (n for n in ast.walk(function) if isinstance(n, ast.Return)), key=lambda n: n.lineno
    )
    assert replay_return.lineno < next(c.lineno for c in calls if _name(c) == f"prepare_{verb}")
    for forbidden in ("record_change_log", "start_campaign_idempotency", "connection.execute"):
        assert forbidden not in function_source, forbidden
