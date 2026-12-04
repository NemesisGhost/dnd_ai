"""Knowledge effects take origin attributions (P15-C16-S01-T01-K, acceptance cases KA1-KA6).

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §4.4 (Amendment K) and §6.1a. The owner approved
OD-C16-1 option (a) on 2026-12-04: a `shared_knowledge` effect needs an origin-campaign attribution, exactly as a
`campaign_mechanical` one does. Revision 159's attribution trigger (A2) therefore accepts both attributed classes and
still refuses `shared_narrative`. Every other rule is unchanged and applies to knowledge identically: campaign
equality, the `authorized_at_write` basis, A3's transaction and cluster identity, `recorded_at`, and append-only.
Nothing here changes knowledge content or any reader; no application path writes an attribution yet.

- KA1: each of the 10 `shared_knowledge` codes, read from the registry, is attributable to its event's campaign.
- KA2: a knowledge attribution to another campaign, on a campaign-less event, under another event, at a non-
  transaction `recorded_at`, in a later transaction, or under another cluster's stamp is refused with the same error
  as a mechanical one.
- KA3: a `shared_narrative` attribution is still refused, and an unregistered code still cannot be written.
- KA4: mechanical attribution is unchanged (also E5 and the transaction-identity cases).
- KA5: a knowledge effect without a transaction stamp (the shape of a pre-159 row) cannot be attributed.
- KA6: the classes the trigger accepts are exactly `ATTRIBUTED_CLASSES`.
- Append-only parity: a knowledge attribution cannot be updated or deleted by the migration owner (trigger) or the
  application role (privilege), and its effect cannot be deleted; the application role itself can record one.

KA7 (round trip, coverage, staging guard) is the unchanged migration, coverage and guard tests.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError

from dnd_ai.domain.effect_classes import (
    ATTRIBUTED_CLASSES,
    AUTHORIZED_AT_WRITE,
    CAMPAIGN_MECHANICAL,
    EFFECT_CLASSES,
    EFFECT_COMPONENT_CLASSES,
    SHARED_KNOWLEDGE,
    SHARED_NARRATIVE,
)
from tests.database.test_phase8_populated_upgrade import (
    _alembic_upgrade,
    _connect_args,
    _drop_database,
    _provision_database,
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

_ATTRIBUTIONS = "campaign.event_effect_attributions"
_BASIS = (
    "(SELECT effect_attribution_basis_id FROM campaign.effect_attribution_bases "
    f"WHERE code = '{AUTHORIZED_AT_WRITE}')"
)
_KNOWLEDGE = "awareness_level"
_NOT_THIS_TRANSACTION = "was not written in this transaction"


def _attribute(
    c: Connection,
    effect: uuid.UUID,
    event: uuid.UUID,
    campaign: uuid.UUID,
    recorded_at: str = "now()",
) -> uuid.UUID:
    value = c.execute(
        text(f"""
            INSERT INTO {_ATTRIBUTIONS}
                (event_effect_id, event_id, campaign_id, effect_attribution_basis_id, recorded_at)
            VALUES (:effect, :event, :campaign, {_BASIS}, {recorded_at})
            RETURNING event_effect_attribution_id
        """),
        {"effect": effect, "event": event, "campaign": campaign},
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


def _refused(c: Connection, fragment: str, action: Any) -> None:
    """`action(c)` fails inside a savepoint with an error containing `fragment`; the outer transaction survives."""
    savepoint = c.begin_nested()
    with pytest.raises(DBAPIError) as exc:
        action(c)
    savepoint.rollback()
    assert fragment in str(exc.value), exc.value


def _accepted(c: Connection, action: Any) -> bool:
    savepoint = c.begin_nested()
    try:
        action(c)
    except DBAPIError:
        savepoint.rollback()
        return False
    savepoint.rollback()
    return True


# --- one transaction: the per-session database ----------------------------------------------------------


@dataclass
class Setting:
    a: uuid.UUID
    b: uuid.UUID
    character: uuid.UUID
    event_a: uuid.UUID
    event_none: uuid.UUID


@pytest.fixture
def s(db_connection: Connection) -> Setting:
    c = db_connection
    world = make_world(c, f"ka-{uuid.uuid4().hex[:8]}")
    timeline = make_timeline(c, world, is_primary=True)
    t0 = make_world_time(c, world, 10)
    a = make_campaign(c, timeline, "A")
    return Setting(
        a=a,
        b=make_campaign(c, timeline, "B"),
        character=make_character(c, world, name="Knower"),
        event_a=make_event(c, world, timeline, t0, campaign_id=a),
        event_none=make_event(c, world, timeline, t0),
    )


def _effect(c: Connection, s: Setting, component: str, event: uuid.UUID | None = None) -> uuid.UUID:
    return make_event_effect(
        c, event or s.event_a, target_entity_id=s.character, target_component=component
    )


def _registry_codes(c: Connection, class_code: str) -> list[str]:
    return [
        str(code)
        for code in c.execute(
            text("""
                SELECT r.target_component
                FROM campaign.effect_component_classes r
                JOIN campaign.effect_classes c ON c.effect_class_id = r.effect_class_id
                WHERE c.code = :class ORDER BY r.target_component
            """),
            {"class": class_code},
        ).scalars()
    ]


def test_ka1_every_knowledge_code_is_attributable_to_its_events_campaign(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    codes = _registry_codes(c, SHARED_KNOWLEDGE)
    assert codes == sorted(k for k, v in EFFECT_COMPONENT_CLASSES.items() if v == SHARED_KNOWLEDGE)
    assert len(codes) == 10
    for code in codes:
        effect = _effect(c, s, code)
        attribution = _attribute(c, effect, s.event_a, s.a)
        stored = c.execute(
            text(f"""
                SELECT a.campaign_id, b.code
                FROM {_ATTRIBUTIONS} a
                JOIN campaign.effect_attribution_bases b
                  ON b.effect_attribution_basis_id = a.effect_attribution_basis_id
                WHERE a.event_effect_attribution_id = :i
            """),
            {"i": attribution},
        ).one()
        assert tuple(stored) == (s.a, AUTHORIZED_AT_WRITE), code


def test_ka2_knowledge_attribution_keeps_every_consistency_rule(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    effect = _effect(c, s, _KNOWLEDGE)
    _refused(c, "not campaign", lambda c: _attribute(c, effect, s.event_a, s.b))
    loose = _effect(c, s, _KNOWLEDGE, s.event_none)
    _refused(c, "campaign-less event", lambda c: _attribute(c, loose, s.event_none, s.a))
    _refused(
        c,
        "fk_event_effect_attributions_effect",
        lambda c: _attribute(c, effect, s.event_none, s.a),
    )
    _refused(
        c,
        "must be the transaction timestamp",
        lambda c: _attribute(c, effect, s.event_a, s.a, "now() - interval '1 second'"),
    )
    # The same refusals as for a mechanical effect (the error texts the knowledge cases matched).
    hp = _effect(c, s, "current_hit_points")
    _refused(c, "not campaign", lambda c: _attribute(c, hp, s.event_a, s.b))
    hp_loose = _effect(c, s, "current_hit_points", s.event_none)
    _refused(c, "campaign-less event", lambda c: _attribute(c, hp_loose, s.event_none, s.a))
    # At most one attribution per effect, knowledge included.
    _attribute(c, effect, s.event_a, s.a)
    _refused(
        c,
        "ux_event_effect_attributions_event_effect",
        lambda c: _attribute(c, effect, s.event_a, s.a),
    )


def test_ka3_narrative_stays_unattributable_and_unregistered_codes_unwritable(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    for code in _registry_codes(c, SHARED_NARRATIVE):
        effect = _effect(c, s, code)
        _refused(
            c, "takes no origin attribution", lambda c, e=effect: _attribute(c, e, s.event_a, s.a)
        )
    _refused(
        c, "fk_event_effects_target_component", lambda c: _effect(c, s, "not_a_registered_code")
    )


def test_ka4_ka6_the_trigger_accepts_exactly_the_attributed_classes(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    assert set(ATTRIBUTED_CLASSES) == {CAMPAIGN_MECHANICAL, SHARED_KNOWLEDGE}
    accepted = set()
    for class_code in EFFECT_CLASSES:
        code = _registry_codes(c, class_code)[0]
        effect = _effect(c, s, code)
        if _accepted(c, lambda c, e=effect: _attribute(c, e, s.event_a, s.a)):
            accepted.add(class_code)
    assert accepted == set(ATTRIBUTED_CLASSES)


def test_a_knowledge_attribution_is_append_only_for_owner_and_application(
    db_connection: Connection, s: Setting
) -> None:
    c = db_connection
    effect = _effect(c, s, _KNOWLEDGE)
    attribution = _attribute(c, effect, s.event_a, s.a)
    params = {"i": attribution, "b": s.b}
    for statement in (
        f"UPDATE {_ATTRIBUTIONS} SET campaign_id = :b WHERE event_effect_attribution_id = :i",
        f"DELETE FROM {_ATTRIBUTIONS} WHERE event_effect_attribution_id = :i",
    ):
        _refused(c, "append-only", lambda c, q=statement: c.execute(text(q), params))

        def as_app(c: Connection, q: str = statement) -> None:
            c.execute(text("SET LOCAL ROLE app_read_write"))
            c.execute(text(q), params)

        _refused(c, "permission denied", as_app)
    _refused(c, "append-only", lambda c: c.execute(text(f"TRUNCATE {_ATTRIBUTIONS}")))
    # A6: the attributed knowledge effect cannot be deleted.
    _refused(
        c,
        "fk_event_effect_attributions_effect",
        lambda c: c.execute(
            text("DELETE FROM narrative.event_effects WHERE event_effect_id = :e"), {"e": effect}
        ),
    )


def test_the_application_role_records_a_knowledge_attribution(
    app_read_write_connection: Connection,
) -> None:
    c = app_read_write_connection
    assert c.execute(text("SELECT current_user")).scalar_one() == "app_read_write"
    world = make_world(c, f"ka-app-{uuid.uuid4().hex[:8]}")
    timeline = make_timeline(c, world, is_primary=True)
    campaign = make_campaign(c, timeline, "A", lifecycle_status_code="pending")
    event = make_event(c, world, timeline, make_world_time(c, world, 10), campaign_id=campaign)
    effect = make_event_effect(
        c, event, target_entity_id=make_character(c, world), target_component=_KNOWLEDGE
    )
    stamp = c.execute(
        text("""
            SELECT created_transaction_id = pg_current_xact_id(),
                   created_system_identifier = (SELECT system_identifier FROM pg_control_system())
            FROM narrative.event_effects WHERE event_effect_id = :e
        """),
        {"e": effect},
    ).one()
    assert tuple(stamp) == (True, True)
    _attribute(c, effect, event, campaign)
    _refused(
        c,
        "permission denied",
        lambda c: c.execute(
            text(f"DELETE FROM {_ATTRIBUTIONS} WHERE event_effect_id = :e"), {"e": effect}
        ),
    )


# --- committed rows: a throwaway database -----------------------------------------------------------------


@dataclass
class Committed:
    engine: Engine
    campaign: uuid.UUID
    event: uuid.UUID
    character: uuid.UUID


@pytest.fixture(scope="module")
def committed() -> Iterator[Committed]:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, "head")
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as c:
            world = make_world(c, f"ka-x-{uuid.uuid4().hex[:8]}")
            timeline = make_timeline(c, world, is_primary=True)
            # Pending: a committed active campaign must keep an access manager, which these cases do not need.
            campaign = make_campaign(c, timeline, "A", lifecycle_status_code="pending")
            character = make_character(c, world, name="Knower")
            event = make_event(
                c, world, timeline, make_world_time(c, world, 10), campaign_id=campaign
            )
        yield Committed(engine=engine, campaign=campaign, event=event, character=character)
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def _knowledge_effect(c: Connection, x: Committed) -> uuid.UUID:
    return make_event_effect(c, x.event, target_entity_id=x.character, target_component=_KNOWLEDGE)


def _refused_in_new_transaction(x: Committed, fragment: str, action: Any) -> None:
    with x.engine.connect() as c:
        with pytest.raises(DBAPIError) as exc, c.begin():
            action(c)
        assert fragment in str(exc.value), exc.value


def test_ka2_a_later_transaction_cannot_attribute_a_knowledge_effect(committed: Committed) -> None:
    x = committed
    # P15-C16-S02-T01 adaptation: revision 160's authoring rule refuses to commit an unattributed knowledge effect,
    # so the earlier transaction writes the stamp the trigger would have written (its own transaction ID and this
    # cluster's identity) with triggers bypassed, and checks it before committing. The refusal below is unchanged.
    with x.engine.begin() as c:
        c.execute(text("SET LOCAL session_replication_role = replica"))
        effect = c.execute(
            text("""
                INSERT INTO narrative.event_effects
                    (event_id, target_entity_id, target_component, created_transaction_id,
                     created_system_identifier)
                VALUES (:event, :character, :component, pg_current_xact_id(),
                        (SELECT system_identifier FROM pg_control_system()))
                RETURNING event_effect_id
            """),
            {"event": x.event, "character": x.character, "component": _KNOWLEDGE},
        ).scalar_one()
        c.execute(text("SET LOCAL session_replication_role = origin"))
        assert c.execute(
            text("""
                SELECT created_transaction_id = pg_current_xact_id()
                FROM narrative.event_effects WHERE event_effect_id = :e
            """),
            {"e": effect},
        ).scalar_one()
    _refused_in_new_transaction(
        x, _NOT_THIS_TRANSACTION, lambda c: _attribute(c, effect, x.event, x.campaign)
    )
    # Control: the creating transaction itself is accepted (rolled back).
    with x.engine.connect() as c:
        transaction = c.begin()
        _attribute(c, _knowledge_effect(c, x), x.event, x.campaign)
        transaction.rollback()


def test_ka2_another_clusters_stamp_cannot_attribute_a_knowledge_effect(
    committed: Committed,
) -> None:
    x = committed

    def restored_shape(c: Connection, offset: int) -> uuid.UUID:
        c.execute(text("SET LOCAL session_replication_role = replica"))
        effect = c.execute(
            text("""
                INSERT INTO narrative.event_effects
                    (event_id, target_entity_id, target_component, created_transaction_id,
                     created_system_identifier)
                VALUES (:event, :character, :component, pg_current_xact_id(),
                        (SELECT system_identifier FROM pg_control_system()) + :offset)
                RETURNING event_effect_id
            """),
            {"event": x.event, "character": x.character, "component": _KNOWLEDGE, "offset": offset},
        ).scalar_one()
        c.execute(text("SET LOCAL session_replication_role = origin"))
        assert isinstance(effect, uuid.UUID)
        return effect

    _refused_in_new_transaction(
        x,
        _NOT_THIS_TRANSACTION,
        lambda c: _attribute(c, restored_shape(c, 1), x.event, x.campaign),
    )
    with x.engine.connect() as c:
        transaction = c.begin()
        _attribute(c, restored_shape(c, 0), x.event, x.campaign)
        transaction.rollback()


def test_ka5_an_unstamped_knowledge_effect_cannot_be_attributed(committed: Committed) -> None:
    x = committed
    with x.engine.begin() as c:
        c.execute(text("SET LOCAL session_replication_role = replica"))
        effect = _knowledge_effect(c, x)
    with x.engine.begin() as c:
        stamp = c.execute(
            text(
                "SELECT created_transaction_id, created_system_identifier FROM narrative.event_effects "
                "WHERE event_effect_id = :e"
            ),
            {"e": effect},
        ).one()
        assert tuple(stamp) == (None, None)
    _refused_in_new_transaction(
        x, _NOT_THIS_TRANSACTION, lambda c: _attribute(c, effect, x.event, x.campaign)
    )
