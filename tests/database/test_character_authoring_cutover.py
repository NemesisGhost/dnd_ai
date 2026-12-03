"""P15-C13-S02-T03: the per-character authoring cutover (ADR 0021 §4.2-§4.4, §4.9; OD-C13-2, OD-C13-7).

Plan: docs/delivery/p15-c13-s02-fresh-authoring-plan.md §4.3 (E1-E8) and §2 clarifications 1-2. HTTP through the real
routes on the per-test transaction (the delegation tests' `Scene`): world W owned by `gm`, campaigns A (`cid`) and B on
it. `plain_gm` holds `gm` in A with no world role; `b_gm` (added here) holds `gm` in B with no world role;
`reviewer_gm` holds `gm` in A plus `world_reviewer`; `gm` holds every world capability (a steward).

The pure rule's full matrix is `tests/unit/test_character_authoring_rule.py`; these cases prove the wiring.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.database.test_character_authoring_delegations import Scene, error

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


class Cut(Scene):
    def __init__(self, harness: AuthoringHarness, connection: Connection) -> None:
        super().__init__(harness, connection)
        self.b_gm = self.harness.new_actor("B GM")
        connection.execute(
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
                WHERE r.code = 'gm' AND r.campaign_id IS NULL
            """),
            {"c": self.b, "u": self.b_gm.user_id},
        )
        self.species = next(
            o["species_id"]
            for o in self.gm.get(
                f"/campaigns/{self.cid}/authoring/player-characters/options"
            ).json()["species"]
            if o["name"].lower() == "human"
        )

    # -- helpers ------------------------------------------------------------------------------------------------------

    def create(self, actor: Actor, campaign: str | None = None, name: str = "Quill") -> Any:
        return actor.post_raw(
            f"/campaigns/{campaign or self.cid}/authoring/player-characters",
            {"name": name, "species_id": self.species, "size_category": "medium"},
            key=actor.fresh_key(),
        )

    def version(self, entity: str) -> int:
        return int(
            self.connection.execute(
                text("SELECT row_version FROM core.entities WHERE entity_id = :e"), {"e": entity}
            ).scalar_one()
        )

    def status(self, entity: str) -> str | None:
        value = self.connection.execute(
            text("""
                SELECT cs.code FROM core.entities e
                JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
                WHERE e.entity_id = :e
            """),
            {"e": entity},
        ).scalar()
        return None if value is None else str(value)

    def origin(self, entity: str) -> Any:
        return self.connection.execute(
            text("""
                SELECT origin_campaign_id, created_by_user_id
                FROM character.character_authoring_origins WHERE character_id = :e
            """),
            {"e": entity},
        ).one_or_none()

    def update(
        self, actor: Actor, entity: str, campaign: str | None = None, key: str | None = None
    ) -> Any:
        return actor.post_raw(
            f"/campaigns/{campaign or self.cid}/authoring/player-characters/{entity}/update",
            {
                "expected_row_version": self.version(entity),
                "name": f"Renamed {uuid.uuid4().hex[:6]}",
                "species_id": self.species,
                "size_category": "medium",
            },
            key=key,
        )

    def act(
        self,
        actor: Actor,
        entity: str,
        action: str,
        campaign: str | None = None,
        key: str | None = None,
    ) -> Any:
        body: dict[str, Any] = {"expected_row_version": self.version(entity)}
        if action in ("delete-draft", "reject", "restore"):
            body["reason"] = "Because"
        return actor.post_raw(
            f"/campaigns/{campaign or self.cid}/entities/{entity}/lifecycle/{action}", body, key=key
        )

    def lifecycle(self, actor: Actor, entity: str, campaign: str | None = None) -> Any:
        return actor.get(f"/campaigns/{campaign or self.cid}/entities/{entity}/lifecycle")

    def private_view(self, actor: Actor, entity: str, campaign: str | None = None) -> Any:
        return actor.get(f"/campaigns/{campaign or self.cid}/authoring/player-characters/{entity}")

    def detail(self, actor: Actor, entity: str, campaign: str | None = None) -> Any:
        return actor.get(f"/campaigns/{campaign or self.cid}/characters/{entity}")

    def search(self, actor: Actor, campaign: str) -> str:
        """The world search with unpublished definitions requested (ignored for a caller who may not see them)."""
        response = actor.get(
            f"/campaigns/{campaign}/world/search", include_noncanon="true", q="Quill"
        )
        assert response.status_code == 200, response.text
        return response.text

    def draft_steward_pc(self, name: str = "Steward Draft") -> str:
        created = self.create(self.gm, name=name)
        assert created.status_code == 201, created.text
        entity = created.json()["player_character_id"]
        assert self.origin(entity) is None
        return str(entity)

    def to(self, entity: str, *actions: str) -> None:
        """Move `entity` along the lifecycle as the steward through campaign A."""
        for action in actions:
            moved = self.act(self.gm, entity, action)
            assert moved.status_code == 200, (action, moved.text)


