"""The origin-aware disclosure predicate (P15-C16-S01-T02, acceptance cases P1-P9).

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §3.3 and §6.2, as amended by Amendment K (§4.4,
OD-C16-1 option (a)). `dnd_ai.queries.effect_disclosure` is evaluated on synthetic rows inside the rolled-back test
transaction: effects inserted directly, attributions recorded in the same transaction (A3), campaigns A and B on one
timeline and campaign C on a branch of it. A retained row the application could no longer write (an unregistered
code) is inserted with triggers bypassed, as a pre-revision-159 row exists.

- P1 effect visibility for every class x attribution (none, A, B) x caller (A, B, C).
- P2 an unregistered code is withheld from everyone.
- P3 a mechanical effect without attribution, on A's event or a campaign-less event, is withheld from everyone.
- P4 event visibility (and shape) for no effects, mechanical-only, knowledge-only, narrative+knowledge, mixed and
  all-withheld events.
- P5 full visibility (the correction gate).
- P6 world-level visibility.
- P7 the fragments filter inside a statement, before LIMIT and count(*).
- P8 knowledge follows option (a): unattributed is withheld, attributed to A is A's only, world level ignores it.
- P9 the fragments only narrow: a statement's own exclusions (draft, deny) stay excluded, and a fragment is one
  parenthesized expression, so AND-ing it cannot change the statement's precedence.
"""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, text

