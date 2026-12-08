"""Cross-surface isolation of conditions and resources, end to end through the API (P15-C18-S02-T02, acceptance A1-A3).

Plan: docs/delivery/p15-c18-conditions-resources-cutover-plan.md §6.4 and §8; rules foundations T22, T54; ADR 0021 §3.5.
Test-only: this file changes no production behavior.

Campaigns A and B share one timeline and one character K (a published NPC); each campaign has its own GM and player
(A's are the world owner's campaign members, B's are added to B). A legacy condition row (`poisoned`, `prone`) and a
legacy resource row (`ki_point`, 1 of 4) for K sit on the timeline throughout, written by the test through the revision-162
fixture helper, and are never read.

- A1 (T22, G2 journey): A applies and removes conditions and spends a tracked resource while B holds its own condition
  and its own tracked resource. After every step B's view (GM and player), the `npc-runtime-options` list, B's rows and
  the legacy rows are unchanged, compared whole. A's G2 events are attributed to A, a keyed replay writes nothing,
  unauthorized callers get refusals that write nothing, and A's GM is refused every correction of a G2 event with nothing
  written (G2 is not reversible). B's GM gets 404 for each of A's G2 events and none is in B's event search.
- A2 (Foundry): on the committed integration fixture, with a second campaign on the timeline, a real paired Foundry
  device scoped to A calls the three routes `applyCondition`, `removeCondition` and `adjustResource` (the paths
  `foundry-module/scripts/api-client.mjs` builds) and writes A's rows only; replays write nothing; a device without the
  scope and a device used against B's path are refused. B's rows, events and query-layer views are identical after each
  step. The Foundry routes cannot run on the authoring harness's single rolled-back transaction (the C17 limit), so
  this is a separate test; it compares B's condition and resource rows, B's event count, the legacy rows, and B's
  character view and sheet read through the query layer, and claims nothing beyond those surfaces.
- A3 (T54, G2 part): for B's GM, B's player and a controller of K in B, K reads no conditions and no tracked resources,
  no answer includes A's or a legacy value, and B's adjust is the 404.
- The client contract is unchanged: the three routes keep their methods and response fields, and no route begins
  tracking a resource (OD-C18-1 option (a); tracking is the internal administrative `track_character_resource`).
"""

import json
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from dnd_ai.api.app import create_app
from dnd_ai.commands.character_state import track_character_resource
from dnd_ai.commands.foundry_pairing import (
    consume_foundry_pairing_code,
    create_foundry_pairing_code,
)
from dnd_ai.queries.character import get_character_view
from dnd_ai.queries.character_sheet import get_character_sheet_view
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.content_support import ContentSetup, add_member
from tests.database.test_api_integration import (
    Fixture,
    _foundry_client,
    _pair_foundry_device,
    _register_system_as_gm,
)
from tests.database.test_api_integration import client_factory as integration_clients  # noqa: F401
from tests.database.test_api_integration import f as integration  # noqa: F401
from tests.database.test_api_knowledge_runtime import published_npc
from tests.database.test_api_routes_travel import clock_at
from tests.factories import (
    make_campaign,
    make_campaign_character_condition,
    make_character_condition,
    make_character_resource,
    make_condition,
    make_control_assignment,
    make_resource_definition,
)

pytestmark = pytest.mark.database

_COND = "campaign.campaign_character_conditions"
_RES = "campaign.campaign_character_resources"
_LEGACY_COND = "campaign.character_conditions"
_LEGACY_RES = "campaign.character_resources"
_G2_COMMANDS = (
    "apply_character_condition",
    "remove_character_condition",
    "adjust_character_resource",
)


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


def _definition(c: Connection, table: str, column: str, version: uuid.UUID, code: str) -> str:
    return str(
        c.execute(
            text(f"SELECT {column} FROM rules.{table} WHERE ruleset_version_id = :v AND code = :c"),
            {"v": version, "c": code},
        ).scalar_one()
    )


