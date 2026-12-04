"""Campaign-keyed item state, schema rules (P15-C15-S01-T02, acceptance cases B2-B6).

Plan: docs/delivery/p15-c15-campaign-state-staging-plan.md §3.1, §3.2 and §6.2. Revision 158 stages
`campaign.campaign_item_state`, `campaign_inventory_entries` and `campaign_item_attunements` empty; no application
path writes them yet, so every row here is inserted by the test as administrator, inside the rolled-back test
transaction. Each refused statement runs in its own savepoint.

- B2: two campaigns on one timeline each hold item state, a possession and an open attunement for one item, with
  different values and holders (T34 and T36 representability); a second state or possession row for the same
  (campaign, item) is refused.
- B3: possession holds at most one place, never the item itself, and only same-world holders, containers and
  locations.
- B4: one open attunement per (campaign, item); another campaign's open attunement is independent; a closed one
  makes room; characters and world times are same-world; a break is strictly after the attunement.
- B5: E1, as A6, for all three tables.
- B6: K1, K2 and ON DELETE RESTRICT, as A3.
"""

import uuid
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.database.test_campaign_character_state_schema import _accepted, _refused
from tests.factories import (
    make_campaign,
    make_character,
    make_event,
    make_item_container,
    make_item_definition,
    make_item_instance,
    make_location,
    make_ruleset_version_for_world,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

_STATE = "campaign.campaign_item_state"
_ENTRIES = "campaign.campaign_inventory_entries"
_ATTUNEMENTS = "campaign.campaign_item_attunements"


@dataclass
class Setting:
    world: uuid.UUID
    timeline: uuid.UUID
    other_timeline: uuid.UUID
    a: uuid.UUID
    b: uuid.UUID
    item: uuid.UUID
    bag: uuid.UUID
    foreign_item: uuid.UUID
    foreign_bag: uuid.UUID
    hero: uuid.UUID
    rival: uuid.UUID
    foreign_character: uuid.UUID
    place: uuid.UUID
    foreign_place: uuid.UUID
    early: uuid.UUID
    late: uuid.UUID
    foreign_time: uuid.UUID


@pytest.fixture
def s(db_connection: Connection) -> Setting:
    c = db_connection
    world = make_world(c, f"ci-{uuid.uuid4().hex[:8]}")
    foreign = make_world(c, f"ci-o-{uuid.uuid4().hex[:8]}")
    version = make_ruleset_version_for_world(c, world)
    foreign_version = make_ruleset_version_for_world(c, foreign)
    definition = make_item_definition(c, version, code=f"ring_{uuid.uuid4().hex[:6]}")
    foreign_definition = make_item_definition(
        c, foreign_version, code=f"ring_{uuid.uuid4().hex[:6]}"
    )
    timeline = make_timeline(c, world, is_primary=True)
    bag = make_item_instance(c, world, definition, name="Bag")
    make_item_container(c, bag)
    foreign_bag = make_item_instance(c, foreign, foreign_definition, name="Foreign Bag")
    make_item_container(c, foreign_bag)
    return Setting(
        world=world,
        timeline=timeline,
        other_timeline=make_timeline(c, world, "Second"),
        a=make_campaign(
            c, timeline, "A", ruleset_version_id=version, lifecycle_status_code="pending"
        ),
        b=make_campaign(
            c, timeline, "B", ruleset_version_id=version, lifecycle_status_code="pending"
        ),
        item=make_item_instance(c, world, definition, name="Ring"),
        bag=bag,
        foreign_item=make_item_instance(c, foreign, foreign_definition, name="Foreign Ring"),
        foreign_bag=foreign_bag,
        hero=make_character(c, world, name="Hero"),
        rival=make_character(c, world, name="Rival"),
        foreign_character=make_character(c, foreign, name="Stranger"),
        place=make_location(c, world, name="Cellar"),
        foreign_place=make_location(c, foreign, name="Elsewhere"),
        early=make_world_time(c, world, 100),
        late=make_world_time(c, world, 200),
        foreign_time=make_world_time(c, foreign, 100),
    )


def _insert(c: Connection, table: str, values: dict[str, Any]) -> None:
    names = ", ".join(values)
    binds = ", ".join(f":{k}" for k in values)
    c.execute(text(f"INSERT INTO {table} ({names}) VALUES ({binds})"), values)


def _state(c: Connection, campaign: Any, timeline: Any, item: Any, **values: Any) -> None:
    _insert(
        c,
        _STATE,
        {"campaign_id": campaign, "timeline_id": timeline, "item_instance_id": item, **values},
    )


def _entry(c: Connection, campaign: Any, timeline: Any, item: Any, **values: Any) -> None:
    _insert(
        c,
        _ENTRIES,
        {"campaign_id": campaign, "timeline_id": timeline, "item_instance_id": item, **values},
    )


def _attunement(
    c: Connection, campaign: Any, timeline: Any, item: Any, character: Any, **values: Any
) -> None:
    _insert(
        c,
        _ATTUNEMENTS,
        {
            "campaign_id": campaign,
            "timeline_id": timeline,
            "item_instance_id": item,
            "character_id": character,
            **values,
        },
    )


def _writers(s: Setting) -> dict[str, Any]:
    """One insert per table for (campaign, timeline, item), keyed by table."""
    return {
        _STATE: lambda c, campaign, timeline, item, **kw: _state(c, campaign, timeline, item, **kw),
        _ENTRIES: lambda c, campaign, timeline, item, **kw: _entry(
            c, campaign, timeline, item, holder_entity_id=s.hero, **kw
        ),
        _ATTUNEMENTS: lambda c, campaign, timeline, item, **kw: _attunement(
            c, campaign, timeline, item, s.hero, **kw
        ),
    }


def test_b2_two_campaigns_on_one_timeline_hold_their_own_item_state_possession_and_attunement(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    for campaign, quantity, holder in ((s.a, 1, s.hero), (s.b, 3, s.rival)):
        _state(c, campaign, s.timeline, s.item, quantity=quantity, is_equipped=campaign == s.a)
        _entry(c, campaign, s.timeline, s.item, holder_entity_id=holder)
        _attunement(c, campaign, s.timeline, s.item, holder, attuned_world_time_id=s.early)

    rows = c.execute(
        text(f"""
            SELECT st.campaign_id, st.quantity, st.is_equipped, en.holder_entity_id, at.character_id
            FROM {_STATE} st
            JOIN {_ENTRIES} en USING (campaign_id, item_instance_id)
            JOIN {_ATTUNEMENTS} at USING (campaign_id, item_instance_id)
            WHERE st.item_instance_id = :i ORDER BY st.quantity
        """),
        {"i": s.item},
    ).all()
    assert [tuple(r) for r in rows] == [
        (s.a, 1, True, s.hero, s.hero),
        (s.b, 3, False, s.rival, s.rival),
    ]

    # The legacy key (timeline, item) holds one row for both campaigns.
    legacy = "INSERT INTO campaign.item_state (timeline_id, item_instance_id) VALUES (:t, :i)"
    c.execute(text(legacy), {"t": s.timeline, "i": s.item})
    _refused(
        c,
        "ux_item_state_timeline_item",
        lambda c: c.execute(text(legacy), {"t": s.timeline, "i": s.item}),
    )

    # A second item-state or possession row for one (campaign, item) is refused.
    _refused(
        c,
        "ux_campaign_item_state_campaign_item",
        lambda c: _state(c, s.a, s.timeline, s.item, quantity=2),
    )
    _refused(
        c,
        "ux_campaign_inventory_entries_campaign_item",
        lambda c: _entry(c, s.a, s.timeline, s.item, location_id=s.place),
    )
    # The mirrored charges check holds.
    _refused(
        c,
        "ck_campaign_item_state_charges_range",
        lambda c: _state(c, s.a, s.timeline, s.bag, charges_current=4, charges_maximum=3),
    )


def test_b3_possession_holds_one_same_world_place(db_connection: Connection, s: Setting) -> None:
    c = db_connection
    _refused(
        c,
        "ck_campaign_inventory_entries_at_most_one_place",
        lambda c: _entry(c, s.a, s.timeline, s.item, holder_entity_id=s.hero, location_id=s.place),
    )
    _refused(
        c,
        "ck_campaign_inventory_entries_container_not_self",
        lambda c: _entry(c, s.a, s.timeline, s.bag, container_id=s.bag),
    )
    for values, fragment in (
        ({"holder_entity_id": s.foreign_character}, "holder_entity_id"),
        ({"container_id": s.foreign_bag}, "container_id"),
        ({"location_id": s.foreign_place}, "location_id"),
    ):
        _refused(c, fragment, lambda c, v=values: _entry(c, s.a, s.timeline, s.item, **v))
    _refused(
        c,
        "item instance",
        lambda c: _entry(c, s.a, s.timeline, s.foreign_item, holder_entity_id=s.hero),
    )
    # Each kind of place is accepted on its own, and an unplaced row is representable.
    _entry(c, s.a, s.timeline, s.item, container_id=s.bag)
    _entry(c, s.b, s.timeline, s.item, location_id=s.place)
    _entry(c, s.a, s.timeline, s.bag)


def test_b4_one_open_attunement_per_campaign_and_item(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    _attunement(c, s.a, s.timeline, s.item, s.hero, attuned_world_time_id=s.early)
    _refused(
        c,
        "ux_campaign_item_attunements_open_per_item",
        lambda c: _attunement(c, s.a, s.timeline, s.item, s.rival),
    )
    # Another campaign's open attunement of the same item is independent.
    _attunement(c, s.b, s.timeline, s.item, s.rival)
    # Closing A's attunement makes room for a new open one in A.
    c.execute(
        text(f"UPDATE {_ATTUNEMENTS} SET broken_world_time_id = :late WHERE campaign_id = :a"),
        {"late": s.late, "a": s.a},
    )
    _attunement(c, s.a, s.timeline, s.item, s.rival, attuned_world_time_id=s.late)

    _refused(
        c,
        "Item attunement belongs to world",
        lambda c: _attunement(c, s.a, s.timeline, s.bag, s.foreign_character),
    )
    _refused(
        c,
        "item instance",
        lambda c: _attunement(c, s.a, s.timeline, s.foreign_item, s.hero),
    )
    for column in ("attuned_world_time_id", "broken_world_time_id"):
        values = {"attuned_world_time_id": s.early, column: s.foreign_time}
        _refused(c, column, lambda c, v=values: _attunement(c, s.a, s.timeline, s.bag, s.hero, **v))
    _refused(
        c,
        "must be strictly after",
        lambda c: _attunement(
            c,
            s.a,
            s.timeline,
            s.bag,
            s.hero,
            attuned_world_time_id=s.late,
            broken_world_time_id=s.early,
        ),
    )
    _refused(
        c,
        "ck_campaign_item_attunements_broken_requires_attuned",
        lambda c: _attunement(c, s.a, s.timeline, s.bag, s.hero, broken_world_time_id=s.late),
    )


def test_b5_the_last_event_belongs_to_the_rows_campaign(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    own = make_event(c, s.world, s.timeline, s.early, campaign_id=s.a)
    other_campaign = make_event(c, s.world, s.timeline, s.early, campaign_id=s.b)
    campaign_less = make_event(c, s.world, s.timeline, s.early)
    for table, write in _writers(s).items():
        for event in (other_campaign, campaign_less):
            _refused(
                c,
                "must cite an event of the same campaign",
                lambda c, w=write, e=event: w(c, s.a, s.timeline, s.item, last_event_id=e),
            )
        write(c, s.a, s.timeline, s.item, last_event_id=own)
        write(c, s.b, s.timeline, s.item, last_event_id=None)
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


def test_b6_the_row_timeline_is_its_campaigns_keys_are_immutable_and_deletes_are_restricted(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    writers = _writers(s)
    for table, write in writers.items():
        _refused(
            c,
            f"fk_{table.split('.')[1]}_campaign_timeline",
            lambda c, w=write: w(c, s.a, s.other_timeline, s.item),
        )
    for write in writers.values():
        write(c, s.a, s.timeline, s.item)

    changes = (
        [(t, "campaign_id = :v", {"v": s.b}) for t in writers]
        + [(t, "timeline_id = :v", {"v": s.other_timeline}) for t in writers]
        + [(t, "item_instance_id = :v", {"v": s.bag}) for t in writers]
        + [(_ATTUNEMENTS, "character_id = :v", {"v": s.rival})]
    )
    for table, assignment, params in changes:
        _refused(
            c,
            "is immutable",
            lambda c, t=table, a=assignment, p=params: c.execute(
                text(f"UPDATE {t} SET {a} WHERE campaign_id = :a"), {**p, "a": s.a}
            ),
        )
    # Non-key updates are accepted.
    _accepted(
        c,
        lambda c: c.execute(
            text(f"UPDATE {_STATE} SET quantity = 2 WHERE campaign_id = :a"), {"a": s.a}
        ),
    )
    _accepted(
        c,
        lambda c: c.execute(
            text(
                f"UPDATE {_ENTRIES} SET holder_entity_id = NULL, location_id = :l WHERE campaign_id = :a"
            ),
            {"l": s.place, "a": s.a},
        ),
    )

    # RESTRICT: a campaign holding a row of any one table cannot be deleted, nor can the item.
    for table, write in writers.items():
        lone = make_campaign(c, s.timeline, "Lone", lifecycle_status_code="pending")
        write(c, lone, s.timeline, s.bag)
        _refused(
            c,
            f"fk_{table.split('.')[1]}_campaign_timeline",
            lambda c, lone=lone: c.execute(
                text("DELETE FROM campaign.campaigns WHERE campaign_id = :c"), {"c": lone}
            ),
        )
    _refused(
        c,
        'is referenced from table "campaign_',
        lambda c: c.execute(
            text("DELETE FROM world.item_instances WHERE item_instance_id = :i"), {"i": s.item}
        ),
    )