from dnd_ai.queries.effect_disclosure import (
    SHAPE_CAMPAIGN_SCOPED,
    SHAPE_MIXED,
    SHAPE_NARRATIVE,
    disclosure_params,
    effect_visible_sql,
    event_fully_visible_sql,
    event_shape_sql,
    event_visible_sql,
    event_world_visible_sql,
)
from tests.factories import (
    make_campaign,
    make_character,
    make_event,
    make_event_effect,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

MECHANICAL = "current_hit_points"
KNOWLEDGE = "awareness_level"
NARRATIVE = "current_location_id"
UNREGISTERED = "retained_unregistered_code"


@dataclass
class Setting:
    c: Connection
    world: uuid.UUID
    timeline: uuid.UUID
    t0: uuid.UUID
    a: uuid.UUID
    b: uuid.UUID
    branch_c: uuid.UUID
    subject: uuid.UUID

    def event(
        self, campaign: uuid.UUID | None, *, name: str = "E", status: str = "recorded"
    ) -> uuid.UUID:
        return make_event(
            self.c,
            self.world,
            self.timeline,
            self.t0,
            campaign_id=campaign,
            name=name,
            event_status_code=status,
        )

    def effect(
        self, event: uuid.UUID, code: str, attribute_to: uuid.UUID | None = None
    ) -> uuid.UUID:
        effect = make_event_effect(
            self.c, event, target_entity_id=self.subject, target_component=code
        )
        if attribute_to is not None:
            self.c.execute(
                text("""
                    INSERT INTO campaign.event_effect_attributions
                        (event_effect_id, event_id, campaign_id, effect_attribution_basis_id)
                    VALUES (:e, :ev, :c, (SELECT effect_attribution_basis_id
                                          FROM campaign.effect_attribution_bases
                                          WHERE code = 'authorized_at_write'))
                """),
                {"e": effect, "ev": event, "c": attribute_to},
            )
        return effect

    def retained(self, event: uuid.UUID, code: str) -> uuid.UUID:
        """A row in a shape the application can no longer write, inserted with triggers and keys bypassed."""
        self.c.execute(text("SET LOCAL session_replication_role = replica"))
        effect = self.c.execute(
            text("""
                INSERT INTO narrative.event_effects (event_id, target_entity_id, target_component)
                VALUES (:ev, :t, :code) RETURNING event_effect_id
            """),
            {"ev": event, "t": self.subject, "code": code},
        ).scalar_one()
        self.c.execute(text("SET LOCAL session_replication_role = origin"))
        assert isinstance(effect, uuid.UUID)
        return effect

    def effect_visible(self, effect: uuid.UUID, campaign: uuid.UUID) -> bool:
        return bool(
            self.c.execute(
                text(
                    f"SELECT {effect_visible_sql('e')} FROM narrative.event_effects e "
                    "WHERE e.event_effect_id = :id"
                ),
                {"id": effect, **disclosure_params(campaign)},
            ).scalar_one()
        )

    def _event_scalar(self, fragment: str, event: uuid.UUID, campaign: uuid.UUID | None) -> object:
        params: dict[str, object] = {"id": event}
        if campaign is not None:
            params.update(disclosure_params(campaign))
        return self.c.execute(
            text(f"SELECT {fragment} FROM narrative.events ev WHERE ev.event_id = :id"), params
        ).scalar_one()

    def visible(self, event: uuid.UUID, campaign: uuid.UUID) -> bool:
        return bool(self._event_scalar(event_visible_sql("ev"), event, campaign))

    def fully(self, event: uuid.UUID, campaign: uuid.UUID) -> bool:
        return bool(self._event_scalar(event_fully_visible_sql("ev"), event, campaign))

    def world_visible(self, event: uuid.UUID) -> bool:
        return bool(self._event_scalar(event_world_visible_sql("ev"), event, None))

    def shape(self, event: uuid.UUID, campaign: uuid.UUID) -> object:
        return self._event_scalar(event_shape_sql("ev"), event, campaign)

    def visible_to(self, event: uuid.UUID) -> set[str]:
        return {name for name, cid in self.callers() if self.visible(event, cid)}

    def callers(self) -> Iterable[tuple[str, uuid.UUID]]:
        return (("A", self.a), ("B", self.b), ("C", self.branch_c))


@pytest.fixture
def s(db_connection: Connection) -> Setting:
    c = db_connection
    world = make_world(c, f"disc-{uuid.uuid4().hex[:8]}")
    timeline = make_timeline(c, world, is_primary=True)
    t0 = make_world_time(c, world, 10)
    branch = make_timeline(
        c,
        world,
        "Branch",
        parent_timeline_id=timeline,
        branch_world_time_id=make_world_time(c, world, 20),
    )
    return Setting(
        c=c,
        world=world,
        timeline=timeline,
        t0=t0,
        a=make_campaign(c, timeline, "A"),
        b=make_campaign(c, timeline, "B"),
        branch_c=make_campaign(c, branch, "C"),
        subject=make_character(c, world, name="Subject"),
    )


# --- P1 ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("code", [MECHANICAL, KNOWLEDGE, NARRATIVE])
def test_p1_effect_visibility_by_class_attribution_and_caller(s: Setting, code: str) -> None:
    unattributed = s.effect(s.event(s.a), code)
    of_a = s.effect(e_a := s.event(s.a), code, attribute_to=None if code == NARRATIVE else s.a)
    of_b = s.effect(s.event(s.b), code, attribute_to=None if code == NARRATIVE else s.b)
    assert e_a

    def seen(effect: uuid.UUID) -> set[str]:
        return {name for name, cid in s.callers() if s.effect_visible(effect, cid)}

    if code == NARRATIVE:
        # Released by classification: no attribution needed, every campaign on or branched from the timeline.
        assert seen(unattributed) == seen(of_a) == seen(of_b) == {"A", "B", "C"}
    else:
        assert seen(unattributed) == set()
        assert seen(of_a) == {"A"}
        assert seen(of_b) == {"B"}


# --- P2, P3 -----------------------------------------------------------------------------------------


def test_p2_an_unregistered_code_is_withheld_from_everyone(s: Setting) -> None:
    event = s.event(s.a)
    effect = s.retained(event, UNREGISTERED)
    assert {name for name, cid in s.callers() if s.effect_visible(effect, cid)} == set()
    assert s.visible_to(event) == set()
    assert not s.world_visible(event)


def test_p3_an_unattributed_mechanical_effect_is_withheld_on_campaign_and_campaign_less_events(
    s: Setting,
) -> None:
    for event in (s.event(s.a), s.event(None)):
        effect = s.effect(event, MECHANICAL)
        assert not s.effect_visible(effect, s.a)
        assert not s.effect_visible(effect, s.b)
        assert s.visible_to(event) == set()


# --- P4 ---------------------------------------------------------------------------------------------


def test_p4_event_visibility_and_shape(s: Setting) -> None:
    empty = s.event(s.a)
    assert s.visible_to(empty) == {"A", "B", "C"}
    assert s.shape(empty, s.a) == SHAPE_NARRATIVE

    mechanical_only = s.event(s.a)
    s.effect(mechanical_only, MECHANICAL, attribute_to=s.a)
    assert s.visible_to(mechanical_only) == {"A"}
    assert s.shape(mechanical_only, s.a) == SHAPE_CAMPAIGN_SCOPED

    knowledge_only = s.event(s.a)
    s.effect(knowledge_only, KNOWLEDGE, attribute_to=s.a)
    assert s.visible_to(knowledge_only) == {"A"}
    assert s.shape(knowledge_only, s.a) == SHAPE_CAMPAIGN_SCOPED

    narrative_and_knowledge = s.event(s.a)
    s.effect(narrative_and_knowledge, NARRATIVE)
    s.effect(narrative_and_knowledge, KNOWLEDGE, attribute_to=s.a)
    assert s.visible_to(narrative_and_knowledge) == {"A", "B", "C"}
    assert s.shape(narrative_and_knowledge, s.a) == SHAPE_MIXED
    # B sees it through the narrative part only.
    assert s.shape(narrative_and_knowledge, s.b) == SHAPE_NARRATIVE

    mixed = s.event(s.a)
    s.effect(mixed, NARRATIVE)
    s.effect(mixed, MECHANICAL, attribute_to=s.a)
    assert s.visible_to(mixed) == {"A", "B", "C"}
    assert s.shape(mixed, s.a) == SHAPE_MIXED
    assert s.shape(mixed, s.b) == SHAPE_NARRATIVE

    all_withheld = s.event(s.a)
    s.effect(all_withheld, MECHANICAL)
    s.effect(all_withheld, KNOWLEDGE)
    s.retained(all_withheld, UNREGISTERED)
    assert s.visible_to(all_withheld) == set()


# --- P5 ---------------------------------------------------------------------------------------------


def test_p5_full_visibility_is_the_correction_gate(s: Setting) -> None:
    mixed = s.event(s.a)
    s.effect(mixed, NARRATIVE)
    s.effect(mixed, MECHANICAL, attribute_to=s.a)
    s.effect(mixed, KNOWLEDGE, attribute_to=s.a)
    assert s.fully(mixed, s.a)
    assert not s.fully(mixed, s.b)
    assert not s.fully(mixed, s.branch_c)

    partly_withheld = s.event(s.a)
    s.effect(partly_withheld, NARRATIVE)
    s.effect(partly_withheld, MECHANICAL, attribute_to=s.a)
    s.effect(partly_withheld, MECHANICAL)  # no attribution
    assert s.visible(partly_withheld, s.a)
    assert not s.fully(partly_withheld, s.a)
    assert not s.fully(partly_withheld, s.b)

    unregistered = s.event(s.a)
    s.effect(unregistered, MECHANICAL, attribute_to=s.a)
    s.retained(unregistered, UNREGISTERED)
    assert not s.fully(unregistered, s.a)

    empty = s.event(s.a)
    assert s.fully(empty, s.a) and s.fully(empty, s.b)


# --- P6 ---------------------------------------------------------------------------------------------


def test_p6_world_level_visibility(s: Setting) -> None:
    assert s.world_visible(s.event(s.a))

    with_narrative = s.event(s.a)
    s.effect(with_narrative, NARRATIVE)
    s.effect(with_narrative, MECHANICAL, attribute_to=s.a)
    assert s.world_visible(with_narrative)

    mechanical_only = s.event(s.a)
    s.effect(mechanical_only, MECHANICAL, attribute_to=s.a)
    assert not s.world_visible(mechanical_only)


# --- P7 ---------------------------------------------------------------------------------------------


def test_p7_the_fragments_filter_before_limit_and_count(s: Setting) -> None:
    # In name order, B can see only the events marked True; the withheld ones sort first.
    plan = [
        ("e1", False),
        ("e2", False),
        ("e3", True),
        ("e4", False),
        ("e5", True),
        ("e6", True),
    ]
    ids = []
    for name, visible_to_b in plan:
        event = s.event(s.a, name=name)
        s.effect(
            event,
            NARRATIVE if visible_to_b else MECHANICAL,
            attribute_to=None if visible_to_b else s.a,
        )
        ids.append(event)

    statement = f"""
        SELECT ce.canonical_name FROM narrative.events ev
        JOIN core.entities ce ON ce.entity_id = ev.event_id
        WHERE ev.event_id = ANY(CAST(:ids AS uuid[])) AND {event_visible_sql("ev")}
        ORDER BY ce.canonical_name
    """
    params = {"ids": [str(i) for i in ids], **disclosure_params(s.b)}
    first_page = s.c.execute(text(statement + " LIMIT 2"), params).scalars().all()
    assert first_page == ["e3", "e5"]  # a filter applied after LIMIT 2 would return nothing
    counted = s.c.execute(
        text(
            "SELECT count(*) FROM narrative.events ev "
            f"WHERE ev.event_id = ANY(CAST(:ids AS uuid[])) AND {event_visible_sql('ev')}"
        ),
        params,
    ).scalar_one()
    assert counted == 3
    assert s.c.execute(text(statement), {**params, **disclosure_params(s.a)}).scalars().all() == [
        name for name, _ in plan
    ]


# --- P8 ---------------------------------------------------------------------------------------------


def test_p8_knowledge_follows_option_a(s: Setting) -> None:
    unattributed = s.effect(e1 := s.event(s.a), KNOWLEDGE)
    assert not s.effect_visible(unattributed, s.a)
    assert not s.effect_visible(unattributed, s.b)
    assert s.visible_to(e1) == set()

    attributed = s.effect(e2 := s.event(s.a), KNOWLEDGE, attribute_to=s.a)
    assert s.effect_visible(attributed, s.a)
    assert not s.effect_visible(attributed, s.b)
    assert not s.effect_visible(attributed, s.branch_c)
    assert s.visible_to(e2) == {"A"}

    # World level ignores knowledge effects.
    assert not s.world_visible(e2)


# --- P9 ---------------------------------------------------------------------------------------------


def test_p9_the_fragments_only_narrow(s: Setting) -> None:
    visible = s.event(s.a, name="visible")
    s.effect(visible, MECHANICAL, attribute_to=s.a)
    draft = s.event(s.a, name="draft", status="draft")
    s.effect(draft, MECHANICAL, attribute_to=s.a)
    denied = s.event(s.a, name="denied")
    s.effect(denied, NARRATIVE)
    ids = [str(visible), str(draft), str(denied)]

    for fragment in (
        event_visible_sql("ev"),
        event_fully_visible_sql("ev"),
        event_world_visible_sql("ev"),
    ):
        rows = (
            s.c.execute(
                text(f"""
                SELECT ce.canonical_name FROM narrative.events ev
                JOIN core.entities ce ON ce.entity_id = ev.event_id
                JOIN narrative.event_statuses es ON es.event_status_id = ev.event_status_id
                WHERE ev.event_id = ANY(CAST(:ids AS uuid[]))
                  AND es.code <> 'draft'
                  AND NOT (ev.event_id = ANY(CAST(:denied AS uuid[])))
                  AND {fragment}
            """),
                {"ids": ids, "denied": [str(denied)], **disclosure_params(s.a)},
            )
            .scalars()
            .all()
        )
        assert "draft" not in rows and "denied" not in rows, (fragment, rows)
        # One parenthesized expression: a statement already false stays false.
        assert (
            s.c.execute(
                text(f"SELECT count(*) FROM narrative.events ev WHERE false AND {fragment}"),
                disclosure_params(s.a),
            ).scalar_one()
            == 0
        )
    assert (
        s.c.execute(
            text(
                f"SELECT count(*) FROM narrative.event_effects e WHERE false AND {effect_visible_sql('e')}"
            ),
            disclosure_params(s.a),
        ).scalar_one()
        == 0
    )


def test_an_alias_must_be_a_plain_identifier() -> None:
    for bad in ("ev; DROP TABLE x", "Ev", "1ev", "ev.x", ""):
        with pytest.raises(ValueError):
            event_visible_sql(bad)