@dataclass
class Journey:
    s: ContentSetup
    b: str
    b_gm: Actor
    b_player: Actor
    timeline: uuid.UUID
    k: str
    now: str
    version: uuid.UUID
    poisoned: str
    stunned: str
    prone: str
    ki: str

    @property
    def c(self) -> Connection:
        return self.s.connection

    @property
    def a(self) -> str:
        return self.s.cid

    # --- routes ---------------------------------------------------------------------------------
    def apply(
        self,
        cid: str,
        condition: str,
        *,
        actor: Actor | None = None,
        key: str | None = None,
        **extra: Any,
    ) -> Any:
        who = actor or self.s.gm
        return who.post_raw(
            f"/campaigns/{cid}/characters/{self.k}/conditions",
            {"condition_id": condition, "world_time_id": self.now, **extra},
            key=key or who.fresh_key(),
        )

    def remove(self, cid: str, condition: str, *, actor: Actor | None = None) -> Any:
        who = actor or self.s.gm
        return who.post_raw(
            f"/campaigns/{cid}/characters/{self.k}/conditions/{condition}/remove",
            {"world_time_id": self.now},
            key=who.fresh_key(),
        )

    def adjust(
        self, cid: str, delta: int, *, actor: Actor | None = None, key: str | None = None
    ) -> Any:
        who = actor or self.s.gm
        return who.post_raw(
            f"/campaigns/{cid}/characters/{self.k}/resources",
            {"resource_definition_id": self.ki, "delta": delta, "world_time_id": self.now},
            key=key or who.fresh_key(),
        )

    def track(self, campaign: str, maximum: int) -> None:
        """The internal administrative command of OD-C18-1 option (a); there is no route."""
        track_character_resource(
            self.c,
            campaign_id=uuid.UUID(campaign),
            character_id=uuid.UUID(self.k),
            resource_definition_id=uuid.UUID(self.ki),
            maximum_amount=maximum,
        )

    def view(self, cid: str, actor: Actor) -> Any:
        return actor.get(f"/campaigns/{cid}/characters/{self.k}")

    def options(self, cid: str, actor: Actor) -> Any:
        return actor.get(f"/campaigns/{cid}/authoring/npc-runtime-options")

    # --- rows and counts --------------------------------------------------------------------------
    def rows(self, table: str, cid: str) -> list[tuple]:
        return [
            tuple(r)
            for r in self.c.execute(
                text(
                    f"SELECT * FROM {table} WHERE campaign_id = :c AND character_id = :k ORDER BY 3, 4"
                ),
                {"c": cid, "k": self.k},
            )
        ]

    def legacy(self) -> tuple[list[tuple], list[tuple]]:
        def read(table: str) -> list[tuple]:
            return [
                tuple(r)
                for r in self.c.execute(
                    text(
                        f"SELECT * FROM {table} WHERE timeline_id = :t AND character_id = :k ORDER BY 3"
                    ),
                    {"t": self.timeline, "k": self.k},
                )
            ]

        return read(_LEGACY_COND), read(_LEGACY_RES)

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
        """Everything a G2 command could write: rows of all four tables, events, effects, attributions, audit, receipts."""
        return tuple(
            self.c.execute(
                text(f"""
                    SELECT
                      (SELECT count(*) FROM {_COND}), (SELECT count(*) FROM {_RES}),
                      (SELECT count(*) FROM {_LEGACY_COND}), (SELECT count(*) FROM {_LEGACY_RES}),
                      (SELECT count(*) FROM narrative.events),
                      (SELECT count(*) FROM narrative.event_effects),
                      (SELECT count(*) FROM campaign.event_effect_attributions),
                      (SELECT count(*) FROM audit.change_log WHERE command_name = ANY(:names)),
                      (SELECT count(*) FROM security.idempotent_requests)
                """),
                {"names": list(_G2_COMMANDS)},
            ).one()
        )

    def b_surfaces(self) -> dict[str, Any]:
        """Everything B can see of K's mechanical state, compared whole."""
        gm, player = self.view(self.b, self.b_gm), self.view(self.b, self.b_player)
        options = self.options(self.b, self.b_gm)
        assert gm.status_code == 200 and options.status_code == 200, (gm.text, options.text)
        return {
            "gm": gm.json(),
            "player": (player.status_code, player.json() if player.status_code == 200 else None),
            "options": options.json(),
            "conditions": self.rows(_COND, self.b),
            "resources": self.rows(_RES, self.b),
            "legacy": self.legacy(),
        }


