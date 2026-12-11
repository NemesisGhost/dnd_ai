"""Producer coverage of the closed effect-code registry (P15-C16-S01-T01, acceptance case E3; T64 unit part).

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §2.1 and §6.1. Every `target_component` code a
command writes into `narrative.event_effects` must be in `domain.effect_classes.EFFECT_COMPONENT_CLASSES` (revision
159's seed), and every registered code must still be written by some command. The scan reads `src/dnd_ai/commands`
without importing it and collects codes from the four ways a command supplies one:

1. a quoted SQL literal inside an `INSERT INTO narrative.event_effects` statement;
2. a `component="..."` keyword literal (the shared item and quest effect helpers);
3. the second argument of a `_Field(...)` spec (`commands/dungeon_state`);
4. a `*COMPONENT` / `*COMPONENTS` constant a command imports from `dnd_ai.domain` (the clock, build, party and
   knowledge codes), resolved by importing that domain module.

An insert that binds its code instead of quoting one must be in `_BOUND_CODE_WRITERS`, whose codes reach it through
sources 2-4 (or, for corrections, copy the corrected effect's own code). A new writer of either kind therefore fails
here until its codes are classified.
"""

import ast
import importlib
import re
from pathlib import Path

from dnd_ai.domain.effect_classes import (
    CAMPAIGN_MECHANICAL,
    EFFECT_CLASSES,
    EFFECT_COMPONENT_CLASSES,
    SHARED_KNOWLEDGE,
    SHARED_NARRATIVE,
)

_COMMANDS = Path(__file__).resolve().parents[2] / "src" / "dnd_ai" / "commands"
_INSERT = "INSERT INTO narrative.event_effects"
_QUOTED = re.compile(r"'([^']*)'")
_CONSTANT_NAME = re.compile(r"(^|_)COMPONENTS?$|^COMPONENT_")

# Effect inserts that bind :component rather than quoting a code (plan §2.1).
_BOUND_CODE_WRITERS = {
    "campaign_clock.py",  # CLOCK_COMPONENT
    "character_builds.py",  # BUILD_COMPONENT
    "dungeon_state.py",  # _Field specs
    "event_corrections.py",  # copies the corrected effect's own code
    "item_operations.py",  # component= literals
    "knowledge_runtime.py",  # COMPONENT_LEARNED, COMPONENT_PUBLIC, BELIEF_COMPONENTS
    "party_members.py",  # PARTY_MEMBERSHIP_COMPONENT
    "quest_runtime.py",  # component= literals
}


def _string_text(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str)
        )
    return None


def _constant_codes(value: object) -> set[str]:
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        return {str(v) for v in value.values()}
    if isinstance(value, (set, frozenset, tuple, list)):
        return {str(v) for v in value}
    raise AssertionError(f"unexpected component constant shape: {value!r}")


def _scan() -> tuple[set[str], dict[str, int], dict[str, set[str]]]:
    """(emitted codes, effect-insert count per module, codes per source kind)."""
    codes: dict[str, set[str]] = {"sql": set(), "keyword": set(), "field": set(), "constant": set()}
    inserts: dict[str, int] = {}
    for path in sorted(_COMMANDS.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        seen: set[int] = set()
        for node in ast.walk(tree):
            text = _string_text(node)
            if text is not None and _INSERT in text and id(node) not in seen:
                # An f-string's constant parts are also Constant nodes; count the statement once.
                if isinstance(node, ast.JoinedStr):
                    seen.update(id(v) for v in node.values)
                inserts[path.name] = inserts.get(path.name, 0) + 1
                quoted = set(_QUOTED.findall(text))
                if not quoted:
                    assert path.name in _BOUND_CODE_WRITERS, (
                        f"{path.name}:{node.lineno} binds its effect code; add its source to the scan"
                    )
                codes["sql"] |= quoted
            if isinstance(node, ast.Call):
                for keyword in node.keywords:
                    if keyword.arg == "component":
                        value = _string_text(keyword.value)
                        if value is not None:
                            codes["keyword"].add(value)
                if (
                    isinstance(node.func, ast.Name)
                    and node.func.id == "_Field"
                    and len(node.args) >= 2
                ):
                    value = _string_text(node.args[1])
                    assert value is not None, (
                        f"{path.name}:{node.lineno} _Field code is not a literal"
                    )
                    codes["field"].add(value)
            if (
                isinstance(node, ast.ImportFrom)
                and node.module is not None
                and node.module.startswith("dnd_ai.domain")
            ):
                module = importlib.import_module(node.module)
                for alias in node.names:
                    if _CONSTANT_NAME.search(alias.name):
                        codes["constant"] |= _constant_codes(getattr(module, alias.name))
    emitted = set().union(*codes.values())
    return emitted, inserts, codes


def test_every_emitted_code_is_registered_and_every_registered_code_is_emitted() -> None:
    emitted, _inserts, _codes = _scan()
    registered = set(EFFECT_COMPONENT_CLASSES)
    assert sorted(emitted - registered) == [], "commands emit codes the registry does not classify"
    assert sorted(registered - emitted) == [], "registered codes that no command emits"


def test_the_scan_is_not_vacuous() -> None:
    """Every source kind contributes, and the scan sees the plan's 25 insert sites in 17 modules (+1 in `character_state.py`: P15-C20-S01-T01's temporary hit points)."""
    _emitted, inserts, codes = _scan()
    assert all(codes.values()), {kind: len(found) for kind, found in codes.items()}
    assert sum(inserts.values()) == 26, inserts
    assert len(inserts) == 17, sorted(inserts)
    assert set(inserts) >= _BOUND_CODE_WRITERS


def test_the_mirror_has_36_codes_in_three_classes() -> None:
    by_class: dict[str, int] = {}
    for effect_class in EFFECT_COMPONENT_CLASSES.values():
        by_class[effect_class] = by_class.get(effect_class, 0) + 1
    assert set(by_class) == set(EFFECT_CLASSES)
    assert by_class == {CAMPAIGN_MECHANICAL: 9, SHARED_NARRATIVE: 17, SHARED_KNOWLEDGE: 10}
