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


def test_the_allow_list_is_exactly_the_s01_and_s02_t01_operations() -> None:
    # S01's two hit-point codes plus S02-T01's resource code; S02-T02 and S03 extend it in their own tasks.
    assert (
        frozenset({"adjust_hit_points", "set_temporary_hit_points", "adjust_character_resource"})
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
    )
    for path in CONTROLLER_MODULES:
        code = _code(path)
        for name in forbidden:
            if name in (
                "adjust_hit_points(",
                "set_temporary_hit_points(",
                "adjust_character_resource(",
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
    assert len(handlers) == 3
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
