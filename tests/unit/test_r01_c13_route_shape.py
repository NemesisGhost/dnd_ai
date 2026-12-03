"""R01 shape of the P15-C13-S02-T02 authoring-delegation grant and revoke routes (keyed-optional post-write).

Each handler takes the plan, registers every decision before the idempotency start (`require_authoring_decisions`
before `start_campaign_idempotency`, which receives the plan), calls exactly one command that receives the plan,
writes its audit and receipt, and ends with `plan.finalize(connection)` as its last statement, exactly once. Both are
finalized and opted in to the reservation deferral (authoring-scope family). They are kept out of
`test_r01_s2_route_shape.py` because that test recognises commands by verb prefix and the plan names the grant command
`grant_character_authoring_delegation`.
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
from tests.r01_manifest import _C13S02T02_ROUTES, _iter_api_routes

pytestmark = pytest.mark.unit

_COMMANDS = {
    "grant_character_authoring_delegation",
    "revoke_character_authoring_delegation",
}
_DB_CALLS = {"record_change_log", "finish_campaign_idempotency", "start_campaign_idempotency"}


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


def test_the_two_routes_are_finalized_deferred_and_not_pending() -> None:
    assert len(_C13S02T02_ROUTES) == 2
    assert set(_handlers()) == set(_C13S02T02_ROUTES)
    assert frozenset(R01_FINALIZED_ROUTES) >= _C13S02T02_ROUTES
    assert frozenset(R01_DEFERRED_RESERVATION_ROUTES) >= _C13S02T02_ROUTES
    assert not _C13S02T02_ROUTES & set(R01_PENDING_ROUTES)


@pytest.mark.parametrize("route", sorted(_C13S02T02_ROUTES))
def test_the_handler_registers_first_runs_one_command_and_finalizes_last(
    route: tuple[str, str],
) -> None:
    tree = ast.parse(textwrap.dedent(inspect.getsource(_handlers()[route])))
    function = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))
    assert "plan" in {a.arg for a in function.args.args}
    calls = [n for n in ast.walk(function) if isinstance(n, ast.Call)]

    finalizes = [c for c in calls if _name(c) == "finalize"]
    assert len(finalizes) == 1, "exactly one plan.finalize per handler"
    final = finalizes[0]
    statement = next(s for s in function.body if isinstance(s, ast.Expr) and s.value is final)
    assert [
        s for s in function.body if s.lineno > statement.lineno and not isinstance(s, ast.Return)
    ] == [], "a statement follows the final check"

    commands = [c for c in calls if _name(c) in _COMMANDS]
    assert len(commands) == 1
    assert any(k.arg == "plan" for k in commands[0].keywords)
    for call in calls:
        if _name(call) in _DB_CALLS | _COMMANDS:
            assert call.lineno < final.lineno, f"{_name(call)} follows the final check"

    (start,) = [c for c in calls if _name(c) == "start_campaign_idempotency"]
    assert any(
        k.arg == "plan" and isinstance(k.value, ast.Name) and k.value.id == "plan"
        for k in start.keywords
    )
    registrations = [c for c in calls if _name(c) == "require_authoring_decisions"]
    assert registrations and all(r.lineno < start.lineno for r in registrations), (
        "every decision is registered before the idempotency start (R-D4)"
    )
    assert commands[0].lineno > start.lineno
