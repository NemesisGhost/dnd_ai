"""Revision 160's commit-time authoring rule is compatible with the R01 final-check contract (P15-C16; PR #86 CI).

R01 (ACCESS_CONTROL "The authorization instant", R-D1) puts the final authorization check last before COMMIT;
deferred constraint triggers run after it, at COMMIT, as an accepted residual. A commit-time trigger stays within
that contract only if it writes nothing, takes no row or advisory lock, and reads no authority source, so it cannot
change what the final check judged or wait on rows the final check did not account for.
`tests/database/test_r01_s0_probes.py` pins the deferred triggers; this file is the evidence for the new one,
`narrative.event_effects.tr_event_effects_require_origin_attribution`.

STRUCTURAL (catalog and function text, nothing executed):
- the trigger is a constraint trigger, AFTER INSERT, FOR EACH ROW, DEFERRABLE INITIALLY DEFERRED;
- its function writes nothing, has no lock construct and no dynamic SQL, and names exactly five relations, none of
  them an R01 authority source (`dnd_ai.domain.access.AUTHORITY_READER_TABLES`).

BEHAVIORAL (the trigger fired in a disposable transaction, then rolled back):
- a valid attributed effect is accepted; firing it adds no advisory lock, and a second session can still
  row-lock, `NOWAIT`, the pre-existing class and registry rows it read (the other rows it reads are the
  transaction's own new rows);
- a missing attribution is refused. Atomic refusal at a real COMMIT (nothing of the transaction remains) is the W4
  evidence in `test_effect_attribution_writers.py`, run with this file.

DOES NOT ESTABLISH: relation-lock modes (a plain SELECT takes `AccessShareLock`; the seeding statements already hold
every mode, so no delta is observable and the structural scan is the evidence); timing under contention.
"""

import re
import uuid

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from dnd_ai.commands._effect_attribution import record_effect_attributions
from dnd_ai.domain.access import AUTHORITY_READER_TABLES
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

_TRIGGER = "tr_event_effects_require_origin_attribution"
_FUNCTION = "narrative.enforce_effect_origin_attribution()"
_READS = frozenset(
    {
        "campaign.effect_classes",
        "campaign.effect_component_classes",
        "campaign.event_effect_attributions",
        "narrative.event_effects",
        "narrative.events",
    }
)


# --- structural -------------------------------------------------------------------------------------


def test_structural_the_trigger_is_a_row_level_deferred_constraint_trigger_on_insert(
    postgres_engine: Engine,
) -> None:
    with postgres_engine.connect() as c:
        row = c.execute(
            text("""
                SELECT t.tgconstraint <> 0 AS is_constraint, t.tgdeferrable, t.tginitdeferred,
                       (t.tgtype & 1) <> 0 AS for_each_row, (t.tgtype & 4) <> 0 AS on_insert,
                       (t.tgtype & 8) <> 0 AS on_delete, (t.tgtype & 16) <> 0 AS on_update,
                       t.tgfoid = to_regprocedure(:fn) AS calls_the_rule
                FROM pg_trigger t
                WHERE t.tgrelid = 'narrative.event_effects'::regclass AND t.tgname = :name
            """),
            {"name": _TRIGGER, "fn": _FUNCTION},
        ).one()
    assert tuple(row) == (True, True, True, True, True, False, False, True)


def test_structural_the_function_writes_nothing_locks_nothing_and_reads_no_authority_source(
    postgres_engine: Engine,
) -> None:
    with postgres_engine.connect() as c:
        body = str(
            c.execute(
                text("SELECT pg_get_functiondef(to_regprocedure(:fn))"), {"fn": _FUNCTION}
            ).scalar_one()
        )
    code = re.sub(r"--[^\n]*", "", body).lower()  # comments describe, code acts
    code = re.sub(r"'(?:[^']|'')*'", "''", code)  # string literals (the error texts) are not code
    for construct in (
        r"\bfor\s+(no\s+key\s+)?update\b",
        r"\bfor\s+(key\s+)?share\b",
        r"\block\s+table\b",
        r"pg_(try_)?advisory",
        r"\binsert\b",
        r"\bupdate\b",
        r"\bdelete\b",
        r"\btruncate\b",
        r"\bmerge\b",
        r"\bexecute\b",
        r"\bperform\b",
    ):
        assert not re.search(construct, code), construct
    named = set(
        re.findall(
            r"\b(narrative|campaign|security|core|character|knowledge|world)\.([a-z_]+)\b", code
        )
    )
    relations = {f"{schema}.{name}" for schema, name in named} - {_FUNCTION.split("(")[0]}
    assert relations == _READS
    assert not (relations & AUTHORITY_READER_TABLES)


