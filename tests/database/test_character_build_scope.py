"""P15-C14-S01-T02: explicit build scope, per-character build authority and capability eligibility.

Plan: docs/delivery/p15-c14-actor-consumers-plan.md §3.2 and §6.2 (B2-B10, B12; B1 is the migration file, B11 the
race file). HTTP through the real routes on the per-test transaction, reusing C13's cutover scene (`Cut`): world W owned
by `gm` (a steward: every world capability, and the owner of campaigns A and B); `plain_gm` holds `gm` in A with no
world role; `b_gm` holds `gm` in B with no world role. A and B pin the same ruleset version on one timeline.

Non-disclosure (§3.2, C13): a player character the route campaign may not see is answered exactly as an unknown id of
the same route answers the same caller. On the build list that is the 404; on create, activate and initialize it is the
route's existing unknown-character answer (400 `build_character_invalid`), or 403 `world_authority_required` on create
for a caller without the world capability (which an unknown id needs there too).
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.database.test_character_authoring_cutover import Cut
from tests.database.test_character_authoring_delegations import error
from tests.factories import make_character, make_location, make_ruleset_version_for_world

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


class Builds(Cut):
    # -- routes -------------------------------------------------------------------------------------------------------

    def url(self, character: str, campaign: str, suffix: str = "") -> str:
        return f"/campaigns/{campaign}/authoring/characters/{character}{suffix}"

    def create_build(
        self,
        actor: Actor,
        character: str,
        campaign: str | None = None,
        scope: str | None = None,
        key: str | None = None,
    ) -> Any:
        body: dict[str, Any] = {"label": "Build"}
        if scope is not None:
            body["build_scope"] = scope
        return actor.post_raw(
            self.url(character, campaign or self.cid, "/builds"),
            body,
            key=key or actor.fresh_key(),
        )

    def list_builds(self, actor: Actor, character: str, campaign: str | None = None) -> Any:
        return actor.get(self.url(character, campaign or self.cid, "/builds"))

    def initialize(self, actor: Actor, character: str, campaign: str | None = None) -> Any:
        return actor.post_raw(
            self.url(character, campaign or self.cid, "/state/initialize"),
            {"maximum_hit_points": 10},
            key=actor.fresh_key(),
        )

    def activate(
        self,
        actor: Actor,
        character: str,
        build: str,
        campaign: str | None = None,
        expected: str | None = None,
    ) -> Any:
        return actor.post_raw(
            self.url(character, campaign or self.cid, f"/builds/{build}/activate"),
            {"expected_active_build_id": expected},
            key=actor.fresh_key(),
        )

    # -- delegations ---------------------------------------------------------------------------------------------------

    def grant(self, character: str, operation: str, campaign: str | None = None) -> str:
        response = self.gm.post_raw(
            f"/campaigns/{campaign or self.cid}/characters/{character}/authoring-delegations",
            {"operations": [operation], "reason": "Build delegation"},
            key=self.gm.fresh_key(),
        )
        assert response.status_code == 201, response.text
        (delegation,) = response.json()["created_delegation_ids"]
        return str(delegation)

    def revoke(self, character: str, delegation: str, campaign: str | None = None) -> None:
        response = self.gm.post_raw(
            f"/campaigns/{campaign or self.cid}/characters/{character}/authoring-delegations/"
            f"{delegation}/revoke",
            {"reason": "Done"},
            key=self.gm.fresh_key(),
        )
        assert response.status_code == 200, response.text

    # -- inspection ----------------------------------------------------------------------------------------------------

    def builds_of(self, character: str) -> list[Any]:
        return list(
            self.connection.execute(
                text("""
                    SELECT b.character_build_id, s.code AS scope, b.origin_campaign_id, b.created_by_user_id
                    FROM character.character_builds b
                    JOIN character.build_scopes s ON s.build_scope_id = b.build_scope_id
                    WHERE b.character_id = :c ORDER BY b.created_at, b.character_build_id
                """),
                {"c": character},
            ).all()
        )

    def written(self) -> tuple[int, int, int]:
        """Builds, state rows and build/state audit rows on the whole database (the per-test transaction)."""
        return (
            int(
                self.connection.execute(
                    text("SELECT count(*) FROM character.character_builds")
                ).scalar_one()
            ),
            int(
                self.connection.execute(
                    text("SELECT count(*) FROM campaign.campaign_character_state")
                ).scalar_one()
            ),
            int(
                self.connection.execute(
                    text(
                        "SELECT count(*) FROM audit.change_log WHERE command_name IN "
                        "('create_character_build', 'activate_character_build', 'initialize_character_state')"
                    )
                ).scalar_one()
            ),
        )

    def origin_draft(self, name: str = "Quill") -> str:
        """A draft player character originated in A by `plain_gm` (no world role)."""
        created = self.create(self.plain_gm, name=name)
        assert created.status_code == 201, created.text
        return str(created.json()["player_character_id"])

    def publish_through_a(self, character: str) -> None:
        assert self.act(self.plain_gm, character, "submit-for-review").status_code == 200
        for action in ("approve", "publish"):
            response = self.act(self.gm, character, action)
            assert response.status_code == 200, response.text


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> Builds:
    return Builds(harness, db_connection)


def _refused(response: Any) -> tuple[int, str | None]:
    return response.status_code, error(response)


def _scope_rows(s: Builds, character: str) -> list[tuple[str, Any, Any]]:
    return [
        (row.scope, row.origin_campaign_id, row.created_by_user_id)
        for row in s.builds_of(character)
    ]


# --- B2: stewardship creates world_shared, explicitly and by default --------------------------------------------------


def test_b2_a_steward_creates_world_shared_builds_explicitly_and_by_default(s: Builds) -> None:
    for scope in ("world_shared", None):
        response = s.create_build(s.gm, s.npc, scope=scope)
        assert response.status_code == 201, response.text
    assert _scope_rows(s, s.npc) == [("world_shared", None, s.gm.user_id)] * 2
    audit = (
        s.connection.execute(
            text(
                "SELECT changed_fields FROM audit.change_log WHERE command_name = 'create_character_build' "
                "AND entity_id = :c ORDER BY change_log_id"
            ),
            {"c": s.npc},
        )
        .scalars()
        .all()
    )
    assert len(audit) == 2
    assert all(row["build_scope"] == "world_shared" for row in audit), audit
    assert all("origin_campaign_id" not in row for row in audit), audit


# --- B3: a campaign GM without a world role builds no NPC -------------------------------------------------------------


def test_b3_a_campaign_gm_without_a_world_role_cannot_build_a_published_npc(s: Builds) -> None:
    before = s.written()
    for scope in ("world_shared", "campaign", None):
        assert _refused(s.create_build(s.plain_gm, s.npc, scope=scope)) == (
            403,
            "world_authority_required",
        )
    assert s.written() == before


# --- B4: the origin campaign (OD-C14-1, clarification 2) and the delegation -------------------------------------------


def test_b4_the_origin_campaign_builds_its_draft_until_publication_then_needs_a_delegation(
    s: Builds,
) -> None:
    q = s.origin_draft()
    created = s.create_build(s.plain_gm, q)  # default: no world capability -> campaign
    assert created.status_code == 201, created.text
    assert _scope_rows(s, q) == [("campaign", uuid.UUID(s.cid), s.plain_gm.user_id)]
    assert _refused(s.create_build(s.plain_gm, q, scope="world_shared")) == (
        403,
        "world_authority_required",
    )

    s.publish_through_a(q)  # first publication ends the origin rights (clarification 2)
    before = s.written()
    assert _refused(s.create_build(s.plain_gm, q, scope="campaign")) == (
        403,
        "world_authority_required",
    )
    assert s.written() == before

    delegation = s.grant(q, "build_create_campaign_scoped")
    assert s.create_build(s.plain_gm, q, scope="campaign").status_code == 201
    s.revoke(q, delegation)
    before = s.written()
    assert _refused(s.create_build(s.plain_gm, q, scope="campaign")) == (
        403,
        "world_authority_required",
    )
    assert s.written() == before
    assert [row[0] for row in _scope_rows(s, q)] == ["campaign", "campaign"]


# --- B5: a delegation is campaign- and operation-specific -------------------------------------------------------------


def test_b5_a_delegation_covers_only_its_campaign_and_its_operation(s: Builds) -> None:
    s.grant(s.pc, "build_create_campaign_scoped")  # to A
    before = s.written()
    assert _refused(s.create_build(s.b_gm, s.pc, campaign=s.b, scope="campaign")) == (
        403,
        "world_authority_required",
    )
    s.grant(s.pc_two, "identity_edit")  # an identity delegation is not a build delegation
    assert _refused(s.create_build(s.plain_gm, s.pc_two, scope="campaign")) == (
        403,
        "world_authority_required",
    )
    assert s.written() == before
    assert s.create_build(s.plain_gm, s.pc, scope="campaign").status_code == 201  # the control


# --- B6: campaign builds stay in their origin campaign ----------------------------------------------------------------


def test_b6_a_campaign_build_is_listed_and_found_only_in_its_origin_campaign(s: Builds) -> None:
    s.grant(s.pc, "build_create_campaign_scoped")
    campaign_build = s.create_build(s.plain_gm, s.pc, scope="campaign").json()["character_build_id"]
    shared_build = s.create_build(s.gm, s.pc, scope="world_shared").json()["character_build_id"]

    in_a = s.list_builds(s.plain_gm, s.pc)
    assert in_a.status_code == 200, in_a.text
    assert {(b["character_build_id"], b["build_scope"]) for b in in_a.json()["builds"]} == {
        (campaign_build, "campaign"),
        (shared_build, "world_shared"),
    }
    in_b = s.list_builds(s.gm, s.pc, s.b)
    assert in_b.status_code == 200, in_b.text
    assert [(b["character_build_id"], b["build_scope"]) for b in in_b.json()["builds"]] == [
        (shared_build, "world_shared")
    ]
    assert campaign_build not in in_b.text

    assert s.initialize(s.gm, s.pc, s.b).status_code == 201
    foreign = s.activate(s.gm, s.pc, campaign_build, s.b)
    unknown = s.activate(s.gm, s.pc, str(uuid.uuid4()), s.b)

    def answer(response: Any) -> tuple[int, str, str]:
        body = response.json()["error"]
        return (
            response.status_code,
            body["code"],
            body["message"],
        )  # all but the request's correlation id

    assert answer(foreign) == answer(unknown)
    assert foreign.status_code == 404


# --- B7 (IF-1): another campaign's GM never reaches a never-published origin character --------------------------------


def test_b7_another_campaigns_gm_gets_the_unknown_id_answer_on_every_build_route(s: Builds) -> None:
    """Shown failing on the baseline source first (plan §6.2). No `build_scope` is sent or read, so the same test runs
    on the baseline schema."""
    q = s.origin_draft()
    shared = s.create_build(s.gm, q)  # a steward through the origin campaign: allowed
    assert shared.status_code == 201, shared.text
    build = shared.json()["character_build_id"]
    assert s.initialize(s.gm, q).status_code == 201
    unknown = str(uuid.uuid4())
    before = s.written()

    for actor in (s.gm, s.b_gm):  # a GM of B with and without a world role
        assert s.list_builds(actor, q, s.b).status_code == 404
        assert _refused(s.list_builds(actor, q, s.b)) == _refused(
            s.list_builds(actor, unknown, s.b)
        )
        assert _refused(s.create_build(actor, q, s.b)) == _refused(
            s.create_build(actor, unknown, s.b)
        )
        assert _refused(s.initialize(actor, q, s.b)) == _refused(s.initialize(actor, unknown, s.b))
        assert _refused(s.activate(actor, q, build, s.b)) == _refused(
            s.activate(actor, unknown, build, s.b)
        )
    assert _refused(s.create_build(s.gm, q, s.b)) == (400, "build_character_invalid")
    assert _refused(s.create_build(s.b_gm, q, s.b)) == (403, "world_authority_required")
    assert _refused(s.initialize(s.b_gm, q, s.b)) == (400, "build_character_invalid")
    assert _refused(s.activate(s.b_gm, q, build, s.b)) == (400, "build_character_invalid")
    assert s.written() == before
    assert (
        s.list_builds(s.plain_gm, q).status_code == 200
    )  # the control: the origin campaign sees it


# --- B8: campaign builds are not activated before C15 ---------------------------------------------------------------


def test_b8_a_campaign_build_activates_nowhere_and_the_version_guard_answers_first(
    s: Builds,
) -> None:
    s.grant(s.pc, "build_create_campaign_scoped")
    build = s.create_build(s.plain_gm, s.pc, scope="campaign").json()["character_build_id"]
    assert s.initialize(s.plain_gm, s.pc).status_code == 201
    before = s.written()
    assert _refused(s.activate(s.plain_gm, s.pc, build)) == (
        409,
        "campaign_build_activation_requires_isolation",
    )
    assert _refused(s.activate(s.gm, s.pc, build)) == (
        409,
        "campaign_build_activation_requires_isolation",
    )
    assert s.written() == before

    # A campaign build of A on another ruleset version than A's pin (inserted as a fixture: no route can create one,
    # since a build is validated against its route campaign's pin) answers the version guard first.
    other_version = make_ruleset_version_for_world(s.connection, s.world_id)
    mismatched = s.connection.execute(
        text("""
            INSERT INTO character.character_builds
                (character_id, ruleset_version_id, build_scope_id, origin_campaign_id, created_by_user_id)
            VALUES (:c, :v, (SELECT build_scope_id FROM character.build_scopes WHERE code = 'campaign'), :a, :u)
            RETURNING character_build_id
        """),
        {"c": s.pc, "v": other_version, "a": s.cid, "u": s.gm.user_id},
    ).scalar_one()
    before = s.written()
    assert _refused(s.activate(s.gm, s.pc, str(mismatched))) == (400, "build_ruleset_mismatch")
    assert s.written() == before


# --- B9: eligibility does not depend on the NPC/PC kind ---------------------------------------------------------------


def test_b9_any_active_character_entity_takes_builds_and_state(s: Builds) -> None:
    bare = str(make_character(s.connection, s.world_id, name="Bare Creature"))
    created = s.create_build(s.gm, bare)
    assert created.status_code == 201, created.text
    assert _scope_rows(s, bare) == [("world_shared", None, s.gm.user_id)]
    assert s.initialize(s.gm, bare).status_code == 201
    listed = s.list_builds(s.gm, bare)
    assert listed.status_code == 200 and listed.json()["character"]["kind"] == "character"
    assert s.activate(s.gm, bare, created.json()["character_build_id"]).status_code == 200

    place = str(
        make_location(s.connection, s.world_id)
    )  # a non-character entity stays outside the build routes
    assert s.list_builds(s.gm, place).status_code == 404
    assert _refused(s.create_build(s.gm, place)) == (400, "build_character_invalid")

    s.connection.execute(
        text("""
            UPDATE core.entities SET lifecycle_status_id =
                (SELECT lifecycle_status_id FROM core.lifecycle_statuses WHERE code = 'archived')
            WHERE entity_id = :c
        """),
        {"c": s.npc},
    )
    assert _refused(s.create_build(s.gm, s.npc)) == (400, "build_character_invalid")
    assert _refused(s.initialize(s.gm, s.npc)) == (400, "build_character_invalid")


# --- B10: idempotency ---------------------------------------------------------------------------------------------------


def test_b10_a_keyed_replay_returns_the_receipt_and_a_changed_scope_is_a_conflict(
    s: Builds,
) -> None:
    first = s.create_build(s.gm, s.npc, scope="world_shared", key="b10-key")
    replay = s.create_build(s.gm, s.npc, scope="world_shared", key="b10-key")
    assert first.status_code == replay.status_code == 201
    assert first.json() == replay.json()
    assert len(s.builds_of(s.npc)) == 1
    conflict = s.create_build(s.gm, s.npc, scope="campaign", key="b10-key")
    assert conflict.status_code == 409, conflict.text
    assert len(s.builds_of(s.npc)) == 1


def test_b10_an_invalid_scope_is_a_validation_error(s: Builds) -> None:
    before = s.written()
    response = s.create_build(s.gm, s.npc, scope="legacy_unscoped")
    assert response.status_code == 422, response.text
    assert s.written() == before


# --- B12: the list payload is unchanged but for the additive scope ------------------------------------------------------


def test_b12_the_list_payload_only_gains_the_build_scope(s: Builds) -> None:
    s.create_build(s.gm, s.npc)
    body = s.list_builds(s.gm, s.npc).json()
    assert set(body) == {"character", "state", "active_build_id", "builds"}
    assert set(body["character"]) == {"character_id", "name", "kind"}
    assert set(body["builds"][0]) == {
        "character_build_id",
        "label",
        "ruleset_version_id",
        "created_at",
        "is_active",
        "counts",
        "build_scope",
    }
