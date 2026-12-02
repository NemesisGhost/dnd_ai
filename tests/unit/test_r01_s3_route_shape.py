"""R01 S3: the shape of the 71 migrated definition authoring and lifecycle routes.

Plan section 12.5: AST checks are inventory safeguards only (the runtime proof is in
`tests/database/test_r01_s3_authoring_routes.py`). For each of the 71 routes in `_S3_ROUTES` they pin
that:

- the handler takes the request's plan, declared after the `access` dependency that opens it;
- the plan reaches the idempotency start (so a replay is judged, R-D4) and the command;
- exactly one `plan.finalize(connection)` is the last statement of the function that finalizes, after
  every call that touches the database (command, audit, receipt completion), and nothing but the return
  follows it;
- the authoring decisions are registered before any replay can finalize.

Most routes delegate to a module-local helper (`_run`, `_write`, `_authoring_write`, `_route`); the
chain is followed through functions of the handler's module that take a `plan`. No database.

Each route is one test case that runs every rule above and fails once with every violation it finds,
each naming the route's method and path and the failed rule (`tests/route_shape_support.py`). The route
map is built once for the module.
"""

import functools
import importlib
import inspect
import types
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.routing import APIRoute

from dnd_ai.api.app import create_app
from dnd_ai.domain.authorization import AuthorizationPlan
from tests.r01_manifest import _S3_ROUTES, _iter_api_routes
from tests.route_shape_support import (
    Chain,
    Route,
    assert_route_follows_rules,
    calls,
    chain,
    command_names,
    final_statement_violations,
    manifest_records,
    name,
    plan_after_access_violations,
    plan_reaches_violations,
    route_params,
    tree,
)

pytestmark = pytest.mark.unit


@functools.cache
def _routes() -> types.MappingProxyType[Route, Callable[..., Any]]:
    """The 71 S3 handlers, found in the application's routes once for this module."""
    app = create_app()
    found: dict[Route, Callable[..., Any]] = {}
    for route in _iter_api_routes(list(app.routes)):
        assert isinstance(route, APIRoute)
        for method in route.methods:
            if (method, route.path) in _S3_ROUTES:
                found[(method, route.path)] = route.endpoint
    return types.MappingProxyType(found)


def test_the_s3_inventory_resolves_to_71_handlers() -> None:
    assert len(_S3_ROUTES) == 71
    assert set(_routes()) == set(_S3_ROUTES)


#: The functions that open an idempotency key. R01 O-2 routes the nine entity-lifecycle routes' reservation through
#: `begin_planned_idempotent_request` (the one helper that defers and binds for an opted-in plan); the decisions must
#: still be registered before it, exactly as before it replaced the direct `begin_idempotent_request` call.
_RESERVATION_OPENERS = (
    "start_campaign_idempotency",
    "begin_idempotent_request",
    "begin_planned_idempotent_request",
)


def _decisions_registered_violations(handler_chain: Chain) -> list[str]:
    """R-D4: a replay finalizes the plan before the command runs, so every decision the command
    registers must already be in the plan. In the function of the chain that opens the idempotency key,
    `require_authoring_decisions(connection, plan, access, world_capability=...)` is called first."""
    openers = [
        (function, function_tree)
        for function, function_tree in handler_chain
        if any(name(c) in _RESERVATION_OPENERS for c in calls(function_tree))
    ]
    if len(openers) != 1:
        return [
            "exactly one function of the chain opens the idempotency key "
            f"(found {len(openers)}: {[f.__name__ for f, _ in openers]})"
        ]
    _function, function_tree = openers[0]
    ordered = sorted(calls(function_tree), key=lambda c: (c.lineno, c.col_offset))
    open_line = next(c.lineno for c in ordered if name(c) in _RESERVATION_OPENERS)
    registered = [c for c in ordered if name(c) == "require_authoring_decisions"]
    if len(registered) != 1:
        return [
            f"the decisions are registered exactly once, in the opener (found {len(registered)})"
        ]
    found: list[str] = []
    if registered[0].lineno >= open_line:
        found.append("the decisions are registered after the replay can answer")
    if not any(k.arg == "world_capability" for k in registered[0].keywords):
        found.append("require_authoring_decisions is not given a world_capability")
    return found


@pytest.mark.parametrize("route", **route_params(_S3_ROUTES))
def test_a_migrated_route_satisfies_every_applicable_rule(route: Route) -> None:
    handler = _routes()[route]
    handler_chain = chain(handler)
    assert_route_follows_rules(
        route,
        [
            (
                "plan after the access dependency",
                lambda: plan_after_access_violations(tree(handler)),
            ),
            (
                "plan reaches the idempotency start and the command",
                lambda: plan_reaches_violations(
                    route, handler_chain, closure_actions={"archive", "restore"}
                ),
            ),
            (
                "one final statement follows every database call",
                lambda: final_statement_violations(handler_chain),
            ),
            (
                "decisions registered before any replay can finalize",
                lambda: _decisions_registered_violations(handler_chain),
            ),
        ],
    )


def test_every_migrated_command_requires_a_keyword_only_plan() -> None:
    """The command signatures: `plan` has no default, so a caller cannot forget it."""
    seen = 0
    for route in sorted(_S3_ROUTES):
        for command_name in command_names(route):
            for record in manifest_records():
                if (record["method"], record["path"]) != route:
                    continue
                for command in record["commands"]:
                    module_path, _, function = command.rpartition(".")
                    if function != command_name:
                        continue
                    function_object = getattr(importlib.import_module(module_path), function)
                    parameters = inspect.signature(function_object).parameters
                    if "plan" not in parameters:
                        # `create_npc` and `update_npc` forward **kwargs to the identity command
                        assert any(
                            p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()
                        ), command
                        continue
                    parameter = parameters["plan"]
                    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY, command
                    assert parameter.default is inspect.Parameter.empty, command
                    assert parameter.annotation in (AuthorizationPlan, "AuthorizationPlan"), command
                    seen += 1
    assert seen >= 60, "the test lost its subject"
