"""Structure of the extracted item-operation implementations (P15-C20-S03-T01; plan §4.2.5, IX3).

Each public command that has an extracted implementation calls `_scope_and_time` exactly once and then that
implementation; no implementation takes an authorization scope (`lock_operation_scope` or `_scope_and_time`), so a
controller entry point can reuse it under its own scope without ever reaching the canonical `canon.edit` check.
"""

import ast
from pathlib import Path

_MODULE = Path(__file__).resolve().parents[2] / "src" / "dnd_ai" / "commands" / "item_operations.py"

#: Public entry point (or the shared state wrapper) -> the implementation it must call after its scope.
_WRAPPERS = {
    "_state_operation": "_state_operation_impl",
    "attune_item": "_attune_item_impl",
    "end_item_attunement": "_end_item_attunement_impl",
}
_STATE_COMMANDS = (
    "equip_item",
    "unequip_item",
    "consume_item",
    "damage_item",
    "repair_item",
    "destroy_item",
)
_SCOPES = {"lock_operation_scope", "_scope_and_time"}


def _functions() -> dict[str, ast.FunctionDef]:
    tree = ast.parse(_MODULE.read_text(encoding="utf-8"))
    return {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}


def _calls(function: ast.FunctionDef) -> list[str]:
    """Names called in the function, in source order."""
    calls = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    ]
    calls.sort(key=lambda node: (node.lineno, node.col_offset))
    return [node.func.id for node in calls if isinstance(node.func, ast.Name)]


def test_ix3_each_wrapper_scopes_once_then_calls_its_implementation() -> None:
    functions = _functions()
    for wrapper, implementation in _WRAPPERS.items():
        calls = _calls(functions[wrapper])
        assert calls.count("_scope_and_time") == 1, wrapper
        assert calls.count(implementation) == 1, wrapper
        assert calls.index("_scope_and_time") < calls.index(implementation), wrapper
        assert "_begin" not in calls and "lock_operation_scope" not in calls, wrapper


def test_ix3_the_six_state_commands_still_go_through_the_shared_wrapper() -> None:
    functions = _functions()
    for command in _STATE_COMMANDS:
        assert _calls(functions[command]) == ["_state_operation"], command


def test_ix3_no_implementation_takes_an_authorization_scope() -> None:
    functions = _functions()
    for implementation in _WRAPPERS.values():
        calls = set(_calls(functions[implementation]))
        assert not (calls & _SCOPES), implementation
        assert "_begin" in calls, implementation


def test_ix3_the_holder_check_runs_before_the_token_compare() -> None:
    """`_begin` raises the not-in-world error for `required_holder_id` before it compares either token."""
    source = ast.get_source_segment(_MODULE.read_text(encoding="utf-8"), _functions()["_begin"])
    assert source is not None
    holder = source.index("required_holder_id is not None")
    assert holder < source.index("StaleCampaignItemError")
    assert holder < source.index("StaleOwnershipError")
    assert holder > source.index("_load(")
