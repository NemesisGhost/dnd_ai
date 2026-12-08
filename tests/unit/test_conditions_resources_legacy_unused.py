"""Legacy-unused guard: no runtime path names the legacy timeline-keyed condition or resource tables (P15-C18).

C18 plan §3.1, §3.9, §6.1 (K8) and §6.2 (R8); ADR 0021 §3.5, A-1. Since the conditions switch (S01-T01) and the resources
switch (S01-T02), a character's conditions and resources are read and written only in `campaign.campaign_character_conditions`
and `campaign.campaign_character_resources`, keyed by the route campaign. The legacy `campaign.character_conditions` and
`campaign.character_resources` rows stay in place, unread; revision 162 (S02-T01) will refuse new writes to them at the
database. This guard keeps the
application from reaching them in the meantime: it scans `src/dnd_ai` and `scripts/` for the schema-qualified name (also
when a docstring wraps it across lines) and for the SQLAlchemy table object's columns, and allows them only in the
metadata package, the data classification and the entity-lifecycle classification. Migrations are outside the scanned roots.
"""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCANNED = (_ROOT / "src" / "dnd_ai", _ROOT / "scripts")
_SUFFIXES = {".py", ".sql", ".sh", ".ps1", ".toml", ".json", ".yaml", ".yml", ".md", ".txt"}
_LEGACY = re.compile(
    r"\bcampaign\s*\.\s*\"?character_(?:conditions|resources)\b|\bcharacter_(?:conditions|resources)\.c\b"
)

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


def test_no_runtime_path_names_a_legacy_condition_or_resource_table() -> None:
    offending = {
        str(path.relative_to(_ROOT)): hits
        for path, hits in _references().items()
        if not _allowed(path)
    }
    assert not offending, (
        "a runtime path names a legacy timeline-keyed condition or resource table after the G2 switch "
        f"(P15-C18 plan §3.9): {offending}"
    )


def test_the_scan_sees_the_legacy_table_where_it_is_allowed() -> None:
    """Not vacuous: the metadata package and the classifications still name the legacy table, and the pattern finds it."""
    references = _references()
    assert any(_ALLOWED_DIR in path.parents for path in references)
    assert _ROOT / "src" / "dnd_ai" / "domain" / "data_classification.py" in references


def test_the_pattern_matches_every_spelling_it_must_refuse() -> None:
    for refused in (
        "SELECT 1 FROM campaign.character_conditions WHERE x",
        'DELETE FROM campaign."character_conditions" WHERE x',
        "the `campaign.\ncharacter_conditions` row",
        "select(character_conditions.c.condition_id)",
        "SELECT 1 FROM campaign.character_resources WHERE x",
        'UPDATE campaign."character_resources" SET a = 1',
        "the `campaign.\ncharacter_resources` row",
        "select(character_resources.c.current_amount)",
    ):
        assert _hits(refused), refused
    for accepted in (
        "FROM campaign.campaign_character_conditions",
        "tr_character_conditions_enforce_ruleset_allowed",
        "FROM campaign.campaign_character_resources",
        "ck_character_resources_current_within_max",
    ):
        assert not _hits(accepted), accepted