@pytest.fixture
def j(harness: AuthoringHarness, db_connection: Connection) -> Journey:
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
    b = created.json()["campaign_id"]
    b_gm, b_player = harness.new_actor("B GM"), harness.new_actor("B Player")
    add_member(db_connection, b, b_gm.user_id, "gm")
    add_member(db_connection, b, b_player.user_id, "player")
    k = published_npc(s, "Kestrel")
    # B's player controls K in B, so the player's answers are the controller tier (A1 compares them; A3 reads them).
    membership = db_connection.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": b, "u": b_player.user_id},
    ).scalar_one()
    make_control_assignment(
        db_connection, membership, uuid.UUID(k), "primary_controller", "ongoing"
    )
    poisoned, stunned, prone = (
        _definition(db_connection, "conditions", "condition_id", version, code)
        for code in ("poisoned", "stunned", "prone")
    )
    ki = _definition(
        db_connection, "resource_definitions", "resource_definition_id", version, "ki_point"
    )
    # The legacy rows a pre-switch database holds on the shared timeline, present throughout and never read.
    for condition in (poisoned, prone):
        make_character_condition(
            db_connection,
            timeline,
            uuid.UUID(k),
            uuid.UUID(condition),
            source_description="legacy-only-note",
        )
    make_character_resource(
        db_connection, timeline, uuid.UUID(k), uuid.UUID(ki), current_amount=1, maximum_amount=4
    )
    return Journey(
        s=s,
        b=b,
        b_gm=b_gm,
        b_player=b_player,
        timeline=timeline,
        k=k,
        now=now,
        version=version,
        poisoned=poisoned,
        stunned=stunned,
        prone=prone,
        ki=ki,
    )


def _event_ids(actor: Actor, cid: str) -> set[str]:
    response = actor.get(f"/campaigns/{cid}/world/search", category="event", limit=100)
    assert response.status_code == 200, response.text
    return {item["entity_id"] for item in response.json()["items"]}


def _listed(j: Journey, cid: str, actor: Actor) -> tuple[list[str], list[tuple[str, int, int]]]:
    body = j.view(cid, actor).json()
    return (
        [c["condition_code"] for c in body["conditions"]],
        [(r["resource_code"], r["current_amount"], r["maximum_amount"]) for r in body["resources"]],
    )


