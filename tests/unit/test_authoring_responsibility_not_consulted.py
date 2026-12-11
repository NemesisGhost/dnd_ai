"""A8: only the listed readers and writers name the authoring-responsibility tables (P15-C13-S02-T03 cutover).

Plans: docs/delivery/p15-c13-s01-authoring-responsibility-plan.md §4.5 (A8, RC-3) and
docs/delivery/p15-c13-s02-fresh-authoring-plan.md §1.2 ("A8 becomes: only the listed readers and writers name the
tables"), §4.1 and §4.3. Before T03 this test pinned that nothing consulted the tables; the cutover is the first
authorization reader, so it now pins exactly who reads and writes them. A module under `src/dnd_ai` may name one of the
three remaining tables only if it is:

- the persistence metadata (`persistence/tables/characters.py` and its package re-export);
- the vocabulary module `domain/authoring_responsibility.py`;
- a registry or the one reviewed reader: `domain/data_classification.py` (its column classes) and
  `commands/entity_lifecycle.py` (its reference classification, plus `delete_draft_entity`'s single origin-snapshot
  read for the audit row, OD-C13-6);
- the delegation routes, writer and reader (`api/authoring_delegations.py`, `commands/authoring_delegation_plans.py`,
  `queries/authoring_delegations.py`), which name only the delegations and the operations lookup, never origins;
- the T03 authority readers and the origin writer (`CUTOVER_MODULES` below).

Nothing else reads or writes a row. Creator, kind, first campaign, `player_user_id` and audit are never read to infer a
delegation or an origin.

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
# P15-C13-S02-T02 (plan §1.2: "only the listed readers and writers name the tables"): the delegation grant/revoke
# commands and the list query. They never touch origins (the T03 cutover writes those).
DELEGATION_MODULES = {
    "api/authoring_delegations.py",  # names the delegations table only in its docstring and audit
    "commands/authoring_delegation_plans.py",  # the pre-write grant/revoke declarations (T03)
    "queries/authoring_delegations.py",
}
# P15-C13-S02-T03: the cutover's readers and the one origin writer.
CUTOVER_MODULES = {
    "commands/npcs.py": "writes the origin of a new player character (ADR 0021 §4.4)",
    "queries/character_authoring.py": "reads a character's origin and live delegations (the rule's facts)",
    "queries/entity_lifecycle.py": "per-character read visibility (origin, live delegation)",
    "queries/character_private_read.py": "the one-statement private read reads the origin (correction F-3)",
    "queries/pc_visibility.py": "the in-statement visibility gate reads origins and live delegations (correction C-3)",
    "domain/access.py": "the R01 final-check snapshot reads the live delegations and the operations lookup",
    "domain/authorization.py": "names the snapshot's `authoring_operations` source in a docstring",
    "commands/character_authoring.py": "names the snapshot's `authoring_operations` source",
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
    unexpected = sorted(
        set(mentions) - ALLOWED - DELEGATION_MODULES - set(CUTOVER_MODULES) - set(REGISTRY_MENTIONS)
    )
    assert not unexpected, (
        "only the listed readers and writers may name the authoring-responsibility tables; "
        f"also named in: {unexpected}"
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


def test_the_responsibility_module_is_a_pure_rule() -> None:
    """The decided rule stays pure (P15-C13-S02-T03): standard-library imports and sibling pure domain modules only, no
    database or framework. Who imports it is pinned so a new authorization reader is a reviewed change."""
    tree = ast.parse(Path(authoring_responsibility.__file__).read_text(encoding="utf-8"))
    modules = {
        node.module or ""
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.level == 0
    } | {a.name for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names}
    assert modules <= {"collections.abc", "enum", "types", "typing", "uuid"}, modules
    relative = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.level > 0
    }
    assert relative <= {"content_authoring", "entity_lifecycle", "world_authority"}, relative
    importers = sorted(
        path.relative_to(_SRC).as_posix()
        for path in _SRC.rglob("*.py")
        if "authoring_responsibility" in path.read_text(encoding="utf-8")
        and path.name != "authoring_responsibility.py"
    )
    assert (
        importers
        == [
            "api/access.py",
            "api/character_builds.py",  # the two build actions, before the idempotency lookup (P15-C14-S01-T02)
            "commands/character_authoring.py",
            "commands/character_builds.py",  # the two build actions, under the entity lock (P15-C14-S01-T02)
            "domain/access.py",  # names it in the snapshot component's comment only
            "domain/authoring_delegations.py",
            "domain/record_authoring.py",  # names it in a comment only
            "queries/character_authoring.py",
            "queries/character_private_read.py",  # the private-read decision (correction F-3)
            "queries/entity_lifecycle.py",
            "queries/knowledge_browse.py",  # NEVER_PUBLISHED_STATUSES only: the unpublished filter's status set (P15-C21-S01-T01)
            "queries/pc_visibility.py",  # the in-statement visibility gate (correction C-3)
        ]
    )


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


def test_the_delegation_modules_never_name_origins() -> None:
    """The delegation routes and their writer and reader name no origin table: origins are written only at creation
    (`commands/npcs.py`) and read only by the rule's facts and the read visibility."""
    for module in DELEGATION_MODULES:
        text = (_SRC / module).read_text(encoding="utf-8")
        assert "character_authoring_origins" not in text, module
    writers = sorted(
        path.relative_to(_SRC).as_posix()
        for path in _SRC.rglob("*.py")
        if "INSERT INTO character.character_authoring_origins" in path.read_text(encoding="utf-8")
    )
    assert writers == ["commands/npcs.py"]
