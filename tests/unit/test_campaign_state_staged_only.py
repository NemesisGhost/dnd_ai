"""Staging guard: no runtime path uses the still-staged campaign-keyed state tables yet (P15-C15, plan §3.5).

Revisions 157 and 158 stage the campaign-keyed character- and item-state tables EMPTY. Until a family's cutover (G1 in
P15-C17, G2 in P15-C18, G3 in P15-C19) every command, query, route and script keeps reading and writing the legacy
timeline tables.
This test scans `src/dnd_ai` and `scripts/` for the new table names, schema-qualified SQL text and SQLAlchemy
identifiers alike (a bare word match covers both), and allows them only in the metadata package, the data
classification and the entity-reference classification. Each cutover removes its family from `_STAGED` in the same
change that switches its readers and writers.

P15-C17-S01-T02 (C17 plan §6.2, §3.10) switched G1 (`campaign_character_state`, `mechanical_state_origins`) and removed
it here, together with S01-T01's staged-reader allowance and its no-import checks, whose contract ended with the
switch. `tests/unit/test_character_core_legacy_unused.py` now guards the legacy G1 table instead. G2 and G3 stay staged.

P15-C18-S01-T01 (C18 plan §6.1, §3.9) switched the G2 conditions table (`campaign_character_conditions`) and removed it
here, and P15-C18-S01-T02 switched the G2 resources table (`campaign_character_resources`), which empties G2;
`tests/unit/test_conditions_resources_legacy_unused.py` guards both legacy G2 tables instead. Only G3 stays staged.
"""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCANNED = (_ROOT / "src" / "dnd_ai", _ROOT / "scripts")
_SUFFIXES = {".py", ".sql", ".sh", ".ps1", ".toml", ".json", ".yaml", ".yml", ".md", ".txt"}

# Family -> the staged tables it switches. C17 removed G1 and C18 removed G2 (conditions in S01-T01, resources in
# S01-T02); C19 removes G3.
_STAGED: dict[str, tuple[str, ...]] = {
    "G3": ("campaign_item_state", "campaign_inventory_entries", "campaign_item_attunements"),
}
_TABLES = tuple(table for tables in _STAGED.values() for table in tables)
_PATTERN = re.compile(r"\b(" + "|".join(_TABLES) + r")\b")

_ALLOWED_DIR = _ROOT / "src" / "dnd_ai" / "persistence" / "tables"
_ALLOWED_FILES = {
    _ROOT / "src" / "dnd_ai" / "domain" / "data_classification.py",
    _ROOT / "src" / "dnd_ai" / "commands" / "entity_lifecycle.py",
}


def _allowed(path: Path) -> bool:
    return path in _ALLOWED_FILES or _ALLOWED_DIR in path.parents


def _runtime_files() -> list[Path]:
    return [
        path
        for base in _SCANNED
        for path in sorted(base.rglob("*"))
        if path.is_file() and path.suffix in _SUFFIXES and "__pycache__" not in path.parts
    ]


def _references() -> dict[Path, list[str]]:
    found: dict[Path, list[str]] = {}
    for path in _runtime_files():
        hits = [
            f"{number}: {line.strip()}"
            for number, line in enumerate(
                path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
            )
            if _PATTERN.search(line)
        ]
        if hits:
            found[path] = hits
    return found


def test_no_runtime_path_names_a_staged_campaign_state_table() -> None:
    offending = {
        str(path.relative_to(_ROOT)): hits
        for path, hits in _references().items()
        if not _allowed(path)
    }
    assert not offending, (
        "a runtime path names a staged campaign-keyed state table before its family's cutover "
        f"(P15-C15 plan §3.5): {offending}"
    )


def test_the_scan_sees_the_staged_tables_where_they_are_allowed() -> None:
    """The guard is not vacuous: the metadata names every staged table, and the classifications name theirs."""
    references = _references()
    metadata_text = "\n".join(
        line for path, hits in references.items() if _ALLOWED_DIR in path.parents for line in hits
    )
    for table in _TABLES:
        assert re.search(rf"\b{table}\b", metadata_text), table
    # P15-C18-S01-T01 adaptation: `data_classification.py` classified only the conditions table (the one staged table
    # with a classified column), which has switched; the entity-lifecycle map still names the staged tables.
    assert _ROOT / "src" / "dnd_ai" / "commands" / "entity_lifecycle.py" in references
    assert set(references) <= _ALLOWED_FILES | {p for p in references if _ALLOWED_DIR in p.parents}


def test_g2_is_no_longer_staged() -> None:
    """G2 switched in P15-C18 (conditions in S01-T01, resources in S01-T02): its tables are not staged."""
    assert "G2" not in _STAGED
    assert not {"campaign_character_conditions", "campaign_character_resources"} & set(_TABLES)


def test_g1_is_no_longer_staged() -> None:
    """G1 switched in P15-C17-S01-T02: its tables are not in the staged set, and runtime code reads them."""
    assert "G1" not in _STAGED
    assert not {"campaign_character_state", "mechanical_state_origins"} & set(_TABLES)