def test_a1_the_t22_g2_journey_leaves_campaign_b_untouched_at_every_step(j: Journey) -> None:
    legacy = j.legacy()
    assert len(legacy[0]) == 2 and len(legacy[1]) == 1
    # B holds its own condition and its own tracked resource, so "unchanged" is not trivially "empty".
    b_applied = j.apply(j.b, j.stunned, actor=j.b_gm)
    assert b_applied.status_code == 200 and b_applied.json()["changed"] is True, b_applied.text
    b_event = b_applied.json()["event_id"]
    assert j.attributed_to(b_event) == {j.b}
    j.track(j.b, 5)
    j.track(j.a, 3)
    assert _listed(j, j.b, j.b_gm) == (["stunned"], [("ki_point", 5, 5)])
    assert _listed(j, j.a, j.s.gm) == (
        [],
        [("ki_point", 3, 3)],
    )  # the legacy rows are not A's either
    before = j.b_surfaces()
    assert before["player"][0] == 200  # the controller's tier, not a refusal
    a_events: list[str] = []

    def b_unchanged(step: str) -> None:
        assert j.b_surfaces() == before, step
        assert j.legacy() == legacy, step

    def a_event(response: Any, step: str) -> str:
        assert response.status_code == 200, (step, response.text)
        assert response.json()["changed"] is True, step
        event = response.json()["event_id"]
        assert j.attributed_to(event) == {j.a}, step  # every A event is attributed to A alone
        a_events.append(event)
        return str(event)

    # A applies poisoned (held by a legacy row only) and stunned (held by B): both are real changes in A.
    key = j.s.gm.fresh_key()
    first = j.apply(j.a, j.poisoned, key=key, source_description="A's bite")
    a_event(first, "apply poisoned")
    b_unchanged("apply poisoned")
    a_event(j.apply(j.a, j.stunned), "apply stunned")
    b_unchanged("apply stunned")
    assert _listed(j, j.a, j.s.gm)[0] == ["poisoned", "stunned"]

    # A keyed replay returns the original receipt and writes nothing.
    snapshot = j.writes()
    replay = j.apply(j.a, j.poisoned, key=key, source_description="A's bite")
    assert (replay.status_code, replay.json()) == (200, first.json())
    assert j.writes() == snapshot
    b_unchanged("replayed apply")

    # A removes poisoned.
    a_event(j.remove(j.a, j.poisoned), "remove poisoned")
    b_unchanged("remove poisoned")
    assert _listed(j, j.a, j.s.gm)[0] == ["stunned"]

    # A spends a tracked resource, and a keyed replay writes nothing.
    spend_key = j.s.gm.fresh_key()
    spent = j.adjust(j.a, -1, key=spend_key)
    a_event(spent, "adjust ki")
    b_unchanged("adjust ki")
    assert _listed(j, j.a, j.s.gm)[1] == [("ki_point", 2, 3)]
    snapshot = j.writes()
    again = j.adjust(j.a, -1, key=spend_key)
    assert (again.status_code, again.json()) == (200, spent.json())
    assert j.writes() == snapshot
    b_unchanged("replayed adjust")

    # Authorization refusals write nothing, and B is still unchanged: A's player, and B's GM and player on A's paths.
    snapshot, a_conditions, a_resources = j.writes(), j.rows(_COND, j.a), j.rows(_RES, j.a)
    for name, actor in (("A player", j.s.player), ("B GM", j.b_gm), ("B player", j.b_player)):
        for response in (j.apply(j.a, j.prone, actor=actor), j.adjust(j.a, -1, actor=actor)):
            assert response.status_code in (403, 404), (name, response.text)
        assert j.writes() == snapshot, name
    assert (j.rows(_COND, j.a), j.rows(_RES, j.a)) == (a_conditions, a_resources)
    b_unchanged("authorization refusals")

    # A's GM may not correct a G2 event: every one is refused as not reversible, and nothing is written.
    snapshot, a_conditions, a_resources = j.writes(), j.rows(_COND, j.a), j.rows(_RES, j.a)
    for event in a_events:
        preview = j.s.gm.get(f"/campaigns/{j.a}/events/{event}/correction-preview")
        assert preview.status_code == 200, preview.text
        assert preview.json()["can_correct"] is False
        assert {e["reason"] for e in preview.json()["effects"]} == {"unsupported_effect"}
        for action in ("void", "correct"):
            body: dict[str, Any] = {"reason": "Mistaken"}
            if action == "correct":
                body["replacement"] = {
                    "event_type_code": "other",
                    "name": "What happened",
                    "world_time_id": j.now,
                }
            refused = j.s.gm.post_raw(
                f"/campaigns/{j.a}/events/{event}/{action}", body, key=j.s.gm.fresh_key()
            )
            assert (refused.status_code, refused.json()["error"]["code"]) == (
                409,
                "correction_not_reversible",
            ), (action, refused.text)
            assert j.writes() == snapshot
    assert (j.rows(_COND, j.a), j.rows(_RES, j.a)) == (a_conditions, a_resources)
    b_unchanged("refused corrections")

    # B's GM gets 404 for each of A's G2 events (C16), none is in B's event search, and B's own event is still found.
    in_b = _event_ids(j.b_gm, j.b)
    assert b_event in in_b
    for event in a_events:
        assert event not in in_b
        assert j.b_gm.get(f"/campaigns/{j.b}/events/{event}").status_code == 404
        assert j.b_gm.get(f"/campaigns/{j.b}/events/{event}/correction-preview").status_code == 404

    # The end state: each campaign holds exactly its own state, and the legacy rows were never touched.
    assert _listed(j, j.a, j.s.gm) == (["stunned"], [("ki_point", 2, 3)])
    assert _listed(j, j.b, j.b_gm) == (["stunned"], [("ki_point", 5, 5)])


