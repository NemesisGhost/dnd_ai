"""R01 S4: the shape of the 54 migrated campaign operation routes.

Plan section 12.5: AST checks are inventory safeguards only (the runtime proof is in
`tests/database/test_r01_s4_operation_routes.py`). For each of the 54 routes in `_S4_ROUTES` they pin
that:

- the handler takes the request's plan, declared after the `access` dependency that opens it;
- the plan reaches the idempotency start (so a replay is judged, R-D4) and the command;
- exactly one `plan.finalize(connection)` is the last statement of the function that finalizes, after
  every call that touches the database (command, audit, receipt completion), and nothing but the return
  follows it.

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
from tests.r01_manifest import _S4_ROUTES, _iter_api_routes
from tests.route_shape_support import (
    Route,
    assert_route_follows_rules,
    chain,
    command_names,
    final_statement_violations,
    manifest_records,
    plan_after_access_violations,
    plan_reaches_violations,
    route_params,
    tree,
)

pytestmark = pytest.mark.unit


#: The item routes whose command is a closure parameter of `_simple_route` / `_amount_route`.
_CLOSURE_ITEM_ACTIONS = {
    "consume",
    "damage",
    "destroy",
    "end-attunement",
    "equip",
    "repair",
    "unequip",
}


@functools.cache
def _routes() -> types.MappingProxyType[Route, Callable[..., Any]]:
    """The 54 S4 handlers, found in the application's routes once for this module."""
    app = create_app()
    found: dict[Route, Callable[..., Any]] = {}
    for route in _iter_api_routes(list(app.routes)):
        assert isinstance(route, APIRoute)
        for method in route.methods:
            if (method, route.path) in _S4_ROUTES:
                found[(method, route.path)] = route.endpoint
    return types.MappingProxyType(found)


def test_the_s4_inventory_resolves_to_55_handlers() -> (
    None
):  # 54 + P15-C19-S01-T01 item-ownership route
    assert len(_S4_ROUTES) == 55
    assert set(_routes()) == set(_S4_ROUTES)


@pytest.mark.parametrize("route", **route_params(_S4_ROUTES))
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
                    route, handler_chain, closure_actions=_CLOSURE_ITEM_ACTIONS
                ),
            ),
            (
                "one final statement follows every database call",
                lambda: final_statement_violations(handler_chain),
            ),
        ],
    )


def test_every_migrated_command_requires_a_keyword_only_plan() -> None:
    """The command signatures: `plan` has no default, so a caller cannot forget it (the item wrappers
    take it before their `**kwargs`)."""
    seen = 0
    for route in sorted(_S4_ROUTES):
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
                        raise AssertionError(f"{command} takes no plan")
                    parameter = parameters["plan"]
                    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY, command
                    assert parameter.default is inspect.Parameter.empty, command
                    assert parameter.annotation in (AuthorizationPlan, "AuthorizationPlan"), command
                    seen += 1
    assert seen >= 50, "the test lost its subject"
