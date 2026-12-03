"""P15-C13-S02-T02: granting, revoking and listing player-character authoring delegations over real HTTP.

Plan: docs/delivery/p15-c13-s02-fresh-authoring-plan.md §4.2 (D1-D4; D3's concurrency and D5 are in
`test_character_authoring_delegation_races.py`). ADR 0021 §4.3 (OD-5): granting and revoking need campaign
`canon.edit` on the route campaign **and** `world.canon.review`; a grant also needs each operation's matching world
capability. Player characters only (OD-C13-8). Everything runs through `create_app()` on the test's rolled-back
connection; nothing here changes authoring authorization (T03 does).
"""

import uuid
from collections.abc import Iterator
from typing import Any, get_args

import pytest
from sqlalchemy import Connection, text

from dnd_ai.api.authoring_delegations import Operation
from dnd_ai.domain.authoring_responsibility import AUTHORING_OPERATIONS
from dnd_ai.domain.data_classification import replay_body
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.database.test_api_entity_lifecycle import Setup
from tests.factories import make_character, make_world_role_assignment

pytestmark = pytest.mark.database

GRANT_ALL_EDIT = ["identity_edit", "lifecycle_submit", "build_create_campaign_scoped"]
GRANT_ALL_REVIEW = ["lifecycle_publish", "lifecycle_archive_restore"]


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


