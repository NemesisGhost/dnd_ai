"""Alias correlation in the disclosure fragments (P15-C16-S01-T02, correction of review finding C16-T02-F1).

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §10.8. The fragments interpolate the caller's row
alias. Before the correction their internal aliases were fixed names (`attr`, `r`, `k`, `dvx_e`, `dvx_v`, `dfx_w`,
`dwx_e`, `dwx_n`, `dsx_s`, `dsx_n`), so a valid caller alias equal to one of them turned a correlation into a
self-comparison: with the effect aliased `attr`, an unattributed effect read as visible whenever any other effect was
attributed to the campaign. The correction derives every internal alias from the alias it correlates with
(`<alias>__<role>`), so no internal alias can equal it at any nesting depth; caller aliases are capped in length so
PostgreSQL's identifier truncation cannot make two names equal.

- Luna's exact regression: an effect aliased `attr` without attribution, beside a sibling attributed to A, stays
  invisible to A; the sibling (positive control) is visible.
- Every former internal alias, and names shaped like the new derived ones, give exactly the results of an ordinary
  alias for every fragment (effect, event, full, world, shape), over events chosen so that a broken correlation
  changes an answer.
- An over-long alias is rejected clearly.
"""

import uuid
from dataclasses import dataclass

import pytest
from sqlalchemy import Connection, text