def test_a3_k_reads_no_conditions_and_no_tracked_resources_in_a_campaign_that_holds_none(
    j: Journey,
) -> None:
    """T54, G2 part. K holds conditions and a tracked resource in A and has legacy rows on the timeline; in B it holds
    nothing. B's GM, B's player and a controller of K in B each read none, and no answer carries an A or legacy value."""
    assert j.apply(j.a, j.poisoned, source_description="A-only-note").status_code == 200
    assert j.apply(j.a, j.stunned).status_code == 200
    j.track(j.a, 3)
    assert j.adjust(j.a, -1).status_code == 200
    controller = j.b_player  # the controller of K in B (see the fixture)

    foreign = ("legacy-only-note", "A-only-note", j.poisoned, j.stunned, j.prone, j.ki, "ki_point")
    for name, actor in (("B GM", j.b_gm), ("B player and controller", controller)):
        view = j.view(j.b, actor)
        assert view.status_code == 200, (name, view.text)
        body = view.json()
        assert body.get("conditions") in (None, []), name
        assert body.get("resources") in (None, []), name
        dump = json.dumps(body)
        assert not any(value in dump for value in foreign), name

    # B's writes are the same answers as for a never-tracked resource: the 404, and a removal is a no-op.
    snapshot = j.writes()
    refused = j.adjust(j.b, -1, actor=j.b_gm)
    assert refused.status_code == 404, refused.text
    assert (
        refused.json()["error"]["code"] == "not_found"
    )  # the non-disclosing 404, not a tracking-specific code
    assert j.writes() == snapshot
    removed = j.remove(j.b, j.poisoned, actor=j.b_gm)
    assert removed.status_code == 200 and removed.json()["changed"] is False
    # A no-op removal writes no row, event, effect, attribution or audit row; like a net-zero adjust it stores the
    # keyed replay receipt (one more `security.idempotent_requests` row), as S01 recorded.
    after = j.writes()
    assert after[:8] == snapshot[:8] and after[8] == snapshot[8] + 1
    assert j.rows(_COND, j.b) == [] and j.rows(_RES, j.b) == []


def test_the_client_contract_is_unchanged_and_no_route_begins_tracking_a_resource() -> None:
    """The three routes the Foundry client and the portal call keep their methods and bodies, and nothing creates a
    resource: a resource is tracked only by the internal command."""
    spec = create_app().openapi()
    base = "/campaigns/{campaign_id}/characters/{character_id}"
    for path in (
        f"{base}/conditions",
        f"{base}/conditions/{{condition_id}}/remove",
        f"{base}/resources",
    ):
        assert set(spec["paths"][path]) == {"post"}, path
    schemas = spec["components"]["schemas"]
    # The request and response fields the clients (foundry-module/scripts/api-client.mjs, the portal) rely on. C18 changed
    # the API module's audit table names and docstrings only (`git diff 61f44ea8 HEAD -- src/dnd_ai/api/character_state.py`).
    assert set(schemas["AdjustCharacterResourceRequest"]["properties"]) == {
        "world_time_id",
        "resource_definition_id",
        "delta",
        "session_id",
        "details",
    }
    assert set(schemas["AdjustCharacterResourceResponse"]["properties"]) == {
        "event_id",
        "previous_amount",
        "new_amount",
        "changed",
    }
    assert set(schemas["ApplyCharacterConditionRequest"]["properties"]) == {
        "world_time_id",
        "condition_id",
        "source_description",
        "session_id",
        "details",
    }
    assert set(schemas["ApplyCharacterConditionResponse"]["properties"]) == {"event_id", "changed"}
    # No route's path or operation names tracking, and the resource path has no creating method.
    assert not [p for p in spec["paths"] if "track" in p.lower()]
    assert not [
        method
        for path, item in spec["paths"].items()
        for method, operation in item.items()
        if "track" in str(operation.get("operationId", "")).lower()
        and ("resource" in path or "resource" in str(operation.get("operationId", "")).lower())
    ]


