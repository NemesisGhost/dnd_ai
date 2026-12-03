"""A8: nothing in the application consults the authoring-responsibility tables before the P15-C13-S02 cutover.

Plan: docs/delivery/p15-c13-s01-authoring-responsibility-plan.md §4.5 (A8) and RC-3. A module under `src/dnd_ai`
may name one of the five revision-153 tables only if it is:

- the persistence metadata (`persistence/tables/characters.py` and its package re-export);
- the vocabulary module `domain/authoring_responsibility.py`;
- a registry that reads no rows (deviation D-1/D-2 of plan §10.1): `domain/data_classification.py` (its column
  classes) and `commands/entity_lifecycle.py` (its reference classification, owned-cascade entries only, so
  `delete_draft` never queries them).

T02 extends the allow-list with `queries/authoring_manifest.py` only. Also pins that the vocabulary module decides
nothing and that its codes are exactly the migration's seeds.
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
    "authoring_exception_dispositions",
    "character_authoring_delegations",
    "character_authoring_legacy_exceptions",
    "character_authoring_origins",
)
_NAMES = re.compile(r"\b(" + "|".join(NEW_TABLES) + r")\b")

ALLOWED = {
    "persistence/tables/characters.py",
    "persistence/tables/__init__.py",
    "domain/authoring_responsibility.py",
}
# Registries that hold a table name as data and read no rows: exactly this many mentions each.
REGISTRY_MENTIONS = {
    "domain/data_classification.py": 4,  # four COLUMN_CLASSES keys (two lookups, reason, basis)
    "commands/entity_lifecycle.py": 3,  # three ENTITY_REFERENCE_CLASSIFICATION keys
}
_RESPONSIBILITY_REFERENCES = {
    ("character", "character_authoring_delegations", "character_id"),
    ("character", "character_authoring_legacy_exceptions", "character_id"),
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
        f"revision-153 tables before the P15-C13-S02 cutover; also named in: {unexpected}"
    )
    for module, expected in REGISTRY_MENTIONS.items():
        assert mentions.get(module, 0) == expected, (module, mentions.get(module, 0))


def test_a8_the_entity_lifecycle_registry_never_makes_delete_draft_read_a_new_table() -> None:
    classification = entity_lifecycle.ENTITY_REFERENCE_CLASSIFICATION
    named = {key for key in classification if key[1] in NEW_TABLES}
    assert named == _RESPONSIBILITY_REFERENCES
    assert all(classification[key] == entity_lifecycle.OWNED_CASCADE for key in named)
    assert not named & set(entity_lifecycle._BLOCKING_REFERENCES)


def test_the_vocabulary_module_decides_nothing() -> None:
    tree = ast.parse(Path(authoring_responsibility.__file__).read_text(encoding="utf-8"))
    definitions = [
        node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
    ]
    assert definitions == []
    imports = [node for node in ast.walk(tree) if isinstance(node, ast.Import | ast.ImportFrom)]
    assert [(i.module, [a.name for a in i.names]) for i in imports] == [("typing", ["Final"])]


def test_the_vocabulary_is_exactly_the_migrations_seeds() -> None:
    spec = importlib.util.spec_from_file_location("authoring_responsibility_migration", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert tuple(code for code, *_ in module._OPERATIONS) == (
        authoring_responsibility.AUTHORING_OPERATIONS
    )
    assert tuple(code for code, *_ in module._DISPOSITIONS) == (
        authoring_responsibility.AUTHORING_EXCEPTION_DISPOSITIONS
    )
    assert module._BASIS == authoring_responsibility.LEGACY_EXCEPTION_BASIS