from dnd_ai.queries.effect_disclosure import (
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

# Every internal alias the uncorrected module used, plus names shaped like the corrected module's derived aliases.
_FORMER_INTERNAL = ("attr", "r", "k", "dvx_e", "dvx_v", "dfx_w", "dwx_e", "dwx_n", "dsx_s", "dsx_n")
_DERIVED_SHAPED = ("e__attr", "e__class", "ev__vis", "ev__vis__attr", "ev__any", "x__")
_ALIASES = (*_FORMER_INTERNAL, *_DERIVED_SHAPED)


@dataclass
class Rows:
    a: uuid.UUID
    b: uuid.UUID
    unattributed: uuid.UUID
    attributed_sibling: uuid.UUID
    events: dict[str, uuid.UUID]
    effects: list[uuid.UUID]


def _attribute(c: Connection, effect: uuid.UUID, event: uuid.UUID, campaign: uuid.UUID) -> None:
    c.execute(
        text("""
            INSERT INTO campaign.event_effect_attributions
                (event_effect_id, event_id, campaign_id, effect_attribution_basis_id)
            VALUES (:e, :ev, :c, (SELECT effect_attribution_basis_id FROM campaign.effect_attribution_bases
                                  WHERE code = 'authorized_at_write'))
        """),
        {"e": effect, "ev": event, "c": campaign},
    )


@pytest.fixture
def rows(db_connection: Connection) -> Rows:
    c = db_connection
    world = make_world(c, f"alias-{uuid.uuid4().hex[:8]}")
    timeline = make_timeline(c, world, is_primary=True)
    t0 = make_world_time(c, world, 10)
    a = make_campaign(c, timeline, "A")
    b = make_campaign(c, timeline, "B")
    subject = make_character(c, world, name="Subject")

    def event(name: str) -> uuid.UUID:
        return make_event(c, world, timeline, t0, campaign_id=a, name=name)

    def effect(ev: uuid.UUID, code: str, attributed: bool = False) -> uuid.UUID:
        eff = make_event_effect(c, ev, target_entity_id=subject, target_component=code)
        if attributed:
            _attribute(c, eff, ev, a)
        return eff

    # Luna's case: one event, an unattributed mechanical effect beside a sibling attributed to A.
    luna = event("luna")
    unattributed = effect(luna, "current_hit_points")
    sibling = effect(luna, "current_hit_points", attributed=True)
    # Events whose answers a self-correlated fragment would change.
    withheld_only = event(
        "withheld_only"
    )  # only an unattributed effect: invisible, not full, not world
    w = effect(withheld_only, "condition_id")
    narrative_only = event("narrative_only")  # visible to all, world-visible, shape narrative
    n = effect(narrative_only, "current_location_id")
    mixed = event("mixed")  # A: mixed; B: narrative
    m1 = effect(mixed, "current_location_id")
    m2 = effect(mixed, "awareness_level", attributed=True)
    scoped = event("scoped")  # A only, shape campaign_scoped, not world-visible
    s1 = effect(scoped, "item_state", attributed=True)
    empty = event("empty")
    return Rows(
        a=a,
        b=b,
        unattributed=unattributed,
        attributed_sibling=sibling,
        events={
            "luna": luna,
            "withheld_only": withheld_only,
            "narrative_only": narrative_only,
            "mixed": mixed,
            "scoped": scoped,
            "empty": empty,
        },
        effects=[unattributed, sibling, w, n, m1, m2, s1],
    )


def _effect_answers(
    c: Connection, alias: str, rows: Rows, campaign: uuid.UUID
) -> dict[uuid.UUID, bool]:
    result = c.execute(
        text(
            f"SELECT {alias}.event_effect_id, {effect_visible_sql(alias)} "
            f"FROM narrative.event_effects {alias} WHERE {alias}.event_effect_id = ANY(CAST(:ids AS uuid[]))"
        ),
        {"ids": [str(e) for e in rows.effects], **disclosure_params(campaign)},
    ).all()
    return {r[0]: bool(r[1]) for r in result}


def _event_answers(
    c: Connection, alias: str, rows: Rows, campaign: uuid.UUID
) -> dict[str, tuple[object, ...]]:
    result = c.execute(
        text(f"""
            SELECT {alias}.event_id, {event_visible_sql(alias)}, {event_fully_visible_sql(alias)},
                   {event_world_visible_sql(alias)}, {event_shape_sql(alias)}
            FROM narrative.events {alias} WHERE {alias}.event_id = ANY(CAST(:ids AS uuid[]))
        """),
        {"ids": [str(e) for e in rows.events.values()], **disclosure_params(campaign)},
    ).all()
    by_id = {r[0]: tuple(r[1:]) for r in result}
    return {name: by_id[event] for name, event in rows.events.items()}


def test_luna_regression_an_effect_aliased_attr_without_attribution_stays_invisible(
    db_connection: Connection, rows: Rows
) -> None:
    answers = _effect_answers(db_connection, "attr", rows, rows.a)
    assert answers[rows.unattributed] is False
    assert answers[rows.attributed_sibling] is True  # positive control


def test_the_reference_answers_are_the_policy(db_connection: Connection, rows: Rows) -> None:
    """The ordinary-alias answers the collision cases are compared with, pinned to the policy."""
    a = _event_answers(db_connection, "ev", rows, rows.a)
    b = _event_answers(db_connection, "ev", rows, rows.b)
    #                 visible, fully, world, shape
    assert a["withheld_only"] == (False, False, False, "narrative")
    assert a["luna"] == (True, False, False, "campaign_scoped")
    assert b["luna"] == (False, False, False, "narrative")
    assert a["narrative_only"] == b["narrative_only"] == (True, True, True, "narrative")
    assert a["mixed"] == (True, True, True, "mixed")
    assert b["mixed"] == (True, False, True, "narrative")
    assert a["scoped"] == (True, True, False, "campaign_scoped")
    assert b["scoped"] == (False, False, False, "narrative")
    assert a["empty"] == b["empty"] == (True, True, True, "narrative")


@pytest.mark.parametrize("alias", _ALIASES)
def test_every_alias_gives_the_ordinary_aliass_answers(
    db_connection: Connection, rows: Rows, alias: str
) -> None:
    for campaign in (rows.a, rows.b):
        assert _effect_answers(db_connection, alias, rows, campaign) == _effect_answers(
            db_connection, "e", rows, campaign
        )
        assert _event_answers(db_connection, alias, rows, campaign) == _event_answers(
            db_connection, "ev", rows, campaign
        )


def test_an_over_long_alias_is_rejected() -> None:
    with pytest.raises(ValueError, match="alias"):
        effect_visible_sql("a" * 41)
    assert effect_visible_sql("a" * 40)
