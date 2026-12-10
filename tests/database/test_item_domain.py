"""rules.item_categories/.item_definitions, world.item_instances/.
item_containers, campaign.item_ownership and knowledge.item_identification
(revision 077; the timeline-keyed item_state, inventory_entries,
item_attunements and the character_inventory view were retired by revision
164, and their campaign-keyed counterparts are covered by
test_campaign_item_state_schema.py).

Covers: item instance CTI/subtype enforcement, the ruleset-allowance guard
on item_instances (reusing rules.ruleset_allowed_for_world() from revision
029), same-world guards across the new domain, and item_identification's
level CHECK and per-(timeline, item, knower) uniqueness.
"""

import pytest
from sqlalchemy import Connection
from sqlalchemy.exc import DataError, IntegrityError, InternalError, ProgrammingError

from tests.factories import (
    make_character,
    make_item_container,
    make_item_definition,
    make_item_identification,
    make_item_instance,
    make_item_ownership,
    make_location,
    make_ruleset_version,
    make_ruleset_version_for_world,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

CONSTRAINT_ERRORS = (IntegrityError, InternalError, ProgrammingError, DataError)


class Fixture:
    def __init__(self, connection: Connection, slug: str) -> None:
        self.world_id = make_world(connection, slug=slug)
        self.timeline_id = make_timeline(connection, self.world_id, is_primary=True)
        self.t0 = make_world_time(connection, self.world_id, 100)
        self.t1 = make_world_time(connection, self.world_id, 200)
        self.ruleset_version_id = make_ruleset_version_for_world(connection, self.world_id)
        self.item_definition_id = make_item_definition(
            connection, self.ruleset_version_id, code="test_longsword", display_name="Longsword"
        )
        self.item_instance_id = make_item_instance(
            connection, self.world_id, self.item_definition_id, name="A Longsword"
        )
        self.character_id = make_character(connection, self.world_id, name="Rin")
        self.location_id = make_location(connection, self.world_id)


@pytest.fixture
def f(db_connection: Connection) -> Fixture:
    return Fixture(db_connection, "item-domain-world")


# ---------------------------------------------------------------------------
# rules.item_definitions / world.item_instances
# ---------------------------------------------------------------------------


def test_an_item_instance_can_be_created(db_connection: Connection, f: Fixture) -> None:
    assert f.item_instance_id is not None


def test_an_item_definitions_code_must_be_unique_per_ruleset_version(
    db_connection: Connection, f: Fixture
) -> None:
    with pytest.raises(CONSTRAINT_ERRORS) as exc:
        make_item_definition(
            db_connection, f.ruleset_version_id, code="test_longsword", display_name="Duplicate"
        )
    assert "ux_item_definitions_ruleset_version_code" in str(exc.value)


def test_an_item_definitions_rarity_must_be_valid(db_connection: Connection, f: Fixture) -> None:
    with pytest.raises(CONSTRAINT_ERRORS) as exc:
        make_item_definition(db_connection, f.ruleset_version_id, rarity="not_a_rarity")
    assert "ck_item_definitions_rarity" in str(exc.value)


def test_an_item_instance_requires_a_ruleset_its_world_allows(db_connection: Connection) -> None:
    world_id = make_world(db_connection, slug="item-domain-ruleset-not-allowed")
    unallowed_ruleset_version_id = make_ruleset_version(db_connection)
    item_definition_id = make_item_definition(db_connection, unallowed_ruleset_version_id)

    with pytest.raises(CONSTRAINT_ERRORS) as exc:
        make_item_instance(db_connection, world_id, item_definition_id)
    assert "ruleset is not allowed for world" in str(exc.value)


# ---------------------------------------------------------------------------
# world.item_containers
# ---------------------------------------------------------------------------


def test_an_item_instance_can_be_marked_as_a_container(
    db_connection: Connection, f: Fixture
) -> None:
    backpack_definition_id = make_item_definition(
        db_connection, f.ruleset_version_id, code="test_backpack", item_category_code="gear"
    )
    backpack_id = make_item_instance(db_connection, f.world_id, backpack_definition_id)
    make_item_container(db_connection, backpack_id, capacity_weight=30, capacity_items=20)


# ---------------------------------------------------------------------------
# campaign.item_ownership
# ---------------------------------------------------------------------------


def test_item_ownership_can_be_unclaimed(db_connection: Connection, f: Fixture) -> None:
    make_item_ownership(db_connection, f.timeline_id, f.item_instance_id, owner_entity_id=None)


def test_item_ownership_owner_must_share_its_timelines_world(
    db_connection: Connection, f: Fixture
) -> None:
    other_world = make_world(db_connection, slug="item-domain-owner-other-world")
    foreign_character = make_character(db_connection, other_world)

    with pytest.raises(CONSTRAINT_ERRORS) as exc:
        make_item_ownership(
            db_connection, f.timeline_id, f.item_instance_id, owner_entity_id=foreign_character
        )
    assert "belongs to world" in str(exc.value)


# ---------------------------------------------------------------------------
# knowledge.item_identification
# ---------------------------------------------------------------------------


def test_item_identification_level_must_be_valid(db_connection: Connection, f: Fixture) -> None:
    with pytest.raises(CONSTRAINT_ERRORS) as exc:
        make_item_identification(
            db_connection,
            f.timeline_id,
            f.item_instance_id,
            f.character_id,
            identification_level="not_a_level",
        )
    assert "ck_item_identification_level" in str(exc.value)


def test_only_one_identification_row_per_timeline_item_and_knower(
    db_connection: Connection, f: Fixture
) -> None:
    make_item_identification(db_connection, f.timeline_id, f.item_instance_id, f.character_id)
    with pytest.raises(CONSTRAINT_ERRORS) as exc:
        make_item_identification(db_connection, f.timeline_id, f.item_instance_id, f.character_id)
    assert "ux_item_identification_timeline_item_knower" in str(exc.value)


def test_different_knowers_may_hold_different_identification_levels(
    db_connection: Connection, f: Fixture
) -> None:
    other_character = make_character(db_connection, f.world_id, name="Borrin")
    make_item_identification(
        db_connection,
        f.timeline_id,
        f.item_instance_id,
        f.character_id,
        identification_level="fully_identified",
    )
    make_item_identification(
        db_connection,
        f.timeline_id,
        f.item_instance_id,
        other_character,
        identification_level="unidentified",
    )