@pytest.fixture
def c(harness: AuthoringHarness, db_connection: Connection) -> Cut:
    return Cut(harness, db_connection)


def _ok(response: Any) -> bool:
    return response.status_code in (200, 201)


def _forbidden(response: Any) -> bool:
    return (response.status_code, error(response)) == (403, "world_authority_required")


# --- E1: T81 in full ---------------------------------------------------------------------------------------------------


def test_e1_t81_a_campaign_gms_new_player_character_from_draft_to_delegated_editing(c: Cut) -> None:
    created = c.create(c.plain_gm)
    assert created.status_code == 201, created.text
    q = created.json()["player_character_id"]
    assert c.status(q) == "draft"
    origin = c.origin(q)
    assert (str(origin.origin_campaign_id), origin.created_by_user_id) == (
        c.cid,
        c.plain_gm.user_id,
    )

    # B's GM neither sees nor edits it: lists, detail, the private reads and the edit.
    assert q not in c.search(c.b_gm, c.b)
    assert c.detail(c.b_gm, q, c.b).status_code == 404
    assert c.lifecycle(c.b_gm, q, c.b).status_code == 404
    assert c.private_view(c.b_gm, q, c.b).status_code == 404
    assert _forbidden(c.update(c.b_gm, q, c.b))
    # ... and neither does B's steward before it is submitted (hidden: the not-found answer of an unknown id).
    assert c.lifecycle(c.gm, q, c.b).status_code == 404
    assert c.update(c.gm, q, c.b).status_code == 404
    # A's GM reads, edits and sees it in lists.
    assert q in c.search(c.plain_gm, c.cid)
    assert c.lifecycle(c.plain_gm, q).status_code == 200
    assert c.private_view(c.plain_gm, q).status_code == 200
    assert _ok(c.update(c.plain_gm, q))
    # A's GM cannot publish it or grant a delegation.
    assert _forbidden(c.act(c.plain_gm, q, "approve"))
    assert c.grant(c.plain_gm, ["identity_edit"], character=q).status_code == 403

    assert _ok(c.act(c.plain_gm, q, "submit-for-review"))
    # Once submitted, a world reviewer sees it through another campaign (review rules), still B's plain GM does not.
    assert c.lifecycle(c.gm, q, c.b).status_code == 200
    assert c.lifecycle(c.b_gm, q, c.b).status_code == 404
    assert _ok(c.act(c.reviewer_gm, q, "approve"))
    assert _ok(c.act(c.reviewer_gm, q, "publish"))
    assert c.status(q) == "canon"

    # Afterwards A's GM edits only under a delegation.
    assert _forbidden(c.update(c.plain_gm, q))
    assert c.lifecycle(c.plain_gm, q).status_code == 404
    assert c.grant(c.gm, ["identity_edit"], character=q).status_code == 201
    assert _ok(c.update(c.plain_gm, q))
    assert _forbidden(c.update(c.b_gm, q, c.b))


# --- E2: the mapping, wired --------------------------------------------------------------------------------------------


