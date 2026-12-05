"""Campaign character-core resolution, staged (P15-C17-S01-T01, acceptance cases F1-F4).

Plan: docs/delivery/p15-c17-character-core-cutover-plan.md §3.2 and §6.1; ADR 0021 §3.4, §3.5 and §3.7, A-1.
`queries/campaign_character_core` reads the route campaign's own `campaign_character_state` row and nothing else.
No application path writes that table before S01-T02, so every row here is inserted by the test as administrator
(`make_campaign_character_state`, or a direct statement for the defensive cases), inside the rolled-back test
transaction.

- F1: the campaign's own row is returned; a NULL build is `none`, a world-shared build of the pinned version and the
  campaign's own `campaign` build are `usable`.
- F2: with no campaign row the answer is uninitialized (`None`, `none`), although the same timeline holds a legacy row
  with HP and a build, another campaign on that timeline holds a row, and a campaign on the parent timeline holds a
  row (with a legacy row there too). Adding the campaign's own row then returns exactly that row's values.
- F3: the defensive statuses: another campaign's `campaign` build is `out_of_scope`; a build whose version is no longer
  the campaign's pin (an administrator pin change, on the C14 two-version fixture) is `incompatible_ruleset_version`.
- F4: staged. Importing every `dnd_ai` module except this one does not load it (the dynamic half; the static scan of
  `src/dnd_ai` and `scripts/` is `tests/unit/test_campaign_state_staged_only.py`).
"""

import subprocess
import sys
import textwrap
import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, text

