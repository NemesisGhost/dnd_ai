"""Resources are per campaign (P15-C18-S01-T02, acceptance cases R1-R8).

Plan: docs/delivery/p15-c18-conditions-resources-cutover-plan.md §3.1-§3.5, §3.6, §3.8 and §6.2; owner decision
OD-C18-1 option (a) (plan §10.3); ADR 0021 §2.5a, §3.5, A-1; rules foundations T22, T57. Adjusting a resource reads and
writes only the route campaign's `campaign_character_resources` row; the legacy timeline-keyed rows are inert and never
read. A campaign begins tracking a resource only through the internal administrative command `track_character_resource`
(no route).

Campaigns A and B share the primary timeline T; C is on a branch of T. K is a published NPC. A legacy resource row for K
on T (amounts 1/4, written with the legacy factory) sits there throughout the harness cases.

- R1, R2: A tracks `ki_point` 3/3 and spends 1; B's adjust is the 404 an unknown resource gets; B tracks 5/5 and spends 2;
  each view shows its own amounts; the legacy row is never read and is byte-identical after every write.
- R3: a branch campaign tracks none and gets the 404.
- R4: bounds are 400 and write nothing; a net-zero adjust is a no-op.
- R5: tracking (option (a)): administrative, defaulting to the maximum; a duplicate and a wrong-version definition write
  nothing; no route exists for it.
- R6: non-disclosure, atomicity, keyed replay and concurrency (observed waits; no sleeps).
- R7: corrections of a resource event are unchanged.
- R8: the audit log names `campaign_character_resources`; the guards and the manifest are the unit-level evidence.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

import dnd_ai.commands.character_state as character_state_commands
from dnd_ai.api.app import create_app
from dnd_ai.commands.character_state import (
    CharacterResourceAlreadyTrackedError,
    ResourceRulesetMismatchError,
    _adjust_character_resource_impl,
    adjust_character_resource,
    track_character_resource,
)
from dnd_ai.domain.access import FOUNDRY_ACCESS_AUTH_METHOD, AuthenticatedPrincipal
from dnd_ai.domain.errors import SafeMessageError
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids, make_authored_campaign
from tests.content_support import ContentSetup
from tests.database.test_api_campaign_clock import _branch_campaign
from tests.database.test_api_knowledge_runtime import published_npc
from tests.database.test_api_routes_travel import clock_at
from tests.database.test_character_build_concurrency import Fixture
from tests.database.test_character_build_concurrency import fx as build_race  # noqa: F401
from tests.database.test_character_build_version_guard import TwoVersions
from tests.database.test_character_build_version_guard import w as two_versions  # noqa: F401
from tests.database.test_content_authoring_concurrency import observed_race
from tests.factories import make_character_resource, make_resource_definition

pytestmark = pytest.mark.database

_RESOURCES = "campaign.campaign_character_resources"
_LEGACY = "campaign.character_resources"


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
    ki: str

    @property
    def c(self) -> Connection:
        return self.s.connection

    @property
    def gm(self) -> Actor:
        return self.s.gm

    def track(
        self,
        campaign: str,
        maximum: int,
        current: int | None = None,
        *,
        resource: str | None = None,
    ) -> None:
        track_character_resource(
            self.c,
            campaign_id=uuid.UUID(campaign),
            character_id=uuid.UUID(self.k),
            resource_definition_id=uuid.UUID(resource or self.ki),
            maximum_amount=maximum,
            current_amount=current,
        )

    def adjust(
        self,
        cid: str,
        delta: int,
        *,
        resource: str | None = None,
        actor: Actor | None = None,
        key: str | None = None,
    ):  # type: ignore[no-untyped-def]
        who = actor or self.gm
        return who.post_raw(
            f"/campaigns/{cid}/characters/{self.k}/resources",
            {
                "resource_definition_id": resource or self.ki,
                "delta": delta,
                "world_time_id": self.now,
            },
            key=key or who.fresh_key(),
        )

    def listed(self, cid: str, actor: Actor | None = None) -> list[tuple[str, int, int]]:
        response = (actor or self.gm).get(f"/campaigns/{cid}/characters/{self.k}")
        assert response.status_code == 200, response.text
        return [
            (r["resource_code"], r["current_amount"], r["maximum_amount"])
            for r in response.json()["resources"]
        ]

    def rows(self, cid: str) -> list[tuple]:
        return [
            tuple(r)
            for r in self.c.execute(
                text(
                    f"SELECT * FROM {_RESOURCES} WHERE campaign_id = :c AND character_id = :k ORDER BY 1, 3, 4"
                ),
                {"c": cid, "k": self.k},
            )
        ]

    def legacy(self) -> list[tuple]:
        return [
            tuple(r)
            for r in self.c.execute(
                text(
                    f"SELECT * FROM {_LEGACY} WHERE timeline_id = :t AND character_id = :k ORDER BY 1, 2, 3"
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
        return tuple(
            self.c.execute(
                text(f"""
                    SELECT
                      (SELECT count(*) FROM {_RESOURCES}),
                      (SELECT count(*) FROM {_LEGACY}),
                      (SELECT count(*) FROM narrative.events),
                      (SELECT count(*) FROM narrative.event_effects),
                      (SELECT count(*) FROM campaign.event_effect_attributions),
                      (SELECT count(*) FROM audit.change_log WHERE command_name = 'adjust_character_resource'),
                      (SELECT count(*) FROM security.idempotent_requests)
                """)
            ).one()
        )


def _resource(c: Connection, version: uuid.UUID, code: str) -> str:
    return str(
        c.execute(
            text(
                "SELECT resource_definition_id FROM rules.resource_definitions WHERE ruleset_version_id = :v AND code = :c"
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
    ki = _resource(db_connection, version, "ki_point")
    # R2: a legacy resource row for K on the shared timeline (1 of 4), as a pre-switch database would hold it.
    make_character_resource(
        db_connection, timeline, uuid.UUID(k), uuid.UUID(ki), current_amount=1, maximum_amount=4
    )
    return World(
        s=s,
        a=s.cid,
        b=created.json()["campaign_id"],
        timeline=timeline,
        k=k,
        now=now,
        version=version,
        ki=ki,
    )


# --- R1 and R2 --------------------------------------------------------------------------------------


def test_r1_r2_resources_are_per_campaign_and_the_legacy_row_is_inert(w: World) -> None:
    legacy = w.legacy()
    assert len(legacy) == 1
    # Untracked everywhere (the legacy row is never read): the view lists none and an adjust is the 404 of an unknown id.
    assert w.listed(w.a) == [] and w.listed(w.b) == []
    unknown = w.adjust(w.a, -1, resource=str(uuid.uuid4()))
    untracked = w.adjust(w.a, -1)
    assert (untracked.status_code, untracked.json()["error"]["code"]) == (404, "not_found")
    assert (unknown.status_code, unknown.json()["error"]["code"]) == (404, "not_found")
    assert untracked.json()["error"]["message"] == unknown.json()["error"]["message"]
    assert w.legacy() == legacy and w.rows(w.a) == []

    w.track(w.a, 3)
    assert w.listed(w.a) == [("ki_point", 3, 3)] and w.listed(w.b) == []
    spent = w.adjust(w.a, -1)
    assert spent.status_code == 200 and spent.json()["changed"] is True
    assert (spent.json()["previous_amount"], spent.json()["new_amount"]) == (3, 2)
    assert w.attributed_to(spent.json()["event_id"]) == {w.a}
    assert w.listed(w.a) == [("ki_point", 2, 3)]
    a_rows = w.rows(w.a)
    assert w.legacy() == legacy

    # B: its adjust is the 404 of an unknown resource, identical in body, and A's row is byte-identical.
    refused = w.adjust(w.b, -1)
    assert (refused.status_code, refused.json()["error"]["code"]) == (404, "not_found")
    assert refused.json()["error"]["message"] == unknown.json()["error"]["message"]
    assert w.rows(w.a) == a_rows and w.rows(w.b) == []

    # B tracks it at 5/5 and spends 2; A is unchanged and each view shows its own amounts.
    w.track(w.b, 5)
    spent_b = w.adjust(w.b, -2)
    assert spent_b.json()["changed"] is True and w.attributed_to(spent_b.json()["event_id"]) == {
        w.b
    }
    assert (w.listed(w.a), w.listed(w.b)) == ([("ki_point", 2, 3)], [("ki_point", 3, 5)])
    assert w.rows(w.a) == a_rows
    assert w.legacy() == legacy


# --- R3 ---------------------------------------------------------------------------------------------


def test_r3_a_branch_campaign_tracks_none_and_gets_the_404(w: World) -> None:
    w.track(w.a, 3)
    c_cid = _branch_campaign(w.s, w.now)
    assert w.listed(c_cid) == []
    refused = w.adjust(c_cid, -1)
    assert (refused.status_code, refused.json()["error"]["code"]) == (404, "not_found")
    w.track(c_cid, 6, 4)
    assert w.adjust(c_cid, -1).json()["changed"] is True
    assert (w.listed(c_cid), w.listed(w.a)) == ([("ki_point", 3, 6)], [("ki_point", 3, 3)])
    assert len(w.legacy()) == 1


# --- R4 ---------------------------------------------------------------------------------------------


def test_r4_bounds_are_400_and_write_nothing_and_a_net_zero_adjust_is_a_no_op(w: World) -> None:
    w.track(w.a, 3)
    rows, snapshot = w.rows(w.a), w.writes()
    for delta in (-4, 1):  # spending past zero; restoring past the maximum
        response = w.adjust(w.a, delta)
        assert (response.status_code, response.json()["error"]["code"]) == (
            400,
            "validation_failed",
        ), delta
        assert (w.rows(w.a), w.writes()) == (rows, snapshot)
    noop = w.adjust(w.a, 0)
    assert (
        noop.status_code == 200
        and noop.json()["changed"] is False
        and noop.json()["event_id"] is None
    )
    # No row, event, effect, attribution or audit change; the 200 stores its replay receipt, and only that.
    after = w.writes()
    assert (w.rows(w.a), after[:6]) == (rows, snapshot[:6])
    assert after[6] == snapshot[6] + 1


# --- R5 ---------------------------------------------------------------------------------------------


def test_r5_tracking_is_administrative_and_a_duplicate_writes_nothing(w: World) -> None:
    before = w.writes()
    w.track(w.a, 4)  # current defaults to the maximum
    (row,) = w.c.execute(
        text(
            f"SELECT current_amount, maximum_amount, last_event_id FROM {_RESOURCES} "
            "WHERE campaign_id = :c AND character_id = :k"
        ),
        {"c": w.a, "k": w.k},
    ).all()
    assert tuple(row) == (4, 4, None)  # administrative: no event
    after = w.writes()
    assert (
        after[0] == before[0] + 1 and after[2:] == before[2:]
    )  # one row, no event, effect, attribution, audit or receipt
    rows = w.rows(w.a)
    with pytest.raises(CharacterResourceAlreadyTrackedError) as duplicate, w.c.begin_nested():
        w.track(w.a, 9, 9)
    assert (duplicate.value.safe_status_code, duplicate.value.safe_error_code) == (
        409,
        "character_resource_already_tracked",
    )
    assert w.rows(w.a) == rows and w.writes() == after
    # An unknown definition id keeps a plain 400 `validation_failed` (V1 would otherwise make it a 500).
    with pytest.raises(SafeMessageError) as unknown, w.c.begin_nested():
        w.track(w.b, 3, resource=str(uuid.uuid4()))
    assert (unknown.value.safe_status_code, unknown.value.safe_error_code) == (
        400,
        "validation_failed",
    )
    assert w.writes() == after


def test_r5_a_definition_of_another_version_is_refused_and_writes_nothing(
    two_versions: TwoVersions,  # noqa: F811
) -> None:
    v = two_versions
    c = v.s.connection
    v2_resource = make_resource_definition(c, v.v2, "r5_v2_resource")
    npc = uuid.UUID(v.npc)

    def count() -> int:
        return int(c.execute(text(f"SELECT count(*) FROM {_RESOURCES}")).scalar_one())

    before = count()
    with pytest.raises(ResourceRulesetMismatchError) as refused, c.begin_nested():
        track_character_resource(
            c,
            campaign_id=uuid.UUID(v.a),
            character_id=npc,
            resource_definition_id=v2_resource,
            maximum_amount=2,
        )
    assert (refused.value.safe_status_code, refused.value.safe_error_code) == (
        400,
        "resource_ruleset_mismatch",
    )
    assert count() == before
    # B, pinned to version 2, tracks it.
    track_character_resource(
        c,
        campaign_id=uuid.UUID(v.b),
        character_id=npc,
        resource_definition_id=v2_resource,
        maximum_amount=2,
    )
    assert count() == before + 1


def test_r5_no_route_begins_tracking() -> None:
    """Option (a): the only route naming resources is the adjust route, and nothing mentions tracking."""
    paths = list(create_app().openapi()["paths"])
    assert [p for p in paths if "resources" in p and "/characters/" in p] == [
        "/campaigns/{campaign_id}/characters/{character_id}/resources"
    ]
    assert not [p for p in paths if "track" in p]


# --- R6 ---------------------------------------------------------------------------------------------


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


def test_r6_unauthorized_callers_get_the_same_answer_whether_or_not_a_campaign_tracks_the_resource(
    w: World,
) -> None:
    def answers() -> dict[str, tuple]:
        body = {"resource_definition_id": w.ki, "delta": -1, "world_time_id": w.now}
        path = f"/campaigns/{w.a}/characters/{w.k}/resources"
        out: dict[str, tuple] = {}
        for name, actor in (("player", w.s.player), ("stranger", w.s.stranger)):
            response = actor.post_raw(path, body, key=actor.fresh_key())
            out[name] = (response.status_code, response.json()["error"]["code"])
        for name, campaign, scopes in (
            ("device without the scope", w.a, frozenset({"encounter_read"})),
            ("device paired to B", w.b, frozenset({"character_state_sync"})),
        ):
            response = _device(w, campaign, scopes).post(
                path, json=body, headers={"Idempotency-Key": f"r6-{uuid.uuid4().hex[:8]}"}
            )
            out[name] = (response.status_code, response.json()["error"]["code"])
        b_refused = w.adjust(w.b, -1)
        out["B's adjust"] = (b_refused.status_code, b_refused.json()["error"]["code"])
        out["B's view"] = (tuple(w.listed(w.b)), tuple(w.rows(w.b)))
        return out

    before = answers()
    assert all(
        status in (403, 404) for key, (status, *_r) in before.items() if key not in ("B's view",)
    )
    w.track(w.a, 3)  # A now tracks it
    assert answers() == before
    assert w.listed(w.a) == [("ki_point", 3, 3)]


def test_r6_a_keyed_replay_returns_the_receipt_and_writes_nothing(w: World) -> None:
    w.track(w.a, 3)
    key = w.gm.fresh_key()
    first = w.adjust(w.a, -1, key=key)
    assert first.status_code == 200, first.text
    snapshot, rows = w.writes(), w.rows(w.a)
    replay = w.adjust(w.a, -1, key=key)
    assert (replay.status_code, replay.json()) == (200, first.json())
    assert w.writes() == snapshot and w.rows(w.a) == rows


def _committed(fx: Fixture) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """(timeline, world time, the seeded `ki_point` of the campaign's pinned version) of the committed race fixture."""
    with fx.engine.connect() as connection:
        timeline, now, version = connection.execute(
            text("""
                SELECT c.timeline_id, tc.current_world_time_id, c.ruleset_version_id
                FROM campaign.campaigns c JOIN campaign.timeline_clocks tc ON tc.timeline_id = c.timeline_id
                WHERE c.campaign_id = :c
            """),
            {"c": fx.campaign_id},
        ).one()
        resource = connection.execute(
            text(
                "SELECT resource_definition_id FROM rules.resource_definitions WHERE ruleset_version_id = :v AND code = 'ki_point'"
            ),
            {"v": version},
        ).scalar_one()
    return timeline, now, resource


def _amounts(engine: Engine, character: uuid.UUID) -> dict[uuid.UUID, int]:
    with engine.connect() as connection:
        return {
            r.campaign_id: int(r.current_amount)
            for r in connection.execute(
                text(
                    f"SELECT campaign_id, current_amount FROM {_RESOURCES} WHERE character_id = :k"
                ),
                {"k": character},
            )
        }


def _events(engine: Engine, campaign: uuid.UUID) -> int:
    with engine.connect() as connection:
        return int(
            connection.execute(
                text(
                    "SELECT count(*) FROM narrative.events e JOIN narrative.event_types t "
                    "ON t.event_type_id = e.event_type_id WHERE e.campaign_id = :c AND t.code = 'resource_adjusted'"
                ),
                {"c": campaign},
            ).scalar_one()
        )


def test_r6_an_adjust_refused_at_commit_leaves_the_amount_event_and_effect_unchanged(
    build_race: Fixture,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fx = build_race
    timeline, now, resource = _committed(fx)
    with fx.engine.begin() as setup:
        track_character_resource(
            setup,
            campaign_id=fx.campaign_id,
            character_id=fx.character_id,
            resource_definition_id=resource,
            maximum_amount=3,
        )
    # The attribution is skipped after the row update: A5 refuses the whole transaction at COMMIT.
    monkeypatch.setattr(
        character_state_commands, "record_effect_attributions", lambda *a, **k: None
    )
    with pytest.raises(DBAPIError, match="has no origin attribution"):
        adjust_character_resource(
            fx.engine,
            timeline_id=timeline,
            character_id=fx.character_id,
            resource_definition_id=resource,
            delta=-1,
            world_time_id=now,
            campaign_id=fx.campaign_id,
            actor_user_id=fx.owner,
        )
    assert _amounts(fx.engine, fx.character_id) == {fx.campaign_id: 3}
    assert _events(fx.engine, fx.campaign_id) == 0
    with fx.engine.connect() as connection:
        effects = connection.execute(
            text(
                "SELECT count(*) FROM narrative.event_effects "
                "WHERE target_entity_id = :k AND target_component = 'current_amount'"
            ),
            {"k": fx.character_id},
        ).scalar_one()
    assert effects == 0


def test_r6_adjusts_in_two_campaigns_never_wait_and_adjusts_in_one_serialize(
    build_race: Fixture,  # noqa: F811
) -> None:
    fx = build_race
    timeline, now, resource = _committed(fx)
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

        b = make_authored_campaign(setup, _World, timeline_id=timeline, name="Resources Race B")  # type: ignore[arg-type]
        for campaign in (fx.campaign_id, b):
            track_character_resource(
                setup,
                campaign_id=campaign,
                character_id=fx.character_id,
                resource_definition_id=resource,
                maximum_amount=5,
            )

    def adjust(connection: Connection, campaign: uuid.UUID, delta: int) -> Any:
        return _adjust_character_resource_impl(
            connection,
            timeline_id=timeline,
            character_id=fx.character_id,
            resource_definition_id=resource,
            delta=delta,
            world_time_id=now,
            campaign_id=campaign,
            actor_user_id=fx.owner,
        )

    # A holds its adjust uncommitted; B adjusts its own row for the same character, refusing to wait at all.
    with fx.engine.connect() as holder, fx.engine.connect() as other:
        held = holder.begin()
        assert adjust(holder, fx.campaign_id, -1).changed is True
        racing = other.begin()
        other.execute(text("SET LOCAL lock_timeout = '2s'"))
        assert adjust(other, b, -2).changed is True
        racing.commit()
        held.commit()
    assert _amounts(fx.engine, fx.character_id) == {fx.campaign_id: 4, b: 3}

    # Two adjusts in A serialize on its row: the racer is observed blocked by the holder, then applies on top of it, so
    # the final amount reflects both and each has its own event.
    out = observed_race(
        fx.engine,
        lambda c: adjust(c, fx.campaign_id, -1),
        lambda c: adjust(c, fx.campaign_id, -1),
    )
    assert "error" not in out, out
    assert out["value"].changed is True and (
        out["value"].previous_amount,
        out["value"].new_amount,
    ) == (3, 2)
    assert _amounts(fx.engine, fx.character_id)[fx.campaign_id] == 2
    assert (
        _events(fx.engine, fx.campaign_id) == 3
    )  # the earlier A adjust, the holder's and the racer's


# --- R7 ---------------------------------------------------------------------------------------------


def test_r7_corrections_of_a_resource_event_are_unchanged(w: World) -> None:
    w.track(w.a, 3)
    event = w.adjust(w.a, -1).json()["event_id"]
    preview = w.gm.get(f"/campaigns/{w.a}/events/{event}/correction-preview")
    assert preview.status_code == 200, preview.text
    assert preview.json()["can_correct"] is False
    assert [(e["component"], e["reason"]) for e in preview.json()["effects"]] == [
        ("current_amount", "unsupported_effect")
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
    assert w.gm.get(f"/campaigns/{w.b}/events/{event}/correction-preview").status_code == 404


# --- R8 ---------------------------------------------------------------------------------------------


def test_r8_the_audit_log_names_the_campaign_resource_table(w: World) -> None:
    w.track(w.a, 3)
    assert w.adjust(w.a, -1).status_code == 200
    rows = w.c.execute(
        text(
            "SELECT command_name, schema_name, table_name FROM audit.change_log "
            "WHERE entity_id = :k AND command_name = 'adjust_character_resource'"
        ),
        {"k": w.k},
    ).all()
    assert [tuple(r) for r in rows] == [
        ("adjust_character_resource", "campaign", "campaign_character_resources")
    ]
