"""A3: an origin attribution is recorded only by the transaction that created its effect (P15-C16-S01-T01, E6).

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §3.2 (A3) and §6.1 (E6); correction of review
finding C16-T01-F1 (§10.2), which showed that equal timestamps do not prove one transaction. Revision 159 stamps
every new `narrative.event_effects` row with its top-level transaction ID (`pg_current_xact_id()`) and its cluster's
`system_identifier`; the attribution trigger compares that stamp with the current transaction's.

These cases commit effects, so they run on one throwaway database at head. Accepted attributions are rolled back.

- Same transaction: accepted, and the stored stamp is the top-level transaction's.
- A later transaction: refused.
- Controlled equal timestamps: the later transaction sets the effect's `created_at` to its own `now()` and records
  the attribution at `now()`, so both timestamps equal the transaction timestamp; still refused. Conversely, one
  transaction whose effect's `created_at` differs from `now()` is accepted: timestamps play no part.
- Savepoints: identity is the top-level transaction. An effect written in a released savepoint and attributed
  outside it, or written outside and attributed inside one, is accepted; the row's `xmin` (the subtransaction) is
  not the stamp. An effect in a rolled-back savepoint is gone, so there is nothing to attribute.
- The stamp is the database's: a supplied value is overwritten on INSERT, and no UPDATE may change it, including
  setting the NULL stamp of an effect older than the stamp (no later stamping, no backfill).
- Transaction-ID lifetime: a row whose stamped ID equals this transaction's but which came from another cluster (as
  after a restore into a new cluster, whose ID counter restarts) is refused; the same row with this cluster's
  identity is accepted, so the cluster identity is what refuses it.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError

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

_NOT_THIS_TRANSACTION = "was not written in this transaction"


@dataclass
class Setting:
    engine: Engine
    campaign: uuid.UUID
    event: uuid.UUID
    character: uuid.UUID


@pytest.fixture(scope="module")
def s() -> Iterator[Setting]:
    admin_url, test_url = _provision_database()
    try:
        _alembic_upgrade(test_url, "head")
        engine = create_engine(test_url, connect_args=_connect_args())
        with engine.begin() as c:
            world = make_world(c, f"xid-{uuid.uuid4().hex[:8]}")
            timeline = make_timeline(c, world, is_primary=True)
            t0 = make_world_time(c, world, 10)
            # Pending: a committed active campaign must keep an access manager, which these cases do not need.
            campaign = make_campaign(c, timeline, "A", lifecycle_status_code="pending")
            character = make_character(c, world, name="Subject")
            event = make_event(c, world, timeline, t0, campaign_id=campaign)
        yield Setting(engine=engine, campaign=campaign, event=event, character=character)
        engine.dispose()
    finally:
        _drop_database(admin_url, test_url)


def _effect(c: Connection, s: Setting) -> uuid.UUID:
    return make_event_effect(
        c, s.event, target_entity_id=s.character, target_component="current_hit_points", new_value=5
    )


def _attribute(c: Connection, s: Setting, effect: uuid.UUID) -> None:
    c.execute(
        text("""
            INSERT INTO campaign.event_effect_attributions
                (event_effect_id, event_id, campaign_id, effect_attribution_basis_id)
            VALUES (:effect, :event, :campaign,
                    (SELECT effect_attribution_basis_id FROM campaign.effect_attribution_bases
                     WHERE code = 'authorized_at_write'))
        """),
        {"effect": effect, "event": s.event, "campaign": s.campaign},
    )


def _stamp(c: Connection, effect: uuid.UUID) -> tuple[Any, Any]:
    row = c.execute(
        text(
            "SELECT created_transaction_id::text, created_system_identifier FROM narrative.event_effects "
            "WHERE event_effect_id = :e"
        ),
        {"e": effect},
    ).one()
    return (row[0], row[1])


def _current(c: Connection) -> tuple[str, int]:
    row = c.execute(
        text(
            "SELECT pg_current_xact_id()::text, (SELECT system_identifier FROM pg_control_system())"
        )
    ).one()
    return (str(row[0]), int(row[1]))


def _committed_effect(s: Setting) -> uuid.UUID:
    """A protected effect committed, unattributed, by an earlier transaction, stamped with that transaction's own
    identity.

    P15-C16-S02-T01 adaptation: since revision 160 the database refuses to commit such an effect (the authoring rule,
    A5), so the earlier transaction writes exactly the stamp the trigger would have written (its own
    `pg_current_xact_id()` and this cluster's identity) with triggers bypassed, as `_restored_shape_effect` does. The
    stamp is checked against that transaction before it commits; the later-transaction refusals are unchanged."""
    with s.engine.begin() as c:
        effect = _restored_shape_effect(c, s, 0)
        assert _stamp(c, effect) == _current(c)
        return effect


def _refused_in_new_transaction(s: Setting, fragment: str, action: Any) -> None:
    with s.engine.connect() as c:
        with pytest.raises(DBAPIError) as exc, c.begin():
            action(c)
        assert fragment in str(exc.value), exc.value


def _accepted_and_rolled_back(s: Setting, action: Any) -> None:
    count = "SELECT count(*) FROM campaign.event_effect_attributions"
    with s.engine.connect() as c:
        transaction = c.begin()
        # Relative to this transaction's start, so a case does not depend on what another case left behind.
        before = c.execute(text(count)).scalar_one()
        action(c)
        assert c.execute(text(count)).scalar_one() == before + 1
        transaction.rollback()


def test_the_same_transaction_is_accepted_and_the_stamp_is_its_identity(s: Setting) -> None:
    def action(c: Connection) -> None:
        effect = _effect(c, s)
        assert _stamp(c, effect) == _current(c)
        _attribute(c, s, effect)

    _accepted_and_rolled_back(s, action)


def test_a_later_transaction_is_refused(s: Setting) -> None:
    effect = _committed_effect(s)
    _refused_in_new_transaction(s, _NOT_THIS_TRANSACTION, lambda c: _attribute(c, s, effect))


def test_equal_timestamps_do_not_make_a_later_transaction_the_same(s: Setting) -> None:
    effect = _committed_effect(s)

    def action(c: Connection) -> None:
        # Controlled setup: the effect's creation timestamp becomes this later transaction's own timestamp, and the
        # attribution is recorded at that same timestamp. Only the transaction identity differs.
        c.execute(
            text(
                "UPDATE narrative.event_effects SET created_at = now() WHERE event_effect_id = :e"
            ),
            {"e": effect},
        )
        assert c.execute(
            text(
                "SELECT created_at = now() FROM narrative.event_effects WHERE event_effect_id = :e"
            ),
            {"e": effect},
        ).scalar_one()
        _attribute(c, s, effect)

    _refused_in_new_transaction(s, _NOT_THIS_TRANSACTION, action)


def test_unequal_timestamps_in_one_transaction_are_accepted(s: Setting) -> None:
    def action(c: Connection) -> None:
        effect = _effect(c, s)
        c.execute(
            text(
                "UPDATE narrative.event_effects SET created_at = now() - interval '1 day' "
                "WHERE event_effect_id = :e"
            ),
            {"e": effect},
        )
        _attribute(c, s, effect)

    _accepted_and_rolled_back(s, action)


def test_an_effect_written_in_a_released_savepoint_is_attributed_by_its_transaction(
    s: Setting,
) -> None:
    def action(c: Connection) -> None:
        savepoint = c.begin_nested()
        effect = _effect(c, s)
        row_xmin = c.execute(
            text("SELECT xmin::text FROM narrative.event_effects WHERE event_effect_id = :e"),
            {"e": effect},
        ).scalar_one()
        savepoint.commit()
        top_level, _system = _current(c)
        assert _stamp(c, effect)[0] == top_level
        # The row's xmin is the subtransaction's ID, which is why it is not the stamp.
        assert row_xmin != top_level
        _attribute(c, s, effect)

    _accepted_and_rolled_back(s, action)


def test_an_attribution_in_a_savepoint_of_the_effects_transaction_is_accepted(s: Setting) -> None:
    def action(c: Connection) -> None:
        effect = _effect(c, s)
        savepoint = c.begin_nested()
        _attribute(c, s, effect)
        savepoint.commit()

    _accepted_and_rolled_back(s, action)


def test_an_effect_in_a_rolled_back_savepoint_cannot_be_attributed(s: Setting) -> None:
    def action(c: Connection) -> None:
        savepoint = c.begin_nested()
        effect = _effect(c, s)
        savepoint.rollback()
        _attribute(c, s, effect)

    _refused_in_new_transaction(s, "fk_event_effect_attributions_effect", action)


def test_a_supplied_stamp_is_overwritten(s: Setting) -> None:
    with s.engine.connect() as c, c.begin() as transaction:
        effect = c.execute(
            text("""
                INSERT INTO narrative.event_effects
                    (event_id, target_entity_id, target_component, created_transaction_id,
                     created_system_identifier)
                VALUES (:event, :character, 'current_hit_points', '1'::xid8, 1)
                RETURNING event_effect_id
            """),
            {"event": s.event, "character": s.character},
        ).scalar_one()
        assert _stamp(c, effect) == _current(c)
        transaction.rollback()


def test_no_update_changes_the_stamp(s: Setting) -> None:
    effect = _committed_effect(s)
    _refused_in_new_transaction(
        s,
        "are set only by the INSERT",
        lambda c: c.execute(
            text(
                "UPDATE narrative.event_effects SET created_transaction_id = pg_current_xact_id() "
                "WHERE event_effect_id = :e"
            ),
            {"e": effect},
        ),
    )


def test_an_unstamped_effect_can_be_neither_stamped_nor_attributed(s: Setting) -> None:
    """An effect written without the stamp (as before revision 159, or with triggers disabled) stays unstamped."""
    with s.engine.begin() as c:
        c.execute(text("SET LOCAL session_replication_role = replica"))
        effect = _effect(c, s)
    with s.engine.begin() as c:
        assert _stamp(c, effect) == (None, None)
    _refused_in_new_transaction(
        s,
        "are set only by the INSERT",
        lambda c: c.execute(
            text("""
                UPDATE narrative.event_effects
                SET created_transaction_id = pg_current_xact_id(),
                    created_system_identifier = (SELECT system_identifier FROM pg_control_system())
                WHERE event_effect_id = :e
            """),
            {"e": effect},
        ),
    )
    _refused_in_new_transaction(s, _NOT_THIS_TRANSACTION, lambda c: _attribute(c, s, effect))


def _restored_shape_effect(c: Connection, s: Setting, system_offset: int) -> uuid.UUID:
    """An effect whose stamped transaction ID equals this transaction's, written with triggers bypassed (as a
    restore writes rows), under this cluster's identity plus `system_offset`."""
    c.execute(text("SET LOCAL session_replication_role = replica"))
    effect = c.execute(
        text("""
            INSERT INTO narrative.event_effects
                (event_id, target_entity_id, target_component, created_transaction_id,
                 created_system_identifier)
            VALUES (:event, :character, 'current_hit_points', pg_current_xact_id(),
                    (SELECT system_identifier FROM pg_control_system()) + :offset)
            RETURNING event_effect_id
        """),
        {"event": s.event, "character": s.character, "offset": system_offset},
    ).scalar_one()
    c.execute(text("SET LOCAL session_replication_role = origin"))
    assert isinstance(effect, uuid.UUID)
    return effect


def test_a_colliding_transaction_id_from_another_cluster_is_refused(s: Setting) -> None:
    _refused_in_new_transaction(
        s, _NOT_THIS_TRANSACTION, lambda c: _attribute(c, s, _restored_shape_effect(c, s, 1))
    )
    # Control: the same row under this cluster's identity matches, so the cluster identity is what refused it.
    _accepted_and_rolled_back(s, lambda c: _attribute(c, s, _restored_shape_effect(c, s, 0)))