def test_e2_each_delegated_operation_allows_its_actions_to_the_delegated_campaign_only(
    c: Cut,
) -> None:
    # identity_edit -> update; any delegation -> the private read; nothing for B.
    assert _forbidden(c.update(c.plain_gm, c.pc))
    assert c.lifecycle(c.plain_gm, c.pc).status_code == 404
    assert c.grant(c.gm, ["identity_edit"]).status_code == 201
    assert _ok(c.update(c.plain_gm, c.pc))
    assert c.lifecycle(c.plain_gm, c.pc).status_code == 200
    assert _forbidden(c.update(c.b_gm, c.pc, c.b))
    assert c.lifecycle(c.b_gm, c.pc, c.b).status_code == 404
    assert _forbidden(c.act(c.plain_gm, c.pc, "archive"))  # not delegated

    # lifecycle_archive_restore -> archive, restore
    assert c.grant(c.gm, ["lifecycle_archive_restore"]).status_code == 201
    assert _ok(c.act(c.plain_gm, c.pc, "archive"))
    assert _ok(c.act(c.plain_gm, c.pc, "restore"))
    assert _forbidden(c.act(c.b_gm, c.pc, "archive", c.b))

    # lifecycle_submit -> submit, return_to_draft; lifecycle_publish -> approve, reject, publish (a steward's draft)
    draft = c.draft_steward_pc()
    assert _forbidden(c.act(c.plain_gm, draft, "submit-for-review"))
    assert c.grant(c.gm, ["lifecycle_submit"], character=draft).status_code == 201
    assert _ok(c.act(c.plain_gm, draft, "submit-for-review"))
    assert _ok(c.act(c.plain_gm, draft, "return-to-draft"))
    assert _ok(c.act(c.plain_gm, draft, "submit-for-review"))
    assert _forbidden(c.act(c.plain_gm, draft, "approve"))
    assert c.grant(c.gm, ["lifecycle_publish"], character=draft).status_code == 201
    assert _ok(c.act(c.plain_gm, draft, "approve"))
    assert _ok(c.act(c.plain_gm, draft, "publish"))
    assert _forbidden(c.act(c.b_gm, draft, "archive", c.b))

    # supersede and delete_draft stay stewardship-only, whatever is delegated.
    other = c.draft_steward_pc("Steward Draft Two")
    assert (
        c.grant(
            c.gm,
            ["identity_edit", "lifecycle_submit", "lifecycle_publish", "lifecycle_archive_restore"],
            character=other,
        ).status_code
        == 201
    )
    assert _forbidden(c.act(c.plain_gm, other, "delete-draft"))
    superseded = c.plain_gm.post_raw(
        f"/campaigns/{c.cid}/entities/{c.pc}/lifecycle/supersede",
        {
            "expected_row_version": c.version(c.pc),
            "replacement_entity_id": c.pc_two,
            "replacement_expected_row_version": c.version(c.pc_two),
        },
    )
    assert _forbidden(superseded), superseded.text


# --- E3: revocation ----------------------------------------------------------------------------------------------------


def test_e3_after_revocation_the_next_command_the_private_read_and_a_replay_are_refused(
    c: Cut,
) -> None:
    granted = c.grant(c.gm, ["identity_edit"])
    assert granted.status_code == 201
    assert _ok(c.update(c.plain_gm, c.pc))
    (delegation,) = granted.json()["created_delegation_ids"]
    assert c.revoke(c.gm, delegation).json()["revoked"] is True
    assert _forbidden(c.update(c.plain_gm, c.pc))
    assert c.lifecycle(c.plain_gm, c.pc).status_code == 404
    assert c.private_view(c.plain_gm, c.pc).status_code == 404


def test_e3_a_keyed_replay_of_a_delegated_edit_is_refused_once_the_delegation_is_revoked(
    c: Cut,
) -> None:
    granted = c.grant(c.gm, ["identity_edit"])
    (delegation,) = granted.json()["created_delegation_ids"]
    key = c.plain_gm.fresh_key()
    body = {
        "expected_row_version": c.version(c.pc),
        "name": "Delegated Rename",
        "species_id": c.species,
        "size_category": "medium",
    }
    path = f"/campaigns/{c.cid}/authoring/player-characters/{c.pc}/update"
    first = c.plain_gm.post_raw(path, body, key=key)
    assert first.status_code == 200, first.text
    assert (
        c.plain_gm.post_raw(path, body, key=key).json() == first.json()
    )  # the replay, still delegated
    assert c.revoke(c.gm, delegation).json()["revoked"] is True
    refused = c.plain_gm.post_raw(path, body, key=key)
    assert _forbidden(refused), refused.text
    assert first.json()["player_character_id"] not in refused.text


# --- E4: origin limits -------------------------------------------------------------------------------------------------


def test_e4_origin_rights_end_at_first_publication_and_nothing_revives_them(c: Cut) -> None:
    q = c.create(c.plain_gm).json()["player_character_id"]
    assert _ok(c.act(c.plain_gm, q, "submit-for-review"))
    c.to(q, "approve", "publish")
    for action in ("archive", "restore"):
        c.to(q, action)
        assert _forbidden(c.update(c.plain_gm, q)), action
        assert c.lifecycle(c.plain_gm, q).status_code == 404, action
    # a delegation granted and revoked does not bring the origin back either
    (delegation,) = c.grant(c.gm, ["identity_edit"], character=q).json()["created_delegation_ids"]
    c.revoke(c.gm, delegation, character=q)
    assert _forbidden(c.update(c.plain_gm, q))
    assert c.origin(q) is not None  # the record stays; it grants nothing


