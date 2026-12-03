"""A8: nothing in the application consults the authoring-responsibility tables before the P15-C13-S02 cutover.

Plans: docs/delivery/p15-c13-s01-authoring-responsibility-plan.md §4.5 (A8, RC-3) and
docs/delivery/p15-c13-s02-fresh-authoring-plan.md §1.2 and §4.1 (the manifest and the exception objects are gone). A module
under `src/dnd_ai` may name one of the three remaining tables only if it is:

- the persistence metadata (`persistence/tables/characters.py` and its package re-export);
- the vocabulary module `domain/authoring_responsibility.py`;
- a registry or the one reviewed reader: `domain/data_classification.py` (its column classes) and
  `commands/entity_lifecycle.py` (its reference classification, plus `delete_draft_entity`'s single origin-snapshot
  read for the audit row, OD-C13-6). Nothing else reads or writes a row, and nothing decides access with them.

Also pins that the vocabulary module decides nothing and that its codes are exactly the migration's seeds.
"""

import ast
import importlib.util
import re
from pathlib import Path

import pytest

from dnd_ai.commands import entity_lifecycle
from dnd_ai.domain import authoring_responsibility

pytestmark = pytest.mark.unit

_ROOT = Path(__file__).resolve().parents[2]
_SRC = _ROOT / "src" / "dnd_ai"
_MIGRATION = (
    _ROOT / "database" / "migrations" / "versions" / "153_character_authoring_responsibility.py"
)

NEW_TABLES = (
    "authoring_operations",
    "character_authoring_delegations",
    "character_authoring_origins",
)
_NAMES = re.compile(r"\b(" + "|".join(NEW_TABLES) + r")\b")

ALLOWED = {
    "persistence/tables/characters.py",
    "persistence/tables/__init__.py",
    "domain/authoring_responsibility.py",
}
# Registries (and the one reviewed reader): exactly this many mentions each.
REGISTRY_MENTIONS = {
    "domain/data_classification.py": 2,  # two COLUMN_CLASSES keys (the lookup, the delegation reason)
    # two ENTITY_REFERENCE_CLASSIFICATION keys, and the origin snapshot `delete_draft_entity` reads
    "commands/entity_lifecycle.py": 3,
}
_RESPONSIBILITY_REFERENCES = {
    ("character", "character_authoring_delegations", "character_id"),
    ("character", "character_authoring_origins", "character_id"),
}


def _mentions() -> dict[str, int]:
    found: dict[str, int] = {}
    for path in sorted(_SRC.rglob("*.py")):
        hits = len(_NAMES.findall(path.read_text(encoding="utf-8")))
        if hits:
            found[path.relative_to(_SRC).as_posix()] = hits
    return found


def test_a8_no_application_module_names_a_new_table() -> None:
    mentions = _mentions()
    unexpected = sorted(set(mentions) - ALLOWED - set(REGISTRY_MENTIONS))
    assert not unexpected, (
        "only the persistence metadata, the vocabulary module and the two registries may name the "
        f"authoring-responsibility tables before the P15-C13-S02 cutover; also named in: {unexpected}"
    )
    for module, expected in REGISTRY_MENTIONS.items():
        assert mentions.get(module, 0) == expected, (module, mentions.get(module, 0))


def test_a8_delegations_block_and_origins_cascade_in_the_lifecycle_registry() -> None:
    classification = entity_lifecycle.ENTITY_REFERENCE_CLASSIFICATION
    named = {key for key in classification if key[1] in NEW_TABLES}
    assert named == _RESPONSIBILITY_REFERENCES
    assert classification[("character", "character_authoring_delegations", "character_id")] == (
        entity_lifecycle.BLOCKING
    )
    assert classification[("character", "character_authoring_origins", "character_id")] == (
        entity_lifecycle.OWNED_CASCADE
    )


def test_the_responsibility_module_is_pure_vocabulary_that_nothing_imports() -> None:
    """The module stays a constants module (only `typing`), and no module in `src` imports it: the
    cutover (P15-C13-S02-T03) adds the decided mapping and the first importers."""
    tree = ast.parse(Path(authoring_responsibility.__file__).read_text(encoding="utf-8"))
    modules = {
        node.module or ""
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.level == 0
    } | {a.name for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names}
    assert modules <= {"typing"}, modules
    assert not [
        node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.level > 0
    ]
    assert not [
        node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef))
    ]
    importers = sorted(
        path.relative_to(_SRC).as_posix()
        for path in _SRC.rglob("*.py")
        if "authoring_responsibility" in path.read_text(encoding="utf-8")
        and path.name != "authoring_responsibility.py"
    )
    assert importers == []


def test_the_vocabulary_is_exactly_the_migrations_seeds() -> None:
    spec = importlib.util.spec_from_file_location("authoring_responsibility_migration", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert tuple(code for code, *_ in module._OPERATIONS) == (
        authoring_responsibility.AUTHORING_OPERATIONS
    )
    assert not [name for name in vars(authoring_responsibility) if "DISPOSITION" in name.upper()]


_REMOVED = (
    "authoring_manifest",  # the loader module and the CLI script (`character_authoring_manifest`)
    "character_authoring_legacy_exceptions",
    "authoring_exception_dispositions",
)
# The files that must still name the dropped objects: revision 153 created them, revision 154 drops them,
# its migration test and the schema test assert their absence, and this test names them.
_MAY_NAME_REMOVED = {
    "database/migrations/versions/153_character_authoring_responsibility.py",
    "database/migrations/versions/154_fresh_character_authoring.py",
    "tests/database/test_entity_reference_classification.py",
    "tests/database/test_fresh_character_authoring_migration.py",
    "tests/database/test_character_authoring_responsibility_schema.py",
    "tests/database/test_character_authoring_responsibility_migration.py",
    "tests/unit/test_authoring_responsibility_not_consulted.py",
}


def test_c6_no_module_names_the_removed_manifest_cli_or_exception_tables() -> None:
    """The manifest loader, its CLI and the exception tables went with ADR 0021 amendment A-1 (revision 154)."""
    assert not (_SRC / "queries" / "authoring_manifest.py").exists()
    assert not (_ROOT / "scripts" / "character_authoring_manifest.py").exists()
    offenders = []
    for base in ("src", "scripts", "tests", "database"):
        for path in sorted((_ROOT / base).rglob("*.py")):
            relative = path.relative_to(_ROOT).as_posix()
            if relative in _MAY_NAME_REMOVED:
                continue
            text = path.read_text(encoding="utf-8")
            if any(name in text for name in _REMOVED):
                offenders.append(relative)
    assert offenders == []
