"""Retired-table guard: no runtime path names any of the six removed timeline-keyed mechanical state tables (P15-C19).

C19 plan section 4.3 R11, section 3.1 and section 6.2; ADR 0021 section 3.5, A-1, A-2. Since the G1, G2 and G3 switches
(P15-C17, P15-C18 and P15-C19-S01-T02) a character's core state, conditions and resources, and an item's mechanical state,
possession and attunement, are read and written only in the campaign-keyed tables, keyed by the route campaign.
The legacy tables `campaign.character_state`, `character_conditions`, `character_resources`, `item_state`,
`inventory_entries` and `item_attunements` were removed by revision 164 (P15-C19-S02-T01), with the view
`campaign.character_inventory` that read two of them. This one guard keeps the application from naming them again. It
replaced the staging guard and the two family guards: it scans `src/dnd_ai` and `scripts/` for the schema-qualified name
(also when a docstring wraps it across lines) and for the SQLAlchemy table object's columns. The allowance the metadata
package, the data classification and the entity-lifecycle classification held while the tables existed is empty. The
view's name is refused too. Migrations are outside the scanned roots. Corrections have no allowance.
"""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCANNED = (_ROOT / "src" / "dnd_ai", _ROOT / "scripts")
_SUFFIXES = {".py", ".sql", ".sh", ".ps1", ".toml", ".json", ".yaml", ".yml", ".md", ".txt"}
_RETIRED = (
    "character_state",
    "character_conditions",
    "character_resources",
    "item_state",
    "inventory_entries",
    "item_attunements",
)
_NAMES = "|".join(_RETIRED)
_LEGACY = re.compile(
    rf"\bcampaign\s*\.\s*\"?(?:{_NAMES}|character_inventory)\b|\b(?:{_NAMES})\.c\b"
)


def _hits(source: str) -> list[str]:
    return [
        f"{source.count(chr(10), 0, match.start()) + 1}: {match.group(0)!r}"
        for match in _LEGACY.finditer(source)
    ]


def _references() -> dict[Path, list[str]]:
    found: dict[Path, list[str]] = {}
    for base in _SCANNED:
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix not in _SUFFIXES or "__pycache__" in path.parts:
                continue
            hits = _hits(path.read_text(encoding="utf-8", errors="replace"))
            if hits:
                found[path] = hits
    return found


def test_no_runtime_path_names_a_retired_mechanical_state_table() -> None:
    offending = {str(path.relative_to(_ROOT)): hits for path, hits in _references().items()}
    assert not offending, (
        "a runtime path names a retired timeline-keyed mechanical state table after the G1, G2 and G3 "
        f"switches (P15-C19 plan R11): {offending}"
    )


def test_the_scan_reads_the_runtime_sources_and_the_allowance_is_empty() -> None:
    """Not vacuous: the scan visits the application and its scripts, and nothing is exempt from it."""
    visited = [
        path for base in _SCANNED for path in base.rglob("*.py") if "__pycache__" not in path.parts
    ]
    assert len(visited) > 300
    assert _ROOT / "src" / "dnd_ai" / "persistence" / "tables" / "items.py" in visited
    assert _ROOT / "src" / "dnd_ai" / "commands" / "entity_lifecycle.py" in visited
    assert _ROOT / "src" / "dnd_ai" / "domain" / "data_classification.py" in visited
    assert "_allowed" not in globals() and "_ALLOWED_FILES" not in globals()


def test_the_pattern_matches_every_spelling_it_must_refuse() -> None:
    for table in _RETIRED:
        for refused in (
            f"SELECT 1 FROM campaign.{table} WHERE x",
            f'DELETE FROM campaign."{table}" WHERE x',
            f"the `campaign.\n{table}` row",
            f"select({table}.c.some_column)",
        ):
            assert _hits(refused), refused
    assert _hits("SELECT 1 FROM campaign.character_inventory")  # the removed view
    for accepted in (
        "FROM campaign.campaign_character_state",
        "FROM campaign.campaign_character_conditions",
        "FROM campaign.campaign_character_resources",
        "FROM campaign.campaign_item_state",
        "FROM campaign.campaign_inventory_entries",
        "FROM campaign.campaign_item_attunements",
        "campaign_item_state.c.last_event_id",
        "ck_campaign_inventory_entries_at_most_one_place",
        "tr_character_conditions_enforce_ruleset_allowed",
        "FROM campaign.item_ownership",
    ):
        assert not _hits(accepted), accepted
