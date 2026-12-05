"""Legacy-unused guard: no runtime path names the legacy timeline-keyed character-core table (P15-C17-S01-T02).

C17 plan §3.1, §3.10 and §6.2 (S9); ADR 0021 §3.5, A-1. Since the G1 switch, character core is read and written only
in `campaign.campaign_character_state`, keyed by the route campaign. The legacy `campaign.character_state` rows stay in
place, unread; revision 161 (S02-T01) will refuse new writes to them at the database. This guard keeps the application
from reaching them in the meantime: it scans `src/dnd_ai` and `scripts/` for the schema-qualified name (also when a
docstring wraps it across lines) and for the SQLAlchemy table object's columns, and allows them only in the metadata
package, the data classification and the entity-reference classification. Migrations are outside the scanned roots.
Corrections have no allowance (plan finding §10.1-1, withdrawn allowance in §3.10).
"""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCANNED = (_ROOT / "src" / "dnd_ai", _ROOT / "scripts")
_SUFFIXES = {".py", ".sql", ".sh", ".ps1", ".toml", ".json", ".yaml", ".yml", ".md", ".txt"}
_LEGACY = re.compile(r"\bcampaign\s*\.\s*\"?character_state\b|\bcharacter_state\.c\b")

_ALLOWED_DIR = _ROOT / "src" / "dnd_ai" / "persistence" / "tables"
_ALLOWED_FILES = {
    _ROOT / "src" / "dnd_ai" / "domain" / "data_classification.py",
    _ROOT / "src" / "dnd_ai" / "commands" / "entity_lifecycle.py",
}


def _allowed(path: Path) -> bool:
    return path in _ALLOWED_FILES or _ALLOWED_DIR in path.parents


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


def test_no_runtime_path_names_the_legacy_character_core_table() -> None:
    offending = {
        str(path.relative_to(_ROOT)): hits
        for path, hits in _references().items()
        if not _allowed(path)
    }
    assert not offending, (
        "a runtime path names the legacy timeline-keyed character-core table after the G1 switch "
        f"(P15-C17 plan §3.10): {offending}"
    )


def test_the_scan_sees_the_legacy_table_where_it_is_allowed() -> None:
    """Not vacuous: the metadata package still defines the legacy table, and the pattern finds it there."""
    references = _references()
    assert any(_ALLOWED_DIR in path.parents for path in references)


def test_the_pattern_matches_every_spelling_it_must_refuse() -> None:
    for refused in (
        "SELECT 1 FROM campaign.character_state WHERE x",
        'UPDATE campaign."character_state" SET a = 1',
        "the `campaign.\ncharacter_state` row",
        "select(character_state.c.character_id)",
    ):
        assert _hits(refused), refused
    for accepted in (
        "FROM campaign.campaign_character_state",
        "character_state_not_initialized",
        "commands.character_state",
    ):
        assert not _hits(accepted), accepted
