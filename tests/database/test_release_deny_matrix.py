"""P15-C22 release contracts for the whole-character `campaign.view` deny (checklist V-REL-03).

ADR 0021 section 2.9: the deny "suppresses discovery, profiles, mechanics and play from every
source". Two surfaces did not apply it (findings F-C22-017 and F-C22-018): the knowledge
perspective of a character the caller controls, and the GM routes keyed by the character id.
Each refusal is checked beside the same call for a character that is not denied.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, text

from dnd_ai.queries.bootstrap import get_session_bootstrap
from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.content_support import ContentSetup
from tests.database.test_api_campaign_clock import Times
from tests.database.test_api_event_corrections import published_pc
from tests.database.test_party_membership_effective_time import AFTER, Scene
from tests.database.test_r01_s4b_routes import (  # noqa: F401
    FINAL,
    FIRST_WRITE,
    Clients,
    Ctx,
    clients,
    ctx,
    pooled,
    state,
    w,
)
from tests.database.test_r01_s5e5_group_routes import _tidy  # noqa: F401
from tests.factories import (
    make_campaign_character_resource,
    make_condition,
    make_location,
    make_resource_definition,
    make_resource_grant,
)
from tests.http_race_support import StatementGate, new_key, run_in_thread

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


def _deny(
    connection: Connection, campaign_id: str, user_id: uuid.UUID, character: str, code: str
) -> None:
    membership = connection.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": campaign_id, "u": user_id},
    ).scalar_one()
    capability = connection.execute(
        text("SELECT capability_id FROM security.capabilities WHERE code = :c"), {"c": code}
    ).scalar_one()
    make_resource_grant(
        connection,
        uuid.UUID(campaign_id),
        capability,
        grantee_campaign_membership_id=membership,
        entity_id=uuid.UUID(character),
        effect="deny",
    )


# --- GM routes keyed by the character id (F-C22-018) --------------------------------------------

OPERATIONS = (
    "hit_points",
    "temporary_hit_points",
    "condition_apply",
    "condition_remove",
    "resources",
    "location",
    "build_list",
    "build_create",
    "build_activate",
    "state_initialize",
)


class Table:
    """A campaign with two initialized characters, each with a spare build and a condition applied."""

    def __init__(self, s: ContentSetup) -> None:
        self.s = s
        connection = s.connection
        ruleset = connection.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": s.cid},
        ).scalar_one()
        self.time = Times(s).at(1)
        self.condition = str(make_condition(connection, ruleset, code="release_dazed"))
        self.other_condition = str(make_condition(connection, ruleset, code="release_slowed"))
        self.resource = str(make_resource_definition(connection, ruleset, code="release_points"))
        self.location = str(make_location(connection, uuid.UUID(str(s.world_id)), name="Square"))
        self.denied = published_pc(s, "Denied")
        self.allowed = published_pc(s, "Allowed")
        self.spare: dict[str, str] = {}
        for character in (self.denied, self.allowed):
            # Initialized for every operation but `state_initialize`, which needs a third character.
            assert self._post(self._state(character), {"maximum_hit_points": 20}).status_code == 201
            make_campaign_character_resource(
                connection,
                uuid.UUID(s.cid),
                uuid.UUID(character),
                uuid.UUID(self.resource),
                current_amount=1,
                maximum_amount=5,
            )
            applied = self.call("condition_apply", character, condition=self.other_condition)
            assert applied.status_code == 200, applied.text
            built = self.call("build_create", character)
            assert built.status_code == 201, built.text
            self.spare[character] = built.json()["character_build_id"]
        self.blank = {"denied": published_pc(s, "Blank D"), "allowed": published_pc(s, "Blank A")}

    def _post(self, url: str, body: dict[str, Any]) -> Any:
        return self.s.gm.post(url, body, key=self.s.gm.fresh_key())

    def _state(self, character: str) -> str:
        return f"/campaigns/{self.s.cid}/authoring/characters/{character}/state/initialize"

    def call(self, operation: str, character: str, *, condition: str | None = None) -> Any:
        play = f"/campaigns/{self.s.cid}/characters/{character}"
        builds = f"/campaigns/{self.s.cid}/authoring/characters/{character}/builds"
        when = {"world_time_id": self.time}
        if operation == "hit_points":
            return self._post(f"{play}/hit-points", {**when, "delta": -1})
        if operation == "temporary_hit_points":
            body = {**when, "temporary_hit_points": 3, "expected_temporary_hit_points": 0}
            return self._post(f"{play}/temporary-hit-points", body)
        if operation == "condition_apply":
            body = {**when, "condition_id": condition or self.condition}
            return self._post(f"{play}/conditions", body)
        if operation == "condition_remove":
            return self._post(f"{play}/conditions/{self.other_condition}/remove", when)
        if operation == "resources":
            body = {**when, "resource_definition_id": self.resource, "delta": 1}
            return self._post(f"{play}/resources", body)
        if operation == "location":
            return self._post(f"{play}/location", {**when, "location_id": self.location})
        if operation == "build_list":
            return self.s.gm.get(builds)
        if operation == "build_create":
            return self._post(builds, {})
        if operation == "build_activate":
            url = f"{builds}/{self.spare[character]}/activate"
            return self._post(url, {"expected_active_build_id": None})
        assert operation == "state_initialize"
        return self._post(self._state(character), {"maximum_hit_points": 12})

    def rows(self) -> tuple[int, ...]:
        """What a refused write must leave alone."""
        queries = (
            "SELECT count(*) FROM narrative.events",
            "SELECT count(*) FROM audit.change_log",
            "SELECT count(*) FROM security.idempotent_requests",
            "SELECT count(*) FROM character.character_builds",
        )
        return tuple(int(self.s.connection.execute(text(q)).scalar_one()) for q in queries)


@pytest.fixture
def table(db_connection: Connection, harness: AuthoringHarness) -> Table:
    return Table(ContentSetup(harness, db_connection))


@pytest.mark.real_relationship_policy
@pytest.mark.parametrize("operation", OPERATIONS)
def test_a_whole_character_deny_refuses_the_gm_route_and_writes_nothing(
    table: Table, operation: str
) -> None:
    blank = operation == "state_initialize"
    denied = table.blank["denied"] if blank else table.denied
    allowed = table.blank["allowed"] if blank else table.allowed
    _deny(table.s.connection, table.s.cid, table.s.gm.user_id, denied, "campaign.view")
    before = table.rows()
    refused = table.call(operation, denied)
    assert refused.status_code == 404, (operation, refused.status_code, refused.text)
    assert table.rows() == before
    control = table.call(operation, allowed)
    assert control.status_code in (200, 201), (operation, control.text)


@pytest.mark.real_relationship_policy
@pytest.mark.parametrize("operation", ("hit_points", "build_list", "location"))
def test_an_edit_only_deny_does_not_block_the_gm_route(table: Table, operation: str) -> None:
    _deny(table.s.connection, table.s.cid, table.s.gm.user_id, table.denied, "canon.edit")
    response = table.call(operation, table.denied)
    assert response.status_code == 200, (operation, response.text)


def test_a_deny_committed_during_a_gm_write_is_refused_by_its_final_check(
    ctx: Ctx,  # noqa: F811
    pooled: Engine,  # noqa: F811
    clients: Clients,  # noqa: F811
) -> None:
    """The deny commits after the route's early checks and before its last statement."""
    url = f"{ctx.w.base}/characters/{ctx.character}/hit-points"
    key = new_key()

    def call() -> Any:
        with clients.browser(ctx.w.gm_user) as client:
            body = {"world_time_id": ctx.world_time, "delta": -1}
            return client.post(url, json=body, headers={"Idempotency-Key": key})

    before = state(ctx, key)
    with StatementGate(pooled, FIRST_WRITE) as first, StatementGate(pooled, FINAL) as final:
        request = run_in_thread("release-deny", call)
        first.wait_reached()
        with ctx.w.engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            _deny(
                connection,
                str(ctx.w.campaign_id),
                ctx.w.gm_user,
                str(ctx.character),
                "campaign.view",
            )
        first.release()
        final.wait_reached()
        final.release()
        response = request.wait("the gated request finishes")
    assert response.status_code == 404, response.text
    assert state(ctx, key) == before