# --- behavioral -------------------------------------------------------------------------------------


def _own_locks(c) -> set[tuple[str, str, str, str]]:  # type: ignore[no-untyped-def]
    """(locktype, relation or '', mode, advisory key) for every lock this backend holds; an index lock is reported
    against its table, and an advisory lock carries its key so that two different advisory locks differ."""
    return {
        (str(r.locktype), str(r.relation or ""), str(r.mode), str(r.key or ""))
        for r in c.execute(
            text("""
                SELECT l.locktype,
                       COALESCE(ix.indrelid, l.relation)::regclass::text AS relation,
                       l.mode,
                       CASE WHEN l.locktype = 'advisory'
                            THEN concat_ws(':', l.classid, l.objid, l.objsubid) END AS key
                FROM pg_locks l
                LEFT JOIN pg_index ix ON ix.indexrelid = l.relation
                WHERE l.pid = pg_backend_pid()
            """)
        )
    }


def _seed(c, *, attribute: bool) -> None:  # type: ignore[no-untyped-def]
    world = make_world(c, f"r01-a5-{uuid.uuid4().hex[:8]}")
    timeline = make_timeline(c, world, is_primary=True)
    campaign = make_campaign(c, timeline, "A", lifecycle_status_code="pending")
    event = make_event(c, world, timeline, make_world_time(c, world, 10), campaign_id=campaign)
    make_event_effect(
        c,
        event,
        target_entity_id=make_character(c, world, name="Subject"),
        target_component="current_hit_points",
    )
    if attribute:
        record_effect_attributions(c, event_id=event, campaign_id=campaign, actor_user_id=None)


def _fire(c) -> None:  # type: ignore[no-untyped-def]
    c.execute(text(f"SET CONSTRAINTS narrative.{_TRIGGER} IMMEDIATE"))


def test_behavioral_a_valid_attributed_effect_passes_and_firing_takes_no_row_or_advisory_lock(
    postgres_engine: Engine,
) -> None:
    """The rows the trigger reads in `events`, `event_effects` and the attributions are the committing transaction's
    own new rows, invisible to every other session. The pre-existing rows it reads are the class and registry rows of
    the effect's code: after the trigger fires, a second session must still be able to row-lock them at once.
    `effect_classes` is probed `FOR UPDATE` (it conflicts with every row-lock mode); the registry row is probed
    `FOR NO KEY UPDATE`, because the effect insert's own foreign-key check already holds `FOR KEY SHARE` on it, so
    only a lock the trigger adds (`FOR SHARE` or stronger) would conflict. Advisory locks are always listed in
    `pg_locks` with their key, so firing must add none (the seeding statements' subtype guards already hold some). (A relation-lock delta is not observed: the seeding statements
    already hold every relation-lock mode a SELECT or a row lock would add.)"""
    with postgres_engine.connect() as c, postgres_engine.connect() as other:
        transaction = c.begin()
        try:
            _seed(c, attribute=True)
            advisory_before = {lock for lock in _own_locks(c) if lock[0] == "advisory"}
            _fire(c)  # the deferred check runs here, exactly as at COMMIT
            # The seeding statements' own subtype guards hold advisory locks; firing must add none.
            assert {lock for lock in _own_locks(c) if lock[0] == "advisory"} == advisory_before
            probe = other.begin()
            try:
                other.execute(text("SET LOCAL lock_timeout = '2s'"))
                other.execute(
                    text("""
                        SELECT 1 FROM campaign.effect_classes
                        WHERE code = 'campaign_mechanical' FOR UPDATE NOWAIT
                    """)
                )
                other.execute(
                    text("""
                        SELECT 1 FROM campaign.effect_component_classes
                        WHERE target_component = 'current_hit_points' FOR NO KEY UPDATE NOWAIT
                    """)
                )
            finally:
                probe.rollback()
        finally:
            transaction.rollback()


def test_behavioral_a_missing_attribution_is_refused_when_the_check_runs(
    postgres_engine: Engine,
) -> None:
    with postgres_engine.connect() as c:
        transaction = c.begin()
        try:
            _seed(c, attribute=False)
            with pytest.raises(DBAPIError, match="has no origin attribution"):
                _fire(c)
        finally:
            transaction.rollback()