class Scene(Setup):
    """`gm` owns world W and campaign A (campaign owner: `canon.edit`; world owner: every world capability). B is a
    second campaign on W; E a campaign on another world, owned by `other_owner`. The members of A:

    - `plain_gm`: the built-in `gm` role, no world role (a campaign GM without world authority);
    - `reviewer_gm`: `gm` plus `world_reviewer` (review, not edit);
    - `editor_reviewer`: `gm` plus `world_editor` and `world_reviewer` (a fully qualifying granter);
    - `world_reviewer_player`: `world_reviewer` but only the `player` role in A (no route `canon.edit`);
    - `player` (from `Setup`): the `player` role, no world role.
    """

    def __init__(self, harness: AuthoringHarness, connection: Connection) -> None:
        super().__init__(harness, connection)
        timeline = connection.execute(
            text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": self.cid},
        ).scalar_one()
        _ruleset, version = dnd5e_ids(connection)
        self.b: str = self.gm.post(
            "/campaigns",
            {
                "timeline_id": str(timeline),
                "ruleset_version_id": str(version),
                "name": "Campaign B",
                "description": None,
            },
            key=self.gm.fresh_key(),
        ).json()["campaign_id"]
        self.other_owner: Actor = harness.new_actor("Other Owner", world_creator=True)
        other = self.other_owner.post(
            "/worlds",
            {
                "name": "Other World",
                "description": None,
                "ruleset_ids": [str(_ruleset)],
                "default_ruleset_id": str(_ruleset),
                "primary_timeline": {"name": "Main", "description": None},
            },
            key=self.other_owner.fresh_key(),
        ).json()
        self.e: str = self.other_owner.post(
            "/campaigns",
            {
                "timeline_id": other["primary_timeline_id"],
                "ruleset_version_id": str(version),
                "name": "Campaign E",
                "description": None,
            },
            key=self.other_owner.fresh_key(),
        ).json()["campaign_id"]
        self.plain_gm = self._member("Plain GM", "gm")
        self.reviewer_gm = self._member("Reviewer GM", "gm", "world_reviewer")
        self.editor_reviewer = self._member(
            "Editor Reviewer", "gm", "world_editor", "world_reviewer"
        )
        self.world_reviewer_player = self._member("Reviewer Player", "player", "world_reviewer")
        self.pc = self._character("Hero", "player_character")
        self.pc_two = self._character("Second Hero", "player_character")
        self.npc = self._character("Warden", "npc")

    def _member(self, name: str, role: str, *world_roles: str) -> Actor:
        actor = self.harness.new_actor(name)
        self.connection.execute(
            text("""
                WITH m AS (
                    INSERT INTO security.campaign_memberships
                        (campaign_id, user_id, membership_status_id, joined_at)
                    VALUES (:c, :u, (SELECT membership_status_id FROM security.membership_statuses
                                     WHERE code = 'active'), now())
                    RETURNING campaign_membership_id
                )
                INSERT INTO security.membership_roles (campaign_membership_id, role_id)
                SELECT m.campaign_membership_id, r.role_id FROM m, security.roles r
                WHERE r.code = :role AND r.campaign_id IS NULL
            """),
            {"c": self.cid, "u": actor.user_id, "role": role},
        )
        for code in world_roles:
            make_world_role_assignment(self.connection, self.world_id, actor.user_id, code)
        return actor

    def _character(self, name: str, kind: str) -> str:
        character = make_character(self.connection, self.world_id, name=name, entity_type_code=kind)
        table, column = (
            ("player_characters", "player_character_id")
            if kind == "player_character"
            else ("npcs", "npc_id")
        )
        self.connection.execute(
            text(f"INSERT INTO character.{table} ({column}) VALUES (:c)"),  # noqa: S608
            {"c": character},
        )
        return str(character)

    def path(self, character: str, campaign: str | None = None, suffix: str = "") -> str:
        return f"/campaigns/{campaign or self.cid}/characters/{character}/authoring-delegations{suffix}"

    def grant(
        self,
        actor: Actor,
        operations: list[str],
        *,
        character: str | None = None,
        campaign: str | None = None,
        key: str | None = None,
        reason: str = "Campaign A runs this hero",
    ) -> Any:
        return actor.post_raw(
            self.path(character or self.pc, campaign),
            {"operations": operations, "reason": reason},
            key=key,
        )

    def revoke(
        self,
        actor: Actor,
        delegation: str,
        *,
        character: str | None = None,
        campaign: str | None = None,
        key: str | None = None,
        reason: str = "No longer needed",
    ) -> Any:
        return actor.post_raw(
            self.path(character or self.pc, campaign, f"/{delegation}/revoke"),
            {"reason": reason},
            key=key,
        )

    def rows(self, character: str | None = None) -> list[Any]:
        return list(
            self.connection.execute(
                text("""
                    SELECT d.character_authoring_delegation_id, d.campaign_id, o.code AS operation,
                           d.granted_by_user_id, d.reason, d.revoked_by_user_id, d.revoked_at
                    FROM character.character_authoring_delegations d
                    JOIN character.authoring_operations o
                      ON o.authoring_operation_id = d.authoring_operation_id
                    WHERE d.character_id = :c
                    ORDER BY d.granted_at, d.character_authoring_delegation_id
                """),
                {"c": character or self.pc},
            ).all()
        )

    def delegation_audit(self) -> list[Any]:
        return list(
            self.connection.execute(
                text("""
                    SELECT a.code AS action, cl.command_name, cl.actor_user_id, cl.reason,
                           cl.record_id, cl.entity_id, cl.world_id, cl.changed_fields, cl.table_name
                    FROM audit.change_log cl
                    JOIN audit.change_actions a ON a.change_action_id = cl.change_action_id
                    WHERE cl.table_name = 'character_authoring_delegations'
                    ORDER BY cl.change_log_id
                """)
            ).all()
        )


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> Scene:
    return Scene(harness, db_connection)


def error(response: Any) -> str | None:
    try:
        return str(response.json()["error"]["code"])
    except (ValueError, KeyError, TypeError):
        return None


def test_the_request_vocabulary_is_exactly_the_closed_operation_set() -> None:
    assert tuple(get_args(Operation)) == AUTHORING_OPERATIONS


