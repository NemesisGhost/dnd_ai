"""Structure pins of the controller hit-point intents (P15-C20-S01-T02; plan section 6.2, C17).

The allow-list is exactly two codes; the controller modules never reach the canonical authorization (`canon.edit`,
`lock_operation_scope`, the public canonical wrappers); the canonical routes still require `canon.edit`; every controller
handler takes the request's plan and finalizes it exactly once, last.
"""

import ast
import pathlib

from dnd_ai.domain.controller_operations import (
    CONTROLLER_MECHANICAL_STATE,
    CONTROLLER_OPERATIONS,
)

ROOT = pathlib.Path(__file__).resolve().parents[2] / "src" / "dnd_ai"
CONTROLLER_MODULES = (
    ROOT / "domain" / "controller_operations.py",
    ROOT / "commands" / "_controller_operations.py",
    ROOT / "commands" / "controller_character_state.py",
    ROOT / "api" / "controller_character_state.py",
)


def _code(path: pathlib.Path) -> str:
    """The module's source with its docstrings and comments removed (they may name what the module avoids)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.FunctionDef | ast.ClassDef) and ast.get_docstring(
            node
        ):
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


def test_the_allow_list_is_exactly_the_s01_and_s02_operations() -> None:
    # S01's two hit-point codes, S02-T01's resource code and S02-T02's two condition codes, and (adapted in
    # P15-C20-S03-T02) S03's four item codes: the nine C20 codes (EQ15).
    assert (
        frozenset(
            {
                "adjust_hit_points",
                "set_temporary_hit_points",
                "adjust_character_resource",
                "apply_character_condition",
                "remove_character_condition",
                "equip_item",
                "unequip_item",
                "attune_item",
                "end_item_attunement",
            }
        )
        == CONTROLLER_OPERATIONS
    )
    assert CONTROLLER_MECHANICAL_STATE == "character.edit_mechanical_state"


def test_the_controller_modules_never_reach_the_canonical_authorization() -> None:
    forbidden = (
        "lock_operation_scope",
        "canon.edit",
        "canon_edit",
        "adjust_hit_points(",  # the canonical public wrapper (the controller calls `_adjust_hit_points_impl`)
        "set_temporary_hit_points(",
        "adjust_character_resource(",
        "apply_character_condition(",
        "remove_character_condition(",
    )
    for path in CONTROLLER_MODULES:
        code = _code(path)
        for name in forbidden:
            if name in (
                "adjust_hit_points(",
                "set_temporary_hit_points(",
                "adjust_character_resource(",
                "apply_character_condition(",
                "remove_character_condition(",
            ):
                # `controller_adjust_hit_points(` and the impls are allowed; the bare public wrappers are not.
                bare = [
                    line
                    for line in code.splitlines()
                    if name in line
                    and f"controller_{name}" not in line
                    and f"_{name}" not in line.replace(f"controller_{name}", "")
                ]
                assert bare == [], (path.name, name, bare)
            else:
                assert name not in code, (path.name, name)


def test_the_canonical_routes_still_require_canon_edit() -> None:
    source = (ROOT / "api" / "character_state.py").read_text(encoding="utf-8")
    assert 'require_campaign_capability("canon.edit"' in source or "canon.edit" in source


def test_every_controller_handler_finalizes_its_plan_exactly_once_and_last() -> None:
    tree = ast.parse((ROOT / "api" / "controller_character_state.py").read_text(encoding="utf-8"))
    handlers = [
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef)
        and any(
            isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "post"
            for d in n.decorator_list
        )
    ]
    assert len(handlers) == 5
    for handler in handlers:
        finalizes = [
            n
            for n in ast.walk(handler)
            if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "finalize"
        ]
        assert len(finalizes) == 1, handler.name
        statement = handler.body[-2]  # the last statement before `return`
        assert isinstance(statement, ast.Expr) and statement.value is finalizes[0], handler.name
        assert "plan" in {a.arg for a in handler.args.args}


def _calls(function: ast.FunctionDef) -> list[str]:
    return [
        getattr(node.func, "id", getattr(node.func, "attr", ""))
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
    ]


def test_the_controller_condition_intents_check_the_designation_after_the_scope_and_before_the_clock() -> (
    None
):
    """CD13 / probe 1: designation governs both application and removal, and the designation row is read after the
    controller scope (so the assignment rows are locked first) and before the clock and the shared implementation."""
    tree = ast.parse(
        (ROOT / "commands" / "controller_character_state.py").read_text(encoding="utf-8")
    )
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name in ("controller_apply_character_condition", "controller_remove_character_condition"):
        calls = _calls(functions[name])
        order = [
            calls.index("lock_controller_operation_scope"),
            calls.index("_require_self_manageable"),
            calls.index("controller_operation_time"),
        ]
        assert order == sorted(order), name
        assert calls.count("_require_self_manageable") == 1, name
    designation = _calls(functions["_require_self_manageable"])
    assert "execute" in designation
    source = ast.unparse(functions["_require_self_manageable"])
    assert (
        "FOR SHARE" in source
        and "campaign_id = :campaign" in source
        and "ended_at IS NULL" in source
    )


def test_the_designation_commands_are_the_only_writers_and_never_reached_from_the_controller_modules() -> (
    None
):
    for path in CONTROLLER_MODULES:
        code = _code(path)
        assert "designate_self_manageable_condition" not in code, path.name
        assert "end_self_manageable_condition_designation" not in code, path.name
    designation = _code(ROOT / "commands" / "self_manageable_conditions.py")
    assert "lock_operation_scope" in designation  # canon.edit, the operation-scope prefix
    assert "pg_advisory_xact_lock" in designation and "FOR UPDATE" in designation
    routes = (ROOT / "api" / "self_manageable_conditions.py").read_text(encoding="utf-8")
    assert routes.count('require_campaign_capability("canon.edit")') == 1
    assert routes.count('require_campaign_capability("campaign.view")') == 1
    assert "allow_foundry_access" not in routes  # a Foundry principal is refused
