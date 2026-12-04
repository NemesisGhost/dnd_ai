"""Staging guard: no runtime path applies the disclosure rule yet, and only the writer helper writes origin
attributions (P15-C16, plan §3.8; extended in S01-T02, write half lifted in S02-T01).

Revision 159 staged `campaign.event_effect_attributions` (and the registry) for P15-C16-S01. S02-T01 switched the
writers: every effect-writing command records attributions through `commands/_effect_attribution.py`, the only
runtime module besides the metadata package, the classification files and the predicate module allowed to name the
table. No query, route or script reads it, and nothing imports `effect_disclosure`, until S02-T02 switches the
readers; that task removes the read half and deletes the guard.
"""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCANNED = (_ROOT / "src" / "dnd_ai", _ROOT / "scripts")
_SUFFIXES = {".py", ".sql", ".sh", ".ps1", ".toml", ".json", ".yaml", ".yml", ".md", ".txt"}

_ATTRIBUTIONS = re.compile(r"\bevent_effect_attributions\b")
_DISCLOSURE_IMPORT = re.compile(r"\beffect_disclosure\b")

_ALLOWED_DIR = _ROOT / "src" / "dnd_ai" / "persistence" / "tables"
_WRITER = _ROOT / "src" / "dnd_ai" / "commands" / "_effect_attribution.py"
_ALLOWED_FILES = {
    _ROOT / "src" / "dnd_ai" / "domain" / "data_classification.py",
    _ROOT / "src" / "dnd_ai" / "commands" / "entity_lifecycle.py",
    _ROOT / "src" / "dnd_ai" / "queries" / "effect_disclosure.py",
    _WRITER,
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


def test_no_runtime_path_reads_attributions_or_applies_the_disclosure_rule() -> None:
    offending = {
        str(path.relative_to(_ROOT)): hits
        for path, hits in _references().items()
        if not _allowed(path)
    }
    assert not offending, (
        "a runtime path other than the writer helper names campaign.event_effect_attributions, or a path imports "
        f"effect_disclosure, before the P15-C16-S02-T02 reader switch (plan §3.8): {offending}"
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


def test_the_scan_sees_the_writer_helper() -> None:
    """S02-T01: the write half is lifted for the one writer helper, and the scan reads it."""
    assert any(_ATTRIBUTIONS.search(line) for line in _references()[_WRITER])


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