# ---------------------------------------------------------------------------
# D1: grant authority matrix
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("who", "operations", "status", "code"),
    [
        # a campaign GM without a world role, for their own campaign
        ("plain_gm", ["lifecycle_publish"], 403, "world_authority_required"),
        ("plain_gm", ["identity_edit"], 403, "world_authority_required"),
        # a world reviewer without route `canon.edit` (only a player in A): the dependency refuses first
        ("world_reviewer_player", ["lifecycle_publish"], 403, None),
        # an operation whose matching capability (`world.canon.edit`) the granter lacks
        ("reviewer_gm", ["identity_edit"], 403, "world_authority_required"),
        ("reviewer_gm", ["lifecycle_submit"], 403, "world_authority_required"),
        ("reviewer_gm", ["build_create_campaign_scoped"], 403, "world_authority_required"),
        ("reviewer_gm", ["lifecycle_publish", "identity_edit"], 403, "world_authority_required"),
        # a member without either
        ("player", ["lifecycle_publish"], 403, None),
        # qualifying granters
        ("reviewer_gm", GRANT_ALL_REVIEW, 201, None),
        ("editor_reviewer", GRANT_ALL_EDIT + GRANT_ALL_REVIEW, 201, None),
        ("gm", list(AUTHORING_OPERATIONS), 201, None),
    ],
)
def test_d1_the_grant_authority_matrix(
    s: Scene, who: str, operations: list[str], status: int, code: str | None
) -> None:
    response = s.grant(getattr(s, who), operations)
    assert response.status_code == status, response.text
    if code is not None:
        assert error(response) == code
    if status == 201:
        assert sorted(r.operation for r in s.rows()) == sorted(operations)
        assert {str(r.campaign_id) for r in s.rows()} == {s.cid}
        assert {r.granted_by_user_id for r in s.rows()} == {getattr(s, who).user_id}
    else:
        assert s.rows() == [] and s.delegation_audit() == []


def test_d1_revoke_needs_review_and_route_canon_edit(s: Scene) -> None:
    granted = s.grant(s.gm, ["identity_edit"]).json()
    (delegation,) = granted["character_authoring_delegation_ids"]
    for actor, status in ((s.plain_gm, 403), (s.world_reviewer_player, 403), (s.player, 403)):
        assert s.revoke(actor, delegation).status_code == status
    assert s.rows()[0].revoked_at is None
    # A world reviewer with route `canon.edit` revokes even an operation they could not grant.
    assert s.revoke(s.reviewer_gm, delegation).json()["revoked"] is True


# ---------------------------------------------------------------------------
# D2: scope
# ---------------------------------------------------------------------------


def test_d2_an_npc_an_unknown_operation_and_another_worlds_campaign_are_refused(s: Scene) -> None:
    npc = s.grant(s.gm, ["identity_edit"], character=s.npc)
    assert (npc.status_code, error(npc)) == (409, "authoring_delegation_requires_player_character")
    unknown = s.grant(s.gm, ["identity_rewrite"])
    assert unknown.status_code == 422
    # The route campaign E is on another world: P is not on E's world, the same 404 as a missing character.
    foreign = s.grant(s.other_owner, ["identity_edit"], campaign=s.e)
    missing = s.grant(s.other_owner, ["identity_edit"], campaign=s.e, character=str(uuid.uuid4()))
    assert (
        (foreign.status_code, error(foreign))
        == (missing.status_code, error(missing))
        == (
            404,
            error(missing),
        )
    )
    assert s.rows() == [] and s.rows(s.npc) == []
    assert s.grant(s.gm, [], character=s.pc).status_code == 422
    assert s.grant(s.gm, ["identity_edit"], reason="").status_code == 422


def test_d2_authority_is_judged_before_the_character_is_resolved(s: Scene) -> None:
    """A caller without the world authority learns nothing about the character: an NPC, a PC and an unknown id are
    the same refusal."""
    answers = {
        (r.status_code, error(r))
        for r in (
            s.grant(s.plain_gm, ["lifecycle_publish"], character=s.npc),
            s.grant(s.plain_gm, ["lifecycle_publish"], character=s.pc),
            s.grant(s.plain_gm, ["lifecycle_publish"], character=str(uuid.uuid4())),
        )
    }
    assert answers == {(403, "world_authority_required")}


# ---------------------------------------------------------------------------
# D3: history (concurrency in the races file)
# ---------------------------------------------------------------------------


