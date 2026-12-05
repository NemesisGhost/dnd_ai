"""dnd_ai.domain.context_assembly, dnd_ai.commands.ai_npc, and
dnd_ai.commands.ai_proposals — Phase 12's NPC-portrayal use case and the
Generated -> Proposed -> Validated -> Approved -> Applied proposal
lifecycle (docs/PLAN.md Phase 12, docs/ENTITY_LIFECYCLE.md §10).

Context assembly is tested against the rollback-wrapped `db_connection`
fixture; the full proposal pipeline (`request_npc_conversation_turn`/
`review_proposed_change`) is engine-based and multi-transaction (see
`dnd_ai.commands.ai_npc`'s own docstring for why), so those tests use the
real, session-scoped `postgres_engine` with explicit cleanup — the same
shape `tests/database/test_api_integration.py` already established for
engine-based commands.
"""

import json
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, Engine, text

from dnd_ai.commands.ai_proposals import ProposedChangeNotFoundError
from dnd_ai.domain.ai_provider import FakeAiProvider
from dnd_ai.domain.context_assembly import assemble_npc_conversation_context
from tests.ai_e2_support import delete_campaign_security_rows, make_interactor, npc_turn
from tests.ai_review_support import (
    delete_reviewer,
    make_active_campaign,
    make_gm_reviewer,
    review_proposed_change,
)
from tests.factories import (
    cleanup_committed_ai_world,
    make_agent,
    make_agent_assignment,
    make_campaign_party,
    make_character,
    make_encounter,
    make_encounter_participant,
    make_knowledge_item,
    make_party,
    make_party_knowledge,
    make_party_membership,
    make_quest,
    make_quest_participant,
    make_quest_state,
    make_timeline,
    make_timeline_clock,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database


def _assert_reveal_attribution(
    engine: Engine, *, event_id: uuid.UUID, campaign_id: uuid.UUID, actor_user_id: uuid.UUID
) -> None:
    with engine.connect() as verify:
        rows = verify.execute(
            text("""
                SELECT a.campaign_id, a.authorized_by_user_id, b.code, ee.target_component
                FROM campaign.event_effect_attributions a
                JOIN campaign.effect_attribution_bases b
                  ON b.effect_attribution_basis_id = a.effect_attribution_basis_id
                JOIN narrative.event_effects ee USING (event_effect_id)
                WHERE a.event_id = :e
            """),
            {"e": event_id},
        ).all()
    assert {row.target_component for row in rows} == {"awareness_level", "party_discovered"}
    assert all(row.campaign_id == campaign_id for row in rows)
    assert all(row.authorized_by_user_id == actor_user_id for row in rows)
    assert all(row.code == "authorized_at_write" for row in rows)


class Fixture:
    agent_id: uuid.UUID
    assignment_id: uuid.UUID

    def __init__(self, connection: Connection, slug: str) -> None:
        self.world_id = make_world(connection, slug=slug)
        self.timeline_id = make_timeline(connection, self.world_id, is_primary=True)
        self.world_time_id = make_world_time(connection, self.world_id, 100)
        # R01 E1: the proposal review now runs under the operation scope, which requires an `active`
        # campaign. An active campaign must retain a qualifying access.manage membership at commit time
        # (DATABASE_MODEL.md §22 rule 19), so `make_active_campaign` creates it pending, gives it an
        # owner and activates it.
        self.campaign_id = make_active_campaign(connection, self.timeline_id)
        # R01 E2: the NPC turn authorizes the party perspective at the campaign clock, for a member who
        # holds `character.interact` and `character.view_knowledge` (decision G-2).
        make_timeline_clock(connection, self.timeline_id, self.world_time_id)
        self.interactor_id = make_interactor(connection, self.campaign_id)
        self.npc_id = make_character(connection, self.world_id, name="Old Innkeeper")
        self.pc_id = make_character(connection, self.world_id, name="Hero")
        self.party_id = make_party(connection, self.world_id)
        make_campaign_party(connection, self.campaign_id, self.party_id)
        make_party_membership(
            connection, self.timeline_id, self.party_id, self.pc_id, self.world_time_id
        )

        # A fact about the NPC the party does not yet know — the candidate
        # `reveal_knowledge` can propose.
        self.secret_id = make_knowledge_item(
            connection,
            self.world_id,
            statement="The innkeeper is secretly a retired adventurer.",
            subject_entity_id=self.npc_id,
        )
        # A fact the party already knows — must never be re-offered.
        self.known_id = make_knowledge_item(
            connection,
            self.world_id,
            statement="The innkeeper runs the local inn.",
            subject_entity_id=self.npc_id,
        )
        make_party_knowledge(connection, self.timeline_id, self.party_id, self.known_id)

        # A quest the NPC is involved in, with the party's own current
        # status for it — "responses can reference current ... quest ...
        # state."
        self.quest_id = make_quest(connection, self.world_id, name="Find the Lost Amulet")
        make_quest_participant(
            connection, self.quest_id, self.npc_id, participant_role="quest_giver"
        )
        make_quest_state(
            connection,
            self.timeline_id,
            self.quest_id,
            party_id=self.party_id,
            status_code="active",
        )


@pytest.fixture
def f(db_connection: Connection) -> Fixture:
    return Fixture(db_connection, f"ai-npc-{uuid.uuid4().hex[:8]}")


def test_context_assembly_offers_only_unknown_facts(db_connection: Connection, f: Fixture) -> None:
    context = assemble_npc_conversation_context(
        db_connection,
        npc_entity_id=f.npc_id,
        campaign_id=f.campaign_id,
        timeline_id=f.timeline_id,
        expected_world_id=f.world_id,
        requesting_character_id=f.pc_id,
        requesting_party_id=f.party_id,
    )

    revealable_ids = {k.knowledge_item_id for k in context.revealable_knowledge}
    assert revealable_ids == {f.secret_id}
    assert "runs the local inn" in " ".join(context.known_facts_about_npc)


def test_context_assembly_includes_the_partys_own_quest_state(
    db_connection: Connection, f: Fixture
) -> None:
    context = assemble_npc_conversation_context(
        db_connection,
        npc_entity_id=f.npc_id,
        campaign_id=f.campaign_id,
        timeline_id=f.timeline_id,
        expected_world_id=f.world_id,
        requesting_character_id=f.pc_id,
        requesting_party_id=f.party_id,
    )

    assert len(context.related_quests) == 1
    quest = context.related_quests[0]
    assert quest.quest_id == f.quest_id
    assert quest.name == "Find the Lost Amulet"
    assert quest.participant_role == "quest_giver"
    assert quest.status_code == "active"


def test_context_assembly_carries_no_encounter_reference(
    db_connection: Connection, f: Fixture
) -> None:
    """P03-A slice A0: context assembly has no audience context from which to establish encounter
    discovery, so the reference is suppressed even for a same-campaign active encounter."""
    encounter_id = make_encounter(
        db_connection, f.timeline_id, f.world_time_id, campaign_id=f.campaign_id, status="active"
    )
    make_encounter_participant(db_connection, encounter_id, f.npc_id)

    context = assemble_npc_conversation_context(
        db_connection,
        npc_entity_id=f.npc_id,
        campaign_id=f.campaign_id,
        timeline_id=f.timeline_id,
        expected_world_id=f.world_id,
        requesting_character_id=f.pc_id,
        requesting_party_id=f.party_id,
    )
    assert context.active_encounter_id is None


def test_context_payload_is_json_serializable(db_connection: Connection, f: Fixture) -> None:
    context = assemble_npc_conversation_context(
        db_connection,
        npc_entity_id=f.npc_id,
        campaign_id=f.campaign_id,
        timeline_id=f.timeline_id,
        expected_world_id=f.world_id,
        requesting_character_id=f.pc_id,
        requesting_party_id=f.party_id,
    )
    json.dumps(context.as_prompt_payload())  # must not raise


@pytest.fixture
def committed(postgres_engine: Engine) -> Iterator[Fixture]:
    with postgres_engine.begin() as connection:
        fixture = Fixture(connection, f"ai-npc-commit-{uuid.uuid4().hex[:8]}")
        fixture.agent_id = make_agent(connection)
        fixture.assignment_id = make_agent_assignment(
            connection, fixture.agent_id, fixture.campaign_id, fixture.npc_id
        )
    yield fixture
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        delete_campaign_security_rows(cleanup, fixture.campaign_id)
        cleanup_committed_ai_world(
            cleanup,
            world_id=fixture.world_id,
            campaign_id=fixture.campaign_id,
            agent_id=fixture.agent_id,
        )


def test_public_reveal_is_auto_approved_and_applied(
    postgres_engine: Engine, committed: Fixture
) -> None:
    result = npc_turn(
        postgres_engine,
        user_id=committed.interactor_id,
        campaign_id=committed.campaign_id,
        agent_assignment_id=committed.assignment_id,
        requesting_character_id=committed.pc_id,
        requesting_party_id=committed.party_id,
        player_message="Tell me something about yourself.",
        provider=FakeAiProvider(
            dialogue="I used to be an adventurer.", reveal_first_candidate=True
        ),
        timeline_id=committed.timeline_id,
        expected_world_id=committed.world_id,
        world_time_id=committed.world_time_id,
    )

    assert result.dialogue == "I used to be an adventurer."
    assert result.ai_proposed_change_id is not None
    assert result.proposal_status == "applied"
    assert result.applied_event_id is not None
    _assert_reveal_attribution(
        postgres_engine,
        event_id=result.applied_event_id,
        campaign_id=committed.campaign_id,
        actor_user_id=committed.interactor_id,
    )

    with postgres_engine.connect() as verify:
        aware = verify.execute(
            text("""
                SELECT count(*) FROM campaign.party_knowledge
                WHERE timeline_id = :t AND party_id = :p AND knowledge_item_id = :k
            """),
            {"t": committed.timeline_id, "p": committed.party_id, "k": committed.secret_id},
        ).scalar()
        assert aware == 1


def test_review_rejects_a_proposal_from_a_different_campaign(
    postgres_engine: Engine, committed: Fixture
) -> None:
    """A GM authorized (`canon.edit`) for one campaign must not be able to
    review/apply a pending proposal belonging to a different campaign,
    merely by naming its `ai_proposed_change_id` — see `ProposedChangeNot
    FoundError`'s own docstring for the confused-deputy risk this closes."""
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE knowledge.knowledge_items SET sensitivity = 'secret' "
                "WHERE knowledge_item_id = :k"
            ),
            {"k": committed.secret_id},
        )
        other_campaign_id = make_active_campaign(
            connection, committed.timeline_id, "Other Campaign"
        )
        reviewer_user_id = make_gm_reviewer(
            connection, other_campaign_id, "Cross-Campaign Reviewer"
        )

    result = npc_turn(
        postgres_engine,
        user_id=committed.interactor_id,
        campaign_id=committed.campaign_id,
        agent_assignment_id=committed.assignment_id,
        requesting_character_id=committed.pc_id,
        requesting_party_id=committed.party_id,
        player_message="Tell me a secret.",
        provider=FakeAiProvider(dialogue="Perhaps another time.", reveal_first_candidate=True),
        timeline_id=committed.timeline_id,
        expected_world_id=committed.world_id,
        world_time_id=committed.world_time_id,
    )
    assert result.ai_proposed_change_id is not None

    with pytest.raises(ProposedChangeNotFoundError):
        review_proposed_change(
            postgres_engine,
            ai_proposed_change_id=result.ai_proposed_change_id,
            campaign_id=other_campaign_id,
            reviewer_user_id=reviewer_user_id,
            decision="approve",
        )

    with postgres_engine.connect() as verify:
        status = verify.execute(
            text("SELECT status FROM ai.proposed_changes WHERE ai_proposed_change_id = :id"),
            {"id": result.ai_proposed_change_id},
        ).scalar()
        assert status == "pending"

    with postgres_engine.begin() as cleanup:
        cleanup.execute(
            text("DELETE FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": other_campaign_id},
        )
        delete_reviewer(cleanup, reviewer_user_id)