from dnd_ai.queries.campaign_character_core import (
    ActiveBuildResolution,
    CampaignCharacterCore,
    read_campaign_character_core,
    resolve_campaign_active_build,
)
from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.database.test_character_build_version_guard import TwoVersions
from tests.database.test_character_build_version_guard import w as two_versions  # noqa: F401
from tests.factories import (
    make_campaign,
    make_campaign_character_state,
    make_character,
    make_character_build,
    make_character_state,
    make_ruleset_version_for_world,
    make_timeline,
    make_user,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

_NONE = ActiveBuildResolution(status="none")


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class Setting:
    """`a` and `b` share the branch timeline `branch`; `parent_campaign` is on its parent `parent`. All pin `version`."""

    connection: Connection
    parent: uuid.UUID
    branch: uuid.UUID
    a: uuid.UUID
    b: uuid.UUID
    parent_campaign: uuid.UUID
    character: uuid.UUID
    shared_build: uuid.UUID
    other_shared_build: uuid.UUID
    a_build: uuid.UUID
    b_build: uuid.UUID


def _campaign_build(
    c: Connection, character: uuid.UUID, version: uuid.UUID, origin: uuid.UUID
) -> uuid.UUID:
    value = c.execute(
        text("""
            INSERT INTO character.character_builds
                (character_id, ruleset_version_id, build_scope_id, origin_campaign_id, created_by_user_id)
            VALUES (:c, :v, (SELECT build_scope_id FROM character.build_scopes WHERE code = 'campaign'), :o, :u)
            RETURNING character_build_id
        """),
        {"c": character, "v": version, "o": origin, "u": make_user(c)},
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


@pytest.fixture
def s(db_connection: Connection) -> Setting:
    c = db_connection
    world = make_world(c, f"ccc-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(c, world)
    parent = make_timeline(c, world, "Parent", is_primary=True)
    branch = make_timeline(
        c,
        world,
        "Branch",
        parent_timeline_id=parent,
        branch_world_time_id=make_world_time(c, world, 100),
    )

    def campaign(timeline: uuid.UUID, name: str) -> uuid.UUID:
        return make_campaign(
            c, timeline, name, ruleset_version_id=version, lifecycle_status_code="pending"
        )

    a, b, parent_campaign = campaign(branch, "A"), campaign(branch, "B"), campaign(parent, "P")
    character = make_character(c, world, name="Kestrel")
    return Setting(
        connection=c,
        parent=parent,
        branch=branch,
        a=a,
        b=b,
        parent_campaign=parent_campaign,
        character=character,
        shared_build=make_character_build(c, character, version, label="shared"),
        other_shared_build=make_character_build(c, character, version, label="other shared"),
        a_build=_campaign_build(c, character, version, a),
        b_build=_campaign_build(c, character, version, b),
    )


def _read(s: Setting, campaign: uuid.UUID) -> CampaignCharacterCore | None:
    return read_campaign_character_core(
        s.connection, campaign_id=campaign, character_id=s.character
    )


def _resolve(s: Setting, campaign: uuid.UUID) -> ActiveBuildResolution:
    return resolve_campaign_active_build(
        s.connection, campaign_id=campaign, character_id=s.character
    )


def _set_build(s: Setting, campaign: uuid.UUID, build: uuid.UUID | None) -> None:
    """An administrator statement: no command writes campaign rows before S01-T02."""
    s.connection.execute(
        text("""
            UPDATE campaign.campaign_character_state SET character_build_id = :b
            WHERE campaign_id = :c AND character_id = :k
        """),
        {"b": build, "c": campaign, "k": s.character},
    )


# --- F1 ---------------------------------------------------------------------------------------------


def test_f1_the_campaign_row_is_returned_and_resolves_null_shared_and_own_campaign_builds(
    s: Setting,
) -> None:
    make_campaign_character_state(
        s.connection, s.a, s.character, current_hit_points=7, maximum_hit_points=12
    )
    assert _read(s, s.a) == CampaignCharacterCore(
        campaign_id=s.a,
        timeline_id=s.branch,
        character_id=s.character,
        current_hit_points=7,
        maximum_hit_points=12,
        temporary_hit_points=0,
        exhaustion_level=0,
        death_save_successes=0,
        death_save_failures=0,
        initiative=None,
        transformed_into_id=None,
        character_build_id=None,
        last_event_id=None,
    )
    # A NULL build is "explicitly no active build".
    assert _resolve(s, s.a) == _NONE

    _set_build(s, s.a, s.shared_build)
    assert _resolve(s, s.a) == ActiveBuildResolution(
        status="usable", character_build_id=s.shared_build
    )

    _set_build(s, s.a, s.a_build)
    assert _resolve(s, s.a) == ActiveBuildResolution(status="usable", character_build_id=s.a_build)


# --- F2 ---------------------------------------------------------------------------------------------


def test_f2_without_a_campaign_row_nothing_else_is_consulted(s: Setting) -> None:
    c = s.connection
    # A legacy row on A's own timeline with HP and a build; another campaign's row on that timeline; a parent-timeline
    # campaign's row, and a legacy row on the parent too.
    make_character_state(
        c,
        s.branch,
        s.character,
        current_hit_points=3,
        maximum_hit_points=30,
        character_build_id=s.shared_build,
    )
    make_campaign_character_state(
        c,
        s.b,
        s.character,
        current_hit_points=5,
        maximum_hit_points=31,
        character_build_id=s.b_build,
    )
    make_campaign_character_state(
        c,
        s.parent_campaign,
        s.character,
        current_hit_points=9,
        maximum_hit_points=32,
        character_build_id=s.other_shared_build,
    )
    make_character_state(
        c,
        s.parent,
        s.character,
        current_hit_points=11,
        maximum_hit_points=33,
        character_build_id=s.other_shared_build,
    )

    assert _read(s, s.a) is None
    assert _resolve(s, s.a) == _NONE
    # The others still read their own rows, so the setup is what it claims.
    assert (_read(s, s.b) or pytest.fail("B")).maximum_hit_points == 31
    assert _resolve(s, s.b) == ActiveBuildResolution(status="usable", character_build_id=s.b_build)
    assert (_read(s, s.parent_campaign) or pytest.fail("P")).maximum_hit_points == 32

    # Once A is initialized, A reads exactly its own row: no value comes from the legacy or other rows.
    make_campaign_character_state(c, s.a, s.character, current_hit_points=1, maximum_hit_points=2)
    core = _read(s, s.a)
    assert core is not None
    assert (core.campaign_id, core.current_hit_points, core.maximum_hit_points) == (s.a, 1, 2)
    assert core.character_build_id is None
    assert _resolve(s, s.a) == _NONE


# --- F3 ---------------------------------------------------------------------------------------------


def test_f3_another_campaigns_campaign_build_is_out_of_scope(s: Setting) -> None:
    # Administrator-inserted: activation could never place B's campaign build in A's row.
    make_campaign_character_state(s.connection, s.a, s.character, character_build_id=s.b_build)
    assert _resolve(s, s.a) == ActiveBuildResolution(status="out_of_scope")
    # The same build is usable in its origin campaign.
    make_campaign_character_state(s.connection, s.b, s.character, character_build_id=s.b_build)
    assert _resolve(s, s.b) == ActiveBuildResolution(status="usable", character_build_id=s.b_build)


def test_f3_a_build_off_the_campaigns_pin_is_an_incompatible_ruleset_version(
    two_versions: TwoVersions,  # noqa: F811
) -> None:
    w = two_versions
    c = w.s.connection
    a, b, npc = uuid.UUID(w.a), uuid.UUID(w.b), uuid.UUID(w.npc)
    v1_build = make_character_build(c, npc, w.v1, label="v1")
    make_campaign_character_state(c, a, npc, character_build_id=v1_build)
    assert resolve_campaign_active_build(
        c, campaign_id=a, character_id=npc
    ) == ActiveBuildResolution(status="usable", character_build_id=v1_build)
    # A pin change, simulated by an administrator statement (no command changes a pin; C15 A7 does the same).
    c.execute(
        text("UPDATE campaign.campaigns SET ruleset_version_id = :v WHERE campaign_id = :a"),
        {"v": w.v2, "a": a},
    )
    assert resolve_campaign_active_build(
        c, campaign_id=a, character_id=npc
    ) == ActiveBuildResolution(status="incompatible_ruleset_version")
    # B, pinned to v2 on the same timeline, is untouched by A's row: it has none.
    assert resolve_campaign_active_build(c, campaign_id=b, character_id=npc) == _NONE


# --- F4 ---------------------------------------------------------------------------------------------


def test_f4_no_runtime_module_loads_the_staged_reader() -> None:
    """Import every `dnd_ai` module except the staged reader, in a fresh interpreter, and check that none pulled it in.
    Every module must import, so the check cannot pass by skipping one."""
    script = textwrap.dedent("""
        import importlib, pkgutil, sys
        import dnd_ai
        target = "dnd_ai.queries.campaign_character_core"
        names = [m.name for m in pkgutil.walk_packages(dnd_ai.__path__, "dnd_ai.") if m.name != target]
        for name in names:
            importlib.import_module(name)
        print(len(names), target in sys.modules)
    """)
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script], capture_output=True, text=True, check=True, timeout=300
    )
    count, loaded = result.stdout.split()
    assert int(count) > 300
    assert loaded == "False"
