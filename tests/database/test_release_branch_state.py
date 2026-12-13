"""P15-C22 release contract (V-REL-01, register branch-state): the dungeon and quest readers on branch timelines.

Accepted expectation asserted here (CLAUDE rule 7, ADR 0003, DOMAIN_MODEL 5.1): **a timeline never shows parent state written
after its branch point**, across nested forks, for the GM and a party audience, and a branch's own divergence stays on the
branch.

Deliberately **not** asserted: whether dungeon or quest state the parent already had *at* the branch point is visible on the
branch. DOMAIN_MODEL 18.2 names inherited parent state, ENTITY_LIFECYCLE 9 records that typed-state requirement as unresolved
(Fable C1) and ADR 0021 4.11 assigns material-history inheritance to Phase 16. It is finding F-C22-015 in the validation
record; no expectation is taken from current behavior. Event ancestry itself is held by
`tests/scenario/test_branch_effective_history.py`.
"""

import uuid
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, text

from dnd_ai.queries.dungeon import DungeonAreaView, get_dungeon_area_view
from dnd_ai.queries.quest import (
    QuestNotFoundError,
    get_quest_view,
    list_campaign_quests,
)
from dnd_ai.queries.quest_runtime import get_quest_progress
from tests.factories import (
    make_area_feature,
    make_campaign,
    make_campaign_party,
    make_dungeon,
    make_dungeon_area,
    make_knowledge_item,
    make_party,
    make_quest,
    make_quest_objective,
    make_quest_stage,
    make_quest_state,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database


@dataclass
class Tree:
    """primary -> child (forked at t20) -> grandchild (forked at t40)."""

    world: uuid.UUID
    primary: uuid.UUID
    child: uuid.UUID
    grandchild: uuid.UUID
    campaigns: dict[uuid.UUID, uuid.UUID]
    party: uuid.UUID
    area: uuid.UUID
    hidden_feature: uuid.UUID
    secret: uuid.UUID
    quest: uuid.UUID
    objective: uuid.UUID


@pytest.fixture
def tree(db_connection: Connection) -> Tree:
    c = db_connection
    world = make_world(c, slug=f"release-branch-{uuid.uuid4().hex[:8]}")
    primary = make_timeline(c, world, is_primary=True)
    fork_1, fork_2 = make_world_time(c, world, 20), make_world_time(c, world, 40)
    child = make_timeline(
        c, world, "Child", parent_timeline_id=primary, branch_world_time_id=fork_1
    )
    grandchild = make_timeline(
        c, world, "Grandchild", parent_timeline_id=child, branch_world_time_id=fork_2
    )
    campaigns = {
        timeline: make_campaign(c, timeline, f"Campaign {index}", lifecycle_status_code="active")
        for index, timeline in enumerate((primary, child, grandchild))
    }
    party = make_party(c, world, "Release Party")
    for campaign in campaigns.values():
        make_campaign_party(c, campaign, party)
    area = make_dungeon_area(c, make_dungeon(c, world))
    hidden = make_area_feature(c, area, is_hidden=True)
    secret = make_knowledge_item(c, world, subject_area_feature_id=hidden)
    quest = make_quest(c, world, name="Release Quest")
    objective = make_quest_objective(c, make_quest_stage(c, quest), name="Find it")
    return Tree(
        world, primary, child, grandchild, campaigns, party, area, hidden, secret, quest, objective
    )


def _change_dungeon(c: Connection, tree: Tree, timeline: uuid.UUID, alarm: int) -> None:
    c.execute(
        text(
            "INSERT INTO campaign.location_state (timeline_id, location_id, is_searched, alarm_level) "
            "VALUES (:t, :a, true, :level) ON CONFLICT (timeline_id, location_id) "
            "DO UPDATE SET is_searched = true, alarm_level = :level"
        ),
        {"t": timeline, "a": tree.area, "level": alarm},
    )


def _discover_secret(c: Connection, tree: Tree, timeline: uuid.UUID) -> None:
    c.execute(
        text(
            "INSERT INTO knowledge.party_discoveries (timeline_id, party_id, knowledge_item_id) "
            "VALUES (:t, :p, :k)"
        ),
        {"t": timeline, "p": tree.party, "k": tree.secret},
    )


def _area(c: Connection, tree: Tree, timeline: uuid.UUID, *, gm: bool) -> DungeonAreaView:
    return get_dungeon_area_view(
        c,
        dungeon_area_id=tree.area,
        timeline_id=timeline,
        expected_world_id=tree.world,
        party_id=None if gm else tree.party,
        include_hidden=gm,
    )


def _quest_statuses(c: Connection, tree: Tree, timeline: uuid.UUID) -> list[str]:
    progress = get_quest_progress(
        c,
        world_id=tree.world,
        campaign_id=tree.campaigns[timeline],
        timeline_id=timeline,
        quest_id=tree.quest,
    )
    assert progress is not None
    return [scope.status for scope in progress.scopes if scope.status is not None]


def _player_sees_quest(c: Connection, tree: Tree, timeline: uuid.UUID) -> bool:
    try:
        get_quest_view(
            c,
            quest_id=tree.quest,
            timeline_id=timeline,
            expected_world_id=tree.world,
            party_id=tree.party,
            include_hidden=False,
            require_campaign_tracking=True,  # what the player detail route passes
        )
    except QuestNotFoundError:
        return False
    return True


def test_parent_changes_after_the_branch_point_never_reach_the_branch_or_its_branch(
    db_connection: Connection, tree: Tree
) -> None:
    c = db_connection
    # Everything below is written on the primary after both forks exist: none of it may be inherited.
    _change_dungeon(c, tree, tree.primary, 7)
    _discover_secret(c, tree, tree.primary)
    make_quest_state(c, tree.primary, tree.quest, status_code="active")

    assert _player_sees_quest(c, tree, tree.primary)  # the control: the readers do see the parent
    parent = _area(c, tree, tree.primary, gm=False)
    assert (parent.alarm_level, [f.area_feature_id for f in parent.features]) == (
        7,
        [tree.hidden_feature],
    )
    assert _quest_statuses(c, tree, tree.primary) == ["active"]

    for branch in (tree.child, tree.grandchild):
        for gm in (True, False):
            view = _area(c, tree, branch, gm=gm)
            assert (view.alarm_level, view.is_searched) == (0, False), (branch, gm)
        assert _area(c, tree, branch, gm=False).features == ()  # the discovery did not cross
        assert _quest_statuses(c, tree, branch) == []
        assert not _player_sees_quest(c, tree, branch)
        listed = list_campaign_quests(
            c, timeline_id=branch, party_id=tree.party, include_all_parties=False
        )
        assert listed == (), branch


def test_a_branchs_own_divergence_reaches_neither_its_parent_nor_its_child(
    db_connection: Connection, tree: Tree
) -> None:
    c = db_connection
    _change_dungeon(c, tree, tree.child, 3)
    _discover_secret(c, tree, tree.child)
    make_quest_state(c, tree.child, tree.quest, status_code="active")

    child = _area(c, tree, tree.child, gm=False)
    assert (child.alarm_level, len(child.features)) == (3, 1)
    assert _quest_statuses(c, tree, tree.child) == ["active"]

    for other in (tree.primary, tree.grandchild):
        view = _area(c, tree, other, gm=False)
        assert (view.alarm_level, view.features) == (0, ()), other
        assert _quest_statuses(c, tree, other) == []
        assert not _player_sees_quest(c, tree, other)