# --- A2: the Foundry routes, on the committed integration fixture -----------------------------------


@dataclass
class FoundryWorld:
    f: Fixture
    b: uuid.UUID
    k: uuid.UUID
    version: uuid.UUID
    poisoned: uuid.UUID
    stunned: uuid.UUID
    ki: uuid.UUID


@pytest.fixture
def g2(integration: Fixture, postgres_engine: Engine) -> Iterator[FoundryWorld]:  # noqa: F811
    f = integration
    with postgres_engine.begin() as setup:
        version = setup.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": f.campaign_id},
        ).scalar_one()
        # B pins A's version explicitly: with `ruleset_version_id` given, `make_campaign` skips its own selection and inserts
        # that pin, so the same-version setup A2 needs is established directly and does not depend on the default choice.
        b = make_campaign(
            setup,
            f.timeline_id,
            "G2 B",
            ruleset_version_id=version,
            lifecycle_status_code="pending",
        )
        assert (
            setup.execute(
                text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
                {"c": b},
            ).scalar_one()
            == version
        )
        poisoned = make_condition(setup, version, "poisoned")
        stunned = make_condition(setup, version, "stunned")
        ki = make_resource_definition(setup, version, "ki_point")
        make_character_condition(
            setup, f.timeline_id, f.defender_id, poisoned, source_description="legacy-only-note"
        )
        make_character_resource(
            setup, f.timeline_id, f.defender_id, ki, current_amount=1, maximum_amount=4
        )
        make_campaign_character_condition(setup, b, f.defender_id, stunned)
        for campaign, maximum in ((f.campaign_id, 3), (b, 5)):
            track_character_resource(
                setup,
                campaign_id=campaign,
                character_id=f.defender_id,
                resource_definition_id=ki,
                maximum_amount=maximum,
            )
    yield FoundryWorld(f, b, f.defender_id, version, poisoned, stunned, ki)
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        for table in (_COND, _RES, _LEGACY_COND, _LEGACY_RES):
            cleanup.execute(
                text(f"DELETE FROM {table} WHERE timeline_id = :t"), {"t": f.timeline_id}
            )
        cleanup.execute(
            text("DELETE FROM campaign.event_effect_attributions WHERE campaign_id = ANY(:c)"),
            {"c": [f.campaign_id, b]},
        )
        cleanup.execute(
            text("DELETE FROM security.idempotent_requests WHERE campaign_id = ANY(:c)"),
            {"c": [f.campaign_id, b]},
        )


