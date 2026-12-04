"""Staging guard: no runtime path writes origin attributions or applies the disclosure rule yet (P15-C16, plan §3.8;
extended in S01-T02).

Revision 159 stages `campaign.event_effect_attributions` (and the registry) for P15-C16-S01. Until the switch, no
command, query, route or script writes an attribution or imports the disclosure predicate. This test scans
`src/dnd_ai` and `scripts/` for the attribution table's name (SQL text and SQLAlchemy identifiers alike) and for any
import of `effect_disclosure`, and allows them only in the metadata package, the classification files and the module
that will own the predicate. S02-T01 removes the write half (it adds `commands/_effect_attribution.py` and switches
the writers); S02-T02 removes the read half; the guard is deleted when empty.
"""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCANNED = (_ROOT / "src" / "dnd_ai", _ROOT / "scripts")
_SUFFIXES = {".py", ".sql", ".sh", ".ps1", ".toml", ".json", ".yaml", ".yml", ".md", ".txt"}

_ATTRIBUTIONS = re.compile(r"\bevent_effect_attributions\b")
_DISCLOSURE_IMPORT = re.compile(r"\beffect_disclosure\b")

_ALLOWED_DIR = _ROOT / "src" / "dnd_ai" / "persistence" / "tables"
_ALLOWED_FILES = {
    _ROOT / "src" / "dnd_ai" / "domain" / "data_classification.py",
    _ROOT / "src" / "dnd_ai" / "commands" / "entity_lifecycle.py",
    _ROOT / "src" / "dnd_ai" / "queries" / "effect_disclosure.py",
}


def _allowed(path: Path) -> bool:
    return path in _ALLOWED_FILES or _ALLOWED_DIR in path.parents


def _references() -> dict[Path, list[str]]:
    found: dict[Path, list[str]] = {}
    for base in _SCANNED:
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix not in _SUFFIXES or "__pycache__" in path.parts:
                continue
            hits = [
                f"{number}: {line.strip()}"
                for number, line in enumerate(
                    path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
                )
                if _ATTRIBUTIONS.search(line) or _DISCLOSURE_IMPORT.search(line)
            ]
            if hits:
                found[path] = hits
    return found


def test_no_runtime_path_writes_attributions_or_applies_the_disclosure_rule() -> None:
    offending = {
        str(path.relative_to(_ROOT)): hits
        for path, hits in _references().items()
        if not _allowed(path)
    }
    assert not offending, (
        "a runtime path names campaign.event_effect_attributions or imports effect_disclosure before the "
        f"P15-C16-S02 switch (plan §3.8): {offending}"
    )


def test_the_scan_sees_the_attribution_table_in_the_metadata() -> None:
    """The guard is not vacuous: the metadata package names the staged table."""
    metadata_hits = [
        line
        for path, hits in _references().items()
        if _ALLOWED_DIR in path.parents
        for line in hits
        if _ATTRIBUTIONS.search(line)
    ]
    assert metadata_hits


def test_the_scan_sees_the_disclosure_module_and_nothing_imports_it() -> None:
    """S01-T02: the predicate module exists, the scan reads it (it names the attribution table), and no runtime
    file names `effect_disclosure`; the read half lifts in P15-C16-S02-T02 with the reader switch."""
    module = _ROOT / "src" / "dnd_ai" / "queries" / "effect_disclosure.py"
    references = _references()
    assert module in references
    assert any(_ATTRIBUTIONS.search(line) for line in references[module])
    importers = sorted(
        str(path.relative_to(_ROOT))
        for path, hits in references.items()
        if path != module and any(_DISCLOSURE_IMPORT.search(line) for line in hits)
    )
    assert importers == []