def test_d3_a_live_grant_is_a_no_op_revoke_keeps_the_row_and_a_regrant_adds_one(s: Scene) -> None:
    first = s.grant(s.gm, ["identity_edit", "lifecycle_publish"])
    assert first.status_code == 201 and first.json()["granted"] is True
    again = s.grant(s.gm, ["lifecycle_publish", "identity_edit"])
    assert again.status_code == 200 and again.json()["granted"] is False
    assert again.json()["created_delegation_ids"] == []
    assert len(s.rows()) == 2
    publish = next(r for r in s.rows() if r.operation == "lifecycle_publish")
    revoked = s.revoke(s.gm, str(publish.character_authoring_delegation_id))
    assert revoked.status_code == 200 and revoked.json()["revoked"] is True
    twice = s.revoke(s.gm, str(publish.character_authoring_delegation_id))
    assert twice.status_code == 200 and twice.json()["revoked"] is False
    kept = next(
        r
        for r in s.rows()
        if r.character_authoring_delegation_id == publish.character_authoring_delegation_id
    )
    assert kept.revoked_by_user_id == s.gm.user_id and kept.revoked_at is not None
    regrant = s.grant(s.gm, ["lifecycle_publish"])
    assert regrant.status_code == 201
    publishes = [r for r in s.rows() if r.operation == "lifecycle_publish"]
    assert len(publishes) == 2 and sum(r.revoked_at is None for r in publishes) == 1


def test_d3_a_delegation_of_another_campaign_or_character_is_the_same_404(s: Scene) -> None:
    to_b = s.grant(s.gm, ["identity_edit"], campaign=s.b).json()
    (b_delegation,) = to_b["character_authoring_delegation_ids"]
    through_a = s.revoke(s.gm, b_delegation)
    other_character = s.revoke(s.gm, b_delegation, campaign=s.b, character=s.pc_two)
    unknown = s.revoke(s.gm, str(uuid.uuid4()))
    assert {(r.status_code, error(r)) for r in (through_a, other_character, unknown)} == {
        (404, error(unknown))
    }
    assert s.rows()[0].revoked_at is None


# ---------------------------------------------------------------------------
# D4: audit
# ---------------------------------------------------------------------------


def test_d4_each_written_row_has_one_audit_row_with_actor_and_reason(s: Scene) -> None:
    granted = s.grant(s.editor_reviewer, ["identity_edit", "lifecycle_submit"], reason="Run it")
    ids = set(granted.json()["created_delegation_ids"])
    s.grant(s.editor_reviewer, ["identity_edit"], reason="Run it")  # no-op: no audit
    (submit,) = [r for r in s.rows() if r.operation == "lifecycle_submit"]
    s.revoke(s.reviewer_gm, str(submit.character_authoring_delegation_id), reason="Done")
    s.revoke(s.reviewer_gm, str(submit.character_authoring_delegation_id), reason="Done")  # no-op
    audit = s.delegation_audit()
    grants = [a for a in audit if a.command_name == "grant_character_authoring_delegation"]
    revokes = [a for a in audit if a.command_name == "revoke_character_authoring_delegation"]
    assert {str(a.record_id) for a in grants} == ids and len(grants) == 2
    assert all(
        a.action == "created"
        and a.actor_user_id == s.editor_reviewer.user_id
        and a.reason == "Run it"
        and str(a.entity_id) == s.pc
        and a.world_id == s.world_id
        and a.changed_fields["campaign_id"] == s.cid
        for a in grants
    )
    assert {a.changed_fields["operation"] for a in grants} == {"identity_edit", "lifecycle_submit"}
    (revoke,) = revokes
    assert revoke.action == "updated" and revoke.actor_user_id == s.reviewer_gm.user_id
    assert revoke.reason == "Done"
    assert revoke.record_id == submit.character_authoring_delegation_id
    assert revoke.changed_fields == {
        "campaign_id": s.cid,
        "operation": "lifecycle_submit",
        "revoked": True,
    }


# ---------------------------------------------------------------------------
# Receipts and the list
# ---------------------------------------------------------------------------


def test_a_keyed_grant_replays_its_minimal_receipt_and_writes_nothing_more(s: Scene) -> None:
    key = s.gm.fresh_key()
    first = s.grant(s.gm, ["identity_edit", "lifecycle_publish"], key=key)
    assert first.status_code == 201
    replay = s.grant(s.gm, ["identity_edit", "lifecycle_publish"], key=key)
    assert replay.status_code == 201
    assert replay.json() == {
        **replay_body(first.json()),
        "operations": ["identity_edit", "lifecycle_publish"],
    }
    assert "reason" not in replay.text and "Campaign A runs" not in replay.text
    assert len(s.rows()) == 2 and len(s.delegation_audit()) == 2
    conflict = s.grant(s.gm, ["lifecycle_submit"], key=key)
    assert conflict.status_code == 409
    revoke_key = s.gm.fresh_key()
    target = first.json()["created_delegation_ids"][0]
    assert s.revoke(s.gm, target, key=revoke_key).json()["revoked"] is True
    assert s.revoke(s.gm, target, key=revoke_key).json()["revoked"] is True  # the stored receipt
    assert len(s.delegation_audit()) == 3


