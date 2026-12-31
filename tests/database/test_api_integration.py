"""Tests for `dnd_ai.api.integration` — Phase 10 workstream 10's command
endpoints over `dnd_ai.commands.integration.register_external_system`/
`.map_external_identifier` (docs/PLAN.md Phase 10 "command endpoints over
the existing command/application services", the `integration` domain), plus
Phase 11 workstream 1's `link_foundry_identity` endpoint. Mirrors
`tests/database/test_api_events.py`'s shape: `get_authenticated_user_id` is
overridden directly (the OIDC verification chain itself is already fully
covered by `tests/database/test_api_auth.py`) since these tests exercise
campaign-capability enforcement and the integration commands' own HTTP
wiring, not token verification.

`apply_foundry_combat_sync` has no endpoint (see `dnd_ai.api.integration`'s
own module docstring for why — deferred to a follow-up Phase 11 workstream)
and is not covered here; its command-layer behavior remains covered by
`tests/scenario/test_foundry_sync_commands.py`.
"""

import uuid
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from dnd_ai.api.app import create_app
from dnd_ai.api.auth import get_authenticated_user_id
from dnd_ai.api.deps import get_engine
from dnd_ai.commands.foundry_pairing import (
    consume_foundry_pairing_code,
    create_foundry_pairing_code,
)
from dnd_ai.commands.integration import issue_foundry_system_key, link_foundry_identity
from dnd_ai.domain.foundry_pairing import FOUNDRY_SCOPES
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_character_state,
    make_campaign_membership,
    make_character,
    make_membership_role,
    make_role,
    make_role_capability,
    make_timeline,
    make_user,
    make_world,
    make_world_time,
    oidc_principal,
)

pytestmark = pytest.mark.database

# Mirrors dnd_ai.api.integration's own private command-name constants —
# duplicated here deliberately (tests assert on the public audit.change_log
# contract, not by importing the module's private constants).
_REGISTER_EXTERNAL_SYSTEM_COMMAND = "register_external_system"
_MAP_EXTERNAL_IDENTIFIER_COMMAND = "map_external_identifier"
_LINK_FOUNDRY_IDENTITY_COMMAND = "link_foundry_identity"


class Fixture:
    def __init__(self, connection: Connection, slug: str) -> None:
        self.world_id = make_world(connection, slug=slug)
        self.timeline_id = make_timeline(connection, self.world_id, is_primary=True)
        self.campaign_id = make_campaign(
            connection, self.timeline_id, lifecycle_status_code="pending"
        )

        self.actor_id = make_character(connection, self.world_id, name="Rin")

        # Combat-sync fixtures (apply_foundry_combat_sync_endpoint tests).
        self.world_time_id = make_world_time(connection, self.world_id, 100)
        self.attacker_id = make_character(connection, self.world_id, name="Foundry Attacker")
        self.defender_id = make_character(connection, self.world_id, name="Foundry Defender")
        make_campaign_character_state(
            connection,
            self.campaign_id,
            self.defender_id,
            current_hit_points=20,
            maximum_hit_points=20,
        )

        # A second world/timeline/campaign, used only to prove
        # map_external_identifier rejects an external_system_id belonging
        # to a different world than the caller's own authorized campaign.
        self.other_world_id = make_world(connection, slug=f"{slug}-other")
        other_timeline_id = make_timeline(connection, self.other_world_id, is_primary=True)
        self.other_campaign_id = make_campaign(
            connection, other_timeline_id, "Other Campaign", lifecycle_status_code="pending"
        )

        self.gm_user_id = make_user(connection, "Integration API GM")
        gm_membership_id = make_campaign_membership(connection, self.campaign_id, self.gm_user_id)
        role_id = make_role(
            connection, campaign_id=self.campaign_id, code=f"gm_{uuid.uuid4().hex[:8]}"
        )
        canon_edit_id = lookup_id(
            connection, "security", "capabilities", "capability_id", "canon.edit"
        )
        # campaign.view too — sync_state_endpoint's own read-only
        # counterpart to canon.edit (dnd_ai.api.integration's own
        # docstring, "sync_state_endpoint") — canon.edit does not itself
        # imply campaign.view (AccessContext.has_capability checks the
        # exact capability_code, no hierarchy), so a role needs both
        # granted explicitly, mirroring how migration 086 seeds the
        # default gm role with both together.
        campaign_view_id = lookup_id(
            connection, "security", "capabilities", "capability_id", "campaign.view"
        )
        make_role_capability(connection, role_id, canon_edit_id)
        make_role_capability(connection, role_id, campaign_view_id)
        make_membership_role(connection, gm_membership_id, role_id)

        # Membership in the *other* campaign too, with the same capability —
        # used to prove the cross-world rejection is a real ownership check,
        # not just access control.
        other_gm_membership_id = make_campaign_membership(
            connection, self.other_campaign_id, self.gm_user_id
        )
        other_role_id = make_role(
            connection, campaign_id=self.other_campaign_id, code=f"gm_{uuid.uuid4().hex[:8]}"
        )
        make_role_capability(connection, other_role_id, canon_edit_id)
        make_role_capability(connection, other_role_id, campaign_view_id)
        make_membership_role(connection, other_gm_membership_id, other_role_id)

        self.capless_user_id = make_user(connection, "Integration API Capless Member")
        make_campaign_membership(connection, self.campaign_id, self.capless_user_id)

        self.outsider_user_id = make_user(connection, "Integration API Outsider")

        # link_foundry_identity_endpoint requires access.manage, not
        # canon.edit — a separate membership from self.gm_user_id (which
        # only holds canon.edit) so tests can prove that distinction, in
        # both this campaign and the other-world campaign (mirroring
        # gm_user_id's own cross-world setup above).
        self.admin_user_id = make_user(connection, "Integration API Admin")
        admin_membership_id = make_campaign_membership(
            connection, self.campaign_id, self.admin_user_id
        )
        admin_role_id = make_role(
            connection, campaign_id=self.campaign_id, code=f"admin_{uuid.uuid4().hex[:8]}"
        )
        access_manage_id = lookup_id(
            connection, "security", "capabilities", "capability_id", "access.manage"
        )
        make_role_capability(connection, admin_role_id, access_manage_id)
        make_membership_role(connection, admin_membership_id, admin_role_id)

        other_admin_membership_id = make_campaign_membership(
            connection, self.other_campaign_id, self.admin_user_id
        )
        other_admin_role_id = make_role(
            connection, campaign_id=self.other_campaign_id, code=f"admin_{uuid.uuid4().hex[:8]}"
        )
        make_role_capability(connection, other_admin_role_id, access_manage_id)
        make_membership_role(connection, other_admin_membership_id, other_admin_role_id)

        # The platform user a Foundry user id gets linked to in the tests
        # below — distinct from every actor above so assertions can't
        # accidentally pass by coincidence.
        self.link_target_user_id = make_user(connection, "Integration API Link Target")
        self.other_link_target_user_id = make_user(connection, "Integration API Other Link Target")


