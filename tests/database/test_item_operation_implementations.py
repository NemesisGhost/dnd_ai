"""The shared item-operation implementations (P15-C20-S03-T01; plan §4.2.5, IX2).

`_begin`'s `required_holder_id` is checked under the item locks and **before** the token compare: an item that the
named character does not hold directly in the route campaign is the not-in-world 404 (`EntityNotFoundError`), even with
a stale token and even when the item is destroyed, so a controller never learns another item's token or state. The
canonical path (no `required_holder_id`) is unchanged: the same stale token is `stale_write`.
"""

import uuid
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, text

from dnd_ai.commands._content import EntityNotFoundError
from dnd_ai.commands.item_operations import (
    _attune_item_impl,
    _begin,
    _end_item_attunement_impl,
    _state_operation_impl,
)
from dnd_ai.domain.item_runtime import StaleCampaignItemError
from tests.factories import (
    make_campaign,
    make_campaign_inventory_entry,
    make_campaign_item_state,
    make_character,
    make_item_definition,
    make_item_instance,
    make_ruleset_for_world,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database


@dataclass
class Held:
    world: uuid.UUID
    timeline: uuid.UUID
    campaign: uuid.UUID
    holder: uuid.UUID
    other: uuid.UUID
    item: uuid.UUID
    token: uuid.UUID
    now: uuid.UUID


def _held(connection: Connection, *, destroyed: bool = False) -> Held:
    """An item held directly by `holder` in the campaign, with a state row whose token is a real event id."""
    world = make_world(connection, f"ix2-{uuid.uuid4().hex[:8]}")
    timeline = make_timeline(connection, world, is_primary=True)
    ruleset = make_ruleset_for_world(connection, world)
    version = connection.execute(
        text(
            "SELECT ruleset_version_id FROM rules.ruleset_versions WHERE ruleset_id = :r AND is_current"
        ),
        {"r": ruleset},
    ).scalar_one()
    campaign = make_campaign(
        connection, timeline, ruleset_version_id=version, lifecycle_status_code="pending"
    )
    holder = make_character(connection, world, name="Holder")
    other = make_character(connection, world, name="Other")
    definition = make_item_definition(connection, version, requires_attunement=True)
    item = make_item_instance(connection, world, definition, name="Ring")
    now = make_world_time(connection, world, 10)
    token = uuid.uuid4()  # never compared equal to a caller's guess below
    make_campaign_inventory_entry(connection, campaign, item, holder_entity_id=holder)
    make_campaign_item_state(connection, campaign, item, is_destroyed=destroyed)  # token null
    return Held(world, timeline, campaign, holder, other, item, token, now)


def _begin_with(connection: Connection, h: Held, *, holder: uuid.UUID | None) -> None:
    _begin(
        connection,
        world_id=h.world,
        timeline_id=h.timeline,
        campaign_id=h.campaign,
        item_id=h.item,
        expected=h.token,  # stale: the row's token is null
        required_holder_id=holder,
    )


def test_ix2_another_holder_with_a_stale_token_is_the_404_not_stale_write(
    db_connection: Connection,
) -> None:
    h = _held(db_connection)
    with pytest.raises(EntityNotFoundError):
        _begin_with(db_connection, h, holder=h.other)


def test_ix2_the_holder_itself_and_the_canonical_path_still_see_the_stale_token(
    db_connection: Connection,
) -> None:
    h = _held(db_connection)
    with pytest.raises(StaleCampaignItemError):
        _begin_with(db_connection, h, holder=h.holder)
    with pytest.raises(StaleCampaignItemError):
        _begin_with(db_connection, h, holder=None)


def test_ix2_every_implementation_refuses_a_destroyed_item_held_elsewhere_as_the_404(
    db_connection: Connection,
) -> None:
    h = _held(db_connection, destroyed=True)
    common = {
        "world_id": h.world,
        "timeline_id": h.timeline,
        "campaign_id": h.campaign,
        "actor_user_id": uuid.uuid4(),
        "item_instance_id": h.item,
        "expected_last_event_id": h.token,
        "time_id": h.now,
        "session_id": None,
        "details": None,
        "required_holder_id": h.other,
    }
    for operation in ("equip", "unequip"):
        with pytest.raises(EntityNotFoundError):
            _state_operation_impl(db_connection, operation=operation, **common)
    with pytest.raises(EntityNotFoundError):
        _attune_item_impl(db_connection, character_id=h.other, **common)
    with pytest.raises(EntityNotFoundError):
        _end_item_attunement_impl(db_connection, required_attuned_character_id=h.other, **common)
    events = db_connection.execute(
        text("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"), {"c": h.campaign}
    ).scalar_one()
    assert events == 0