def test_f1_a_keyed_grant_retried_after_another_steward_revoked_it_returns_the_receipt_and_regrants_nothing(
    s: Scene,
) -> None:
    """Review finding F-1 regression: grant with key K commits (its response lost); another authorized steward revokes
    the delegation; the retry with K returns the original receipt and creates no new delegation or audit row (the
    pre-write replay runs no effect), so access is not silently restored."""
    key = s.gm.fresh_key()
    first = s.grant(s.gm, ["identity_edit"], key=key)
    assert first.status_code == 201, first.text
    (delegation,) = first.json()["created_delegation_ids"]
    revoked = s.revoke(s.editor_reviewer, delegation)
    assert revoked.status_code == 200 and revoked.json()["revoked"] is True, revoked.text
    rows, audit = len(s.rows()), len(s.delegation_audit())
    retry = s.grant(s.gm, ["identity_edit"], key=key)
    assert retry.status_code == 201, retry.text
    assert retry.json() == {**replay_body(first.json()), "operations": ["identity_edit"]}
    assert (len(s.rows()), len(s.delegation_audit())) == (rows, audit) == (1, 2)
    assert [row.revoked_at is not None for row in s.rows()] == [True]


def test_f1_a_replay_is_judged_against_the_callers_current_authority_and_discloses_nothing(
    s: Scene,
) -> None:
    """The requirements are registered before the key is reserved, so a replay is judged at a fresh instant: a
    reviewer whose world role has ended is refused and the stored receipt does not leave."""
    key = s.reviewer_gm.fresh_key()
    first = s.grant(s.reviewer_gm, ["lifecycle_publish"], key=key)
    assert first.status_code == 201, first.text
    s.connection.execute(
        text("""
            UPDATE security.world_memberships SET ended_at = now()
            WHERE user_id = :u AND ended_at IS NULL
        """),
        {"u": s.reviewer_gm.user_id},
    )
    refused = s.grant(s.reviewer_gm, ["lifecycle_publish"], key=key)
    assert (refused.status_code, error(refused)) == (403, "world_authority_required"), refused.text
    assert first.json()["created_delegation_ids"][0] not in refused.text
    assert len(s.rows()) == 1


def test_an_unkeyed_repeat_is_idempotent_by_state(s: Scene) -> None:
    first = s.grant(s.gm, ["identity_edit"])
    assert first.status_code == 201
    again = s.grant(s.gm, ["identity_edit"])
    assert again.status_code == 200 and again.json()["granted"] is False
    target = first.json()["created_delegation_ids"][0]
    assert s.revoke(s.gm, target).json()["revoked"] is True
    assert s.revoke(s.gm, target).json()["revoked"] is False
    assert len(s.delegation_audit()) == 2


def test_the_list_shows_the_route_campaign_or_every_campaign_to_a_steward(s: Scene) -> None:
    s.grant(s.gm, ["identity_edit"])
    s.grant(s.gm, ["lifecycle_publish"], campaign=s.b)
    campaign_view = s.plain_gm.get(s.path(s.pc))
    assert campaign_view.status_code == 200
    assert campaign_view.json()["scope"] == "campaign"
    assert [d["campaign_id"] for d in campaign_view.json()["delegations"]] == [s.cid]
    steward_view = s.reviewer_gm.get(s.path(s.pc)).json()
    assert steward_view["scope"] == "world"
    assert {d["campaign_id"] for d in steward_view["delegations"]} == {s.cid, s.b}
    assert all(d["live"] for d in steward_view["delegations"])
    assert s.player.get(s.path(s.pc)).status_code == 403
    npc = s.gm.get(s.path(s.npc))
    assert (npc.status_code, error(npc)) == (409, "authoring_delegation_requires_player_character")
    assert s.gm.get(s.path(str(uuid.uuid4()))).status_code == 404