# --- the knowledge perspective (F-C22-017) ------------------------------------------------------


@pytest.mark.real_relationship_policy
def test_a_whole_character_deny_removes_the_controllers_knowledge_perspective(
    db_connection: Connection, harness: AuthoringHarness
) -> None:
    scene = Scene(ContentSetup(harness, db_connection))
    scene.clock_at(AFTER)
    player = scene.s.player

    def offered() -> list[str]:
        boot = get_session_bootstrap(db_connection, user_id=player.user_id)
        campaign = next(c for c in boot.campaigns if str(c.campaign_id) == scene.s.cid)
        return [str(p.character_id) for p in campaign.character_perspectives]

    assert str(scene.party_fact) in scene.item_ids(scene.knowledge(player, **scene.pair()))
    assert str(scene.private_item) in scene.item_ids(
        scene.knowledge(player, **scene.character_only())
    )
    assert offered() == [scene.tobin]

    _deny(db_connection, scene.s.cid, player.user_id, scene.tobin, "campaign.view")

    assert scene.knowledge(player, **scene.pair()).status_code == 404
    only = scene.item_ids(scene.knowledge(player, **scene.character_only()))
    assert str(scene.private_item) not in only and str(scene.party_fact) not in only
    assert str(scene.public_item) in only
    assert offered() == []
