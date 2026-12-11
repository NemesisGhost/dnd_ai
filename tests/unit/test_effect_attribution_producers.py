"""Every effect producer goes through the attribution helper (P15-C16-S02-T01; plan §2.1, §3.5).

The plan inventories 25 raw `INSERT INTO narrative.event_effects` sites in 17 command modules. Each module that
writes an effect must also call `record_effect_attributions`, so a new producer cannot forget its origin attribution
silently: the deferred authoring trigger (revision 160) would refuse its first protected write at commit, and this
scan fails before that, in the unit layer. The count pins the inventory, so a new producer is a reviewed change.
"""

import re
from pathlib import Path

_COMMANDS = Path(__file__).resolve().parents[2] / "src" / "dnd_ai" / "commands"
_INSERT = re.compile(r"INSERT INTO narrative\.event_effects")
_CALL = re.compile(r"\brecord_effect_attributions\(")

# Plan §2.1, re-verified at the S02-T01 baseline.
_PRODUCERS = {
    "campaign_clock.py": 1,
    "character_builds.py": 1,
    "character_state.py": 5,  # +1 P15-C20-S01-T01 temporary hit points
    "dungeon_state.py": 1,
    "encounters.py": 1,
    "event_corrections.py": 1,
    "interactions.py": 4,
    "item_operations.py": 1,
    "items.py": 1,
    "knowledge.py": 2,
    "knowledge_runtime.py": 1,
    "movement.py": 1,
    "party_members.py": 1,
    "quest_runtime.py": 1,
    "quests.py": 1,
    "relationships.py": 2,
    "travel.py": 1,
}


def _scan() -> dict[str, tuple[int, int]]:
    found: dict[str, tuple[int, int]] = {}
    for path in sorted(_COMMANDS.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        inserts = len(_INSERT.findall(source))
        if inserts:
            found[path.name] = (inserts, len(_CALL.findall(source)))
    return found


def test_the_producer_inventory_is_the_planned_one() -> None:
    found = _scan()
    assert {name: inserts for name, (inserts, _calls) in found.items()} == _PRODUCERS
    assert sum(_PRODUCERS.values()) == 26  # 25 planned + P15-C20-S01-T01 temporary hit points
    assert len(_PRODUCERS) == 17


def test_every_producer_module_calls_the_attribution_helper() -> None:
    missing = sorted(name for name, (_inserts, calls) in _scan().items() if calls == 0)
    assert missing == [], f"effect producers that never record origin attributions: {missing}"
