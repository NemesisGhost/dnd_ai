"""Shared inspection helpers and per-route rule reporting for the R01 route-shape tests (S3, S4, S4b).

The route-shape tests are AST inventory safeguards (the runtime proof is in `tests/database`). They used to run
each rule as its own parametrized test over every route, and each of those cases rebuilt the application's route
map. They now run every rule that applies to a route in one test case per route:

- `route_violations` runs each rule, collects every violation (a rule that cannot run is itself a violation),
  and prefixes each with the route's method and path and the failed rule's name;
- `assert_route_follows_rules` fails the route's case once, with every violation in one report.

This module also holds the helpers the S3 and S4 modules duplicated (`tree`, `name`, `calls`, `takes_plan`,
`chain`, `command_names`) and the rules those two modules share verbatim. No database.
"""

import ast
import functools
import inspect
import json
import textwrap
import types
from collections.abc import Callable, Iterable
from typing import Any

import pytest

from tests.r01_manifest import MANIFEST_PATH

Route = tuple[str, str]
Chain = list[tuple[Callable[..., Any], ast.FunctionDef]]
Rule = tuple[str, Callable[[], list[str]]]

#: Calls that touch the database for the request, each of which must precede the final statement.
DB_CALLS = {
    "record_change_log",
    "audit_content_write",
    "_audit_transition",
    "finish_campaign_idempotency",
    "complete_idempotent_request",
    "start_campaign_idempotency",
    "begin_idempotent_request",
    "command",
    "run",
}
#: Read-only helpers a migrated handler may call (they are not command or route-tail statements, but they
#: still must not follow the final statement).
READ_CALLS = {"get_quest_authoring", "get_dungeon_authoring", "get_area_authoring", "_load_view"}
#: Commands that are reads, not writes: the manifest lists them as callees.
NOT_COMMANDS = {
    "quest_has_progress",
    "capture_revision",
    "snapshot_from_view",
    "register_authoring_requirements",
    "lifecycle_world_capability_of",
}


def route_params(routes: Iterable[Route]) -> dict[str, Any]:
    """`pytest.mark.parametrize` arguments: the sorted routes, identified as `METHOD /path`."""
    ordered = sorted(routes)
    return {"argvalues": ordered, "ids": [f"{method} {path}" for method, path in ordered]}


# --- inspection helpers ----------------------------------------------------------------------------------------------


def tree(function: Callable[..., Any]) -> ast.FunctionDef:
    parsed = ast.parse(textwrap.dedent(inspect.getsource(function)))
    return next(n for n in ast.walk(parsed) if isinstance(n, ast.FunctionDef))


def name(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def calls(node: ast.AST) -> list[ast.Call]:
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)]


def takes_plan(function: ast.FunctionDef) -> bool:
    return "plan" in {a.arg for a in function.args.args + function.args.kwonlyargs}


def passes_plan_keyword(call: ast.Call) -> bool:
    return any(
        k.arg == "plan" and isinstance(k.value, ast.Name) and k.value.id == "plan"
        for k in call.keywords
    )


def replay_branch_calls(function_tree: ast.FunctionDef) -> list[ast.Call]:
    """The calls inside any `if ... IdempotentReplay ...:` branch of the function (R-D4's replay branch)."""
    return [
        c
        for node in ast.walk(function_tree)
        if isinstance(node, ast.If) and "IdempotentReplay" in ast.unparse(node.test)
        for c in calls(node)
    ]


def chain(endpoint: Callable[..., Any]) -> Chain:
    """The handler, then every module-local function it calls that takes a plan, transitively."""
    module = inspect.getmodule(endpoint)
    assert module is not None
    seen: Chain = []
    queue: list[Callable[..., Any]] = [endpoint]
    names: set[str] = set()
    while queue:
        function = queue.pop(0)
        function_tree = tree(function)
        seen.append((function, function_tree))
        for call in calls(function_tree):
            target = vars(module).get(name(call))
            if (
                isinstance(target, types.FunctionType)
                and target.__module__ == module.__name__
                and target.__name__ not in names
                and takes_plan(tree(target))
            ):
                names.add(target.__name__)
                queue.append(target)
    return seen


@functools.cache
def manifest_records() -> tuple[dict[str, Any], ...]:
    """The committed route manifest, read once (callers only read it)."""
    return tuple(json.loads(MANIFEST_PATH.read_text(encoding="utf-8")))


def command_names(route: Route) -> set[str]:
    names: set[str] = set()
    for record in manifest_records():
        if (record["method"], record["path"]) == route:
            for command in record["commands"]:
                module, _, function = command.rpartition(".")
                if module.startswith("dnd_ai.commands.") and function not in NOT_COMMANDS:
                    names.add(function)
    return names


# --- the report --------------------------------------------------------------------------------------------------------


def route_violations(route: Route, rules: Iterable[Rule]) -> list[str]:
    """Every violation of every rule for the route, each as `METHOD /path: rule 'name': message`.

    A rule that raises is reported as a violation of that rule and the remaining rules still run."""
    found: list[str] = []
    for rule_name, check in rules:
        try:
            messages = check()
        except Exception as exc:  # noqa: BLE001 - a rule that cannot be evaluated is itself a finding
            messages = [f"the rule could not be evaluated: {type(exc).__name__}: {exc}"]
        found.extend(f"{route[0]} {route[1]}: rule '{rule_name}': {m}" for m in messages)
    return found


