"""Conditions are per campaign (P15-C18-S01-T01, acceptance cases K1-K8).

Plan: docs/delivery/p15-c18-conditions-resources-cutover-plan.md §3.1-§3.4, §3.6, §3.8 and §6.1; ADR 0021 §3.5, A-1;
rules foundations T22, T57. Applying and removing a condition read and write only the route campaign's
`campaign_character_conditions` rows; the legacy timeline-keyed rows are inert and never read.

Campaigns A and B share the primary timeline T; C is on a branch of T. K is a published NPC. A legacy condition row for
K on T (written by the test with the legacy factory) sits there throughout the harness cases (K2).

- K1: A's `poisoned` is absent in B; B's removal is `changed: false`; B's `stunned` leaves A's set unchanged; A's
  removal leaves B's set unchanged; each campaign's events are attributed to that campaign.
- K2: the legacy rows are never read, an apply over a legacy-held condition is a real change, a remove of a legacy-only
  condition is a no-op, and the legacy rows are byte-identical after every write.
- K3: a branch campaign lists none and applies independently.
- K4: the ruleset boundary on the C14 two-version fixture (400 `condition_ruleset_mismatch`, nothing written).
- K5: non-disclosure and authorization.
- K6: atomicity, keyed replay, and concurrency (observed waits; no sleeps).
- K7: corrections of a condition event are unchanged (`unsupported`, nothing written, C16's 404 for B).
- K8: the audit log names `campaign_character_conditions`; the guards and the R01 manifest are the unit-level evidence.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

import dnd_ai.commands.character_state as character_state_commands
from dnd_ai.commands.character_state import (
    _apply_character_condition_impl,
    apply_character_condition,
)
from dnd_ai.domain.access import FOUNDRY_ACCESS_AUTH_METHOD, AuthenticatedPrincipal
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids, make_authored_campaign
from tests.content_support import ContentSetup
from tests.database.test_api_campaign_clock import Times, _branch_campaign
from tests.database.test_api_knowledge_runtime import published_npc
from tests.database.test_api_routes_travel import clock_at
from tests.database.test_character_build_concurrency import Fixture
from tests.database.test_character_build_concurrency import fx as build_race  # noqa: F401
from tests.database.test_character_build_version_guard import TwoVersions
from tests.database.test_character_build_version_guard import w as two_versions  # noqa: F401
from tests.database.test_content_authoring_concurrency import observed_race
from tests.factories import make_character_condition, make_condition
from tests.r01_support import fixture_plan  # noqa: F401

pytestmark = pytest.mark.database

_CONDITIONS = "campaign.campaign_character_conditions"
_LEGACY = "campaign.character_conditions"


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class World:
    s: ContentSetup
    a: str
    b: str
    timeline: uuid.UUID
    k: str
    now: str
    version: uuid.UUID
    poisoned: str
    stunned: str
    prone: str

    @property
    def c(self) -> Connection:
        return self.s.connection

    @property
    def gm(self) -> Actor:
        return self.s.gm

    def apply(
        self,
        cid: str,
        condition: str,
        *,
        actor: Actor | None = None,
        key: str | None = None,
        **extra: Any,
    ):  # type: ignore[no-untyped-def]
        who = actor or self.gm
        return who.post_raw(
            f"/campaigns/{cid}/characters/{self.k}/conditions",
            {"condition_id": condition, "world_time_id": self.now, **extra},
            key=key or who.fresh_key(),
        )

    def remove(self, cid: str, condition: str, *, actor: Actor | None = None):  # type: ignore[no-untyped-def]
        who = actor or self.gm
        return who.post_raw(
            f"/campaigns/{cid}/characters/{self.k}/conditions/{condition}/remove",
            {"world_time_id": self.now},
            key=who.fresh_key(),
        )

    def listed(self, cid: str, actor: Actor | None = None) -> list[str]:
        response = (actor or self.gm).get(f"/campaigns/{cid}/characters/{self.k}")
        assert response.status_code == 200, response.text
        return [c["condition_code"] for c in response.json()["conditions"]]

    def rows(self, cid: str) -> list[tuple]:
        return [
            tuple(r)
            for r in self.c.execute(
                text(
                    f"SELECT * FROM {_CONDITIONS} WHERE campaign_id = :c AND character_id = :k "
                    "ORDER BY condition_id"
                ),
                {"c": cid, "k": self.k},
            )
        ]

    def legacy(self) -> list[tuple]:
        return [
            tuple(r)
            for r in self.c.execute(
                text(
                    f"SELECT * FROM {_LEGACY} WHERE timeline_id = :t AND character_id = :k "
                    "ORDER BY condition_id"
                ),
                {"t": self.timeline, "k": self.k},
            )
        ]

    def attributed_to(self, event: str) -> set[str]:
        return {
            str(r[0])
            for r in self.c.execute(
                text(
                    "SELECT campaign_id FROM campaign.event_effect_attributions WHERE event_id = :e"
                ),
                {"e": event},
            )
        }

    def writes(self) -> tuple:
        """Everything a condition command could write: rows, events, effects, attributions, audit, receipts."""
        return tuple(
            self.c.execute(
                text(f"""
                    SELECT
                      (SELECT count(*) FROM {_CONDITIONS}),
                      (SELECT count(*) FROM {_LEGACY}),
                      (SELECT count(*) FROM narrative.events),
                      (SELECT count(*) FROM narrative.event_effects),
                      (SELECT count(*) FROM campaign.event_effect_attributions),
                      (SELECT count(*) FROM audit.change_log
                         WHERE command_name IN ('apply_character_condition', 'remove_character_condition')),
                      (SELECT count(*) FROM security.idempotent_requests)
                """)
            ).one()
        )


def _condition(c: Connection, version: uuid.UUID, code: str) -> str:
    return str(
        c.execute(
            text(
                "SELECT condition_id FROM rules.conditions WHERE ruleset_version_id = :v AND code = :c"
            ),
            {"v": version, "c": code},
        ).scalar_one()
    )


@pytest.fixture
def w(harness: AuthoringHarness, db_connection: Connection) -> World:
    s = ContentSetup(harness, db_connection)
    now = clock_at(s, 5)
    timeline = db_connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    _ruleset, version = dnd5e_ids(db_connection)
    created = s.gm.post_raw(
        "/campaigns",
        {
            "timeline_id": str(timeline),
            "ruleset_version_id": str(version),
            "name": "Campaign B",
            "description": None,
        },
        key=s.gm.fresh_key(),
    )
    assert created.status_code == 201, created.text
    k = published_npc(s, "Kestrel")
    poisoned, stunned, prone = (
        _condition(db_connection, version, code) for code in ("poisoned", "stunned", "prone")
    )
    # K2: legacy rows for K on the shared timeline, as a pre-switch database would hold them.
    make_character_condition(
        db_connection, timeline, uuid.UUID(k), uuid.UUID(poisoned), source_description="legacy"
    )
    make_character_condition(
        db_connection, timeline, uuid.UUID(k), uuid.UUID(prone), source_description="legacy"
    )
    return World(
        s=s,
        a=s.cid,
        b=created.json()["campaign_id"],
        timeline=timeline,
        k=k,
        now=now,
        version=version,
        poisoned=poisoned,
        stunned=stunned,
        prone=prone,
    )


# --- K1 and K2 --------------------------------------------------------------------------------------


def test_k1_k2_conditions_are_per_campaign_and_the_legacy_rows_are_inert(w: World) -> None:
    legacy = w.legacy()
    assert len(legacy) == 2
    # The legacy poisoned and prone rows are never read: both campaigns list none.
    assert w.listed(w.a) == [] and w.listed(w.b) == []

    applied = w.apply(w.a, w.poisoned, source_description="A's bite")
    assert (
        applied.status_code == 200 and applied.json()["changed"] is True
    )  # a real change over a legacy-held one
    a_event = applied.json()["event_id"]
    assert w.attributed_to(a_event) == {w.a}
    assert w.listed(w.a) == ["poisoned"] and w.listed(w.b) == []
    assert w.legacy() == legacy

    # B's removal of poisoned is a no-op although a legacy row and A's row exist; A's row is byte-identical.
    a_rows = w.rows(w.a)
    noop = w.remove(w.b, w.poisoned)
    assert (
        noop.status_code == 200
        and noop.json()["changed"] is False
        and noop.json()["event_id"] is None
    )
    assert w.rows(w.a) == a_rows and w.legacy() == legacy

    # B applies stunned; A's set is unchanged.
    stunned = w.apply(w.b, w.stunned)
    assert stunned.json()["changed"] is True
    assert w.attributed_to(stunned.json()["event_id"]) == {w.b}
    assert (w.listed(w.a), w.listed(w.b)) == (["poisoned"], ["stunned"])
    assert w.rows(w.a) == a_rows

    # B applies the very condition A holds: a real change of B's own (a timeline-keyed probe would find A's row and
    # make this a no-op), attributed to B, and removing it leaves A's row byte-identical.
    same = w.apply(w.b, w.poisoned)
    assert same.json()["changed"] is True and w.attributed_to(same.json()["event_id"]) == {w.b}
    assert (w.listed(w.a), w.listed(w.b)) == (["poisoned"], ["poisoned", "stunned"])
    assert w.rows(w.a) == a_rows
    assert w.remove(w.b, w.poisoned).json()["changed"] is True
    assert (w.listed(w.a), w.listed(w.b)) == (["poisoned"], ["stunned"])
    assert w.rows(w.a) == a_rows

    # A removing a condition present only in the legacy table is a no-op.
    assert w.remove(w.a, w.prone).json()["changed"] is False
    assert w.legacy() == legacy

    # A removes poisoned; B's set is unchanged.
    b_rows = w.rows(w.b)
    removed = w.remove(w.a, w.poisoned)
    assert removed.json()["changed"] is True and w.attributed_to(removed.json()["event_id"]) == {
        w.a
    }
    assert (w.listed(w.a), w.listed(w.b)) == ([], ["stunned"])
    assert w.rows(w.b) == b_rows
    assert w.legacy() == legacy


# --- K3 ---------------------------------------------------------------------------------------------


def test_k3_a_branch_campaign_lists_none_and_applies_independently(w: World) -> None:
    assert w.apply(w.a, w.poisoned).status_code == 200
    c_cid = _branch_campaign(w.s, w.now)
    assert w.listed(c_cid) == []
    assert w.remove(c_cid, w.poisoned).json()["changed"] is False
    applied = w.apply(c_cid, w.stunned)
    assert applied.status_code == 200 and applied.json()["changed"] is True
    assert (w.listed(c_cid), w.listed(w.a)) == (["stunned"], ["poisoned"])
    assert len(w.legacy()) == 2


# --- K4 ---------------------------------------------------------------------------------------------


def test_k4_a_condition_of_another_ruleset_version_is_refused_first_and_writes_nothing(
    two_versions: TwoVersions,  # noqa: F811
) -> None:
    v = two_versions
    s, c = v.s, v.s.connection
    when = Times(s).at(3)
    v2_condition = str(make_condition(c, v.v2, "k4_v2_condition"))
    path = f"/campaigns/{v.a}/characters/{v.npc}/conditions"

    def count() -> tuple:
        return tuple(
            c.execute(
                text(f"""
                    SELECT (SELECT count(*) FROM {_CONDITIONS}),
                           (SELECT count(*) FROM narrative.events),
                           (SELECT count(*) FROM narrative.event_effects),
                           (SELECT count(*) FROM campaign.event_effect_attributions),
                           (SELECT count(*) FROM audit.change_log WHERE command_name = 'apply_character_condition'),
                           (SELECT count(*) FROM security.idempotent_requests)
                """)
            ).one()
        )

    before = count()
    refused = s.gm.post_raw(
        path, {"condition_id": v2_condition, "world_time_id": when}, key=s.gm.fresh_key()
    )
    assert refused.status_code == 400, refused.text
    assert refused.json()["error"]["code"] == "condition_ruleset_mismatch"  # not V1's 500
    assert count() == before
    # B, pinned to version 2, applies it.
    applied = s.gm.post_raw(
        f"/campaigns/{v.b}/characters/{v.npc}/conditions",
        {"condition_id": v2_condition, "world_time_id": when},
        key=s.gm.fresh_key(),
    )
    assert applied.status_code == 200 and applied.json()["changed"] is True, applied.text
    # A nonexistent condition id keeps today's exact 400 (the body the foreign key's refusal maps to), with no
    # durable effect: the campaign table's V1 trigger would otherwise pre-empt that foreign key with a 500.
    before_missing = count()
    missing = s.gm.post_raw(
        path, {"condition_id": str(uuid.uuid4()), "world_time_id": when}, key=s.gm.fresh_key()
    )
    assert missing.status_code == 400, missing.text
    error = missing.json()["error"]
    assert (error["code"], error["message"]) == (
        "validation_failed",
        "The request could not be processed.",
    )
    assert count() == before_missing


# --- K5 ---------------------------------------------------------------------------------------------


def _device(w: World, campaign: str, scopes: frozenset[str]) -> Any:
    principal = AuthenticatedPrincipal(
        user_id=w.gm.user_id,
        auth_method=FOUNDRY_ACCESS_AUTH_METHOD,
        foundry_external_system_id=uuid.uuid4(),
        foundry_world_id=uuid.uuid4(),
        campaign_id=uuid.UUID(campaign),
        foundry_connection_id=uuid.uuid4(),
        foundry_device_id=uuid.uuid4(),
        foundry_scopes=scopes,
    )
    return w.s.harness.principal_client(principal)


def test_k5_unauthorized_callers_get_the_same_answer_whether_or_not_a_campaign_holds_the_condition(
    w: World,
) -> None:
    def answers() -> dict[str, tuple]:
        body = {"condition_id": w.poisoned, "world_time_id": w.now}
        out: dict[str, tuple] = {}
        for name, actor in (("player", w.s.player), ("stranger", w.s.stranger)):
            for action, path, payload in (
                ("apply", f"/campaigns/{w.a}/characters/{w.k}/conditions", body),
                (
                    "remove",
                    f"/campaigns/{w.a}/characters/{w.k}/conditions/{w.poisoned}/remove",
                    {"world_time_id": w.now},
                ),
            ):
                response = actor.post_raw(path, payload, key=actor.fresh_key())
                out[f"{name} {action}"] = (response.status_code, response.json()["error"]["code"])
        for name, campaign, scopes in (
            ("device without the scope", w.a, frozenset({"encounter_read"})),
            ("device paired to B", w.b, frozenset({"character_state_sync"})),
        ):
            client = _device(w, campaign, scopes)
            response = client.post(
                f"/campaigns/{w.a}/characters/{w.k}/conditions",
                json=body,
                headers={"Idempotency-Key": f"k5-{uuid.uuid4().hex[:8]}"},
            )
            out[name] = (response.status_code, response.json()["error"]["code"])
        out["B's view"] = (tuple(w.listed(w.b)), tuple(tuple(r) for r in w.rows(w.b)))
        out["B's remove"] = (w.remove(w.b, w.poisoned).json()["changed"],)
        return out

    before = answers()
    assert all(
        status in (403, 404)
        for key, (status, *_rest) in before.items()
        if key not in ("B's view", "B's remove")
    )
    assert w.apply(w.a, w.poisoned).status_code == 200  # A now holds the condition
    after = answers()
    assert after == before
    assert w.listed(w.a) == ["poisoned"]


# --- K6 ---------------------------------------------------------------------------------------------


def test_k6_a_keyed_replay_returns_the_receipt_and_writes_nothing(w: World) -> None:
    key = w.gm.fresh_key()
    first = w.apply(w.a, w.poisoned, key=key, source_description="bite")
    assert first.status_code == 200, first.text
    snapshot, rows = w.writes(), w.rows(w.a)
    replay = w.apply(w.a, w.poisoned, key=key, source_description="bite")
    assert (replay.status_code, replay.json()) == (200, first.json())
    assert w.writes() == snapshot and w.rows(w.a) == rows


def _committed_world(fx: Fixture) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """(timeline, world time, a condition of the campaign's pinned version) of the committed race fixture."""
    with fx.engine.connect() as connection:
        timeline, now, version = connection.execute(
            text("""
                SELECT c.timeline_id, tc.current_world_time_id, c.ruleset_version_id
                FROM campaign.campaigns c JOIN campaign.timeline_clocks tc ON tc.timeline_id = c.timeline_id
                WHERE c.campaign_id = :c
            """),
            {"c": fx.campaign_id},
        ).one()
        condition = connection.execute(
            text(
                "SELECT condition_id FROM rules.conditions WHERE ruleset_version_id = :v AND code = 'poisoned'"
            ),
            {"v": version},
        ).scalar_one()
    return timeline, now, condition


def _rows_of(engine: Engine, character: uuid.UUID) -> dict[uuid.UUID, int]:
    with engine.connect() as connection:
        return {
            r.campaign_id: int(r.n)
            for r in connection.execute(
                text(
                    f"SELECT campaign_id, count(*) AS n FROM {_CONDITIONS} WHERE character_id = :k GROUP BY 1"
                ),
                {"k": character},
            )
        }


def test_k6_an_apply_refused_at_commit_leaves_no_row_event_or_effect(
    build_race: Fixture,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fx = build_race
    timeline, now, condition = _committed_world(fx)
    # The attribution is skipped after the row insert: A5 refuses the whole transaction at COMMIT.
    monkeypatch.setattr(
        character_state_commands, "record_effect_attributions", lambda *a, **k: None
    )
    with pytest.raises(DBAPIError, match="has no origin attribution"):
        apply_character_condition(
            fx.engine,
            timeline_id=timeline,
            character_id=fx.character_id,
            condition_id=condition,
            world_time_id=now,
            campaign_id=fx.campaign_id,
            actor_user_id=fx.owner,
        )
    assert _rows_of(fx.engine, fx.character_id) == {}
    with fx.engine.connect() as connection:
        left = connection.execute(
            text(
                "SELECT count(*) FROM narrative.event_effects "
                "WHERE target_entity_id = :k AND target_component = 'condition_id'"
            ),
            {"k": fx.character_id},
        ).scalar_one()
        events = connection.execute(
            text(
                "SELECT count(*) FROM narrative.events e JOIN narrative.event_types t "
                "ON t.event_type_id = e.event_type_id WHERE e.campaign_id = :c AND t.code = 'condition_applied'"
            ),
            {"c": fx.campaign_id},
        ).scalar_one()
    assert (left, events) == (0, 0)


def test_k6_applies_in_two_campaigns_never_wait_for_each_other_and_a_duplicate_in_one_is_observed_waiting(
    build_race: Fixture,  # noqa: F811
) -> None:
    fx = build_race
    timeline, now, condition = _committed_world(fx)
    with fx.engine.begin() as setup:
        world, version = setup.execute(
            text(
                "SELECT t.world_id, c.ruleset_version_id FROM campaign.campaigns c "
                "JOIN campaign.timelines t ON t.timeline_id = c.timeline_id WHERE c.campaign_id = :c"
            ),
            {"c": fx.campaign_id},
        ).one()

        class _World:
            world_id = world
            primary_timeline_id = timeline
            ruleset_version_id = version
            owner_user_id = fx.owner

        b = make_authored_campaign(setup, _World, timeline_id=timeline, name="Conditions Race B")  # type: ignore[arg-type]

    def apply(connection: Connection, campaign: uuid.UUID) -> Any:
        return _apply_character_condition_impl(
            connection,
            timeline_id=timeline,
            character_id=fx.character_id,
            condition_id=condition,
            world_time_id=now,
            campaign_id=campaign,
            actor_user_id=fx.owner,
        )

    # A holds its insert uncommitted; B applies the same condition for the same character, refusing to wait at all.
    with fx.engine.connect() as holder, fx.engine.connect() as other:
        held = holder.begin()
        assert apply(holder, fx.campaign_id).changed is True
        racing = other.begin()
        other.execute(text("SET LOCAL lock_timeout = '2s'"))
        assert apply(other, b).changed is True
        racing.commit()
        held.commit()
    assert _rows_of(fx.engine, fx.character_id) == {fx.campaign_id: 1, b: 1}

    # A concurrent duplicate apply in A: the racer is observed blocked by the holder's uncommitted key, and after the
    # holder commits it fails on the primary key (the API maps 23505 to 409), writing nothing.
    with fx.engine.begin() as cleanup:
        cleanup.execute(
            text(f"DELETE FROM {_CONDITIONS} WHERE campaign_id = :c"), {"c": fx.campaign_id}
        )
    out = observed_race(
        fx.engine,
        lambda c: apply(c, fx.campaign_id),
        lambda c: apply(c, fx.campaign_id),
    )
    error = out.get("error")
    assert isinstance(error, IntegrityError), out
    assert getattr(error.orig, "sqlstate", None) == "23505"
    assert _rows_of(fx.engine, fx.character_id)[fx.campaign_id] == 1
    with fx.engine.connect() as connection:
        events = connection.execute(
            text(
                "SELECT count(*) FROM narrative.events e JOIN narrative.event_types t "
                "ON t.event_type_id = e.event_type_id WHERE e.campaign_id = :c AND t.code = 'condition_applied'"
            ),
            {"c": fx.campaign_id},
        ).scalar_one()
    assert events == 2  # the earlier A apply and the winner; the racer's event rolled back with it


# --- K7 ---------------------------------------------------------------------------------------------


def test_k7_corrections_of_a_condition_event_are_unchanged(w: World) -> None:
    applied = w.apply(w.a, w.poisoned)
    event = applied.json()["event_id"]
    preview = w.gm.get(f"/campaigns/{w.a}/events/{event}/correction-preview")
    assert preview.status_code == 200, preview.text
    assert preview.json()["can_correct"] is False
    # The plan says `unsupported`; the code's reason value is `unsupported_effect`.
    assert [(e["component"], e["reason"]) for e in preview.json()["effects"]] == [
        ("condition_id", "unsupported_effect")
    ]
    legacy, rows, snapshot = w.legacy(), w.rows(w.a), w.writes()
    for action in ("void", "correct"):
        body: dict[str, Any] = {"reason": "Mistaken"}
        if action == "correct":
            body["replacement"] = {
                "event_type_code": "other",
                "name": "What happened",
                "world_time_id": w.now,
            }
        refused = w.gm.post_raw(
            f"/campaigns/{w.a}/events/{event}/{action}", body, key=w.gm.fresh_key()
        )
        assert (refused.status_code, refused.json()["error"]["code"]) == (
            409,
            "correction_not_reversible",
        )
        assert (w.legacy(), w.rows(w.a), w.writes()) == (legacy, rows, snapshot)
    # B (its GM here is the world owner) is refused as C16's 404: the event is another campaign's mechanical event.
    assert w.gm.get(f"/campaigns/{w.b}/events/{event}/correction-preview").status_code == 404


# --- K8 ---------------------------------------------------------------------------------------------


def test_k8_the_audit_log_names_the_campaign_condition_table(w: World) -> None:
    assert w.apply(w.a, w.poisoned).status_code == 200
    assert w.remove(w.a, w.poisoned).status_code == 200
    rows = w.c.execute(
        text("""
            SELECT command_name, schema_name, table_name FROM audit.change_log
            WHERE entity_id = :k AND command_name IN ('apply_character_condition', 'remove_character_condition')
            ORDER BY command_name
        """),
        {"k": w.k},
    ).all()
    assert [tuple(r) for r in rows] == [
        ("apply_character_condition", "campaign", "campaign_character_conditions"),
        ("remove_character_condition", "campaign", "campaign_character_conditions"),
    ]
