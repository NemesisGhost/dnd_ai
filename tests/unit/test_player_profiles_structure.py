"""Unit and structural guards for the A5a player-profile slice (P03-A, no database).

The field vocabulary against migration 147, the GM branch of the read rule against
`has_effective_character_canon_edit`, the classification of the profile text, and the structure A5
promises: no `src/` writer of the profile tables (decision D18), no GM-private store, rules or sheet
module, no `character.view_player_profile` / `character.edit_player_profile` vocabulary outside the P03-B
control-assignment matrix (P15-C11-S01-T02: the codes are set elements of `CONTROL_ASSIGNMENT_CAPABILITIES` and
nowhere else), no preview adapter, and raw test writes confined to the one fixture helper.
"""

import ast
import importlib.util
import inspect
import itertools
import re
import uuid
from pathlib import Path

import pytest

from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.data_classification import COLUMN_CLASSES, DataClass
from dnd_ai.domain.player_profiles import (
    COPY_ELIGIBLE_PLAYER_PROFILE_FIELDS,
    PLAYER_PROFILE_FIELD_LABELS,
    PLAYER_PROFILE_FIELDS,
    PLAYER_PROFILE_TEXT_MAX_LENGTH,
    may_read_player_profile,
    may_read_player_profile_as_controller,
    may_read_player_profile_as_gm,
)
from dnd_ai.domain.public_profiles import (
    PUBLIC_PROFILE_TEXT_MAX_LENGTH,
    has_effective_character_canon_edit,
)

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "dnd_ai"
MIGRATION = ROOT / "database" / "migrations" / "versions" / "147_character_player_profiles.py"

PROFILE_TABLE = re.compile(r"character_player_profile(s|_versions)\b|player_profile_fields\b")
RAW_WRITE = re.compile(
    r"(INSERT\s+INTO|UPDATE|DELETE\s+FROM|TRUNCATE(\s+TABLE)?)\s+(ONLY\s+)?"
    r"campaign\.character_player_profile(s|_versions)\b",
    re.IGNORECASE,
)
# The only src modules that may name the profile tables: the metadata, the two registries, and the
# read-only query module.
TABLE_MODULES = {
    "commands/entity_lifecycle.py",
    "domain/data_classification.py",
    "persistence/tables/__init__.py",
    "persistence/tables/campaign.py",
    "queries/player_profiles.py",
    # A5b: the GM read of a public-profile draft or release reports a cited profile version as its
    # `row_version` number and the source field's code (design section 9.4). The audience readers in
    # the same module still read no profile table (see the audience-tier test below).
    "queries/character_public_profile.py",
    # A5c: the copy command reads the character's profile (the head `FOR SHARE`, then one immutable
    # version) to copy one field. It never writes either table (the no-writer test below).
    "commands/character_public_profile.py",
    # P15-C12-S01-T02: the controller edit command is the only writer, and its route names the head as the audit
    # row's table (never as a statement).
    "commands/player_profiles.py",
    "api/player_profiles.py",
}
PROFILE_MODULES = (
    "api/player_profiles.py",
    "commands/player_profiles.py",
    "domain/player_profiles.py",
    "queries/player_profiles.py",
)
WRITER_MODULE = "commands/player_profiles.py"
FORBIDDEN_NAMES = (
    "character_descriptions",
    "npc_portrayal_profiles",
    "entity_types",
    "entity_revisions",
    "capture_revision",
    "character_sheet",
    "character_calculations",
)
# Raw writes of the profile tables under tests/ are confined to the fixture writer and to the files
# that probe the schema's own refusals or clean up after the Gate.
RAW_WRITE_TEST_FILES = {
    "tests/player_profile_support.py",
    "tests/database/test_character_player_profiles_schema.py",
    "tests/database/test_character_player_profiles_migration.py",
}


