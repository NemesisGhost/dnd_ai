"""Effect-code registry and origin attributions, schema rules (P15-C16-S01-T01, acceptance cases E2, E4, E5, E7).

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §3.1, §3.2 and §6.1. Revision 159 stages the
registry and `campaign.event_effect_attributions`; no application path writes an attribution yet, so every row here
is inserted by the test inside the rolled-back test transaction, the one transaction that also writes the effect
(A3). Each refused statement runs in its own savepoint. A3's transaction identity (E6) is tested in
test_effect_attribution_transaction_identity.py; the upgrade over a retained code (E4), grants (E7) and the
downgrade (E8) need committed rows and run on a throwaway database in test_effect_classification_migration.py.

- E2: the registry holds exactly `EFFECT_COMPONENT_CLASSES`, 9/17/10 by class (8/17/10 at revision 159; +1 mechanical code at revision 165); the class lookup has three codes and
  the basis lookup only `authorized_at_write`.
- E4: a new effect row with an unregistered code is refused by the registry foreign key; a registered one is
  accepted.
- E5 (A2): an attribution for a narrative effect, for a campaign other than the event's, or on a campaign-less
  event is refused; a mechanical effect of the attribution's own campaign is accepted. Since Amendment K
  (OD-C16-1 option (a), S01-T01-K) a knowledge effect of the attribution's own campaign is accepted too; it was
  refused at T01 (deviation D-4). The knowledge cases are in test_effect_knowledge_attribution.py.
- E7 (A1, A4): updating or deleting an attribution or a registry row is refused for the migration owner (trigger)
  and the application role (privilege); the application role cannot insert a registry row. An attributed effect
  cannot be deleted (A6). The authorizing user's deletion is the one permitted change (ON DELETE SET NULL).
"""

