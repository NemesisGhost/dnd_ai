"""Structure pins of the controller equipment and attunement intents (P15-C20-S03-T02; plan §4.2.5, EQ15).

The allow-list is exactly the nine C20 codes. The controller item modules never reach the canonical authorization
(`lock_operation_scope`, `canon.edit`), a public item command, a transfer, an award or an ownership change. Each intent
runs the controller scope, the session check, the clock and the possession pre-check in that order, attunement then
checks identification, and each passes the path character as `required_holder_id` to the shared implementation. The
canonical item routes keep `canon.edit` and their commands. Every controller item handler finalizes its plan exactly
once, last.
"""

import ast
import pathlib

from dnd_ai.domain.controller_operations import CONTROLLER_OPERATIONS

ROOT = pathlib.Path(__file__).resolve().parents[2] / "src" / "dnd_ai"
COMMANDS = ROOT / "commands" / "controller_items.py"
ROUTES = ROOT / "api" / "controller_items.py"
ITEM_OPERATIONS = ROOT / "commands" / "item_operations.py"

#: Every public item command, the transfer core, award and the ownership change: none is reachable from here.
_FORBIDDEN_CALLS = frozenset(
    {
        "lock_operation_scope",
        "_scope_and_time",
        "equip_item",
        "unequip_item",
        "attune_item",
        "end_item_attunement",
        "consume_item",
        "damage_item",
        "repair_item",
        "destroy_item",
        "award_item",
        "transfer_in_context",
        "change_item_ownership",
        "_state_operation",
    }
)


