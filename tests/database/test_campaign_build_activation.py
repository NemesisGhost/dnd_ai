"""Campaign builds activate in their origin campaign only (P15-C17-S02-T02, acceptance cases G1-G4).

Plan: docs/delivery/p15-c17-character-core-cutover-plan.md §3.6 and §6.4; ADR 0021 §3.7. The transitional guard
(409 `campaign_build_activation_requires_isolation`) is removed: activation writes only the route campaign's
`campaign_character_state` row, and revision 161 refuses writes to the legacy timeline row, so a `campaign` build can no
longer become active timeline-wide. Scene: C14's build-scope scene (`Builds`): world W owned by `gm`; campaigns A
(`cid`) and B (`b`) on one timeline with one ruleset pin; `plain_gm` holds `gm` in A with no world role; `b_gm` holds
`gm` in B with no world role; `pc` is a player character of W.

- G1: A's GM activates A's `campaign` build in A (200); A's sheet and builds list show it. B's builds list omits it, B's
  activation of it is the unknown-build 404, and B's row is unchanged.
- G2: a `campaign` build of another version is still 400 `build_ruleset_mismatch` first, and writes nothing.
- G3: no player, controller or Foundry device gains activation authority (403 for each, nothing written).
- G4: a correction of that activation restores the previous build in A only (S02-T01's token rule).

Replaces `test_character_build_scope.py::test_b8_a_campaign_build_activates_nowhere_and_the_version_guard_answers_first`
(the guard's refusal half; its version half is G2). Its claim, "no campaign build becomes timeline-wide", is carried by
G1 (B never sees it), S2 (the legacy row is inert) and W1 (revision 161 refuses legacy writes).
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from dnd_ai.domain.access import FOUNDRY_ACCESS_AUTH_METHOD, AuthenticatedPrincipal
from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.database.test_api_campaign_clock import Times, _advance
from tests.database.test_character_build_scope import Builds, _refused
from tests.factories import make_control_assignment, make_ruleset_version_for_world

pytestmark = pytest.mark.database

_STATE = "campaign.campaign_character_state"


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> Builds:
    return Builds(harness, db_connection)


def _campaign_build(s: Builds) -> str:
    """A `campaign` build of the player character, originated in A by its plain GM through a delegation."""
    s.grant(s.pc, "build_create_campaign_scoped")
    created = s.create_build(s.plain_gm, s.pc, scope="campaign")
    assert created.status_code == 201, created.text
    return str(created.json()["character_build_id"])


def _row(s: Builds, campaign: str) -> tuple | None:
    found = s.connection.execute(
        text(f"SELECT * FROM {_STATE} WHERE campaign_id = :c AND character_id = :k"),
        {"c": campaign, "k": s.pc},
    ).one_or_none()
    return None if found is None else tuple(found)


def _listed(s: Builds, campaign: str, actor: Any) -> dict:
    response = s.list_builds(actor, s.pc, campaign)
    assert response.status_code == 200, response.text
    return dict(response.json())


def test_g1_a_campaign_build_activates_in_its_origin_campaign_only(s: Builds) -> None:
    build = _campaign_build(s)
    assert s.initialize(s.plain_gm, s.pc).status_code == 201
    assert s.initialize(s.b_gm, s.pc, s.b).status_code == 201
    b_row = _row(s, s.b)

    activated = s.activate(s.plain_gm, s.pc, build)
    assert activated.status_code == 200, activated.text
    listed_a = _listed(s, s.cid, s.gm)
    assert listed_a["active_build_id"] == build
    assert [b["character_build_id"] for b in listed_a["builds"] if b["is_active"]] == [build]
    sheet = s.gm.get(f"/campaigns/{s.cid}/characters/{s.pc}/sheet")
    assert sheet.status_code == 200, sheet.text
    assert sheet.json()["character_build_id"] == build

    # B: the build is absent from the list, its activation is the unknown-build 404, and B's row is unchanged.
    listed_b = _listed(s, s.b, s.b_gm)
    assert build not in [b["character_build_id"] for b in listed_b["builds"]]
    assert listed_b["active_build_id"] is None
    before = s.written()
    for actor in (s.b_gm, s.gm):
        assert _refused(s.activate(actor, s.pc, build, s.b)) == (404, "not_found")
    unknown = str(uuid.uuid4())
    assert _refused(s.activate(s.b_gm, s.pc, unknown, s.b)) == (404, "not_found")
    assert s.written() == before
    assert _row(s, s.b) == b_row


def test_g2_a_campaign_build_of_another_version_is_still_refused_first(s: Builds) -> None:
    assert s.initialize(s.gm, s.pc).status_code == 201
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
    before, row = s.written(), _row(s, s.cid)
    assert _refused(s.activate(s.gm, s.pc, str(mismatched))) == (400, "build_ruleset_mismatch")
    assert s.written() == before
    assert _row(s, s.cid) == row


def test_g3_no_player_controller_or_foundry_device_gains_activation_authority(s: Builds) -> None:
    build = _campaign_build(s)
    assert s.initialize(s.gm, s.pc).status_code == 201
    controller = s._member("Controller", "player")
    membership = s.connection.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": s.cid, "u": controller.user_id},
    ).scalar_one()
    make_control_assignment(
        s.connection, membership, uuid.UUID(s.pc), "primary_controller", "ongoing"
    )
    before, row = s.written(), _row(s, s.cid)
    for actor in (s.world_reviewer_player, controller):
        assert s.activate(actor, s.pc, build).status_code == 403
    device = AuthenticatedPrincipal(
        user_id=s.gm.user_id,
        auth_method=FOUNDRY_ACCESS_AUTH_METHOD,
        foundry_external_system_id=uuid.uuid4(),
        foundry_world_id=uuid.uuid4(),
        campaign_id=uuid.UUID(s.cid),
        foundry_connection_id=uuid.uuid4(),
        foundry_device_id=uuid.uuid4(),
        foundry_scopes=frozenset({"character_state_sync", "encounter_read"}),
    )
    client = s.harness.principal_client(device)
    response = client.post(
        s.url(s.pc, s.cid, f"/builds/{build}/activate"),
        json={"expected_active_build_id": None},
        headers={"Idempotency-Key": f"device-{uuid.uuid4().hex[:8]}"},
    )
    assert response.status_code == 403, response.text
    assert s.written() == before
    assert _row(s, s.cid) == row


def test_g4_a_correction_of_the_activation_restores_the_previous_build_in_a_only(
    s: Builds,
) -> None:
    shared = s.create_build(s.gm, s.pc)  # world_shared by default for the steward
    assert shared.status_code == 201, shared.text
    shared_build = str(shared.json()["character_build_id"])
    build = _campaign_build(s)
    assert s.initialize(s.gm, s.pc).status_code == 201
    assert s.initialize(s.b_gm, s.pc, s.b).status_code == 201
    assert s.activate(s.gm, s.pc, shared_build).status_code == 200  # A's administrative baseline
    assert s.activate(s.b_gm, s.pc, shared_build, s.b).status_code == 200  # B's own baseline
    assert (
        _advance(s, Times(s).at(3), 0).status_code == 200
    )  # an event activation needs the campaign clock
    activated = s.activate(s.gm, s.pc, build, expected=shared_build)
    assert activated.status_code == 200, activated.text
    event = activated.json()["event_id"]
    assert event is not None
    b_row = _row(s, s.b)

    voided = s.gm.post_raw(
        f"/campaigns/{s.cid}/events/{event}/void", {"reason": "Wrong build"}, key=s.gm.fresh_key()
    )
    assert voided.status_code == 200, voided.text
    assert _listed(s, s.cid, s.gm)["active_build_id"] == shared_build
    token = s.connection.execute(
        text(f"SELECT last_event_id FROM {_STATE} WHERE campaign_id = :c AND character_id = :k"),
        {"c": s.cid, "k": s.pc},
    ).scalar_one()
    assert str(token) == voided.json()["correcting_event_id"]
    assert _row(s, s.b) == b_row


def test_g5_a_keyed_activation_replay_returns_the_receipt_and_writes_nothing(s: Builds) -> None:
    """Activation-specific keyed replay (S02-T03; review §10.12 noted its absence): replaying an event activation with its
    key returns the stored receipt, and changes no state row, event, effect, attribution, audit or idempotency row. A
    replay with a changed payload under the same key is refused."""
    shared = s.create_build(s.gm, s.pc)
    assert shared.status_code == 201, shared.text
    shared_build = str(shared.json()["character_build_id"])
    build = _campaign_build(s)
    assert s.initialize(s.gm, s.pc).status_code == 201
    assert s.activate(s.gm, s.pc, shared_build).status_code == 200  # the administrative baseline
    assert _advance(s, Times(s).at(3), 0).status_code == 200

    def snapshot() -> tuple:
        counts = s.connection.execute(
            text("""
                SELECT
                  (SELECT count(*) FROM narrative.events),
                  (SELECT count(*) FROM narrative.event_effects),
                  (SELECT count(*) FROM campaign.event_effect_attributions),
                  (SELECT count(*) FROM audit.change_log WHERE command_name = 'activate_character_build'),
                  (SELECT count(*) FROM security.idempotent_requests)
            """)
        ).one()
        return (_row(s, s.cid), tuple(counts))

    path = s.url(s.pc, s.cid, f"/builds/{build}/activate")
    key = s.gm.fresh_key()
    first = s.gm.post_raw(path, {"expected_active_build_id": shared_build}, key=key)
    assert first.status_code == 200, first.text
    assert first.json()["event_id"] is not None
    after_first = snapshot()
    assert after_first[1][1] >= 1  # the activation's own effect and attribution exist
    replay = s.gm.post_raw(path, {"expected_active_build_id": shared_build}, key=key)
    assert (replay.status_code, replay.json()) == (200, first.json())
    assert snapshot() == after_first
    changed = s.gm.post_raw(path, {"expected_active_build_id": None}, key=key)
    assert changed.status_code == 409, changed.text
    assert snapshot() == after_first