import uuid
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from dnd_ai.domain.effect_classes import (
    AUTHORIZED_AT_WRITE,
    CAMPAIGN_MECHANICAL,
    EFFECT_COMPONENT_CLASSES,
    SHARED_KNOWLEDGE,
    SHARED_NARRATIVE,
)
from tests.factories import (
    make_campaign,
    make_character,
    make_event,
    make_event_effect,
    make_timeline,
    make_user,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database

_ATTRIBUTIONS = "campaign.event_effect_attributions"
_REGISTRY = "campaign.effect_component_classes"
_BASIS = (
    "(SELECT effect_attribution_basis_id FROM campaign.effect_attribution_bases "
    f"WHERE code = '{AUTHORIZED_AT_WRITE}')"
)


@dataclass
class Setting:
    a: uuid.UUID
    b: uuid.UUID
    character: uuid.UUID
    user: uuid.UUID
    event_a: uuid.UUID
    event_none: uuid.UUID
    hp_a: uuid.UUID
    hp_none: uuid.UUID
    narrative_a: uuid.UUID
    knowledge_a: uuid.UUID


@pytest.fixture
def s(db_connection: Connection) -> Setting:
    c = db_connection
    world = make_world(c, f"ec-{uuid.uuid4().hex[:8]}")
    timeline = make_timeline(c, world, is_primary=True)
    t0 = make_world_time(c, world, 10)
    a = make_campaign(c, timeline, "A")
    b = make_campaign(c, timeline, "B")
    character = make_character(c, world, name="Subject")
    event_a = make_event(c, world, timeline, t0, campaign_id=a)
    event_none = make_event(c, world, timeline, t0)
    return Setting(
        a=a,
        b=b,
        character=character,
        user=make_user(c, "Authorizer"),
        event_a=event_a,
        event_none=event_none,
        hp_a=make_event_effect(
            c,
            event_a,
            target_entity_id=character,
            target_component="current_hit_points",
            new_value=5,
        ),
        hp_none=make_event_effect(
            c,
            event_none,
            target_entity_id=character,
            target_component="current_hit_points",
            new_value=5,
        ),
        narrative_a=make_event_effect(
            c, event_a, target_entity_id=character, target_component="current_location_id"
        ),
        knowledge_a=make_event_effect(
            c, event_a, target_entity_id=character, target_component="awareness_level"
        ),
    )


def _refused(c: Connection, fragment: str, action: Any) -> None:
    """`action(c)` fails inside a savepoint with an error containing `fragment`; the outer transaction survives."""
    savepoint = c.begin_nested()
    with pytest.raises(DBAPIError) as exc:
        action(c)
    savepoint.rollback()
    assert fragment in str(exc.value), exc.value


def _attribute(
    c: Connection,
    effect: uuid.UUID,
    event: uuid.UUID,
    campaign: uuid.UUID,
    user: uuid.UUID | None = None,
) -> uuid.UUID:
    value = c.execute(
        text(f"""
            INSERT INTO {_ATTRIBUTIONS}
                (event_effect_id, event_id, campaign_id, effect_attribution_basis_id, authorized_by_user_id)
            VALUES (:effect, :event, :campaign, {_BASIS}, :user)
            RETURNING event_effect_attribution_id
        """),
        {"effect": effect, "event": event, "campaign": campaign, "user": user},
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


def _as_app(statement: str, params: dict[str, Any] | None = None) -> Any:
    def action(c: Connection) -> None:
        c.execute(text("SET LOCAL ROLE app_read_write"))
        c.execute(text(statement), params or {})

    return action


# --- E2 ---------------------------------------------------------------------------------------------


def test_e2_the_registry_is_exactly_the_mirror_with_three_classes_and_one_basis(
    db_connection: Connection,
) -> None:
    rows = db_connection.execute(
        text(f"""
            SELECT r.target_component, c.code
            FROM {_REGISTRY} r JOIN campaign.effect_classes c ON c.effect_class_id = r.effect_class_id
        """)
    ).all()
    assert {str(r[0]): str(r[1]) for r in rows} == dict(EFFECT_COMPONENT_CLASSES)
    assert (
        len(rows) == 36
    )  # 35 from revision 159 + `temporary_hit_points` (revision 165, P15-C20-S01-T01)
    by_class: dict[str, int] = {}
    for _code, effect_class in rows:
        by_class[str(effect_class)] = by_class.get(str(effect_class), 0) + 1
    assert by_class == {CAMPAIGN_MECHANICAL: 9, SHARED_NARRATIVE: 17, SHARED_KNOWLEDGE: 10}
    classes = db_connection.execute(
        text("SELECT code FROM campaign.effect_classes ORDER BY sort_order")
    ).scalars()
    assert list(classes) == [CAMPAIGN_MECHANICAL, SHARED_NARRATIVE, SHARED_KNOWLEDGE]
    bases = db_connection.execute(
        text("SELECT code FROM campaign.effect_attribution_bases")
    ).scalars()
    assert list(bases) == [AUTHORIZED_AT_WRITE]


# --- E4 ---------------------------------------------------------------------------------------------


def test_e4_a_new_effect_with_an_unregistered_code_is_refused(
    db_connection: Connection, s: Setting
) -> None:
    for code in ("status", "unclassified", "current_hit_point"):
        _refused(
            db_connection,
            "fk_event_effects_target_component",
            lambda c, code=code: make_event_effect(
                c, s.event_a, target_entity_id=s.character, target_component=code
            ),
        )
    # Re-keying an existing row to an unregistered code is a new write as well.
    _refused(
        db_connection,
        "fk_event_effects_target_component",
        lambda c: c.execute(
            text(
                "UPDATE narrative.event_effects SET target_component = 'status' WHERE event_effect_id = :e"
            ),
            {"e": s.narrative_a},
        ),
    )
    accepted = make_event_effect(
        db_connection, s.event_a, target_entity_id=s.character, target_component="condition_id"
    )
    assert accepted


# --- E5 ---------------------------------------------------------------------------------------------


def test_e5_attribution_consistency(db_connection: Connection, s: Setting) -> None:
    c = db_connection
    _refused(
        c, "takes no origin attribution", lambda c: _attribute(c, s.narrative_a, s.event_a, s.a)
    )
    # Amendment K (OD-C16-1 option (a), S01-T01-K): T01 refused this knowledge attribution (D-4); it is now
    # accepted for the event's own campaign, in its own savepoint so the rest of the case is unchanged.
    savepoint = c.begin_nested()
    _attribute(c, s.knowledge_a, s.event_a, s.a)
    savepoint.rollback()
    _refused(c, "not campaign", lambda c: _attribute(c, s.hp_a, s.event_a, s.b))
    _refused(c, "campaign-less event", lambda c: _attribute(c, s.hp_none, s.event_none, s.a))
    # The composite key proves the (effect, event) pair: an effect cannot be attributed under another event.
    _refused(
        c, "fk_event_effect_attributions_effect", lambda c: _attribute(c, s.hp_a, s.event_none, s.a)
    )
    # A recorded_at other than the transaction timestamp is refused (a timestamp rule, not A3's identity).
    _refused(
        c,
        "must be the transaction timestamp",
        lambda c: c.execute(
            text(f"""
                INSERT INTO {_ATTRIBUTIONS}
                    (event_effect_id, event_id, campaign_id, effect_attribution_basis_id, recorded_at)
                VALUES (:effect, :event, :campaign, {_BASIS}, now() - interval '1 second')
            """),
            {"effect": s.hp_a, "event": s.event_a, "campaign": s.a},
        ),
    )

    attribution = _attribute(c, s.hp_a, s.event_a, s.a, s.user)
    stored = c.execute(
        text(
            f"SELECT campaign_id, recorded_at = now() FROM {_ATTRIBUTIONS} WHERE event_effect_attribution_id = :i"
        ),
        {"i": attribution},
    ).one()
    assert tuple(stored) == (s.a, True)
    # At most one attribution per effect.
    _refused(
        c,
        "ux_event_effect_attributions_event_effect",
        lambda c: _attribute(c, s.hp_a, s.event_a, s.a),
    )


# --- E7 ---------------------------------------------------------------------------------------------


def test_e7_attributions_and_registry_are_append_only_for_owner_and_application(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    attribution = _attribute(c, s.hp_a, s.event_a, s.a, s.user)
    params = {"i": attribution}

    # The migration owner (this connection): the A1/A4 trigger refuses.
    for statement in (
        f"UPDATE {_ATTRIBUTIONS} SET campaign_id = campaign_id WHERE event_effect_attribution_id = :i",
        f"DELETE FROM {_ATTRIBUTIONS} WHERE event_effect_attribution_id = :i",
        f"TRUNCATE {_ATTRIBUTIONS}",
        f"UPDATE {_REGISTRY} SET effect_class_id = effect_class_id WHERE target_component = 'condition_id'",
        f"DELETE FROM {_REGISTRY} WHERE target_component = 'condition_id'",
    ):
        _refused(c, "is append-only", lambda c, st=statement: c.execute(text(st), params))
    # `TRUNCATE ... CASCADE` of the registry: test_e7_a_registry_truncate_is_refused_by_the_append_only_trigger.

    # The application role: no privilege to change either table, or to add a registry code.
    for statement in (
        f"UPDATE {_ATTRIBUTIONS} SET campaign_id = campaign_id WHERE event_effect_attribution_id = :i",
        f"DELETE FROM {_ATTRIBUTIONS} WHERE event_effect_attribution_id = :i",
        f"UPDATE {_REGISTRY} SET effect_class_id = effect_class_id WHERE target_component = 'condition_id'",
        f"DELETE FROM {_REGISTRY} WHERE target_component = 'condition_id'",
        f"INSERT INTO {_REGISTRY} (target_component, effect_class_id) "
        "SELECT 'new_code', effect_class_id FROM campaign.effect_classes WHERE code = 'shared_narrative'",
        "UPDATE campaign.effect_classes SET display_name = display_name",
        "INSERT INTO campaign.effect_attribution_bases (code, display_name) VALUES ('migration_reviewed', 'x')",
    ):
        _refused(c, "permission denied", _as_app(statement, params))

    # A6: an attributed effect cannot be deleted.
    _refused(
        c,
        "fk_event_effect_attributions_effect",
        lambda c: c.execute(
            text("DELETE FROM narrative.event_effects WHERE event_effect_id = :e"), {"e": s.hp_a}
        ),
    )

    # The one permitted change: deleting the authorizing user nulls the reference and nothing else.
    before = c.execute(
        text(
            f"SELECT event_effect_id, event_id, campaign_id, recorded_at FROM {_ATTRIBUTIONS} "
            "WHERE event_effect_attribution_id = :i"
        ),
        params,
    ).one()
    c.execute(text("DELETE FROM security.users WHERE user_id = :u"), {"u": s.user})
    after = c.execute(
        text(
            f"SELECT event_effect_id, event_id, campaign_id, recorded_at, authorized_by_user_id "
            f"FROM {_ATTRIBUTIONS} WHERE event_effect_attribution_id = :i"
        ),
        params,
    ).one()
    assert tuple(after)[:4] == tuple(before)
    assert after.authorized_by_user_id is None


def test_e7_a_registry_truncate_is_refused_by_the_append_only_trigger(
    postgres_engine: Engine,
) -> None:
    """A1: `TRUNCATE campaign.effect_component_classes CASCADE` is refused by the append-only trigger.

    P15-C16-S02-T01 adaptation: moved out of the case above. The cascade reaches narrative.event_effects, and since
    revision 160 every effect insert queues a deferred authoring check, so inside a transaction that has written
    effects PostgreSQL refuses the TRUNCATE itself ("pending trigger events") before any trigger runs. A transaction
    that has written none shows the trigger's own refusal; it is rolled back either way."""
    with postgres_engine.connect() as c:
        transaction = c.begin()
        with pytest.raises(DBAPIError) as exc:
            c.execute(text(f"TRUNCATE {_REGISTRY} CASCADE"))
        transaction.rollback()
    assert "is append-only" in str(exc.value), exc.value