def test_e4_withdraw_and_delete_are_the_origin_campaigns_only_and_a_delegation_is_inert_before_publication(
    c: Cut,
) -> None:
    q = c.create(c.plain_gm, name="Mistake").json()["player_character_id"]
    assert _ok(c.act(c.plain_gm, q, "submit-for-review"))
    # B's steward may review the submission, not withdraw it; B's plain GM sees nothing.
    assert _forbidden(c.act(c.gm, q, "return-to-draft", c.b))
    assert c.act(c.b_gm, q, "return-to-draft", c.b).status_code == 403
    assert _ok(c.act(c.plain_gm, q, "return-to-draft"))
    # A delegation to B is inert before first publication: B still cannot see or edit the pending draft.
    assert c.grant(c.gm, ["identity_edit"], character=q, campaign=c.b).status_code == 201
    assert _forbidden(c.update(c.b_gm, q, c.b))
    assert c.lifecycle(c.b_gm, q, c.b).status_code == 404
    # The origin campaign deletes its own never-published draft once nothing blocks it (here a delegation row does).
    blocked = c.act(c.plain_gm, q, "delete-draft")
    assert (blocked.status_code, error(blocked)) == (409, "entity_referenced")
    fresh = c.create(c.plain_gm, name="Second Mistake").json()["player_character_id"]
    assert c.act(c.b_gm, fresh, "delete-draft", c.b).status_code == 403
    deleted = c.act(c.plain_gm, fresh, "delete-draft")
    assert deleted.status_code == 200, deleted.text
    assert c.status(fresh) is None


def test_e4_the_creators_loss_of_canon_edit_removes_their_access(c: Cut) -> None:
    q = c.create(c.plain_gm).json()["player_character_id"]
    c.connection.execute(
        text("""
            UPDATE security.membership_roles SET revoked_at = now()
            WHERE campaign_membership_id = (
                SELECT campaign_membership_id FROM security.campaign_memberships
                WHERE campaign_id = :c AND user_id = :u
            )
        """),
        {"c": c.cid, "u": c.plain_gm.user_id},
    )
    assert c.update(c.plain_gm, q).status_code in (403, 404)
    assert c.lifecycle(c.plain_gm, q).status_code in (403, 404)
    assert c.private_view(c.plain_gm, q).status_code in (403, 404)


def test_e4_a_delegations_private_read_needs_the_callers_campaign_authority(c: Cut) -> None:
    """Owner clarification 1: a live delegation to A gives no private read to a member of A without `canon.edit`."""
    assert c.grant(c.gm, ["identity_edit"]).status_code == 201
    assert c.lifecycle(c.player, c.pc).status_code in (403, 404)
    assert c.private_view(c.player, c.pc).status_code in (403, 404)


# --- E5, E7, E8 --------------------------------------------------------------------------------------------------------


def test_e5_a_steward_created_player_character_has_no_origin_and_only_stewards_edit_it(
    c: Cut,
) -> None:
    draft = c.draft_steward_pc()
    assert _forbidden(c.update(c.plain_gm, draft))
    assert c.lifecycle(c.plain_gm, draft).status_code == 404
    assert _ok(c.update(c.gm, draft))


def test_e7_portal_flags_differ_per_character_of_the_same_type(c: Cut) -> None:
    q = c.create(c.plain_gm).json()["player_character_id"]
    own = c.detail(c.plain_gm, q).json()["authoring"]
    steward_only = c.detail(c.plain_gm, c.pc).json()["authoring"]
    assert own == {
        "campaign_originated": True,
        "can_read_private": True,
        "can_edit": True,
        "can_review": False,
    }
    assert steward_only == {
        "campaign_originated": False,
        "can_read_private": False,
        "can_edit": False,
        "can_review": False,
    }
    assert c.grant(c.gm, ["lifecycle_archive_restore"]).status_code == 201
    delegated = c.detail(c.plain_gm, c.pc).json()["authoring"]
    assert delegated == {
        "campaign_originated": False,
        "can_read_private": True,
        "can_edit": False,
        "can_review": True,
    }
    view = c.lifecycle(c.plain_gm, c.pc).json()
    assert "archive" in view["available_actions"] and "supersede" not in view["available_actions"]


def test_e8_a_pre_release_player_character_without_origin_or_delegation_is_stewardship_only(
    c: Cut,
) -> None:
    """ADR 0021 §4.9 (A-1): `pc` is a fixture row with neither an origin nor a delegation."""
    assert c.origin(c.pc) is None and c.rows(c.pc) == []
    assert _forbidden(c.update(c.plain_gm, c.pc))
    assert _forbidden(c.act(c.plain_gm, c.pc, "archive"))
    assert c.lifecycle(c.plain_gm, c.pc).status_code == 404
    assert _ok(c.update(c.gm, c.pc))