@pytest.fixture
def f(postgres_engine: Engine) -> Iterator[Fixture]:
    with postgres_engine.begin() as connection:
        fixture = Fixture(connection, f"integration-api-{uuid.uuid4().hex[:8]}")
    yield fixture
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        cleanup.execute(
            text("""
                DELETE FROM security.membership_roles WHERE role_id IN (
                    SELECT role_id FROM security.roles WHERE campaign_id IN (
                        SELECT campaign_id FROM campaign.campaigns
                        WHERE timeline_id IN (
                            SELECT timeline_id FROM campaign.timelines
                            WHERE world_id = ANY(:worlds)
                        )
                    )
                )
            """),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )
        cleanup.execute(
            text("""
                DELETE FROM security.role_capabilities WHERE role_id IN (
                    SELECT role_id FROM security.roles WHERE campaign_id IN (
                        SELECT campaign_id FROM campaign.campaigns
                        WHERE timeline_id IN (
                            SELECT timeline_id FROM campaign.timelines
                            WHERE world_id = ANY(:worlds)
                        )
                    )
                )
            """),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )
        cleanup.execute(
            text("""
                DELETE FROM security.roles WHERE campaign_id IN (
                    SELECT campaign_id FROM campaign.campaigns
                    WHERE timeline_id IN (
                        SELECT timeline_id FROM campaign.timelines WHERE world_id = ANY(:worlds)
                    )
                )
            """),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )
        cleanup.execute(
            text("""
                DELETE FROM security.campaign_memberships WHERE campaign_id IN (
                    SELECT campaign_id FROM campaign.campaigns
                    WHERE timeline_id IN (
                        SELECT timeline_id FROM campaign.timelines WHERE world_id = ANY(:worlds)
                    )
                )
            """),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )
        cleanup.execute(
            text("""
                DELETE FROM security.idempotent_requests WHERE campaign_id IN (
                    SELECT campaign_id FROM campaign.campaigns
                    WHERE timeline_id IN (
                        SELECT timeline_id FROM campaign.timelines WHERE world_id = ANY(:worlds)
                    )
                )
            """),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )
        cleanup.execute(  # P15-C17: campaign-keyed state (the defender's row, and any test's own)
            text("""
                DELETE FROM campaign.campaign_character_state WHERE timeline_id IN (
                    SELECT timeline_id FROM campaign.timelines WHERE world_id = ANY(:worlds)
                )
            """),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )
        cleanup.execute(
            text("""
                DELETE FROM campaign.campaigns WHERE timeline_id IN (
                    SELECT timeline_id FROM campaign.timelines WHERE world_id = ANY(:worlds)
                )
            """),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )
        cleanup.execute(
            text("DELETE FROM security.users WHERE user_id = ANY(:users)"),
            {
                "users": [
                    fixture.gm_user_id,
                    fixture.capless_user_id,
                    fixture.outsider_user_id,
                    fixture.admin_user_id,
                    fixture.link_target_user_id,
                    fixture.other_link_target_user_id,
                ]
            },
        )
        cleanup.execute(
            text("DELETE FROM core.entities WHERE world_id = ANY(:worlds)"),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )
        cleanup.execute(
            text("DELETE FROM core.worlds WHERE world_id = ANY(:worlds)"),
            {"worlds": [fixture.world_id, fixture.other_world_id]},
        )


@pytest.fixture
def client_factory(postgres_engine: Engine) -> Callable[[uuid.UUID], TestClient]:
    def _make(user_id: uuid.UUID) -> TestClient:
        app = create_app()
        app.dependency_overrides[get_engine] = lambda: postgres_engine
        app.dependency_overrides[get_authenticated_user_id] = lambda: oidc_principal(user_id)
        return TestClient(app, raise_server_exceptions=False)

    return _make


def _register_url(campaign_id: uuid.UUID) -> str:
    return f"/campaigns/{campaign_id}/integration/external-systems"


def _identifiers_url(campaign_id: uuid.UUID, external_system_id: uuid.UUID) -> str:
    return f"/campaigns/{campaign_id}/integration/external-systems/{external_system_id}/identifiers"


def _foundry_identities_url(campaign_id: uuid.UUID, external_system_id: uuid.UUID) -> str:
    return (
        f"/campaigns/{campaign_id}/integration/external-systems/{external_system_id}"
        "/foundry-identities"
    )


def _register_body() -> dict[str, object]:
    return {"system_type": "foundry", "display_name": "Test Foundry World"}


def _combat_sync_url(campaign_id: uuid.UUID) -> str:
    return f"/campaigns/{campaign_id}/integration/foundry/combat-sync"


