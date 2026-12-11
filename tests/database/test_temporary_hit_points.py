"""The canonical GM temporary-hit-points command and route (P15-C20-S01-T01; plan section 6.1, H1-H8 and H10).

`POST /campaigns/{id}/characters/{cid}/temporary-hit-points` sets the exact value (0 clears), requires the caller's
last-read value as `expected_temporary_hit_points`, and compares it under the state row lock. Revision 165's own round
trip (H9) is in `test_temporary_hit_points_migration.py`.

- H1 0 -> 7: event `temporary_hit_points_set`, effect previous 0 / new 7, attribution to the route campaign, one audit
  row; current and maximum hit points unchanged.
- H2 an equal value writes no event, effect or audit row and reports `changed=false`.
- H3 a wrong expected value is 409 `stale_write` and writes nothing, even when the requested value equals the stored one.
- H4 no state row is 409 `character_state_not_initialized`; nothing is created and the same key works afterwards.
- H5 bounds, a missing expected value and an unknown field are 422.
- H6 two campaigns on one timeline: a set in A leaves B's row and read unchanged.
- H7 without `canon.edit` the route refuses as the canonical hit-point route does; a Foundry principal is refused.
- H8 a correction reverses H1 while nothing later changed the row; after a later write it is not reversible.
- H10 a keyed replay returns the stored receipt and writes nothing.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, text

import dnd_ai.commands.character_state as character_state_commands
from dnd_ai.domain.access import FOUNDRY_ACCESS_AUTH_METHOD, AuthenticatedPrincipal
from dnd_ai.domain.authoring import StaleWriteError
from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.content_support import ContentSetup
from tests.database.test_api_campaign_clock import Times
from tests.database.test_api_event_corrections import (
    character_with_hp,
    events_url,
    hurt,
    status_of,
    void,
)
from tests.factories import make_external_system, make_foundry_connection, make_foundry_device

pytestmark = pytest.mark.database

_STATE = "campaign.campaign_character_state"


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@dataclass
class Table:
    s: ContentSetup
    pc: str
    now: str
    b: str

    @property
    def c(self) -> Connection:
        return self.s.connection

    @property
    def gm(self) -> Actor:
        return self.s.gm

    def url(self, cid: str | None = None) -> str:
        return f"/campaigns/{cid or self.s.cid}/characters/{self.pc}/temporary-hit-points"

    def body(self, value: int, expected: int, **extra: object) -> dict[str, Any]:
        return {
            "world_time_id": self.now,
            "temporary_hit_points": value,
            "expected_temporary_hit_points": expected,
            **extra,
        }

    def put(
        self,
        value: int,
        expected: int,
        *,
        cid: str | None = None,
        actor: Actor | None = None,
        key: str | None = None,
        **extra: object,
    ):  # type: ignore[no-untyped-def]
        who = actor or self.gm
        return who.post_raw(
            self.url(cid), self.body(value, expected, **extra), key=key or who.fresh_key()
        )

    def row(self, cid: str | None = None) -> tuple[object, ...] | None:
        found = self.c.execute(
            text(f"SELECT * FROM {_STATE} WHERE campaign_id = :c AND character_id = :k"),
            {"c": cid or self.s.cid, "k": self.pc},
        ).one_or_none()
        return None if found is None else tuple(found)

    def values(self, cid: str | None = None) -> tuple[int, int, int]:
        row = self.c.execute(
            text(
                "SELECT current_hit_points, maximum_hit_points, temporary_hit_points "
                f"FROM {_STATE} WHERE campaign_id = :c AND character_id = :k"
            ),
            {"c": cid or self.s.cid, "k": self.pc},
        ).one()
        return (row[0], row[1], row[2])

    def footprint(self) -> tuple[int, ...]:
        """What a refused request must leave unchanged: events, effects, audit rows and reservations."""
        scalar = lambda sql, **p: int(self.c.execute(text(sql), p).scalar() or 0)  # noqa: E731
        return (
            scalar("SELECT count(*) FROM narrative.events WHERE campaign_id = :c", c=self.s.cid),
            scalar(
                "SELECT count(*) FROM narrative.event_effects WHERE target_entity_id = :k",
                k=self.pc,
            ),
            scalar("SELECT count(*) FROM audit.change_log WHERE entity_id = :k", k=self.pc),
            scalar(
                "SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c",
                c=self.s.cid,
            ),
        )


def _code(response: Any) -> str | None:
    try:
        return response.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return None


@pytest.fixture
def t(harness: AuthoringHarness, db_connection: Connection) -> Table:
    s = ContentSetup(harness, db_connection)
    times = Times(s)
    now = times.at(5)
    timeline = db_connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar_one()
    _ruleset, version = dnd5e_ids(db_connection)
    # Campaign B shares the timeline and pins its ruleset version explicitly (plan section 7.1).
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
    pc = character_with_hp(s, 20)
    return Table(s=s, pc=pc, now=now, b=created.json()["campaign_id"])


def _initialize_b(t: Table, maximum: int = 12) -> None:
    response = t.gm.post_raw(
        f"/campaigns/{t.b}/authoring/characters/{t.pc}/state/initialize",
        {"maximum_hit_points": maximum},
        key=t.gm.fresh_key(),
    )
    assert response.status_code == 201, response.text


# --- H1 ---------------------------------------------------------------------------------------------------------


def test_h1_the_gm_sets_temporary_hit_points_with_an_event_attribution_and_one_audit_row(
    t: Table,
) -> None:
    before = t.values()
    assert before == (20, 20, 0)
    response = t.put(7, 0, details="A blessing")
    assert response.status_code == 200, response.text
    receipt = response.json()
    assert receipt["previous_temporary_hit_points"] == 0
    assert receipt["new_temporary_hit_points"] == 7
    assert receipt["changed"] is True
    event_id = receipt["event_id"]

    assert t.values() == (20, 20, 7)  # current and maximum untouched
    event = t.c.execute(
        text("""
            SELECT ty.code, e.campaign_id, e.details FROM narrative.events e
            JOIN narrative.event_types ty ON ty.event_type_id = e.event_type_id WHERE e.event_id = :e
        """),
        {"e": event_id},
    ).one()
    assert (event.code, str(event.campaign_id), event.details) == (
        "temporary_hit_points_set",
        t.s.cid,
        "A blessing",
    )
    effect = t.c.execute(
        text("""
            SELECT target_entity_id, target_component, previous_value, new_value
            FROM narrative.event_effects WHERE event_id = :e
        """),
        {"e": event_id},
    ).one()
    assert (str(effect.target_entity_id), effect.target_component) == (t.pc, "temporary_hit_points")
    assert (effect.previous_value, effect.new_value) == (0, 7)
    attribution = t.c.execute(
        text("""
            SELECT a.campaign_id, a.authorized_by_user_id, b.code
            FROM campaign.event_effect_attributions a
            JOIN campaign.effect_attribution_bases b
              ON b.effect_attribution_basis_id = a.effect_attribution_basis_id
            WHERE a.event_id = :e
        """),
        {"e": event_id},
    ).one()
    assert str(attribution.campaign_id) == t.s.cid
    assert attribution.authorized_by_user_id == t.gm.user_id
    assert attribution.code == "authorized_at_write"
    participants = t.c.execute(
        text(
            "SELECT p.participant_entity_id::text, role.code FROM narrative.event_participants p "
            "JOIN narrative.event_participant_roles role "
            "ON role.event_participant_role_id = p.participant_role_id "
            "WHERE p.event_id = :e"
        ),
        {"e": event_id},
    ).all()
    assert [tuple(p) for p in participants] == [(t.pc, "actor")]
    assert t.c.execute(
        text(
            f"SELECT last_event_id::text FROM {_STATE} WHERE campaign_id = :c AND character_id = :k"
        ),
        {"c": t.s.cid, "k": t.pc},
    ).scalar_one() == str(event_id)
    (audit,) = t.s.audit("set_temporary_hit_points")
    assert (str(audit.entity_id), audit.actor_user_id, audit.action) == (
        t.pc,
        t.gm.user_id,
        "updated",
    )


def test_h1_clearing_sets_zero_and_the_value_can_be_raised_again(t: Table) -> None:
    assert t.put(9, 0).status_code == 200
    cleared = t.put(0, 9)
    assert cleared.status_code == 200 and cleared.json()["new_temporary_hit_points"] == 0
    assert t.values()[2] == 0
    assert t.put(10000, 0).status_code == 200  # the upper bound is inclusive
    assert t.values() == (20, 20, 10000)


def test_h1_an_hp_change_never_makes_a_temporary_hp_set_stale(t: Table) -> None:
    hp = t.gm.post_raw(
        f"/campaigns/{t.s.cid}/characters/{t.pc}/hit-points",
        {"world_time_id": t.now, "delta": -6},
        key=t.gm.fresh_key(),
    )
    assert hp.status_code == 200, hp.text
    assert t.put(4, 0).status_code == 200  # the compare is on the temporary value alone
    assert t.values() == (14, 20, 4)


# --- H2 ---------------------------------------------------------------------------------------------------------


def test_h2_an_equal_value_writes_no_event_effect_or_audit_row(t: Table) -> None:
    assert t.put(7, 0).status_code == 200
    row, footprint = t.row(), t.footprint()
    again = t.put(7, 7)
    assert again.status_code == 200, again.text
    assert again.json() == {
        "event_id": None,
        "previous_temporary_hit_points": 7,
        "new_temporary_hit_points": 7,
        "changed": False,
    }
    # A keyed no-op completes its own idempotency reservation (a receipt); events, effects and audit are unchanged.
    assert t.row() == row and t.footprint()[:3] == footprint[:3]
    zero = t.put(0, 7)
    assert zero.json()["changed"] is True
    noop_zero = t.put(0, 0)
    assert noop_zero.status_code == 200 and noop_zero.json()["changed"] is False


# --- H3 ---------------------------------------------------------------------------------------------------------


def test_h3_a_wrong_expected_value_is_stale_and_writes_nothing(t: Table) -> None:
    assert t.put(7, 0).status_code == 200
    row, footprint = t.row(), t.footprint()
    stale = t.put(3, 0)  # the caller last read 0; the table now holds 7
    assert (stale.status_code, _code(stale)) == (409, "stale_write")
    # The refusal is the fixed safe message: it carries no current value.
    assert stale.json()["error"]["message"] == StaleWriteError.safe_message
    assert t.row() == row and t.footprint() == footprint
    # Even a request that would be a no-op is refused when the compare value is wrong.
    stale_equal = t.put(7, 2)
    assert (stale_equal.status_code, _code(stale_equal)) == (409, "stale_write")
    assert t.row() == row and t.footprint() == footprint
    assert t.put(3, 7).status_code == 200  # the right value applies
    assert t.values()[2] == 3


# --- H4 ---------------------------------------------------------------------------------------------------------


def test_h4_missing_state_is_refused_without_creating_a_row_and_the_key_is_reusable(
    t: Table,
) -> None:
    assert t.row(t.b) is None
    footprint = t.footprint()
    refused = t.put(5, 0, cid=t.b, key="h4-key")
    assert (refused.status_code, _code(refused)) == (409, "character_state_not_initialized")
    assert t.row(t.b) is None  # nothing was created
    assert t.footprint() == footprint  # and no reservation, event or audit row remains
    _initialize_b(t)
    again = t.put(5, 0, cid=t.b, key="h4-key")
    assert again.status_code == 200, again.text
    assert t.values(t.b)[2] == 5


# --- H5 ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"temporary_hit_points": 10001},
        {"temporary_hit_points": -1},
        {"expected_temporary_hit_points": 10001},
        {"expected_temporary_hit_points": -1},
        {"temporary_hit_points": 7.5},
        {"unknown_field": 1},
        {"expected_temporary_hit_points": None},
    ],
)
def test_h5_out_of_range_malformed_and_unknown_inputs_are_422(
    t: Table, change: dict[str, Any]
) -> None:
    row, footprint = t.row(), t.footprint()
    body = {**t.body(7, 0), **change}
    response = t.gm.post_raw(t.url(), body, key=t.gm.fresh_key())
    assert response.status_code == 422, response.text
    assert t.row() == row and t.footprint() == footprint


def test_h5_a_missing_expected_value_is_422(t: Table) -> None:
    body = t.body(7, 0)
    del body["expected_temporary_hit_points"]
    response = t.gm.post_raw(t.url(), body, key=t.gm.fresh_key())
    assert response.status_code == 422, response.text
    assert t.values()[2] == 0


# --- H6 ---------------------------------------------------------------------------------------------------------


def test_h6_a_set_in_one_campaign_leaves_the_other_campaigns_row_and_read_unchanged(
    t: Table,
) -> None:
    _initialize_b(t)
    b_row = t.row(t.b)
    assert t.put(7, 0).status_code == 200
    assert t.values() == (20, 20, 7)
    assert t.row(t.b) == b_row
    assert t.gm.get(f"/campaigns/{t.b}/characters/{t.pc}").json()["temporary_hit_points"] == 0
    assert t.gm.get(f"/campaigns/{t.s.cid}/characters/{t.pc}").json()["temporary_hit_points"] == 7
    # B sets its own value from its own read; A's stays.
    assert t.put(2, 0, cid=t.b).status_code == 200
    assert (t.values()[2], t.values(t.b)[2]) == (7, 2)
    # Each campaign's event is attributed to its own campaign only.
    origins = t.c.execute(
        text("""
            SELECT a.campaign_id::text FROM campaign.event_effect_attributions a
            JOIN narrative.event_effects ee ON ee.event_effect_id = a.event_effect_id
            WHERE ee.target_component = 'temporary_hit_points' AND ee.target_entity_id = :k
        """),
        {"k": t.pc},
    ).scalars()
    assert sorted(origins) == sorted([t.s.cid, t.b])


def test_h6_a_character_of_another_world_is_not_found(t: Table) -> None:
    response = t.gm.post_raw(
        f"/campaigns/{t.s.cid}/characters/{uuid.uuid4()}/temporary-hit-points",
        t.body(1, 0),
        key=t.gm.fresh_key(),
    )
    assert response.status_code == 404, response.text
    assert t.values()[2] == 0


# --- H7 ---------------------------------------------------------------------------------------------------------


def test_h7_a_member_without_canon_edit_is_refused_and_a_stranger_is_not_found(t: Table) -> None:
    row, footprint = t.row(), t.footprint()
    # The campaign's player has no `canon.edit`: refused exactly as the canonical hit-point route refuses.
    hp = t.s.player.post_raw(
        f"/campaigns/{t.s.cid}/characters/{t.pc}/hit-points",
        {"world_time_id": t.now, "delta": -1},
        key=t.s.player.fresh_key(),
    )
    refused = t.put(7, 0, actor=t.s.player)
    assert refused.status_code == hp.status_code == 403, refused.text
    assert _code(refused) == _code(hp)
    stranger = t.put(7, 0, actor=t.s.stranger)
    assert stranger.status_code == 404, stranger.text
    assert t.row() == row and t.footprint() == footprint


def test_h7_a_foundry_principal_is_refused_where_the_hit_point_route_admits_it(
    t: Table, harness: AuthoringHarness
) -> None:
    timeline = t.c.execute(
        text(
            "SELECT world_id FROM campaign.timelines t JOIN campaign.campaigns c "
            "ON c.timeline_id = t.timeline_id WHERE c.campaign_id = :c"
        ),
        {"c": t.s.cid},
    ).scalar_one()
    system = make_external_system(t.c, timeline)
    connection_id = make_foundry_connection(
        t.c, user_id=t.gm.user_id, campaign_id=uuid.UUID(t.s.cid), external_system_id=system
    )
    device_id = make_foundry_device(t.c, connection_id)
    principal = AuthenticatedPrincipal(
        user_id=t.gm.user_id,
        auth_method=FOUNDRY_ACCESS_AUTH_METHOD,
        foundry_external_system_id=system,
        foundry_world_id=timeline,
        campaign_id=uuid.UUID(t.s.cid),
        foundry_connection_id=connection_id,
        foundry_device_id=device_id,
        foundry_scopes=frozenset({"character_state_sync"}),
    )
    client = harness.principal_client(principal)
    row, footprint = t.row(), t.footprint()
    refused = client.post(t.url(), json=t.body(7, 0))
    assert refused.status_code in (401, 403), refused.text
    assert t.row() == row and t.footprint() == footprint
    # Control: the same principal can still adjust current hit points on the canonical route.
    admitted = client.post(
        f"/campaigns/{t.s.cid}/characters/{t.pc}/hit-points",
        json={"world_time_id": t.now, "delta": -1},
    )
    assert admitted.status_code == 200, admitted.text


# --- H8 ---------------------------------------------------------------------------------------------------------


def test_h8_a_correction_reverses_the_set_while_nothing_later_changed_the_row(t: Table) -> None:
    event = t.put(7, 0).json()["event_id"]
    preview = t.gm.get(events_url(t.s, event, "/correction-preview")).json()
    assert preview["can_correct"] is True
    assert [(e["component"], e["reversible"]) for e in preview["effects"]] == [
        ("temporary_hit_points", True)
    ]
    voided = void(t.s, event)
    assert voided.status_code == 200, voided.text
    assert status_of(t.s, event) == "voided"
    assert t.values() == (20, 20, 0)
    correcting = voided.json()["correcting_event_id"]
    assert t.c.execute(
        text(
            f"SELECT last_event_id::text FROM {_STATE} WHERE campaign_id = :c AND character_id = :k"
        ),
        {"c": t.s.cid, "k": t.pc},
    ).scalar_one() == str(correcting)
    compensating = t.c.execute(
        text(
            "SELECT target_component, previous_value, new_value FROM narrative.event_effects "
            "WHERE event_id = :e"
        ),
        {"e": correcting},
    ).one()
    assert tuple(compensating) == ("temporary_hit_points", 7, 0)


def test_h8_a_correction_is_refused_once_a_later_event_moved_the_row(t: Table) -> None:
    first = t.put(7, 0).json()["event_id"]
    # A later current-HP write moves the row's last event; the value still equals the effect's new value.
    hurt(t.s, t.pc, t.now, -3)
    assert t.values()[2] == 7
    preview = t.gm.get(events_url(t.s, first, "/correction-preview")).json()
    assert preview["can_correct"] is False
    assert preview["effects"] == [
        {
            "component": "temporary_hit_points",
            "target_entity_id": t.pc,
            "reversible": False,
            "reason": "state_changed",
        }
    ]
    refused = void(t.s, first)
    assert (refused.status_code, _code(refused)) == (409, "correction_not_reversible")
    assert t.values() == (17, 20, 7)


def test_h8_a_correction_is_refused_once_the_value_changed_again(t: Table) -> None:
    first = t.put(7, 0).json()["event_id"]
    assert t.put(3, 7).status_code == 200
    preview = t.gm.get(events_url(t.s, first, "/correction-preview")).json()
    assert preview["can_correct"] is False
    assert preview["effects"][0]["reason"] == "state_changed"


# --- H10 --------------------------------------------------------------------------------------------------------


def test_h10_a_keyed_replay_returns_the_stored_receipt_and_writes_nothing(t: Table) -> None:
    first = t.put(7, 0, key="h10-key")
    assert first.status_code == 200
    row, footprint = t.row(), t.footprint()
    replay = t.put(7, 0, key="h10-key")  # the same body: without the key it would be stale
    assert replay.status_code == 200, replay.text
    assert replay.json() == first.json()
    assert t.row() == row and t.footprint() == footprint
    # The same key with another body is a conflict, never a second write.
    conflicting = t.put(9, 0, key="h10-key")
    assert conflicting.status_code == 409 and _code(conflicting) != "stale_write"
    assert t.row() == row and t.footprint() == footprint


# --- attribution and final check (probe 2 target) -----------------------------------------------------------------


def test_a_set_whose_attribution_is_missing_is_refused_at_commit_and_leaves_nothing(
    t: Table, monkeypatch: pytest.MonkeyPatch
) -> None:
    row, footprint = t.row(), t.footprint()
    monkeypatch.setattr(
        character_state_commands, "record_effect_attributions", lambda *a, **k: None
    )
    # The harness runs the deferred commit check after the response is built (the test client still receives it) and
    # rolls the request back when it fails: nothing of the request remains.
    t.put(7, 0)
    assert t.row() == row and t.footprint() == footprint
    assert t.values()[2] == 0