def test_secret_reveal_requires_approval_and_review_applies_it(
    postgres_engine: Engine, committed: Fixture
) -> None:
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE knowledge.knowledge_items SET sensitivity = 'secret' "
                "WHERE knowledge_item_id = :k"
            ),
            {"k": committed.secret_id},
        )
        reviewer_user_id = make_gm_reviewer(connection, committed.campaign_id, "Reviewer")

    result = npc_turn(
        postgres_engine,
        user_id=committed.interactor_id,
        campaign_id=committed.campaign_id,
        agent_assignment_id=committed.assignment_id,
        requesting_character_id=committed.pc_id,
        requesting_party_id=committed.party_id,
        player_message="Tell me a secret.",
        provider=FakeAiProvider(dialogue="Perhaps another time.", reveal_first_candidate=True),
        timeline_id=committed.timeline_id,
        expected_world_id=committed.world_id,
        world_time_id=committed.world_time_id,
    )

    assert result.proposal_status == "pending"
    assert result.applied_event_id is None
    assert result.ai_proposed_change_id is not None

    with postgres_engine.connect() as verify:
        aware = verify.execute(
            text("""
                SELECT count(*) FROM campaign.party_knowledge
                WHERE timeline_id = :t AND party_id = :p AND knowledge_item_id = :k
            """),
            {"t": committed.timeline_id, "p": committed.party_id, "k": committed.secret_id},
        ).scalar()
        assert aware == 0

    review = review_proposed_change(
        postgres_engine,
        ai_proposed_change_id=result.ai_proposed_change_id,
        campaign_id=committed.campaign_id,
        reviewer_user_id=reviewer_user_id,
        decision="approve",
    )
    assert review.status == "applied"
    assert review.applied_event_id is not None
    _assert_reveal_attribution(
        postgres_engine,
        event_id=review.applied_event_id,
        campaign_id=committed.campaign_id,
        actor_user_id=reviewer_user_id,
    )

    with postgres_engine.connect() as verify:
        aware = verify.execute(
            text("""
                SELECT count(*) FROM campaign.party_knowledge
                WHERE timeline_id = :t AND party_id = :p AND knowledge_item_id = :k
            """),
            {"t": committed.timeline_id, "p": committed.party_id, "k": committed.secret_id},
        ).scalar()
        assert aware == 1

    with postgres_engine.begin() as cleanup:
        delete_reviewer(cleanup, reviewer_user_id)


