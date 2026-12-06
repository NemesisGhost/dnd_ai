"""Campaign-keyed character state, schema rules (P15-C15-S01-T01, acceptance cases A2-A7).

Plan: docs/delivery/p15-c15-campaign-state-staging-plan.md §3.1, §3.2 and §6.1. Revision 157 stages
`campaign.campaign_character_state`, `campaign_character_conditions` and `campaign_character_resources` empty; no
application path writes them yet, so every row here is inserted by the test as administrator, inside the rolled-back
test transaction. Each refused statement runs in its own savepoint.

- A2: two campaigns on one timeline each hold their own row of every table for one character, which the legacy
  (timeline, character) key cannot represent; a duplicate within one campaign is refused.
- A3: K1 (the row's timeline is its campaign's), K2 (campaign, timeline and subject keys are immutable) and
  ON DELETE RESTRICT.
- A4: W1 (character and transformation target on the campaign's world) and B1 (the build is the character's).
- A5: V1, using the C14 two-version fixture: a condition or resource must come from the campaign's pinned version.
- A6: E1: last_event_id names an event of this campaign; another campaign's event on the same timeline, and a
  campaign-less event, are refused.
- A7: V2: a world cannot drop a ruleset family that campaign condition or resource rows still use after an
  administrative pin change.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError

from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.database.test_character_build_version_guard import TwoVersions
from tests.database.test_character_build_version_guard import w as two_versions  # noqa: F401
from tests.factories import (
    legacy_character_state_fixture_write,
    make_campaign,
    make_character,
    make_character_build,
    make_condition,
    make_event,
    make_resource_definition,
    make_ruleset_version_for_world,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

_STATE = "campaign.campaign_character_state"
_CONDITIONS = "campaign.campaign_character_conditions"
_RESOURCES = "campaign.campaign_character_resources"
_ORIGIN = "(SELECT mechanical_state_origin_id FROM campaign.mechanical_state_origins WHERE code = 'initialized')"


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class Setting:
    world: uuid.UUID
    timeline: uuid.UUID
    other_timeline: uuid.UUID
    a: uuid.UUID
    b: uuid.UUID
    version: uuid.UUID
    character: uuid.UUID
    other_character: uuid.UUID
    foreign_character: uuid.UUID
    build: uuid.UUID
    other_build: uuid.UUID
    condition: uuid.UUID
    resource: uuid.UUID


@pytest.fixture
def s(db_connection: Connection) -> Setting:
    world = make_world(db_connection, f"cs-{uuid.uuid4().hex[:8]}")
    foreign_world = make_world(db_connection, f"cs-o-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(db_connection, world)
    timeline = make_timeline(db_connection, world, is_primary=True)
    other_timeline = make_timeline(db_connection, world, "Second")
    a = make_campaign(
        db_connection, timeline, "A", ruleset_version_id=version, lifecycle_status_code="pending"
    )
    b = make_campaign(
        db_connection, timeline, "B", ruleset_version_id=version, lifecycle_status_code="pending"
    )
    character = make_character(db_connection, world, name="Kestrel")
    other_character = make_character(db_connection, world, name="Wolf Form")
    return Setting(
        world=world,
        timeline=timeline,
        other_timeline=other_timeline,
        a=a,
        b=b,
        version=version,
        character=character,
        other_character=other_character,
        foreign_character=make_character(db_connection, foreign_world, name="Stranger"),
        build=make_character_build(db_connection, character, version),
        other_build=make_character_build(db_connection, other_character, version),
        condition=make_condition(db_connection, version, "poisoned"),
        resource=make_resource_definition(db_connection, version, "ki_points"),
    )


def _state(c: Connection, campaign: Any, timeline: Any, character: Any, **values: Any) -> None:
    columns = {"current_hit_points": 10, "maximum_hit_points": 12, **values}
    names = ", ".join(columns)
    binds = ", ".join(f":{k}" for k in columns)
    c.execute(
        text(
            f"INSERT INTO {_STATE} (campaign_id, timeline_id, character_id, origin_id, {names}) "
            f"VALUES (:campaign, :timeline, :character, {_ORIGIN}, {binds})"
        ),
        {"campaign": campaign, "timeline": timeline, "character": character, **columns},
    )


def _condition(
    c: Connection, campaign: Any, timeline: Any, character: Any, condition: Any, **values: Any
) -> None:
    columns = {"source_description": None, "last_event_id": None, **values}
    c.execute(
        text(
            f"INSERT INTO {_CONDITIONS} (campaign_id, timeline_id, character_id, condition_id, "
            "source_description, last_event_id) "
            "VALUES (:campaign, :timeline, :character, :condition, :source_description, :last_event_id)"
        ),
        {
            "campaign": campaign,
            "timeline": timeline,
            "character": character,
            "condition": condition,
            **columns,
        },
    )


def _resource(
    c: Connection, campaign: Any, timeline: Any, character: Any, resource: Any, **values: Any
) -> None:
    columns = {"current_amount": 1, "maximum_amount": 3, "last_event_id": None, **values}
    c.execute(
        text(
            f"INSERT INTO {_RESOURCES} (campaign_id, timeline_id, character_id, resource_definition_id, "
            "current_amount, maximum_amount, last_event_id) "
            "VALUES (:campaign, :timeline, :character, :resource, :current_amount, :maximum_amount, "
            ":last_event_id)"
        ),
        {
            "campaign": campaign,
            "timeline": timeline,
            "character": character,
            "resource": resource,
            **columns,
        },
    )


def _refused(c: Connection, fragment: str, action: Any) -> None:
    """`action(c)` fails inside a savepoint with an error containing `fragment`; the outer transaction survives."""
    savepoint = c.begin_nested()
    with pytest.raises(DBAPIError) as exc:
        action(c)
    savepoint.rollback()
    assert fragment in str(exc.value), exc.value


def _accepted(c: Connection, action: Any) -> None:
    savepoint = c.begin_nested()
    action(c)
    savepoint.commit()


def _writers(s: Setting) -> dict[str, Any]:
    """One insert per table for (campaign, timeline, character), keyed by table."""
    return {
        _STATE: lambda c, campaign, timeline, character, **kw: _state(
            c, campaign, timeline, character, **kw
        ),
        _CONDITIONS: lambda c, campaign, timeline, character, **kw: _condition(
            c, campaign, timeline, character, s.condition, **kw
        ),
        _RESOURCES: lambda c, campaign, timeline, character, **kw: _resource(
            c, campaign, timeline, character, s.resource, **kw
        ),
    }


def test_a2_two_campaigns_on_one_timeline_hold_their_own_state(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    for campaign, hp, note, amount in ((s.a, 4, "Bitten in A", 1), (s.b, 11, "Bitten in B", 2)):
        _state(c, campaign, s.timeline, s.character, current_hit_points=hp)
        _condition(c, campaign, s.timeline, s.character, s.condition, source_description=note)
        _resource(c, campaign, s.timeline, s.character, s.resource, current_amount=amount)

    rows = c.execute(
        text(f"""
            SELECT st.campaign_id, st.current_hit_points, co.source_description, re.current_amount
            FROM {_STATE} st
            JOIN {_CONDITIONS} co USING (campaign_id, character_id)
            JOIN {_RESOURCES} re USING (campaign_id, character_id)
            WHERE st.character_id = :k ORDER BY st.current_hit_points
        """),
        {"k": s.character},
    ).all()
    assert [tuple(r) for r in rows] == [(s.a, 4, "Bitten in A", 1), (s.b, 11, "Bitten in B", 2)]

    # The legacy key (timeline, character) holds one row for both campaigns (X3). Since revision 161 (P15-C17) the
    # legacy table refuses every ordinary write, so this historical shape is seeded under the shared fixture helper,
    # which disables only that write-block trigger inside a savepoint (the primary key and every other constraint stay
    # active, and the duplicate below is still refused by the key).
    legacy = (
        "INSERT INTO campaign.character_state (timeline_id, character_id, current_hit_points, "
        "maximum_hit_points) VALUES (:t, :k, 5, 12)"
    )
    with legacy_character_state_fixture_write(c):
        c.execute(text(legacy), {"t": s.timeline, "k": s.character})
        _refused(
            c,
            "character_state_pkey",
            lambda c: c.execute(text(legacy), {"t": s.timeline, "k": s.character}),
        )
    # Outside the helper the write block is back: an ordinary legacy insert is refused by revision 161's guard.
    _refused(
        c,
        "P15-C17",
        lambda c: c.execute(text(legacy), {"t": s.timeline, "k": s.character}),
    )

    # A duplicate within one campaign is refused in every table.
    for table, write in _writers(s).items():
        _refused(
            c, "pk_" + table.split(".")[1], lambda c, w=write: w(c, s.a, s.timeline, s.character)
        )

    # The mirrored checks hold.
    _refused(
        c,
        "ck_campaign_character_state_current_within_max",
        lambda c: _state(c, s.a, s.timeline, s.other_character, current_hit_points=13),
    )
    _refused(
        c,
        "ck_campaign_character_state_death_saves",
        lambda c: _state(c, s.a, s.timeline, s.other_character, death_save_failures=4),
    )
    _refused(
        c,
        "ck_campaign_character_resources_current_within_max",
        lambda c: _resource(c, s.a, s.timeline, s.other_character, s.resource, current_amount=4),
    )


def test_a3_the_row_timeline_is_its_campaigns_keys_are_immutable_and_deletes_are_restricted(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    writers = _writers(s)
    # K1: a timeline other than the campaign's is refused in every table.
    for table, write in writers.items():
        _refused(
            c,
            f"fk_{table.split('.')[1]}_campaign_timeline",
            lambda c, w=write: w(c, s.a, s.other_timeline, s.character),
        )
    for write in writers.values():
        write(c, s.a, s.timeline, s.character)

    # K2: campaign, timeline and subject keys never change, even to another valid (campaign, timeline) pair.
    other_condition = make_condition(c, s.version, "stunned")
    other_resource = make_resource_definition(c, s.version, "rage_uses")
    changes = (
        [(table, "campaign_id = :v", {"v": s.b}) for table in writers]
        + [(table, "timeline_id = :v", {"v": s.other_timeline}) for table in writers]
        + [(table, "character_id = :v", {"v": s.other_character}) for table in writers]
        + [
            (_CONDITIONS, "condition_id = :v", {"v": other_condition}),
            (_RESOURCES, "resource_definition_id = :v", {"v": other_resource}),
        ]
    )
    for table, assignment, params in changes:
        _refused(
            c,
            "is immutable",
            lambda c, t=table, a=assignment, p=params: c.execute(
                text(f"UPDATE {t} SET {a} WHERE campaign_id = :a AND character_id = :k"),
                {**p, "a": s.a, "k": s.character},
            ),
        )
    # A non-key update is accepted.
    _accepted(
        c,
        lambda c: c.execute(
            text(f"UPDATE {_STATE} SET current_hit_points = 7 WHERE campaign_id = :a"), {"a": s.a}
        ),
    )

    # RESTRICT: a campaign holding a row of any one table cannot be deleted, nor can its character.
    for table, write in writers.items():
        lone = make_campaign(
            c, s.timeline, "Lone", ruleset_version_id=s.version, lifecycle_status_code="pending"
        )
        write(c, lone, s.timeline, s.other_character)
        _refused(
            c,
            f"fk_{table.split('.')[1]}_campaign_timeline",
            lambda c, lone=lone: c.execute(
                text("DELETE FROM campaign.campaigns WHERE campaign_id = :c"), {"c": lone}
            ),
        )
    _refused(
        c,
        'is referenced from table "campaign_character_',
        lambda c: c.execute(
            text("DELETE FROM character.characters WHERE character_id = :k"), {"k": s.character}
        ),
    )


def test_a4_world_and_build_agreement(db_connection: Connection, s: Setting) -> None:
    c = db_connection
    for write in _writers(s).values():
        _refused(
            c, "belongs to world", lambda c, w=write: w(c, s.a, s.timeline, s.foreign_character)
        )
    _refused(
        c,
        "its transformed form",
        lambda c: _state(c, s.a, s.timeline, s.character, transformed_into_id=s.foreign_character),
    )
    _refused(
        c,
        "belongs to character",
        lambda c: _state(c, s.a, s.timeline, s.character, character_build_id=s.other_build),
    )
    _state(
        c,
        s.a,
        s.timeline,
        s.character,
        transformed_into_id=s.other_character,
        character_build_id=s.build,
    )
    # B1 holds on update too.
    _refused(
        c,
        "belongs to character",
        lambda c: c.execute(
            text(f"UPDATE {_STATE} SET character_build_id = :b WHERE campaign_id = :a"),
            {"b": s.other_build, "a": s.a},
        ),
    )


def _campaign_timeline(c: Connection, campaign: str) -> uuid.UUID:
    value = c.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": campaign}
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


def test_a5_conditions_and_resources_come_from_the_campaigns_pinned_version(
    two_versions: TwoVersions,  # noqa: F811
) -> None:
    w = two_versions
    c = w.s.connection
    timeline = _campaign_timeline(c, w.a)
    assert _campaign_timeline(c, w.b) == timeline
    cases = (
        (
            _condition,
            make_condition(c, w.v1, "poisoned_v1"),
            make_condition(c, w.v2, "poisoned_v2"),
        ),
        (
            _resource,
            make_resource_definition(c, w.v1, "ki_v1"),
            make_resource_definition(c, w.v2, "ki_v2"),
        ),
    )
    for write, of_v1, of_v2 in cases:
        # A is pinned to v1, B to v2, on the same timeline.
        _refused(
            c,
            "is pinned to ruleset version",
            lambda c, write=write, d=of_v2: write(c, w.a, timeline, w.npc, d),
        )
        _refused(
            c,
            "is pinned to ruleset version",
            lambda c, write=write, d=of_v1: write(c, w.b, timeline, w.npc, d),
        )
        write(c, w.a, timeline, w.npc, of_v1)
        write(c, w.b, timeline, w.npc, of_v2)


def test_a6_the_last_event_belongs_to_the_rows_campaign(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    when = make_world_time(c, s.world, 100)
    own = make_event(c, s.world, s.timeline, when, campaign_id=s.a)
    other_campaign = make_event(c, s.world, s.timeline, when, campaign_id=s.b)
    campaign_less = make_event(c, s.world, s.timeline, when)
    for table, write in _writers(s).items():
        for event in (other_campaign, campaign_less):
            _refused(
                c,
                "must cite an event of the same campaign",
                lambda c, w=write, e=event: w(c, s.a, s.timeline, s.character, last_event_id=e),
            )
        write(c, s.a, s.timeline, s.character, last_event_id=own)
        write(c, s.b, s.timeline, s.character, last_event_id=None)
        # The rule holds on update, and NULL stays accepted.
        _refused(
            c,
            "must cite an event of the same campaign",
            lambda c, t=table: c.execute(
                text(f"UPDATE {t} SET last_event_id = :e WHERE campaign_id = :a"),
                {"e": other_campaign, "a": s.a},
            ),
        )
        _accepted(
            c,
            lambda c, t=table: c.execute(
                text(f"UPDATE {t} SET last_event_id = NULL WHERE campaign_id = :a"), {"a": s.a}
            ),
        )


def test_a7_a_world_keeps_a_ruleset_that_campaign_rows_still_use(
    two_versions: TwoVersions,  # noqa: F811
) -> None:
    w = two_versions
    c = w.s.connection
    timeline = _campaign_timeline(c, w.b)
    world, family = c.execute(
        text("""
            SELECT t.world_id, rv.ruleset_id FROM campaign.timelines t, rules.ruleset_versions rv
            WHERE t.timeline_id = :t AND rv.ruleset_version_id = :v
        """),
        {"t": timeline, "v": w.v2},
    ).one()
    _condition(c, w.b, timeline, w.npc, make_condition(c, w.v2, "poisoned_v2"))
    _resource(c, w.b, timeline, w.npc, make_resource_definition(c, w.v2, "ki_v2"))
    # A later pin change, simulated by an administrator statement (no command changes a pin, plan §2.5).
    c.execute(
        text("UPDATE campaign.campaigns SET ruleset_version_id = :v WHERE campaign_id = :b"),
        {"v": w.v1, "b": w.b},
    )

    def remove(c: Connection) -> None:
        c.execute(
            text("DELETE FROM rules.world_rulesets WHERE world_id = :w AND ruleset_id = :r"),
            {"w": world, "r": family},
        )

    _refused(c, "campaign character condition in that world uses it", remove)
    c.execute(text(f"DELETE FROM {_CONDITIONS} WHERE campaign_id = :b"), {"b": w.b})
    _refused(c, "campaign character resource in that world uses it", remove)
    c.execute(text(f"DELETE FROM {_RESOURCES} WHERE campaign_id = :b"), {"b": w.b})
    _accepted(c, remove)
    assert (
        c.execute(
            text(
                "SELECT count(*) FROM rules.world_rulesets WHERE world_id = :w AND ruleset_id = :r"
            ),
            {"w": world, "r": family},
        ).scalar_one()
        == 0
    )
