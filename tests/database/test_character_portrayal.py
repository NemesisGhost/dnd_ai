"""P15-C14-S02-T02: character-keyed GM portrayal routes (plan §3.3, §6.4; OD-C14-3, owner-approved 2026-12-03).

`GET`/`POST /campaigns/{campaign_id}/authoring/characters/{character_id}/portrayal` serve any character entity of the
world. NPCs and bare characters keep the legacy two-key rule (route `canon.edit` plus `world.canon.read_private` to
read, `world.canon.edit` to write). A player character follows OD-C14-3: the read is C13's per-character private read
(stewardship, any live delegation to the route campaign, or the origin campaign before first publication), decided in
the statement that returns the content; the write is C13's `update` decision (stewardship, a live `identity_edit`
delegation, or the origin campaign while `draft`). Controller or player-profile access alone grants nothing; the
profile is never part of a player, character, public-profile or player-profile read. A refused caller gets the answer
of an unknown id (404 for a caller holding the world capability, 403 otherwise).

HTTP through the real routes on the per-test transaction, reusing C13's cutover scene (`Cut`): world W owned by `gm`
(a steward, owner of campaigns A and B); `plain_gm` holds `gm` in A and `b_gm` in B, neither with a world role;
`player` holds `player` in A. B11-style race: `test_character_portrayal_races.py` (P8).
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Connection, text

from dnd_ai.domain.data_classification import replay_body
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.database.test_character_authoring_cutover import Cut
from tests.database.test_character_authoring_delegations import error
from tests.factories import make_character, make_control_assignment

pytestmark = pytest.mark.database

FIELDS = ("voice", "emotional_baseline", "roleplay_guidance")


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


class Portrayal(Cut):
    def url(self, character: str, campaign: str | None = None) -> str:
        return f"/campaigns/{campaign or self.cid}/authoring/characters/{character}/portrayal"

    def legacy_url(self, character: str, campaign: str | None = None) -> str:
        return f"/campaigns/{campaign or self.cid}/authoring/npcs/{character}/portrayal"

    def read(
        self, actor: Actor, character: str, campaign: str | None = None, version: int | None = None
    ) -> Any:
        if version is None:
            return actor.get(self.url(character, campaign))
        return actor.get(self.url(character, campaign), version=str(version))

    def write(
        self,
        actor: Actor,
        character: str,
        expected: int,
        campaign: str | None = None,
        key: str | None = None,
        **fields: object,
    ) -> Any:
        return actor.post_raw(
            self.url(character, campaign),
            {"expected_version": expected, **fields},
            key=key or actor.fresh_key(),
        )

    def grant(self, character: str, operation: str, campaign: str | None = None) -> str:
        response = self.gm.post_raw(
            f"/campaigns/{campaign or self.cid}/characters/{character}/authoring-delegations",
            {"operations": [operation], "reason": "Portrayal delegation"},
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

    def profile_rows(self, character: str) -> int:
        return int(
            self.connection.execute(
                text(
                    "SELECT count(*) FROM character.npc_portrayal_profiles WHERE character_id = :c"
                ),
                {"c": character},
            ).scalar_one()
        )

    def origin_draft(self, name: str = "Quill") -> str:
        created = self.create(self.plain_gm, name=name)
        assert created.status_code == 201, created.text
        return str(created.json()["player_character_id"])


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> Portrayal:
    return Portrayal(harness, db_connection)


def _answer(response: Any) -> tuple[int, str | None]:
    return response.status_code, error(response)


def _ok(response: Any) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    return dict(response.json())


# --- P1: an NPC through the character route equals the legacy route -------------------------------------------------


def test_p1_an_npc_reads_and_writes_alike_through_the_legacy_and_the_character_route(
    s: Portrayal,
) -> None:
    legacy = _ok(
        s.gm.post_raw(
            s.legacy_url(s.npc),
            {"expected_version": 0, "voice": "Low", "change_note": "first"},
            key=s.gm.fresh_key(),
        )
    )
    shared = (
        "name",
        "row_version",
        "canon_status",
        "lifecycle_status",
        "current_version",
        "shown_version",
        "fields",
        "field_labels",
        "limits",
        "versions",
        "can_edit",
    )
    via_character = _ok(s.read(s.gm, s.npc))
    assert {k: via_character[k] for k in shared} == {k: legacy[k] for k in shared}
    assert (via_character["character_id"], via_character["kind"]) == (s.npc, "npc")
    assert not {"npc_id", "detail_level", "detail_levels"} & set(via_character)

    # A save through the character route is visible through the legacy route, and the stale token is refused alike.
    saved = _ok(s.write(s.gm, s.npc, 1, voice="Lower"))
    assert saved["changed"] is True and saved["current_version"] == 2
    assert _ok(s.gm.get(s.legacy_url(s.npc)))["fields"]["voice"] == "Lower"
    stale_character = s.write(s.gm, s.npc, 1, voice="Stale")
    stale_legacy = s.gm.post_raw(
        s.legacy_url(s.npc), {"expected_version": 1, "voice": "Stale"}, key=s.gm.fresh_key()
    )
    assert _answer(stale_character) == _answer(stale_legacy) == (409, "stale_write")
    assert _ok(s.read(s.gm, s.npc, version=1))["fields"]["voice"] == "Low"


def test_p1_npcs_and_bare_characters_keep_the_two_key_rule(s: Portrayal) -> None:
    bare = str(make_character(s.connection, s.world_id, name="Bare Creature"))
    for character in (s.npc, bare):
        _ok(s.write(s.gm, character, 0, voice="Steward"))
        assert _ok(s.read(s.gm, character))["kind"] in {"npc", "character"}
        # a campaign GM without a world role: neither read (read_private) nor write (world.canon.edit)
        assert _answer(s.read(s.plain_gm, character)) == (403, "world_authority_required")
        assert _answer(s.write(s.plain_gm, character, 1, voice="x")) == (
            403,
            "world_authority_required",
        )
        assert s.profile_rows(character) == 1


# --- P2: stewardship on a published player character ------------------------------------------------------------------


def test_p2_a_steward_reads_and_writes_a_published_player_characters_portrayal(
    s: Portrayal,
) -> None:
    written = _ok(s.write(s.gm, s.pc, 0, voice="Hoarse", roleplay_guidance="Never smiles"))
    assert (written["character_id"], written["kind"], written["current_version"]) == (
        s.pc,
        "player_character",
        1,
    )
    read = _ok(s.read(s.gm, s.pc))
    assert read["fields"]["roleplay_guidance"] == "Never smiles"
    assert (
        _ok(s.read(s.gm, s.pc, s.b))["current_version"] == 1
    )  # stewardship through any campaign of W


# --- P3: delegations --------------------------------------------------------------------------------------------------


def test_p3_identity_edit_writes_any_delegation_reads_and_revocation_ends_both(
    s: Portrayal,
) -> None:
    identity = s.grant(s.pc, "identity_edit")
    _ok(s.write(s.plain_gm, s.pc, 0, voice="Delegated"))
    assert _ok(s.read(s.plain_gm, s.pc))["fields"]["voice"] == "Delegated"

    s.grant(s.pc_two, "lifecycle_publish")  # another operation: reads, never writes
    _ok(s.write(s.gm, s.pc_two, 0, voice="Steward's"))
    assert _ok(s.read(s.plain_gm, s.pc_two))["fields"]["voice"] == "Steward's"
    assert _answer(s.write(s.plain_gm, s.pc_two, 1, voice="x")) == (403, "world_authority_required")

    s.revoke(s.pc, identity)
    assert _answer(s.read(s.plain_gm, s.pc)) == (403, "world_authority_required")
    assert _answer(s.write(s.plain_gm, s.pc, 1, voice="x")) == (403, "world_authority_required")
    # the delegation is to A only
    assert _answer(s.read(s.b_gm, s.pc, s.b)) == (403, "world_authority_required")
    assert _answer(s.write(s.b_gm, s.pc, 1, voice="x", campaign=s.b)) == (
        403,
        "world_authority_required",
    )
    assert s.profile_rows(s.pc) == 1 and s.profile_rows(s.pc_two) == 1


def test_p3_a_keyed_replay_after_revocation_is_refused(s: Portrayal) -> None:
    identity = s.grant(s.pc, "identity_edit")
    first = s.write(s.plain_gm, s.pc, 0, key="replay-key", voice="Once")
    again = s.write(s.plain_gm, s.pc, 0, key="replay-key", voice="Once")
    assert _ok(again) == replay_body(_ok(first))  # the stored minimal receipt, as the legacy route
    s.revoke(s.pc, identity)
    replay = s.write(s.plain_gm, s.pc, 0, key="replay-key", voice="Once")
    assert _answer(replay) == (403, "world_authority_required")
    assert s.profile_rows(s.pc) == 1


# --- P4: the origin campaign before first publication -----------------------------------------------------------------


def test_p4_the_origin_campaign_writes_while_draft_reads_until_published_then_nothing(
    s: Portrayal,
) -> None:
    q = s.origin_draft()
    _ok(s.write(s.plain_gm, q, 0, voice="Origin"))
    assert _ok(s.read(s.plain_gm, q))["fields"]["voice"] == "Origin"

    assert s.act(s.plain_gm, q, "submit-for-review").status_code == 200
    assert _answer(s.write(s.plain_gm, q, 1, voice="Submitted")) == (
        403,
        "world_authority_required",
    )
    assert _ok(s.read(s.plain_gm, q))["current_version"] == 1

    for action in ("approve", "publish"):
        assert s.act(s.gm, q, action).status_code == 200
    assert _answer(s.read(s.plain_gm, q)) == (403, "world_authority_required")
    assert _answer(s.write(s.plain_gm, q, 1, voice="Published")) == (
        403,
        "world_authority_required",
    )
    _ok(s.write(s.gm, q, 1, voice="Steward after"))  # the control: stewardship still writes
    assert s.profile_rows(q) == 2


# --- P5: another campaign never reaches a never-published origin character ------------------------------------------


def test_p5_another_campaigns_gm_gets_the_unknown_id_answer_on_both_verbs(s: Portrayal) -> None:
    q = s.origin_draft()
    _ok(s.write(s.plain_gm, q, 0, voice="Private"))
    unknown = str(uuid.uuid4())
    for actor, expected in (
        (s.gm, (404, "not_found")),
        (s.b_gm, (403, "world_authority_required")),
    ):
        read = s.read(actor, q, s.b)
        assert _answer(read) == _answer(s.read(actor, unknown, s.b)) == expected
        assert "Private" not in read.text
        write = s.write(actor, q, 1, campaign=s.b, voice="Intruder")
        assert _answer(write) == _answer(s.write(actor, unknown, 0, campaign=s.b)) == expected
    assert s.profile_rows(q) == 1


def test_p5_a_character_of_another_world_is_an_unknown_id(s: Portrayal) -> None:
    _ok(s.write(s.gm, s.pc, 0, voice="Home"))
    for verb in (
        lambda: s.read(s.other_owner, s.pc, s.e),
        lambda: s.write(s.other_owner, s.pc, 1, campaign=s.e, voice="Away"),
    ):
        assert _answer(verb()) == (404, "not_found")
    assert s.profile_rows(s.pc) == 1


# --- P6: players, controllers and player-facing reads -----------------------------------------------------------------


def test_p6_a_controlling_player_gets_nothing_and_no_player_read_carries_the_profile(
    s: Portrayal,
) -> None:
    secret = "Secretly afraid of the sea"
    _ok(s.write(s.gm, s.pc, 0, emotional_baseline=secret))
    membership = s.connection.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": s.cid, "u": s.player.user_id},
    ).scalar_one()
    make_control_assignment(
        s.connection, membership, uuid.UUID(s.pc), "primary_controller", "ongoing"
    )
    assert s.read(s.player, s.pc).status_code == 403
    assert s.write(s.player, s.pc, 1, voice="Mine").status_code == 403
    for actor in (s.player, s.plain_gm):
        for path in (
            f"/campaigns/{s.cid}/characters/{s.pc}",
            f"/campaigns/{s.cid}/characters/{s.pc}/public-profile",
            f"/campaigns/{s.cid}/characters/{s.pc}/player-profile",
            f"/campaigns/{s.cid}/world/characters/{s.pc}",
            f"/campaigns/{s.cid}/world/search",
            f"/campaigns/{s.cid}/authoring/player-characters/{s.pc}",
        ):
            assert secret not in actor.get(path).text, path
    audit = (
        s.connection.execute(
            text(
                "SELECT changed_fields FROM audit.change_log WHERE entity_id = :c "
                "AND table_name = 'npc_portrayal_profiles'"
            ),
            {"c": s.pc},
        )
        .scalars()
        .all()
    )
    assert len(audit) == 1 and secret not in str(audit[0])
    assert s.profile_rows(s.pc) == 1


# --- P7: the legacy routes stay NPC-only ------------------------------------------------------------------------------


def test_p7_the_legacy_routes_stay_npc_only(s: Portrayal) -> None:
    bare = str(make_character(s.connection, s.world_id, name="Bare"))
    for character in (s.pc, bare):
        assert s.gm.get(s.legacy_url(character)).status_code == 404
        refused = s.gm.post_raw(
            s.legacy_url(character), {"expected_version": 0, "voice": "x"}, key=s.gm.fresh_key()
        )
        assert refused.status_code == 404
        assert s.profile_rows(character) == 0