def test_rejecting_a_proposal_leaves_canonical_state_unchanged(
    postgres_engine: Engine, committed: Fixture
) -> None:
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE knowledge.knowledge_items SET sensitivity = 'secret' WHERE knowledge_item_id = :k"
            ),
            {"k": committed.secret_id},
        )
        reviewer_user_id = make_gm_reviewer(connection, committed.campaign_id, "Reviewer")

    result = npc_turn(
        postgres_engine,
        user_id=committed.interactor_id,
        campaign_id=committed.campaign_id,
        agent_assignment_id=committed.assignment_id,
        requesting_character_id=committed.pc_id,
        requesting_party_id=committed.party_id,
        player_message="Tell me a secret.",
        provider=FakeAiProvider(dialogue="Perhaps another time.", reveal_first_candidate=True),
        timeline_id=committed.timeline_id,
        expected_world_id=committed.world_id,
        world_time_id=committed.world_time_id,
    )
    assert result.ai_proposed_change_id is not None

    review = review_proposed_change(
        postgres_engine,
        ai_proposed_change_id=result.ai_proposed_change_id,
        campaign_id=committed.campaign_id,
        reviewer_user_id=reviewer_user_id,
        decision="reject",
    )
    assert review.status == "rejected"
    assert review.applied_event_id is None

    with postgres_engine.connect() as verify:
        aware = verify.execute(
            text("""
                SELECT count(*) FROM campaign.party_knowledge
                WHERE timeline_id = :t AND party_id = :p AND knowledge_item_id = :k
            """),
            {"t": committed.timeline_id, "p": committed.party_id, "k": committed.secret_id},
        ).scalar()
        assert aware == 0
        status = verify.execute(
            text("SELECT status FROM ai.proposed_changes WHERE ai_proposed_change_id = :id"),
            {"id": result.ai_proposed_change_id},
        ).scalar()
        assert status == "rejected"

    with postgres_engine.begin() as cleanup:
        delete_reviewer(cleanup, reviewer_user_id)
