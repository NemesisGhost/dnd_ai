"""Staging guard: no runtime path uses the campaign-keyed state tables yet (P15-C15, plan §3.5).

Revisions 157 and 158 stage the campaign-keyed character- and item-state tables EMPTY. Until a family's cutover (G1 in
P15-C17, G2 in P15-C18, G3 in P15-C19) every command, query, route and script keeps reading and writing the legacy
timeline tables.
This test scans `src/dnd_ai` and `scripts/` for the new table names, schema-qualified SQL text and SQLAlchemy
identifiers alike (a bare word match covers both), and allows them only in the metadata package, the data
classification and the entity-reference classification. Each cutover removes its family from `_STAGED` in the same
change that switches its readers and writers.

P15-C17-S01-T01 (C17 plan §6.1, F4) stages the G1 reader ahead of the switch: exactly
`src/dnd_ai/queries/campaign_character_core.py` may name the G1 tables (and no G2 or G3 table), and no runtime module
imports it until S01-T02 switches G1.
"""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCANNED = (_ROOT / "src" / "dnd_ai", _ROOT / "scripts")
_SUFFIXES = {".py", ".sql", ".sh", ".ps1", ".toml", ".json", ".yaml", ".yml", ".md", ".txt"}

# Family -> the staged tables it switches. C17 removes G1, C18 removes G2, C19 removes G3.
_STAGED: dict[str, tuple[str, ...]] = {
    "G1": ("campaign_character_state", "mechanical_state_origins"),
    "G2": ("campaign_character_conditions", "campaign_character_resources"),
    "G3": ("campaign_item_state", "campaign_inventory_entries", "campaign_item_attunements"),
}
_TABLES = tuple(table for tables in _STAGED.values() for table in tables)
_PATTERN = re.compile(r"\b(" + "|".join(_TABLES) + r")\b")

_ALLOWED_DIR = _ROOT / "src" / "dnd_ai" / "persistence" / "tables"
_ALLOWED_FILES = {
    _ROOT / "src" / "dnd_ai" / "domain" / "data_classification.py",
    _ROOT / "src" / "dnd_ai" / "commands" / "entity_lifecycle.py",
}
# The staged G1 reader (C17 plan §6.1): allowed to name G1's tables only, and imported by nothing until S01-T02.
_STAGED_G1_READER = _ROOT / "src" / "dnd_ai" / "queries" / "campaign_character_core.py"
_STAGED_G1_MODULE = re.compile(r"\bcampaign_character_core\b")
_OTHER_FAMILIES = re.compile(
    r"\b("
    + "|".join(table for family, tables in _STAGED.items() if family != "G1" for table in tables)
    + r")\b"
)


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
        if not _allowed(path) and path != _STAGED_G1_READER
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
    assert set(references) & _ALLOWED_FILES == _ALLOWED_FILES


def test_the_staged_g1_reader_names_only_g1_tables() -> None:
    """The one allowance is for G1 only: the staged reader may not name a G2 or G3 table ahead of its cutover."""
    references = _references()
    assert _STAGED_G1_READER in references  # not vacuous: the reader does name its G1 table
    assert not [line for line in references[_STAGED_G1_READER] if _OTHER_FAMILIES.search(line)]


def test_no_runtime_module_imports_the_staged_g1_reader() -> None:
    """Until S01-T02 switches G1, no command, query, route or script imports or names the staged reader module, by
    any import form (a bare word match covers relative, absolute and package-attribute imports)."""
    offending = {
        str(path.relative_to(_ROOT)): [
            f"{number}: {line.strip()}"
            for number, line in enumerate(
                path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
            )
            if _STAGED_G1_MODULE.search(line)
        ]
        for path in _runtime_files()
        if path != _STAGED_G1_READER
    }
    offending = {path: hits for path, hits in offending.items() if hits}
    assert not offending, f"a runtime path uses the staged G1 reader before S01-T02: {offending}"