def test_a2_scoped_foundry_calls_write_a_rows_only_and_leave_campaign_b_untouched(
    g2: FoundryWorld,
    integration_clients: Callable[[uuid.UUID], TestClient],  # noqa: F811
    postgres_engine: Engine,
) -> None:
    f, b, k = g2.f, g2.b, g2.k

    def rows(connection: Connection, campaign: uuid.UUID) -> tuple:
        return (
            tuple(
                tuple(r)
                for r in connection.execute(
                    text(f"SELECT * FROM {_COND} WHERE campaign_id = :c ORDER BY condition_id"),
                    {"c": campaign},
                )
            ),
            tuple(
                tuple(r)
                for r in connection.execute(
                    text(
                        f"SELECT * FROM {_RES} WHERE campaign_id = :c ORDER BY resource_definition_id"
                    ),
                    {"c": campaign},
                )
            ),
        )

    def b_state() -> tuple:
        with postgres_engine.connect() as connection:
            view = get_character_view(
                connection,
                character_id=k,
                timeline_id=f.timeline_id,
                expected_world_id=f.world_id,
                include_full=True,
                campaign_id=b,
            )
            sheet = get_character_sheet_view(
                connection, character_id=k, expected_world_id=f.world_id, campaign_id=b
            )
            events = connection.execute(
                text("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"), {"c": b}
            ).scalar_one()
            legacy = tuple(
                tuple(r)
                for table in (_LEGACY_COND, _LEGACY_RES)
                for r in connection.execute(
                    text(f"SELECT * FROM {table} WHERE timeline_id = :t ORDER BY 3"),
                    {"t": f.timeline_id},
                )
            )
            return (rows(connection, b), events, view, sheet, legacy)

    def a_rows() -> tuple:
        with postgres_engine.connect() as connection:
            return rows(connection, f.campaign_id)

    def writes() -> tuple:
        with postgres_engine.connect() as connection:
            return tuple(
                connection.execute(
                    text(f"""
                        SELECT (SELECT count(*) FROM narrative.events),
                               (SELECT count(*) FROM narrative.event_effects),
                               (SELECT count(*) FROM campaign.event_effect_attributions),
                               (SELECT count(*) FROM audit.change_log WHERE command_name = ANY(:n)),
                               (SELECT count(*) FROM {_COND}), (SELECT count(*) FROM {_RES}),
                               (SELECT count(*) FROM security.idempotent_requests
                                WHERE campaign_id = ANY(:campaigns))
                    """),
                    {"n": list(_G2_COMMANDS), "campaigns": [f.campaign_id, b]},
                ).one()
            )

    def receipts() -> tuple:
        """Every stored receipt of the fixture's two campaigns, whole rows (status, response body, timestamps and all),
        so a replay that rewrote, re-completed or added a receipt cannot pass. Scoped to the fixture's campaigns so that
        unrelated receipts of the shared test database cannot affect the comparison."""
        with postgres_engine.connect() as connection:
            return tuple(
                tuple(r)
                for r in connection.execute(
                    text(
                        "SELECT * FROM security.idempotent_requests WHERE campaign_id = ANY(:c) "
                        "ORDER BY campaign_id, idempotency_key"
                    ),
                    {"c": [f.campaign_id, b]},
                )
            )

    def attributed(event: str) -> set[uuid.UUID]:
        with postgres_engine.connect() as connection:
            return {
                r[0]
                for r in connection.execute(
                    text(
                        "SELECT campaign_id FROM campaign.event_effect_attributions WHERE event_id = :e"
                    ),
                    {"e": event},
                )
            }

    system = _register_system_as_gm(integration_clients, f, f.campaign_id)
    token = _pair_foundry_device(
        postgres_engine, campaign_id=f.campaign_id, external_system_id=system, user_id=f.gm_user_id
    )
    headers = {"Authorization": f"FoundryAccess {token}"}
    base = f"/campaigns/{f.campaign_id}/characters/{k}"
    world_time = str(f.world_time_id)
    before_b, before_a, before_receipts = b_state(), a_rows(), receipts()
    assert before_b[0][0] and before_b[0][1], "B holds its own condition and resource"

    with _foundry_client(postgres_engine) as client:
        # applyCondition
        key = f"a2-{uuid.uuid4().hex[:8]}"
        body = {"condition_id": str(g2.poisoned), "world_time_id": world_time}
        applied = client.post(
            f"{base}/conditions", json=body, headers={**headers, "Idempotency-Key": key}
        )
        assert applied.status_code == 200, applied.text
        assert applied.json()["changed"] is True
        assert attributed(applied.json()["event_id"]) == {f.campaign_id}
        assert a_rows() != before_a and len(a_rows()[0]) == 1
        assert b_state() == before_b
        snapshot, stored = writes(), receipts()
        assert len(stored) == len(before_receipts) + 1  # the apply stored its one receipt
        replay = client.post(
            f"{base}/conditions", json=body, headers={**headers, "Idempotency-Key": key}
        )
        assert (replay.status_code, replay.json()) == (200, applied.json())
        assert writes() == snapshot and b_state() == before_b
        assert receipts() == stored  # the complete stored receipt, not only its count

        # adjustResource
        key = f"a2-{uuid.uuid4().hex[:8]}"
        body = {"resource_definition_id": str(g2.ki), "delta": -1, "world_time_id": world_time}
        spent = client.post(
            f"{base}/resources", json=body, headers={**headers, "Idempotency-Key": key}
        )
        assert spent.status_code == 200, spent.text
        assert attributed(spent.json()["event_id"]) == {f.campaign_id}
        with postgres_engine.connect() as connection:
            current, maximum = connection.execute(
                text(
                    f"SELECT current_amount, maximum_amount FROM {_RES} "
                    "WHERE campaign_id = :c AND character_id = :k"
                ),
                {"c": f.campaign_id, "k": k},
            ).one()
        assert (current, maximum) == (2, 3)  # A's row, not the legacy 1 of 4 and not B's 5 of 5
        assert b_state() == before_b
        snapshot, stored = writes(), receipts()
        assert len(stored) == len(before_receipts) + 2  # the adjust stored its own receipt
        again = client.post(
            f"{base}/resources", json=body, headers={**headers, "Idempotency-Key": key}
        )
        assert (again.status_code, again.json()) == (200, spent.json())
        assert writes() == snapshot and b_state() == before_b
        assert receipts() == stored

        # removeCondition
        removed = client.post(
            f"{base}/conditions/{g2.poisoned}/remove",
            json={"world_time_id": world_time},
            headers={**headers, "Idempotency-Key": f"a2-{uuid.uuid4().hex[:8]}"},
        )
        assert removed.status_code == 200 and removed.json()["changed"] is True, removed.text
        assert attributed(removed.json()["event_id"]) == {f.campaign_id}
        assert a_rows()[0] == ()
        assert b_state() == before_b

        # A route of B's, used with a device paired to A: refused, nothing written (exact-campaign scoping).
        snapshot = writes()
        wrong = client.post(
            f"/campaigns/{b}/characters/{k}/resources",
            json={"resource_definition_id": str(g2.ki), "delta": -1, "world_time_id": world_time},
            headers={**headers, "Idempotency-Key": f"a2-{uuid.uuid4().hex[:8]}"},
        )
        assert wrong.status_code in (403, 404), wrong.text
        assert writes() == snapshot and b_state() == before_b

    # A device paired without the scope is refused on all three routes, and nothing is written.
    issued = create_foundry_pairing_code(
        postgres_engine,
        requesting_user_id=f.gm_user_id,
        campaign_id=f.campaign_id,
        external_system_id=system,
        requested_scopes=frozenset({"combat_sync"}),
    )
    consumed = consume_foundry_pairing_code(
        postgres_engine,
        raw_code=issued.raw_code,
        foundry_user_id=f"foundry-user-{uuid.uuid4().hex[:8]}",
        foundry_origin="https://foundry.example.test",
        device_label="a2-unscoped-device",
    )
    unscoped = {"Authorization": f"FoundryAccess {consumed.raw_access_token}"}
    snapshot = writes()
    with _foundry_client(postgres_engine) as client:
        for path, payload in (
            (f"{base}/conditions", {"condition_id": str(g2.poisoned), "world_time_id": world_time}),
            (
                f"{base}/conditions/{g2.poisoned}/remove",
                {"world_time_id": world_time},
            ),
            (
                f"{base}/resources",
                {"resource_definition_id": str(g2.ki), "delta": -1, "world_time_id": world_time},
            ),
        ):
            response = client.post(
                path,
                json=payload,
                headers={**unscoped, "Idempotency-Key": f"a2-{uuid.uuid4().hex[:8]}"},
            )
            assert response.status_code == 403, (path, response.text)
    assert writes() == snapshot and b_state() == before_b