def _start_encounter(client: TestClient, f: Fixture) -> uuid.UUID:
    response = client.post(
        f"/campaigns/{f.campaign_id}/encounters",
        json={
            "world_time_id": str(f.world_time_id),
            "participant_entity_ids": [str(f.attacker_id), str(f.defender_id)],
        },
    )
    assert response.status_code == 201, response.text
    return uuid.UUID(response.json()["encounter_id"])


def _combat_sync_body(
    f: Fixture,
    encounter_id: uuid.UUID,
    *,
    external_system_id: uuid.UUID,
    external_operation_id: str,
) -> dict[str, object]:
    return {
        "external_system_id": str(external_system_id),
        "external_operation_id": external_operation_id,
        "encounter_id": str(encounter_id),
        "round_number": 1,
        "turn_order": 0,
        "actor_entity_id": str(f.attacker_id),
        "world_time_id": str(f.world_time_id),
        "action_kind": "attack",
        "target_entity_id": str(f.defender_id),
        "hit": True,
        "damage_amount": 7,
    }


# ---------------------------------------------------------------------------
# Access control
# ---------------------------------------------------------------------------


def test_a_non_member_gets_not_found(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    with client_factory(f.outsider_user_id) as client:
        response = client.post(_register_url(f.campaign_id), json=_register_body())
    assert response.status_code == 404


def test_a_member_without_the_capability_gets_forbidden(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    with client_factory(f.capless_user_id) as client:
        response = client.post(_register_url(f.campaign_id), json=_register_body())
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# register_external_system
# ---------------------------------------------------------------------------


def test_registering_an_external_system_creates_the_row(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    with client_factory(f.gm_user_id) as client:
        response = client.post(
            _register_url(f.campaign_id),
            json={
                "system_type": "foundry",
                "display_name": "Test Foundry World",
                "external_reference": "foundry-world-123",
            },
        )
    assert response.status_code == 201, response.text
    external_system_id = uuid.UUID(response.json()["external_system_id"])

    with postgres_engine.connect() as verify:
        row = verify.execute(
            text("""
                SELECT world_id, system_type, display_name, external_reference
                FROM integration.external_systems WHERE external_system_id = :s
            """),
            {"s": external_system_id},
        ).one()
    assert row.world_id == f.world_id
    assert row.system_type == "foundry"
    assert row.display_name == "Test Foundry World"
    assert row.external_reference == "foundry-world-123"


def test_the_register_audit_row_has_no_entity_id(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    with client_factory(f.gm_user_id) as client:
        response = client.post(_register_url(f.campaign_id), json=_register_body())
    assert response.status_code == 201, response.text
    external_system_id = uuid.UUID(response.json()["external_system_id"])

    with postgres_engine.connect() as verify:
        row = verify.execute(
            text("""
                SELECT actor_user_id, entity_id, world_id, event_id, ca.code AS change_action_code
                FROM audit.change_log cl
                JOIN audit.change_actions ca ON ca.change_action_id = cl.change_action_id
                WHERE cl.record_id = :s AND cl.command_name = :c
            """),
            {"s": external_system_id, "c": _REGISTER_EXTERNAL_SYSTEM_COMMAND},
        ).one()
    assert row.actor_user_id == f.gm_user_id
    assert row.entity_id is None
    assert row.world_id == f.world_id
    assert row.event_id is None
    assert row.change_action_code == "created"


def test_a_sequential_replay_returns_the_original_response_with_no_new_row(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    key = f"replay-{uuid.uuid4().hex[:8]}"
    body = _register_body()
    with client_factory(f.gm_user_id) as client:
        first = client.post(
            _register_url(f.campaign_id), json=body, headers={"Idempotency-Key": key}
        )
        second = client.post(
            _register_url(f.campaign_id), json=body, headers={"Idempotency-Key": key}
        )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert second.json() == first.json()

    with postgres_engine.connect() as verify:
        count = verify.execute(
            text("SELECT count(*) FROM integration.external_systems WHERE world_id = :w"),
            {"w": f.world_id},
        ).scalar_one()
    assert count == 1


def test_same_key_with_a_different_payload_is_rejected(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    key = f"mismatch-{uuid.uuid4().hex[:8]}"
    with client_factory(f.gm_user_id) as client:
        first = client.post(
            _register_url(f.campaign_id), json=_register_body(), headers={"Idempotency-Key": key}
        )
        second = client.post(
            _register_url(f.campaign_id),
            json={**_register_body(), "display_name": "A different name"},
            headers={"Idempotency-Key": key},
        )

    assert first.status_code == 201, first.text
    assert second.status_code == 409, second.text


# ---------------------------------------------------------------------------
# map_external_identifier
# ---------------------------------------------------------------------------


def _register_system(client: TestClient, campaign_id: uuid.UUID) -> uuid.UUID:
    response = client.post(_register_url(campaign_id), json=_register_body())
    assert response.status_code == 201, response.text
    return uuid.UUID(response.json()["external_system_id"])


def test_mapping_an_identifier_creates_the_row(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    with client_factory(f.gm_user_id) as client:
        external_system_id = _register_system(client, f.campaign_id)
        response = client.post(
            _identifiers_url(f.campaign_id, external_system_id),
            json={"entity_id": str(f.actor_id), "external_kind": "actor", "external_id": "actor-1"},
        )
    assert response.status_code == 200, response.text
    external_identifier_id = uuid.UUID(response.json()["external_identifier_id"])

    with postgres_engine.connect() as verify:
        row = verify.execute(
            text("""
                SELECT external_system_id, entity_id, external_kind, external_id
                FROM integration.external_identifiers WHERE external_identifier_id = :i
            """),
            {"i": external_identifier_id},
        ).one()
    assert row.external_system_id == external_system_id
    assert row.entity_id == f.actor_id
    assert row.external_kind == "actor"
    assert row.external_id == "actor-1"


def test_remapping_the_same_external_object_upserts_rather_than_duplicates(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    with client_factory(f.gm_user_id) as client:
        external_system_id = _register_system(client, f.campaign_id)
        body = {"entity_id": str(f.actor_id), "external_kind": "actor", "external_id": "actor-1"}
        first = client.post(_identifiers_url(f.campaign_id, external_system_id), json=body)
        second = client.post(_identifiers_url(f.campaign_id, external_system_id), json=body)

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json() == second.json()

    with postgres_engine.connect() as verify:
        count = verify.execute(
            text(
                "SELECT count(*) FROM integration.external_identifiers "
                "WHERE external_system_id = :s"
            ),
            {"s": external_system_id},
        ).scalar_one()
    assert count == 1


def test_an_external_system_from_a_different_world_is_rejected(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    # f.gm_user_id also has canon.edit in f.other_campaign_id (a different
    # world), so this proves the cross-world ownership check itself, not
    # merely access control.
    with client_factory(f.gm_user_id) as client:
        foreign_external_system_id = _register_system(client, f.other_campaign_id)
        response = client.post(
            _identifiers_url(f.campaign_id, foreign_external_system_id),
            json={"entity_id": str(f.actor_id), "external_kind": "actor", "external_id": "actor-1"},
        )
    assert response.status_code == 404

    with postgres_engine.connect() as verify:
        count = verify.execute(
            text(
                "SELECT count(*) FROM integration.external_identifiers "
                "WHERE external_system_id = :s"
            ),
            {"s": foreign_external_system_id},
        ).scalar_one()
    assert count == 0


def test_the_map_audit_row_uses_the_mapped_entity(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    with client_factory(f.gm_user_id) as client:
        external_system_id = _register_system(client, f.campaign_id)
        response = client.post(
            _identifiers_url(f.campaign_id, external_system_id),
            json={"entity_id": str(f.actor_id), "external_kind": "actor", "external_id": "actor-1"},
        )
    assert response.status_code == 200, response.text
    external_identifier_id = uuid.UUID(response.json()["external_identifier_id"])

    with postgres_engine.connect() as verify:
        row = verify.execute(
            text("""
                SELECT actor_user_id, entity_id, world_id, ca.code AS change_action_code
                FROM audit.change_log cl
                JOIN audit.change_actions ca ON ca.change_action_id = cl.change_action_id
                WHERE cl.record_id = :i AND cl.command_name = :c
            """),
            {"i": external_identifier_id, "c": _MAP_EXTERNAL_IDENTIFIER_COMMAND},
        ).one()
    assert row.actor_user_id == f.gm_user_id
    assert row.entity_id == f.actor_id
    assert row.world_id == f.world_id
    assert row.change_action_code == "updated"


# ---------------------------------------------------------------------------
# link_foundry_identity
# ---------------------------------------------------------------------------


def _register_system_as_gm(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, campaign_id: uuid.UUID
) -> uuid.UUID:
    """register_external_system requires canon.edit, which f.admin_user_id
    (access.manage only, for link_foundry_identity below) deliberately does
    not hold — see test_a_member_with_only_canon_edit_gets_forbidden_for_
    foundry_identity_link. Registration therefore always happens as
    f.gm_user_id, on its own client, before a separate f.admin_user_id
    client performs the actual foundry-identity link under test."""
    with client_factory(f.gm_user_id) as client:
        return _register_system(client, campaign_id)


def test_a_member_with_only_canon_edit_gets_forbidden_for_foundry_identity_link(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    # f.gm_user_id holds canon.edit (sufficient for register/map above) but
    # not access.manage — proving link_foundry_identity_endpoint really
    # requires the narrower, distinct capability documented in
    # dnd_ai.api.integration's own module docstring, not just any
    # integration-administration-shaped capability.
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        response = client.post(
            _foundry_identities_url(f.campaign_id, external_system_id),
            json={"foundry_user_id": "foundry-user-1", "user_id": str(f.link_target_user_id)},
        )
    assert response.status_code == 403


def test_linking_a_foundry_identity_creates_the_row(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.admin_user_id) as client:
        response = client.post(
            _foundry_identities_url(f.campaign_id, external_system_id),
            json={"foundry_user_id": "foundry-user-1", "user_id": str(f.link_target_user_id)},
        )
    assert response.status_code == 200, response.text
    external_identity_id = uuid.UUID(response.json()["external_identity_id"])

    with postgres_engine.connect() as verify:
        row = verify.execute(
            text("""
                SELECT user_id, issuer, subject, revoked_at
                FROM security.external_identities WHERE external_identity_id = :i
            """),
            {"i": external_identity_id},
        ).one()
    assert row.user_id == f.link_target_user_id
    assert row.issuer == f"foundry:{external_system_id}"
    assert row.subject == "foundry-user-1"
    assert row.revoked_at is None


def test_relinking_the_same_foundry_user_reassigns_rather_than_duplicates(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.admin_user_id) as client:
        first = client.post(
            _foundry_identities_url(f.campaign_id, external_system_id),
            json={"foundry_user_id": "foundry-user-1", "user_id": str(f.link_target_user_id)},
        )
        second = client.post(
            _foundry_identities_url(f.campaign_id, external_system_id),
            json={
                "foundry_user_id": "foundry-user-1",
                "user_id": str(f.other_link_target_user_id),
            },
        )
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    external_identity_id = uuid.UUID(first.json()["external_identity_id"])
    assert uuid.UUID(second.json()["external_identity_id"]) == external_identity_id

    with postgres_engine.connect() as verify:
        rows = verify.execute(
            text("""
                SELECT user_id FROM security.external_identities
                WHERE issuer = :issuer AND subject = 'foundry-user-1'
            """),
            {"issuer": f"foundry:{external_system_id}"},
        ).all()
    assert len(rows) == 1
    assert rows[0].user_id == f.other_link_target_user_id


def test_a_foundry_link_for_an_external_system_from_a_different_world_is_rejected(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    # f.admin_user_id also has access.manage in f.other_campaign_id (a
    # different world), so this proves the cross-world ownership check
    # itself, not merely access control — mirrors
    # test_an_external_system_from_a_different_world_is_rejected above.
    foreign_external_system_id = _register_system_as_gm(client_factory, f, f.other_campaign_id)
    with client_factory(f.admin_user_id) as client:
        response = client.post(
            _foundry_identities_url(f.campaign_id, foreign_external_system_id),
            json={"foundry_user_id": "foundry-user-1", "user_id": str(f.link_target_user_id)},
        )
    assert response.status_code == 404

    with postgres_engine.connect() as verify:
        count = verify.execute(
            text("SELECT count(*) FROM security.external_identities WHERE issuer = :issuer"),
            {"issuer": f"foundry:{foreign_external_system_id}"},
        ).scalar_one()
    assert count == 0


def test_a_nonexistent_target_user_is_rejected(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.admin_user_id) as client:
        response = client.post(
            _foundry_identities_url(f.campaign_id, external_system_id),
            json={"foundry_user_id": "foundry-user-1", "user_id": str(uuid.uuid4())},
        )
    assert response.status_code == 400


def test_the_foundry_identity_audit_row_has_no_entity_id(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.admin_user_id) as client:
        response = client.post(
            _foundry_identities_url(f.campaign_id, external_system_id),
            json={"foundry_user_id": "foundry-user-1", "user_id": str(f.link_target_user_id)},
        )
    assert response.status_code == 200, response.text
    external_identity_id = uuid.UUID(response.json()["external_identity_id"])

    with postgres_engine.connect() as verify:
        row = verify.execute(
            text("""
                SELECT actor_user_id, entity_id, world_id, event_id, ca.code AS change_action_code
                FROM audit.change_log cl
                JOIN audit.change_actions ca ON ca.change_action_id = cl.change_action_id
                WHERE cl.record_id = :i AND cl.command_name = :c
            """),
            {"i": external_identity_id, "c": _LINK_FOUNDRY_IDENTITY_COMMAND},
        ).one()
    assert row.actor_user_id == f.admin_user_id
    assert row.entity_id is None
    assert row.world_id == f.world_id
    assert row.event_id is None
    assert row.change_action_code == "updated"


# ---------------------------------------------------------------------------
# apply_foundry_combat_sync
# ---------------------------------------------------------------------------


def test_a_member_without_canon_edit_gets_forbidden_for_combat_sync(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
    with client_factory(f.capless_user_id) as client:
        response = client.post(
            _combat_sync_url(f.campaign_id),
            json=_combat_sync_body(
                f,
                encounter_id,
                external_system_id=external_system_id,
                external_operation_id=f"op-{uuid.uuid4().hex[:8]}",
            ),
        )
    assert response.status_code == 403


def test_a_foundry_combat_sync_updates_persistent_character_state(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
        response = client.post(
            _combat_sync_url(f.campaign_id),
            json=_combat_sync_body(
                f,
                encounter_id,
                external_system_id=external_system_id,
                external_operation_id=f"op-{uuid.uuid4().hex[:8]}",
            ),
        )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["previous_hit_points"] == 20
    assert body["new_hit_points"] == 13
    assert body["event_id"] is not None
    assert body["replayed"] is False

    with postgres_engine.connect() as verify:
        hp = verify.execute(
            text(
                "SELECT current_hit_points FROM campaign.campaign_character_state "
                "WHERE campaign_id = :campaign AND character_id = :c"
            ),
            {"campaign": f.campaign_id, "c": f.defender_id},
        ).scalar()
    assert hp == 13


def test_a_combat_sync_for_an_encounter_from_a_different_campaign_is_not_found(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    # f.gm_user_id also has canon.edit in f.other_campaign_id, so this
    # proves the encounter-ownership check itself, not merely access
    # control — mirrors dnd_ai.api.encounters' own cross-campaign test.
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
        response = client.post(
            _combat_sync_url(f.other_campaign_id),
            json=_combat_sync_body(
                f,
                encounter_id,
                external_system_id=external_system_id,
                external_operation_id=f"op-{uuid.uuid4().hex[:8]}",
            ),
        )
    assert response.status_code == 404


def test_replaying_the_same_operation_id_is_idempotent(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    operation_id = f"op-{uuid.uuid4().hex[:8]}"
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
        body = _combat_sync_body(
            f,
            encounter_id,
            external_system_id=external_system_id,
            external_operation_id=operation_id,
        )
        first = client.post(_combat_sync_url(f.campaign_id), json=body)
        second = client.post(_combat_sync_url(f.campaign_id), json=body)
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["replayed"] is False
    assert second.json()["replayed"] is True
    assert second.json()["sync_job_id"] == first.json()["sync_job_id"]
    assert second.json()["new_hit_points"] == first.json()["new_hit_points"]


def test_a_conflicting_replay_is_rejected_as_a_conflict(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    operation_id = f"op-{uuid.uuid4().hex[:8]}"
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
        first_body = _combat_sync_body(
            f,
            encounter_id,
            external_system_id=external_system_id,
            external_operation_id=operation_id,
        )
        first = client.post(_combat_sync_url(f.campaign_id), json=first_body)
        second_body = {**first_body, "damage_amount": 3}
        second = client.post(_combat_sync_url(f.campaign_id), json=second_body)
    assert first.status_code == 201, first.text
    assert second.status_code == 409, second.text


def test_a_genuine_foundrysystem_credential_cannot_call_the_combat_sync_endpoint(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    # Workstream 11R High-severity finding 2: a genuine `Authorization:
    # FoundrySystem ...` credential (not the client_factory get_
    # authenticated_user_id override every other test in this file uses) —
    # linked, bound, and, before this correction, fully able to reach this
    # endpoint — must now be rejected outright at the authentication
    # boundary. Replaces the pre-retirement version of this test, which
    # proved the opposite (success).
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)

    link_foundry_identity(
        postgres_engine,
        external_system_id=external_system_id,
        foundry_user_id="foundry-user-combat",
        user_id=f.gm_user_id,
    )
    key_result = issue_foundry_system_key(
        postgres_engine,
        external_system_id=external_system_id,
        principal_foundry_user_id="foundry-user-combat",
    )

    app = create_app()
    app.dependency_overrides[get_engine] = lambda: postgres_engine
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(
            _combat_sync_url(f.campaign_id),
            json=_combat_sync_body(
                f,
                encounter_id,
                external_system_id=external_system_id,
                external_operation_id=f"op-{uuid.uuid4().hex[:8]}",
            ),
            headers={"Authorization": f"FoundrySystem {external_system_id}.{key_result.raw_key}"},
        )
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# sync_state
# ---------------------------------------------------------------------------


def _sync_state_url(
    campaign_id: uuid.UUID,
    external_system_id: uuid.UUID,
    *,
    target_entity_id: uuid.UUID | None = None,
    target_encounter_id: uuid.UUID | None = None,
) -> str:
    query: dict[str, str] = {}
    if target_entity_id is not None:
        query["target_entity_id"] = str(target_entity_id)
    if target_encounter_id is not None:
        query["target_encounter_id"] = str(target_encounter_id)
    base = f"/campaigns/{campaign_id}/integration/external-systems/{external_system_id}/sync-state"
    if not query:
        return base
    return base + "?" + "&".join(f"{k}={v}" for k, v in query.items())


def test_a_non_member_gets_not_found_for_sync_state(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.outsider_user_id) as client:
        response = client.get(
            _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=uuid.uuid4())
        )
    assert response.status_code == 404


def test_a_member_without_campaign_view_gets_forbidden_for_sync_state(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.capless_user_id) as client:
        response = client.get(
            _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=uuid.uuid4())
        )
    assert response.status_code == 403


def test_supplying_both_targets_is_rejected(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        response = client.get(
            _sync_state_url(
                f.campaign_id,
                external_system_id,
                target_entity_id=f.defender_id,
                target_encounter_id=uuid.uuid4(),
            )
        )
    assert response.status_code == 400


def test_supplying_neither_target_is_rejected(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        response = client.get(_sync_state_url(f.campaign_id, external_system_id))
    assert response.status_code == 400


def test_a_never_synced_encounter_returns_not_found(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
        response = client.get(
            _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=encounter_id)
        )
    assert response.status_code == 404


def test_sync_state_reflects_a_completed_combat_sync(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
        sync_response = client.post(
            _combat_sync_url(f.campaign_id),
            json=_combat_sync_body(
                f,
                encounter_id,
                external_system_id=external_system_id,
                external_operation_id=f"op-{uuid.uuid4().hex[:8]}",
            ),
        )
        assert sync_response.status_code == 201, sync_response.text

        response = client.get(
            _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=encounter_id)
        )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["external_system_id"] == str(external_system_id)
    assert body["target_encounter_id"] == str(encounter_id)
    assert body["target_entity_id"] is None
    assert body["sync_status"] == "synced"
    assert body["last_sync_job_id"] == sync_response.json()["sync_job_id"]
    assert body["last_sync_job_status"] == "completed"
    assert body["last_sync_job_error_message"] is None
    assert body["last_synced_at"] is not None


def test_sync_state_for_an_encounter_from_a_different_campaign_is_not_found(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    # f.gm_user_id also has campaign.view in f.other_campaign_id, so this
    # proves the encounter-ownership check itself, not merely access
    # control.
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
        response = client.get(
            _sync_state_url(
                f.other_campaign_id, external_system_id, target_encounter_id=encounter_id
            )
        )
    assert response.status_code == 404


def test_sync_state_for_an_entity_from_a_different_world_is_not_found(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture
) -> None:
    # f.actor_id belongs to f.world_id, not f.other_world_id — this proves
    # the world-ownership check for the target_entity_id branch, mirroring
    # the encounter-ownership test above for the target_encounter_id one.
    external_system_id = _register_system_as_gm(client_factory, f, f.other_campaign_id)
    with client_factory(f.gm_user_id) as client:
        response = client.get(
            _sync_state_url(f.other_campaign_id, external_system_id, target_entity_id=f.actor_id)
        )
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# FoundrySystem credential retirement (Workstream 11R High-severity
# finding 2): a genuine, fully-valid legacy credential (linked, bound,
# active — every precondition the pre-retirement design required) is
# rejected outright, before any per-route authorization is ever reached,
# across every route this module exposes — including the three that used
# to be part of the bounded adapter-facing surface
# (map_external_identifier_endpoint/apply_foundry_combat_sync_endpoint/
# sync_state_endpoint, which used to *accept* this exact credential shape).
# See tests/database/test_api_auth.py's own "FoundrySystem credential is
# retired" section for the dependency-level proof this mirrors at the
# route level; `issue_foundry_system_key_endpoint` itself no longer
# exists as a route at all (dnd_ai.api.integration's own docstring, "Legacy
# FoundrySystem key issuance retired").
# ---------------------------------------------------------------------------


def _foundry_headers(external_system_id: uuid.UUID, raw_key: str) -> dict[str, str]:
    return {"Authorization": f"FoundrySystem {external_system_id}.{raw_key}"}


def _issue_and_link(
    postgres_engine: Engine,
    *,
    external_system_id: uuid.UUID,
    user_id: uuid.UUID,
    foundry_user_id: str,
) -> str:
    """Links foundry_user_id to user_id, then issues a real system key for
    external_system_id bound to that same foundry_user_id — a genuinely
    valid legacy credential, minted through the domain-layer commands
    directly (the HTTP issuance endpoint that used to do this is removed)."""
    link_foundry_identity(
        postgres_engine,
        external_system_id=external_system_id,
        foundry_user_id=foundry_user_id,
        user_id=user_id,
    )
    key_result = issue_foundry_system_key(
        postgres_engine,
        external_system_id=external_system_id,
        principal_foundry_user_id=foundry_user_id,
    )
    assert key_result.principal_user_id == user_id
    return key_result.raw_key


def _foundry_client(postgres_engine: Engine) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_engine] = lambda: postgres_engine
    return TestClient(app, raise_server_exceptions=False)


def test_a_genuine_foundrysystem_credential_is_rejected_across_every_route_in_this_module(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
    raw_key = _issue_and_link(
        postgres_engine,
        external_system_id=external_system_id,
        user_id=f.gm_user_id,
        foundry_user_id="foundry-retired",
    )
    headers = _foundry_headers(external_system_id, raw_key)

    with _foundry_client(postgres_engine) as client:
        register_response = client.post(
            _register_url(f.campaign_id), json=_register_body(), headers=headers
        )
        link_response = client.post(
            _foundry_identities_url(f.campaign_id, external_system_id),
            json={"foundry_user_id": "foundry-user-1", "user_id": str(f.link_target_user_id)},
            headers=headers,
        )
        map_response = client.post(
            _identifiers_url(f.campaign_id, external_system_id),
            json={"entity_id": str(f.actor_id), "external_kind": "actor", "external_id": "actor-1"},
            headers=headers,
        )
        combat_sync_response = client.post(
            _combat_sync_url(f.campaign_id),
            json=_combat_sync_body(
                f,
                encounter_id,
                external_system_id=external_system_id,
                external_operation_id=f"op-{uuid.uuid4().hex[:8]}",
            ),
            headers=headers,
        )
        sync_state_response = client.get(
            _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=encounter_id),
            headers=headers,
        )

    assert register_response.status_code == 401
    assert link_response.status_code == 401
    assert map_response.status_code == 401
    assert combat_sync_response.status_code == 401
    assert sync_state_response.status_code == 401


# ---------------------------------------------------------------------------
# FoundryAccess credential scope (Phase 11R workstream F) — the paired-
# device replacement, exact-campaign-scoped rather than world-scoped.
# Representative coverage for one of the three routes converted in this
# module (map_external_identifier_endpoint); apply_foundry_combat_sync_
# endpoint/sync_state_endpoint share the identical require_campaign_
# capability(allow_foundry_access=True) wiring, already proven generically
# by tests/database/test_api_auth.py's own allow_foundry_access gate tests
# and tests/unit/test_authenticated_principal.py's field-validation tests.
# ---------------------------------------------------------------------------


def _pair_foundry_device(
    postgres_engine: Engine,
    *,
    campaign_id: uuid.UUID,
    external_system_id: uuid.UUID,
    user_id: uuid.UUID,
) -> str:
    """Mints a real, valid FoundryAccess token bound to campaign_id via the
    actual pairing-code create/consume commands (not HTTP) — the minimal
    real-credential setup this module's own `_issue_and_link` establishes
    for the legacy FoundrySystem path, applied to the Workstream D/E
    pairing commands instead."""
    issued = create_foundry_pairing_code(
        postgres_engine,
        requesting_user_id=user_id,
        campaign_id=campaign_id,
        external_system_id=external_system_id,
        requested_scopes=FOUNDRY_SCOPES,
    )
    consumed = consume_foundry_pairing_code(
        postgres_engine,
        raw_code=issued.raw_code,
        foundry_user_id=f"foundry-user-{uuid.uuid4().hex[:8]}",
        foundry_origin="https://foundry.example.test",
        device_label="integration-test-device",
    )
    return consumed.raw_access_token


def test_a_foundryaccess_credential_for_this_campaigns_own_connection_can_map_an_external_identifier(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    raw_access_token = _pair_foundry_device(
        postgres_engine,
        campaign_id=f.campaign_id,
        external_system_id=external_system_id,
        user_id=f.gm_user_id,
    )
    with _foundry_client(postgres_engine) as client:
        response = client.post(
            _identifiers_url(f.campaign_id, external_system_id),
            json={"entity_id": str(f.actor_id), "external_kind": "actor", "external_id": "actor-1"},
            headers={"Authorization": f"FoundryAccess {raw_access_token}"},
        )
    assert response.status_code == 200, response.text


def test_a_foundryaccess_credential_for_a_different_campaign_cannot_map_an_external_identifier(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    # f.gm_user_id genuinely holds canon.edit in both f.campaign_id and
    # f.other_campaign_id — but a connection paired for f.other_campaign_id
    # must not reach f.campaign_id merely because the linked user is also a
    # GM there. Exact-campaign scoping.
    external_system_id = _register_system_as_gm(client_factory, f, f.other_campaign_id)
    raw_access_token = _pair_foundry_device(
        postgres_engine,
        campaign_id=f.other_campaign_id,
        external_system_id=external_system_id,
        user_id=f.gm_user_id,
    )
    with _foundry_client(postgres_engine) as client:
        response = client.post(
            _identifiers_url(f.campaign_id, external_system_id),
            json={"entity_id": str(f.actor_id), "external_kind": "actor", "external_id": "actor-1"},
            headers={"Authorization": f"FoundryAccess {raw_access_token}"},
        )
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# FoundryAccess scope enforcement (Workstream 11R High-severity finding 1)
# ---------------------------------------------------------------------------


def test_a_foundryaccess_credential_missing_combat_sync_scope_cannot_map_an_external_identifier(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    issued = create_foundry_pairing_code(
        postgres_engine,
        requesting_user_id=f.gm_user_id,
        campaign_id=f.campaign_id,
        external_system_id=external_system_id,
        requested_scopes=frozenset({"sync_status_read"}),
    )
    consumed = consume_foundry_pairing_code(
        postgres_engine,
        raw_code=issued.raw_code,
        foundry_user_id=f"foundry-user-{uuid.uuid4().hex[:8]}",
        foundry_origin="https://foundry.example.test",
        device_label="integration-test-device",
    )
    with _foundry_client(postgres_engine) as client:
        response = client.post(
            _identifiers_url(f.campaign_id, external_system_id),
            json={"entity_id": str(f.actor_id), "external_kind": "actor", "external_id": "actor-1"},
            headers={"Authorization": f"FoundryAccess {consumed.raw_access_token}"},
        )
    assert response.status_code == 403


def test_a_foundryaccess_credential_missing_sync_status_read_scope_cannot_read_sync_state(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
    issued = create_foundry_pairing_code(
        postgres_engine,
        requesting_user_id=f.gm_user_id,
        campaign_id=f.campaign_id,
        external_system_id=external_system_id,
        requested_scopes=frozenset({"combat_sync"}),
    )
    consumed = consume_foundry_pairing_code(
        postgres_engine,
        raw_code=issued.raw_code,
        foundry_user_id=f"foundry-user-{uuid.uuid4().hex[:8]}",
        foundry_origin="https://foundry.example.test",
        device_label="integration-test-device",
    )
    with _foundry_client(postgres_engine) as client:
        response = client.get(
            _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=encounter_id),
            headers={"Authorization": f"FoundryAccess {consumed.raw_access_token}"},
        )
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# F-C22-009 (decision D-10): the sync state of an encounter follows the member
# encounter-read rule for a caller without canon.edit.
# ---------------------------------------------------------------------------


def _add_viewer(postgres_engine: Engine, f: Fixture) -> uuid.UUID:
    with postgres_engine.begin() as connection:
        user_id = make_user(connection, "Integration API Viewer")
        membership_id = make_campaign_membership(connection, f.campaign_id, user_id)
        role_id = make_role(
            connection, campaign_id=f.campaign_id, code=f"viewer_{uuid.uuid4().hex[:8]}"
        )
        make_role_capability(
            connection,
            role_id,
            lookup_id(connection, "security", "capabilities", "capability_id", "campaign.view"),
        )
        make_membership_role(connection, membership_id, role_id)
    return user_id


def _synced_encounter(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> tuple[uuid.UUID, uuid.UUID]:
    external_system_id = _register_system_as_gm(client_factory, f, f.campaign_id)
    with client_factory(f.gm_user_id) as client:
        encounter_id = _start_encounter(client, f)
        response = client.post(
            _combat_sync_url(f.campaign_id),
            json=_combat_sync_body(
                f,
                encounter_id,
                external_system_id=external_system_id,
                external_operation_id=f"op-{uuid.uuid4().hex[:8]}",
            ),
        )
    assert response.status_code == 201, response.text
    return external_system_id, encounter_id


def _set_encounter_status(
    postgres_engine: Engine, encounter_id: uuid.UUID, status: str, *, with_event: bool = False
) -> None:
    """The status the read rule looks at, and whether the encounter recorded an event."""
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE narrative.encounters SET status = :status, resulting_event_id = "
                "CASE WHEN :with_event THEN (SELECT event_id FROM narrative.events "
                "ORDER BY event_id LIMIT 1) ELSE NULL END WHERE encounter_id = :encounter"
            ),
            {"status": status, "with_event": with_event, "encounter": encounter_id},
        )


@pytest.mark.parametrize(
    ("status", "with_event", "member_may_read"),
    [
        ("pending", False, False),
        ("active", False, True),
        ("completed", True, True),
        ("aborted", False, False),
        ("aborted", True, True),
    ],
)
def test_sync_state_follows_the_member_encounter_read_rule(
    client_factory: Callable[[uuid.UUID], TestClient],
    f: Fixture,
    postgres_engine: Engine,
    status: str,
    with_event: bool,
    member_may_read: bool,
) -> None:
    external_system_id, encounter_id = _synced_encounter(client_factory, f, postgres_engine)
    viewer_id = _add_viewer(postgres_engine, f)
    _set_encounter_status(postgres_engine, encounter_id, status, with_event=with_event)
    url = _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=encounter_id)

    with client_factory(viewer_id) as client:
        member = client.get(url)
        missing = client.get(
            _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=uuid.uuid4())
        )
    with client_factory(f.gm_user_id) as client:
        editor = client.get(url)

    assert editor.status_code == 200, editor.text
    if member_may_read:
        assert member.status_code == 200, member.text
    else:
        # The refusal is the one an unknown encounter id gets.
        assert member.status_code == 404
        assert missing.status_code == 404
        assert member.json()["error"]["code"] == missing.json()["error"]["code"]
        assert member.json()["error"]["message"] == missing.json()["error"]["message"]


def test_a_foundryaccess_credential_reads_sync_state_before_the_encounter_starts(
    client_factory: Callable[[uuid.UUID], TestClient], f: Fixture, postgres_engine: Engine
) -> None:
    # The adapter's contract is unchanged, whatever capability its paired user holds.
    external_system_id, encounter_id = _synced_encounter(client_factory, f, postgres_engine)
    viewer_id = _add_viewer(postgres_engine, f)
    raw_access_token = _pair_foundry_device(
        postgres_engine,
        campaign_id=f.campaign_id,
        external_system_id=external_system_id,
        user_id=viewer_id,
    )
    _set_encounter_status(postgres_engine, encounter_id, "pending")
    with _foundry_client(postgres_engine) as client:
        response = client.get(
            _sync_state_url(f.campaign_id, external_system_id, target_encounter_id=encounter_id),
            headers={"Authorization": f"FoundryAccess {raw_access_token}"},
        )
    assert response.status_code == 200, response.text