def assert_route_follows_rules(route: Route, rules: Iterable[Rule]) -> None:
    violations = route_violations(route, rules)
    if violations:
        pytest.fail(
            f"{len(violations)} rule violation(s) for {route[0]} {route[1]}:\n"
            + "\n".join(f"  - {v}" for v in violations),
            pytrace=False,
        )


# --- rules shared by the S3, S4 and S4b modules ------------------------------------------------------------------------


def plan_after_access_violations(handler: ast.FunctionDef) -> list[str]:
    """The handler takes the request's plan, declared after the `access` dependency that opens it."""
    arguments = [a.arg for a in handler.args.args]
    found: list[str] = []
    if "plan" not in arguments:
        found.append(f"the handler does not take the plan (arguments: {arguments})")
    if "access" not in arguments:
        found.append(f"the handler does not take the access dependency (arguments: {arguments})")
    both = "plan" in arguments and "access" in arguments
    if both and arguments.index("plan") < arguments.index("access"):
        found.append(f"the plan precedes the dependency that opens it (arguments: {arguments})")
    return found


def plan_reaches_violations(
    route: Route, handler_chain: Chain, *, closure_actions: set[str]
) -> list[str]:
    """Every idempotency start of the chain gets the plan (a replay is judged, R-D4), and each command the
    manifest lists for the route receives it by keyword. A route whose last path segment is in
    `closure_actions` calls its command through a closure parameter (`command`)."""
    all_calls = [
        call for _function, function_tree in handler_chain for call in calls(function_tree)
    ]
    found: list[str] = []
    for call in all_calls:
        if name(call) == "start_campaign_idempotency" and not passes_plan_keyword(call):
            found.append("start_campaign_idempotency does not receive the plan")
    commands = command_names(route)
    if not commands:
        found.append("the manifest lists no command for the route")
    for command in sorted(commands):
        called = [c for c in all_calls if name(c) == command]
        if not called and route[1].rsplit("/", 1)[-1] in closure_actions:
            called = [c for c in all_calls if name(c) == "command" and c.args]
        if not called:
            found.append(f"{command} is not called by the handler chain")
            continue
        for call in called:
            if not any(k.arg == "plan" for k in call.keywords):
                found.append(f"{command} does not receive the plan")
    return found


def final_statement_violations(handler_chain: Chain) -> list[str]:
    """Exactly one function of the chain finalizes the plan; its one final `plan.finalize(connection)` is a
    top-level statement after every call that touches the database, and only the return follows it."""
    finalizing = [
        (function, function_tree)
        for function, function_tree in handler_chain
        if any(name(c) == "finalize" for c in calls(function_tree))
    ]
    if len(finalizing) != 1:
        return [
            "exactly one function of the chain finalizes the plan "
            f"(found {len(finalizing)}: {[f.__name__ for f, _ in finalizing]})"
        ]
    _function, function_tree = finalizing[0]
    finals = [c for c in calls(function_tree) if name(c) == "finalize"]
    # a replay answered from a stored receipt is judged and finalized before it leaves (R-D4); that is
    # the only second finalize a function may hold, and it sits inside the replay branch
    replay = replay_branch_calls(function_tree)
    replay_finals = [c for c in replay if name(c) == "finalize"]
    last = [c for c in finals if c not in replay_finals]
    if len(last) != 1:
        return [f"exactly one final finalize outside the replay branch (found {len(last)})"]
    found: list[str] = []
    statement = next(
        (s for s in function_tree.body if isinstance(s, ast.Expr) and s.value is last[0]), None
    )
    if statement is None:
        found.append("the final finalize is not a top-level statement of the function")
    else:
        after = [
            s
            for s in function_tree.body
            if s.lineno > statement.lineno and not isinstance(s, ast.Return)
        ]
        if after:
            found.append(
                f"a statement follows the final check: {[type(s).__name__ for s in after]}"
            )
        # the return that follows builds a response from values already in hand: it may construct a
        # `JSONResponse` and nothing else (a helper called in the return expression could still touch the
        # database after the final statement)
        for returned in (
            s
            for s in function_tree.body
            if isinstance(s, ast.Return) and s.lineno > statement.lineno
        ):
            extra = {name(c) for c in calls(returned)} - {"JSONResponse"}
            if extra:
                found.append(f"the return after the final check calls {sorted(extra)}")
    for call in calls(function_tree):
        guarded = name(call) in DB_CALLS | READ_CALLS and call is not last[0] and call not in replay
        if guarded and call.lineno >= last[0].lineno:
            found.append(f"{name(call)} follows the final check")
    begins = any(name(c) == "begin_idempotent_request" for c in calls(function_tree))
    if begins and len(replay_finals) != 1:
        found.append(
            "the stored receipt of a replay is not judged before it leaves "
            f"(finalize calls in the replay branch: {len(replay_finals)}, expected 1)"
        )
    return found