def _tree(path: pathlib.Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _code(path: pathlib.Path) -> str:
    """The module's source without docstrings (they may name what the module avoids)."""
    tree = _tree(path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.FunctionDef | ast.ClassDef) and ast.get_docstring(
            node
        ):
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


def _called(tree: ast.AST) -> list[ast.Call]:
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    calls.sort(key=lambda n: (n.lineno, n.col_offset))
    return calls


def _name(call: ast.Call) -> str:
    return str(getattr(call.func, "id", getattr(call.func, "attr", "")))


def _functions(path: pathlib.Path) -> dict[str, ast.FunctionDef]:
    return {n.name: n for n in _tree(path).body if isinstance(n, ast.FunctionDef)}


def test_eq15_the_allow_list_is_exactly_the_nine_c20_codes() -> None:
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


def test_eq15_the_controller_item_modules_never_reach_canonical_authorization_or_ownership() -> (
    None
):
    for path in (COMMANDS, ROUTES):
        called = {_name(call) for call in _called(_tree(path))}
        assert not (called & _FORBIDDEN_CALLS), (path.name, sorted(called & _FORBIDDEN_CALLS))
        code = _code(path)
        assert "canon.edit" not in code and "canon_edit" not in code, path.name
        assert "item_ownership" not in code and "allow_foundry_access" not in code, path.name


def test_eq15_each_intent_scopes_checks_the_session_and_clock_then_possession_then_the_implementation() -> (
    None
):
    functions = _functions(COMMANDS)
    prepare = [_name(c) for c in _called(functions["_prepare"])]
    order = [
        prepare.index("lock_controller_operation_scope"),
        prepare.index("validate_session_campaign"),
        prepare.index("controller_operation_time"),
        prepare.index("_require_held"),
    ]
    assert order == sorted(order)
    implementations = {
        "_state_intent": "_state_operation_impl",
        "controller_attune_item": "_attune_item_impl",
        "controller_end_item_attunement": "_end_item_attunement_impl",
    }
    for name, implementation in implementations.items():
        calls = _called(functions[name])
        names = [_name(c) for c in calls]
        assert names.index("_prepare") < names.index(implementation), name
        impl = next(c for c in calls if _name(c) == implementation)
        holder = next(k for k in impl.keywords if k.arg == "required_holder_id")
        assert isinstance(holder.value, ast.Name) and holder.value.id == "character_id", name
    attune = [_name(c) for c in _called(functions["controller_attune_item"])]
    assert (
        attune.index("_prepare")
        < attune.index("_require_fully_identified")
        < attune.index("_attune_item_impl")
    )
    end = next(
        c
        for c in _called(functions["controller_end_item_attunement"])
        if _name(c) == "_end_item_attunement_impl"
    )
    attune_impl = next(
        c for c in _called(functions["controller_attune_item"]) if _name(c) == "_attune_item_impl"
    )
    knower = next(k for k in attune_impl.keywords if k.arg == "required_identified_knower_id")
    assert isinstance(knower.value, ast.Name) and knower.value.id == "character_id"
    attuned = next(k for k in end.keywords if k.arg == "required_attuned_character_id")
    assert isinstance(attuned.value, ast.Name) and attuned.value.id == "character_id"
    for name in ("controller_equip_item", "controller_unequip_item"):
        assert [_name(c) for c in _called(functions[name])] == ["_state_intent"], name


def test_eq15_the_possession_check_is_the_route_campaigns_direct_holder_and_published_item() -> (
    None
):
    source = ast.unparse(_functions(COMMANDS)["_require_held"])
    assert "ie.campaign_id = :campaign" in source
    assert "ie.holder_entity_id = :character" in source
    assert "e.world_id = :world" in source
    assert "cs.code = 'canon'" in source and "ls.code = 'active'" in source
    assert "EntityNotFoundError" in source
    # The early pre-check and the protected recheck share one query (F-S03-1 moved it to `item_operations`).
    assert [_name(c) for c in _called(_functions(COMMANDS)["_require_fully_identified"])] == [
        "require_full_identification"
    ]
    identification = ast.unparse(_functions(ITEM_OPERATIONS)["require_full_identification"])
    assert "timeline_id = :timeline" in identification
    assert "knower_entity_id = :character" in identification
    assert "AttunementNotAllowedError" in identification


def test_eq15_the_canonical_item_routes_are_unchanged() -> None:
    source = (ROOT / "api" / "item_authoring.py").read_text(encoding="utf-8")
    for line in (
        '_simple_route("equip", "equip_item", equip_item)',
        '_simple_route("unequip", "unequip_item", unequip_item)',
        '_simple_route("end-attunement", "end_item_attunement", end_item_attunement)',
        'command_name="attune_item"',
        'require_campaign_capability("canon.edit")',
    ):
        assert line in source, line


def test_eq15_every_controller_item_handler_finalizes_its_plan_exactly_once_and_last() -> None:
    handlers = [
        n
        for n in _tree(ROUTES).body
        if isinstance(n, ast.FunctionDef)
        and any(
            isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "post"
            for d in n.decorator_list
        )
    ]
    assert len(handlers) == 4
    for handler in handlers:
        calls = _called(handler)
        finalizes = [c for c in calls if _name(c) == "finalize"]
        assert len(finalizes) == 1, handler.name
        statement = handler.body[-2]  # the last statement before `return`
        assert isinstance(statement, ast.Expr) and statement.value is finalizes[0], handler.name
        assert "plan" in {a.arg for a in handler.args.args}
        start = next(c for c in calls if _name(c) == "start_campaign_idempotency")
        assert any(k.arg == "plan" for k in start.keywords), handler.name
        precheck = [
            a
            for a in handler.args.args
            if a.arg == "_precheck_done"  # the rule runs before the idempotency lookup and the body
        ]
        assert precheck, handler.name


def test_f_s03_1_the_attune_implementation_rechecks_identification_under_the_item_lock() -> None:
    """F-S03-1: the authoritative C20-R13 check runs after `_begin` (which takes the item instance `FOR UPDATE` that
    every identification write takes first) and before any other refusal or write; it takes no lock of its own."""
    attune = _functions(ITEM_OPERATIONS)["_attune_item_impl"]
    names = [_name(c) for c in _called(attune)]
    assert (
        names.index("_begin")
        < names.index("require_full_identification")
        < names.index("_require_live")
        < names.index("_record")
    )
    sql = " ".join(
        str(arg.value)
        for call in _called(_functions(ITEM_OPERATIONS)["require_full_identification"])
        if _name(call) == "text"
        for arg in call.args
        if isinstance(arg, ast.Constant)
    )
    assert "knowledge.item_identification" in sql
    assert "FOR UPDATE" not in sql and "FOR SHARE" not in sql and "advisory" not in sql
    writer = ast.unparse(_functions(ROOT / "commands" / "items.py")["_identify_item_impl"])
    assert writer.index("_lock_item_instance(") < writer.index("_lock_item_identification(")