def _load_migration() -> object:
    spec = importlib.util.spec_from_file_location("migration_147", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _without_docstrings(source: str) -> str:
    """The module's code and string literals with every docstring removed, so a guard sees what the
    module does and not what its documentation says it does not do."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and (
            node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        ):
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


def _modules() -> dict[str, str]:
    return {
        path.relative_to(SRC).as_posix(): path.read_text(encoding="utf-8")
        for path in SRC.rglob("*.py")
    }


# --- the vocabulary ---------------------------------------------------------------------------


def test_the_field_constants_match_migration_147_exactly() -> None:
    fields = _load_migration()._FIELDS  # type: ignore[attr-defined]
    assert tuple(code for code, *_ in fields) == PLAYER_PROFILE_FIELDS
    assert {code: label for code, label, *_ in fields} == PLAYER_PROFILE_FIELD_LABELS
    assert tuple(code for code, _l, _d, eligible in fields if eligible) == (
        COPY_ELIGIBLE_PLAYER_PROFILE_FIELDS
    )
    assert _load_migration()._TEXT_MAX == PLAYER_PROFILE_TEXT_MAX_LENGTH  # type: ignore[attr-defined]


def test_the_eleven_d13_fields_in_order_with_the_two_exclusions() -> None:
    assert PLAYER_PROFILE_FIELDS == (
        "portrayal_guidance",
        "personality",
        "ideals",
        "bonds",
        "flaws",
        "goals",
        "fears",
        "loyalties",
        "boundaries",
        "speech_patterns",
        "profile_notes",
    )
    assert set(PLAYER_PROFILE_FIELDS) - set(COPY_ELIGIBLE_PLAYER_PROFILE_FIELDS) == {
        "boundaries",
        "profile_notes",
    }
    assert PLAYER_PROFILE_FIELD_LABELS["profile_notes"] == "Notes for the GM and controllers"
    assert "player_notes" not in PLAYER_PROFILE_FIELDS
    assert PLAYER_PROFILE_TEXT_MAX_LENGTH == PUBLIC_PROFILE_TEXT_MAX_LENGTH == 4000


# --- the read rule ----------------------------------------------------------------------------


def _access(
    character: uuid.UUID,
    *,
    roles: frozenset[str],
    whole_deny: bool,
    edit_deny: bool,
    edit_allow_grant: bool,
    other_character_deny: bool,
) -> AccessContext:
    effects: dict[tuple[str, uuid.UUID], dict[str, str]] = {}
    if whole_deny:
        effects.setdefault(("entity_id", character), {})["campaign.view"] = "deny"
    if edit_deny:
        effects.setdefault(("entity_id", character), {})["canon.edit"] = "deny"
    if edit_allow_grant:
        effects.setdefault(("entity_id", character), {}).setdefault("canon.edit", "allow")
    if other_character_deny:
        effects[("entity_id", uuid.uuid4())] = {"canon.edit": "deny", "campaign.view": "deny"}
    return AccessContext(
        user_id=uuid.uuid4(),
        campaign_id=uuid.uuid4(),
        campaign_membership_id=uuid.uuid4(),
        timeline_id=uuid.uuid4(),
        role_capabilities=roles,
        character_capabilities={},
        grant_effects=effects,
    )


_ROLE_SETS = (
    frozenset(),
    frozenset({"campaign.view"}),
    frozenset({"campaign.view", "canon.edit"}),
    frozenset({"canon.edit"}),
    frozenset({"campaign.view", "character.reveal"}),
    frozenset({"campaign.view", "access.manage", "character.view_summary"}),
)


@pytest.mark.parametrize(
    ("roles", "whole_deny", "edit_deny", "edit_allow_grant", "other_character_deny"),
    list(itertools.product(_ROLE_SETS, (False, True), (False, True), (False, True), (False, True))),
)
def test_the_gm_branch_is_exactly_effective_character_scoped_canon_edit(
    roles: frozenset[str],
    whole_deny: bool,
    edit_deny: bool,
    edit_allow_grant: bool,
    other_character_deny: bool,
) -> None:
    character = uuid.uuid4()
    access = _access(
        character,
        roles=roles,
        whole_deny=whole_deny,
        edit_deny=edit_deny,
        edit_allow_grant=edit_allow_grant,
        other_character_deny=other_character_deny,
    )
    expected = has_effective_character_canon_edit(access, character)
    # Design 9.3: the edit rule (D8) implies the GM read rule, because in A5 both are effective
    # character-scoped `canon.edit`. The copy route still checks the edit rule itself, then this read
    # rule, so the edit gate stays independent. P15-C12 added the separate controller branch to the combined
    # `may_read_player_profile` (GM or controller); it neither broadens `may_read_player_profile_as_gm` nor
    # changes who may copy. This implication must remain (anyone who may edit may also GM-read).
    if expected:
        assert may_read_player_profile_as_gm(access, character), (
            "design 9.3: whoever may edit (effective character-scoped canon.edit) must pass the GM read"
        )
    assert may_read_player_profile_as_gm(access, character) is expected
    # The combined rule is the GM branch OR the controller branch. These cases hold no control assignment, so the
    # controller branch is False and the combined rule equals the GM branch.
    assert may_read_player_profile_as_controller(access, character) is False
    assert may_read_player_profile(access, character) is expected
    # Independently: the role canon.edit (with campaign.view, the base of any character-scoped
    # check) and neither deny. An allow grant, reveal authority or another capability add nothing.
    assert expected == (
        {"canon.edit", "campaign.view"} <= roles and not whole_deny and not edit_deny
    )


def test_reveal_authority_and_an_allow_grant_alone_confer_no_read() -> None:
    character = uuid.uuid4()
    revealer = _access(
        character,
        roles=frozenset({"campaign.view", "character.reveal"}),
        whole_deny=False,
        edit_deny=False,
        edit_allow_grant=True,
        other_character_deny=False,
    )
    assert may_read_player_profile(revealer, character) is False


def test_the_edit_rule_implies_the_read_rule() -> None:
    """Whoever may edit a public-profile draft (the D8 rule) also passes the GM read."""
    character = uuid.uuid4()
    for roles, whole, edit in itertools.product(_ROLE_SETS, (False, True), (False, True)):
        access = _access(
            character,
            roles=roles,
            whole_deny=whole,
            edit_deny=edit,
            edit_allow_grant=False,
            other_character_deny=False,
        )
        if has_effective_character_canon_edit(access, character):
            assert may_read_player_profile(access, character)


def test_each_read_branch_names_only_its_own_sources() -> None:
    """A3. The read rule is exactly the two branches OR-ed: the GM branch names only the canon.edit rule, and the
    controller branch names only the assignment map, the matrix and the whole-character deny. Neither names
    `has_capability`, `role_capabilities`, `grant_effects`, `character_capabilities`, a kind or a relationship type."""
    tree = ast.parse((SRC / "domain" / "player_profiles.py").read_text(encoding="utf-8"))
    functions = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}

    def identifiers(name: str) -> set[str]:
        found: set[str] = set()
        for statement in functions[name].body:
            for node in ast.walk(statement):
                if isinstance(node, ast.Name):
                    found.add(node.id)
                elif isinstance(node, ast.Attribute):
                    found.add(node.attr)
        return found

    assert identifiers("may_read_player_profile_as_gm") == {
        "access",
        "character_id",
        "has_effective_character_canon_edit",
    }
    assert identifiers("may_read_player_profile") == {
        "access",
        "character_id",
        "may_read_player_profile_as_gm",
        "may_read_player_profile_as_controller",
    }
    assert identifiers("may_read_player_profile_as_controller") == {
        "access",
        "character_id",
        "_controller_holds",
        "CONTROLLER_PROFILE_READ",
    }
    assert identifiers("may_edit_player_profile_as_controller") == {
        "access",
        "character_id",
        "_controller_holds",
        "CONTROLLER_PROFILE_EDIT",
    }
    assert identifiers("_controller_holds") == {
        "access",
        "character_id",
        "code",
        "assignment",
        "control_assignments",
        "get",
        "role",
        "CONTROL_ASSIGNMENT_CAPABILITIES",
        "whole_character_denied",
    }


# --- classification ---------------------------------------------------------------------------


def test_every_profile_text_column_is_character_visible_and_the_lookup_is_structural() -> None:
    for code in PLAYER_PROFILE_FIELDS:
        key = f"campaign.character_player_profile_versions.{code}"
        assert COLUMN_CLASSES[key] is DataClass.CHARACTER_VISIBLE, key
    for column in ("code", "description", "display_name"):
        assert COLUMN_CLASSES[f"campaign.player_profile_fields.{column}"] is DataClass.STRUCTURAL
    # PLAYER_PRIVATE stays reserved and unused (ADR 0016 is unchanged).
    assert not [k for k, v in COLUMN_CLASSES.items() if v is DataClass.PLAYER_PRIVATE]


# --- structure: no writer, no private store, no controller vocabulary --------------------------------


def test_only_the_read_query_the_metadata_and_the_registries_name_the_profile_tables() -> None:
    naming = {name for name, source in _modules().items() if PROFILE_TABLE.search(source)}
    assert naming == TABLE_MODULES, sorted(naming ^ TABLE_MODULES)


def test_only_the_controller_edit_command_writes_the_profile_tables() -> None:
    """B10. D18's "no production writer" ended with P15-C12-S01-T02: `commands/player_profiles.py` is the one module
    in `src` that inserts or updates the head and the versions. Nothing deletes or truncates them."""
    constant_write = re.compile(
        r"(INSERT\s+INTO|UPDATE)\s+\{_(HEAD|VERSIONS)\}",
        re.IGNORECASE,
    )
    writers = sorted(
        name
        for name, source in _modules().items()
        if RAW_WRITE.search(source) or constant_write.search(source)
    )
    assert writers == [WRITER_MODULE]
    removal = re.compile(
        r"(DELETE\s+FROM|TRUNCATE(\s+TABLE)?)\s+(ONLY\s+)?(campaign\.character_player_profile(s|_versions)\b|\{_(HEAD|VERSIONS)\})",
        re.IGNORECASE,
    )
    assert [n for n, s in _modules().items() if removal.search(s)] == []
    # No Core insert/update/delete/truncate against the table objects either.
    core_write = re.compile(
        r"(insert|update|delete)\(\s*(tables\.)?(character_player_profiles|"
        r"character_player_profile_versions|player_profile_fields)\b"
    )
    assert [n for n, s in _modules().items() if core_write.search(s)] == []


def test_the_profile_modules_reference_no_private_store_rules_sheet_or_revision_machinery() -> None:
    for relative in PROFILE_MODULES:
        source = _without_docstrings((SRC / relative).read_text(encoding="utf-8"))
        for name in FORBIDDEN_NAMES:
            assert name not in source, (relative, name)
        tree = ast.parse(source)
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.ImportFrom):
                names = [node.module or "", *(alias.name for alias in node.names)]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            if (
                relative == "api/player_profiles.py"
                and isinstance(node, ast.ImportFrom)
                and node.module == "dnd_ai.commands.player_profiles"
            ):
                continue  # the route's one command (T02); no other `commands` import is admitted
            for name in names:
                assert not any(
                    part in ("rules", "commands", "character_sheet")
                    for part in re.split(r"[./]", name)
                ), (relative, name)


def test_the_controller_profile_codes_appear_only_in_the_two_constants() -> None:
    """E37 (P15-C11-S01-T02, plan section 3.2 item 1a), narrowed by P15-C12-S01-T01. The quoted codes appear
    once each, as the two module-level constants of `domain/access.py` that the matrix set names; the constants
    are named only by `domain/access.py` and `domain/player_profiles.py`; the matrix is named only by
    `domain/access.py`, `domain/player_profiles.py` and `queries/effective_access.py`; and no file under
    `database/` holds a quoted code."""
    needle = re.compile(r"""["']character\.(view|edit)_player_profile["']""")
    access_path = SRC / "domain" / "access.py"
    tree = ast.parse(access_path.read_text(encoding="utf-8"))
    constants = {
        node.target.id: node
        for node in tree.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    names = ("CONTROLLER_PROFILE_READ", "CONTROLLER_PROFILE_EDIT")
    values = {}
    for name in names:
        value = constants[name].value
        assert isinstance(value, ast.Constant)
        values[name] = value.value
    assert values == {
        "CONTROLLER_PROFILE_READ": "character.view_player_profile",
        "CONTROLLER_PROFILE_EDIT": "character.edit_player_profile",
    }
    spans = [(constants[n].lineno, constants[n].end_lineno or constants[n].lineno) for n in names]

    # 1. every quoted occurrence in src (raw source: comments and docstrings count) is one of the two constants
    offenders: list[str] = []
    found = 0
    for path in sorted(SRC.rglob("*.py")):
        relative = path.relative_to(SRC).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if needle.search(line):
                if path == access_path and any(a <= number <= b for a, b in spans):
                    found += 1
                else:
                    offenders.append(f"{relative}:{number}")
    assert offenders == []
    assert found == 2

    # 2. who names what
    def naming(identifier: str) -> set[str]:
        return {
            path.relative_to(SRC).as_posix()
            for path in SRC.rglob("*.py")
            if identifier in path.read_text(encoding="utf-8")
        }

    allowed_constants = {"domain/access.py", "domain/player_profiles.py"}
    assert naming("CONTROLLER_PROFILE_READ") == allowed_constants
    assert naming("CONTROLLER_PROFILE_EDIT") == allowed_constants
    # `domain/controller_operations.py` (P15-C20-S01-T02) reads the map to judge a controller operation; the baseline
    # test predated it and failed from that commit on (recorded in the S02 slice record).
    assert naming("CONTROL_ASSIGNMENT_CAPABILITIES") == allowed_constants | {
        "queries/effective_access.py",
        "domain/controller_operations.py",
    }

    # 3. no seed and no migration holds a quoted code, except revision 152, which inserts the two vocabulary rows
    #    and the refusal trigger (P15-C12-S01-T02)
    holders = sorted(
        seed.name
        for seed in (ROOT / "database").rglob("*")
        if seed.is_file()
        and "__pycache__" not in seed.parts
        and needle.search(seed.read_text(encoding="utf-8", errors="ignore"))
    )
    assert holders == ["152_controller_player_profiles.py"]


def test_the_player_profile_routes_are_get_only_and_filtered_by_campaign_view() -> None:
    from dnd_ai.api.app import create_app
    from tests.unit.test_world_gate_registry import _iter_api_routes

    routes = [
        (route.path, sorted(route.methods or ()))
        for route in _iter_api_routes(create_app().routes)
        if "/player-profile" in route.path
    ]
    assert sorted(routes) == [
        ("/campaigns/{campaign_id}/characters/{character_id}/player-profile", ["GET"]),
        ("/campaigns/{campaign_id}/characters/{character_id}/player-profile", ["POST"]),
        (
            "/campaigns/{campaign_id}/characters/{character_id}/player-profile/versions/"
            "{profile_row_version}",
            ["GET"],
        ),
    ]
    api_source = _without_docstrings((SRC / "api" / "player_profiles.py").read_text("utf-8"))
    # Both the reads and the edit are filtered by `campaign.view` (the edit rule is the controller assignment, not a
    # role capability), and no route names `canon.edit`.
    assert "require_campaign_capability('campaign.view')" in api_source
    assert "canon.edit" not in api_source
    assert api_source.count("@router.post(") == 1
    for forbidden in ("router.put", "router.patch", "router.delete"):
        assert forbidden not in api_source


def test_no_preview_adapter_admits_a_profile_table_or_column() -> None:
    from dnd_ai.api.preview import PREVIEW_ADAPTERS

    for adapter in PREVIEW_ADAPTERS.values():
        assert adapter.table_name not in (
            "character_player_profiles",
            "character_player_profile_versions",
            "player_profile_fields",
        )
    preview_source = (SRC / "api" / "preview.py").read_text(encoding="utf-8")
    assert not PROFILE_TABLE.search(preview_source)


def test_released_profile_sql_and_the_audience_tier_do_not_read_the_profile() -> None:
    from dnd_ai.queries import character_public_profile as module

    assert not PROFILE_TABLE.search(module._RELEASED_PROFILE_SQL)
    # The module also holds the GM read (which names the profile tables since A5b); the audience
    # readers in it must not.
    for audience_reader in (module.read_released_profile, module.read_public_character):
        assert not PROFILE_TABLE.search(inspect.getsource(audience_reader)), audience_reader
        assert "player_profile" not in inspect.getsource(audience_reader), audience_reader
    for relative in (
        "queries/public_profile_restrictions.py",
        "queries/world_explorer.py",
        "api/character_public_profile.py",
    ):
        assert not PROFILE_TABLE.search((SRC / relative).read_text(encoding="utf-8")), relative


def test_raw_writes_of_the_profile_tables_under_tests_are_confined() -> None:
    tests_root = ROOT / "tests"
    this_file = Path(__file__).resolve()
    offenders = []
    for path in tests_root.rglob("*.py"):
        if path.resolve() == this_file:
            continue
        relative = path.relative_to(ROOT).as_posix()
        if relative in RAW_WRITE_TEST_FILES:
            continue
        source = path.read_text(encoding="utf-8")
        # A write through a constant such as f"INSERT INTO {HEAD}" is in the allowed files only.
        if RAW_WRITE.search(source):
            offenders.append(relative)
    assert offenders == []
    support = (ROOT / "tests" / "player_profile_support.py").read_text(encoding="utf-8")
    assert "INSERT INTO" in support


@pytest.mark.parametrize(
    ("segment", "expected"),
    [
        pytest.param("1", 1, id="one"),
        pytest.param("0001", 1, id="leading-zeros"),
        pytest.param("0" * 5000 + "7", 7, id="5000-leading-zeros"),
        pytest.param(str(9_223_372_036_854_775_807), 9_223_372_036_854_775_807, id="bigint-max"),
        pytest.param(
            "0" + str(9_223_372_036_854_775_807), 9_223_372_036_854_775_807, id="zero-bigint-max"
        ),
        pytest.param(str(9_223_372_036_854_775_808), None, id="bigint-max-plus-one"),
        pytest.param("9" * 20, None, id="20-nines"),
        pytest.param("1" * 4300, None, id="4300-digits"),
        pytest.param("1" * 4301, None, id="4301-digits"),
        pytest.param("1" * 100_000, None, id="100000-digits"),
        pytest.param("0", None, id="zero"),
        pytest.param("0" * 4301, None, id="4301-zeros"),
        pytest.param("", None, id="empty"),
        pytest.param("-1", None, id="negative"),
        pytest.param("1.5", None, id="decimal"),
        pytest.param("²", None, id="superscript-two"),
        pytest.param("١", None, id="arabic-indic-one"),
        pytest.param("abc", None, id="letters"),
    ],
)
def test_the_version_segment_parser_is_total_and_bounded_by_bigint_not_by_python(
    segment: str, expected: int | None
) -> None:
    from dnd_ai.api.player_profiles import _parse_row_version

    assert _parse_row_version(segment) == expected


# --- A5b: the per-origin source rule and restriction (decision D16) ---------------------------------


def test_each_origin_has_its_own_source_rule_and_authored_has_none() -> None:
    from dnd_ai.domain.player_profiles import (
        SOURCE_RULE_LEGACY,
        SOURCE_RULE_PLAYER_PROFILE,
        source_rule_for_origin,
    )
    from dnd_ai.domain.public_profiles import LEGACY_ORIGINS, RESTRICTED_ORIGINS

    assert LEGACY_ORIGINS | {"player_profile"} == RESTRICTED_ORIGINS
    assert {source_rule_for_origin(o) for o in LEGACY_ORIGINS} == {SOURCE_RULE_LEGACY}
    assert source_rule_for_origin("player_profile") == SOURCE_RULE_PLAYER_PROFILE
    assert source_rule_for_origin("authored") is None
    assert source_rule_for_origin("anything_else") is None


@pytest.mark.parametrize("origin", ["legacy_appearance", "legacy_background", "player_profile"])
@pytest.mark.parametrize(
    ("has_text", "watermark", "covering", "restricted"),
    [
        (True, 3, None, True),  # no release at all
        (True, 3, 2, True),  # the newest release predates the content
        (True, 3, 3, False),  # a release at the watermark covers it
        (True, 3, 7, False),
        (True, None, 7, True),  # copied text with no watermark cannot be proven covered
        (False, 3, None, False),  # no text: nothing to restrict (a cleared field)
    ],
)
def test_a_copied_field_is_restricted_until_a_release_covers_its_watermark(
    origin: str, has_text: bool, watermark: int | None, covering: int | None, restricted: bool
) -> None:
    from dnd_ai.domain.public_profiles import RESTRICTED_ORIGINS, field_is_restricted

    assert (
        field_is_restricted(
            has_text=has_text,
            is_legacy=origin in RESTRICTED_ORIGINS,
            watermark=watermark,
            covering_draft_version=covering,
        )
        is restricted
    )


def test_an_authored_field_is_never_restricted() -> None:
    from dnd_ai.domain.public_profiles import RESTRICTED_ORIGINS, field_is_restricted

    assert "authored" not in RESTRICTED_ORIGINS
    assert not field_is_restricted(
        has_text=True,
        is_legacy="authored" in RESTRICTED_ORIGINS,
        watermark=None,
        covering_draft_version=None,
    )


def test_the_player_profile_provenance_never_reuses_the_legacy_source_version_column() -> None:
    """A5b writes the pair `origin_player_profile_version_id` / `_field_id` and nothing in the
    commands or queries assigns the legacy `origin_entity_row_version` for a player-profile field."""
    commands = (SRC / "commands" / "character_public_profile.py").read_text(encoding="utf-8")
    assert "_PLAYER_PROFILE_COLUMNS" in commands
    migration = (
        ROOT / "database" / "migrations" / "versions" / "148_player_profile_provenance.py"
    ).read_text(encoding="utf-8")
    assert "origin_player_profile_version_id" in migration
    assert 'revision = "148_player_profile_provenance"' in migration
    assert 'down_revision = "147_character_player_profiles"' in migration


# --- A5c: the copy route's pre-check and the command's lock order --------------------------------------


def test_the_copy_command_locks_in_the_designed_order_and_never_writes_the_profile() -> None:
    """World/role/campaign scope, then the character entity `FOR SHARE`, then the profile head `FOR
    SHARE`, then the immutable version read (no lock), then the public draft `FOR UPDATE` or the
    unique-index insert (design 10.1). The profile tables appear only in SELECTs."""
    source = (SRC / "commands/character_public_profile.py").read_text(encoding="utf-8")
    start = source.index("def copy_player_profile_field_to_public_profile_draft(")
    end = source.index("def save_character_public_profile_draft(")
    body = source[start:end]
    order = [
        body.index("lock_authoring_scope("),
        body.index("resolve_access_context("),
        body.index('lock_clause="FOR SHARE"'),
        body.index("FROM campaign.character_player_profiles"),
        body.index("FROM campaign.character_player_profile_versions"),
        body.index("INSERT INTO campaign.character_public_profiles"),
        body.rindex("FOR UPDATE"),
    ]
    assert order == sorted(order), order
    head = body[body.index("FROM campaign.character_player_profiles") :]
    assert "FOR SHARE" in head[: head.index("one_or_none()")]
    # The profile head is only ever locked FOR SHARE (a profile edit takes it FOR UPDATE).
    assert body.count("FOR SHARE") >= 2 and "FROM campaign.character_player_profiles" in body
    assert not re.search(r"character_player_profiles[^\"]*FOR UPDATE", body)
    assert not RAW_WRITE.search(body)
    # World capability is not required (the player-profile read rule is the role's canon.edit only).
    assert "world_capability=None" in body


def test_the_controller_edit_scope_locks_in_the_designed_order_and_uses_no_operation_allow_list() -> (
    None
):
    """B10 (plan 2.5). The prefix of `lock_authoring_scope` first, then the character entity `FOR SHARE`, then the
    caller's live assignment rows `FOR SHARE`, then a fresh `resolve_access_context` and the edit rule; only then the
    head `FOR UPDATE`, the insert race or the head update, and the version. The edit rule is not a controller
    operation: nothing here names `CONTROLLER_OPERATIONS`, `has_capability` or `canon.edit`."""
    source = (SRC / "commands/player_profiles.py").read_text(encoding="utf-8")
    scope = source[
        source.index("def lock_controller_profile_scope(") : source.index(
            "def edit_character_player_profile("
        )
    ]
    scope_order = [
        scope.index("lock_campaign_actor_prefix("),
        scope.index('lock_clause="FOR SHARE"'),
        scope.index("FROM security.membership_character_relationships"),
        scope.index("FOR SHARE", scope.index("FROM security.membership_character_relationships")),
        scope.index("resolve_access_context("),
        scope.index("require_may_edit_player_profile("),
    ]
    assert scope_order == sorted(scope_order), scope_order
    command = source[
        source.index("def edit_character_player_profile(") : source.index("def _insert_version(")
    ]
    command_order = [
        command.index("lock_controller_profile_scope("),
        command.index("FOR UPDATE"),
        command.index("INSERT INTO {_HEAD}"),
        command.index("_insert_version("),
        command.index("UPDATE {_HEAD}"),
        command.rindex("_insert_version("),
    ]
    assert command_order == sorted(command_order), command_order
    for forbidden in (
        "CONTROLLER_OPERATIONS",
        "has_capability",
        "canon.edit",
        "lock_authoring_scope",
    ):
        assert forbidden not in _without_docstrings(source), forbidden
