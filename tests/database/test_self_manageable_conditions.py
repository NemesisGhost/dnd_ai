# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""The GM designates self-manageable conditions (P15-C20-S02-T02; plan §4.1.5, CD1 to CD4).

`POST /campaigns/{id}/self-manageable-conditions` and `.../{condition_id}/end` (campaign `canon.edit`, OIDC only) and
`GET /campaigns/{id}/self-manageable-conditions` (`campaign.view`) over real HTTP on the Gate cast. A designation is a
campaign rule: one row and one audit row per change, no event. The controller intents are in
`test_controller_conditions.py`; the races (CD3, CD9) in `test_controller_conditions_races.py`; the revision's round
trip (CD12) in `test_self_manageable_conditions_migration.py`.
"""

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from dnd_ai.api.app import create_app
from dnd_ai.api.auth import get_authenticated_user_id
from dnd_ai.api.deps import get_engine
from dnd_ai.domain.access import FOUNDRY_ACCESS_AUTH_METHOD, AuthenticatedPrincipal
from tests.database.test_campaign_owner_gate import (  # noqa: F401 - fixtures used by name
    Gate,
    client_factory,
    g,
)
from tests.database.test_character_public_profile_api import body, code, error_code
from tests.database.test_character_public_profile_restrictions import npc  # noqa: F401 - fixture
from tests.database.test_character_reveal_delegation import (  # noqa: F401 - fixtures used by name
    Members,
    m,
)
from tests.database.test_player_profile_controller_edit import (  # noqa: F401 - the autouse fixture
    _tidy_assignments,
    person,
)
from tests.factories import (
    make_campaign,
    make_condition,
    make_ruleset_version_for_world,
    make_timeline_clock,
    make_user,
    make_world_time,
)
from tests.http_race_support import new_key

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]
_TABLE = "campaign.campaign_self_manageable_conditions"
DESIGNATE = "designate_self_manageable_condition"
END = "end_self_manageable_condition_designation"


@dataclass
class Conditions:
    """The committed fixture: the NPC and a campaign clock, `prone` and `blinded` of the campaign's version, and a
    `foreign` condition of another ruleset version (all in the world of the gate)."""

    npc: uuid.UUID
    now: uuid.UUID
    now_key: int
    prone: uuid.UUID
    blinded: uuid.UUID
    foreign: uuid.UUID
    version: uuid.UUID


@pytest.fixture
def cd(postgres_engine: Engine, g: Gate, npc: uuid.UUID) -> Iterator[Conditions]:
    with postgres_engine.begin() as connection:
        now = make_world_time(connection, g.world_id, 50)
        make_timeline_clock(connection, g.timeline_id, now)
        version = connection.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": g.campaign_id},
        ).scalar_one()
        tag = uuid.uuid4().hex[:6]
        prone = make_condition(connection, version, f"prone_{tag}")
        blinded = make_condition(connection, version, f"blinded_{tag}")
        foreign = make_condition(
            connection, make_ruleset_version_for_world(connection, g.world_id), f"prone_{tag}"
        )
    yield Conditions(
        npc=npc, now=now, now_key=50, prone=prone, blinded=blinded, foreign=foreign, version=version
    )
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        params = {"t": g.timeline_id, "w": g.world_id}
        campaigns = "SELECT campaign_id FROM campaign.campaigns WHERE timeline_id = :t"
        events = f"SELECT event_id FROM narrative.events WHERE campaign_id IN ({campaigns})"
        for sql in (
            f"DELETE FROM campaign.event_effect_attributions WHERE event_id IN ({events})",
            f"DELETE FROM narrative.event_effects WHERE event_id IN ({events})",
            f"DELETE FROM narrative.events WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM campaign.campaign_character_conditions WHERE campaign_id IN ({campaigns})",
            f"DELETE FROM {_TABLE} WHERE campaign_id IN ({campaigns})",
            "DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t",
        ):
            cleanup.execute(text(sql), params)  # noqa: S608
        cleanup.execute(
            text("DELETE FROM rules.conditions WHERE condition_id = ANY(:ids)"),
            {"ids": [prone, blinded, foreign]},
        )


# --- requests and probes -------------------------------------------------------------------------------------------


def designations_url(g: Gate, campaign: uuid.UUID | None = None) -> str:
    return f"/campaigns/{campaign or g.campaign_id}/self-manageable-conditions"


def post(
    factory: Factory, user: uuid.UUID, target: str, payload: dict[str, Any], key: str | None = None
) -> Any:
    headers = {"Idempotency-Key": key} if key else {}
    with factory(user) as client:
        return client.post(target, json=payload, headers=headers)


def designate(
    factory: Factory,
    g: Gate,
    condition: uuid.UUID | str,
    *,
    user: uuid.UUID | None = None,
    key: str | None = None,
    campaign: uuid.UUID | None = None,
) -> Any:
    return post(
        factory,
        user or g.o1_user_id,
        designations_url(g, campaign),
        {"condition_id": str(condition)},
        key,
    )


def end(
    factory: Factory,
    g: Gate,
    condition: uuid.UUID,
    *,
    user: uuid.UUID | None = None,
    key: str | None = None,
    campaign: uuid.UUID | None = None,
) -> Any:
    return post(
        factory,
        user or g.o1_user_id,
        f"{designations_url(g, campaign)}/{condition}/end",
        {},
        key,
    )


def listed(factory: Factory, user: uuid.UUID, g: Gate, campaign: uuid.UUID | None = None) -> Any:
    with factory(user) as client:
        return client.get(designations_url(g, campaign))


def rows(engine: Engine, g: Gate, campaign: uuid.UUID | None = None) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        found = connection.execute(
            text(f"""
                SELECT campaign_self_manageable_condition_id AS row_id, condition_id,
                       designated_by_user_id, ended_by_user_id, ended_at IS NOT NULL AS ended
                FROM {_TABLE} WHERE campaign_id = :c ORDER BY designated_at, row_id
            """),  # noqa: S608
            {"c": campaign or g.campaign_id},
        ).mappings()
        return [dict(r) for r in found]


def audits(engine: Engine, g: Gate) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        found = connection.execute(
            text("""
                SELECT command_name, table_name, record_id, event_id, actor_user_id
                FROM audit.change_log WHERE world_id = :w AND table_name = 'campaign_self_manageable_conditions'
                ORDER BY change_log_id
            """),
            {"w": g.world_id},
        ).mappings()
        return [dict(r) for r in found]


def footprint(engine: Engine, g: Gate) -> dict[str, Any]:
    with engine.connect() as connection:

        def scalar(sql: str) -> Any:
            return connection.execute(text(sql), {"c": g.campaign_id, "w": g.world_id}).scalar_one()

        return {
            "rows": rows(engine, g),
            "events": scalar("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"),
            "audit": scalar("SELECT count(*) FROM audit.change_log WHERE world_id = :w"),
            "receipts": scalar(
                "SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c"
            ),
        }


# --- CD1: designate, again, end, designate again ------------------------------------------------------------------------


def test_cd1_designate_again_end_and_designate_again_keeps_the_history_without_an_event(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    events_before = footprint(postgres_engine, g)["events"]
    first = designate(client_factory, g, cd.prone, key=new_key())
    assert code(first) == 200, body(first)
    assert body(first) == {"condition_id": str(cd.prone), "changed": True}
    (row,) = rows(postgres_engine, g)
    assert (row["condition_id"], row["designated_by_user_id"], row["ended"]) == (
        cd.prone,
        g.o1_user_id,
        False,
    )
    assert [
        (a["command_name"], a["record_id"], a["event_id"]) for a in audits(postgres_engine, g)
    ] == [(DESIGNATE, row["row_id"], None)]
    again = designate(client_factory, g, cd.prone)
    assert (code(again), body(again)["changed"]) == (200, False)
    assert len(rows(postgres_engine, g)) == 1 and len(audits(postgres_engine, g)) == 1
    stopped = end(client_factory, g, cd.prone, user=g.o2_user_id)
    assert (code(stopped), body(stopped)) == (200, {"condition_id": str(cd.prone), "changed": True})
    (ended,) = rows(postgres_engine, g)
    assert (ended["row_id"], ended["ended"], ended["ended_by_user_id"]) == (
        row["row_id"],
        True,
        g.o2_user_id,
    )
    stopped_again = end(client_factory, g, cd.prone)
    assert (code(stopped_again), body(stopped_again)["changed"]) == (200, False)
    assert len(audits(postgres_engine, g)) == 2
    second = designate(client_factory, g, cd.prone)
    assert (code(second), body(second)["changed"]) == (200, True)
    history = rows(postgres_engine, g)
    assert [r["ended"] for r in history] == [True, False]
    assert history[0]["row_id"] != history[1]["row_id"]
    assert [a["command_name"] for a in audits(postgres_engine, g)] == [DESIGNATE, END, DESIGNATE]
    assert (
        footprint(postgres_engine, g)["events"] == events_before
    )  # a campaign rule is not world state


def test_cd1_a_replay_returns_the_stored_receipt_and_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    key = new_key()
    first = designate(client_factory, g, cd.prone, key=key)
    before = footprint(postgres_engine, g)
    again = designate(client_factory, g, cd.prone, key=key)
    assert code(again) == 200 and body(again) == body(first)
    assert footprint(postgres_engine, g) == before
    other = designate(
        client_factory, g, cd.blinded, key=key
    )  # the same key with another body is a conflict
    assert code(other) == 409
    assert footprint(postgres_engine, g) == before


# --- CD2: refusals -----------------------------------------------------------------------------------------------------


def test_cd2_designation_needs_canon_edit_oidc_a_known_condition_and_the_campaigns_version(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions, m: Members
) -> None:
    player, _ = person(postgres_engine, g, "CD2player")
    before = footprint(postgres_engine, g)
    for who in (player, g.player_user_id):
        refused = designate(client_factory, g, cd.prone, user=who)
        assert code(refused) in (403, 404), body(refused)
        ended = end(client_factory, g, cd.prone, user=who)
        assert code(ended) in (403, 404), body(ended)
    unknown = designate(client_factory, g, uuid.uuid4())
    assert (code(unknown), error_code(unknown)) == (400, "validation_failed")
    foreign = designate(client_factory, g, cd.foreign)
    assert (code(foreign), error_code(foreign)) == (400, "condition_ruleset_mismatch")
    for payload in (
        {},
        {"condition_id": "nope"},
        {"condition_id": str(cd.prone), "campaign_id": "x"},
    ):
        assert code(post(client_factory, g.o1_user_id, designations_url(g), payload)) == 422
    assert footprint(postgres_engine, g) == before
    principal = AuthenticatedPrincipal(
        user_id=g.o1_user_id,
        auth_method=FOUNDRY_ACCESS_AUTH_METHOD,
        foundry_external_system_id=uuid.uuid4(),
        foundry_world_id=uuid.uuid4(),
        campaign_id=g.campaign_id,
        foundry_connection_id=uuid.uuid4(),
        foundry_device_id=uuid.uuid4(),
        foundry_scopes=frozenset({"character_state_sync"}),
    )
    app = create_app()
    app.dependency_overrides[get_engine] = lambda: postgres_engine
    app.dependency_overrides[get_authenticated_user_id] = lambda: principal
    with TestClient(app, raise_server_exceptions=False) as client:
        via_foundry = client.post(designations_url(g), json={"condition_id": str(cd.prone)})
        ending = client.post(f"{designations_url(g)}/{cd.prone}/end", json={})
    assert code(via_foundry) in (401, 403, 404) and code(ending) in (401, 403, 404)
    assert footprint(postgres_engine, g) == before


def test_cd2_a_raw_insert_of_another_versions_condition_is_refused_by_the_trigger(
    postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    with (
        pytest.raises(IntegrityError, match="ruleset version"),
        postgres_engine.begin() as connection,
    ):
        connection.execute(
            text(
                f"INSERT INTO {_TABLE} (campaign_id, condition_id, designated_by_user_id) "  # noqa: S608
                "VALUES (:c, :k, :u)"
            ),
            {"c": g.campaign_id, "k": cd.foreign, "u": g.o1_user_id},
        )
    assert rows(postgres_engine, g) == []


# --- CD4: the list ---------------------------------------------------------------------------------------------------


def test_cd4_a_member_lists_the_current_designations_sorted_and_never_another_campaigns(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    player, _ = person(postgres_engine, g, "CD4")
    assert body(listed(client_factory, player, g)) == []
    assert code(designate(client_factory, g, cd.prone)) == 200
    assert code(designate(client_factory, g, cd.blinded)) == 200
    with postgres_engine.begin() as connection:
        other = make_campaign(
            connection,
            g.timeline_id,
            "Campaign B",
            # F-S03-2: pinned to A's version explicitly. The fixture's `foreign` condition adds a second ruleset to the
            # world, and an unpinned campaign would take whichever one the lookup returns first.
            ruleset_version_id=cd.version,
            lifecycle_status_code="pending",
        )
        connection.execute(
            text(
                f"INSERT INTO {_TABLE} (campaign_id, condition_id, designated_by_user_id) "  # noqa: S608
                "VALUES (:c, :k, :u)"
            ),
            {"c": other, "k": cd.prone, "u": g.o1_user_id},
        )
        names = {
            r[0]: (r[1], r[2])
            for r in connection.execute(
                text(
                    "SELECT condition_id, code, display_name FROM rules.conditions WHERE condition_id = ANY(:i)"
                ),
                {"i": [cd.prone, cd.blinded]},
            )
        }
    mine = listed(client_factory, player, g)
    assert code(mine) == 200, body(mine)
    expected = sorted(
        (
            {"condition_id": str(k), "code": names[k][0], "name": names[k][1]}
            for k in (cd.prone, cd.blinded)
        ),
        key=lambda e: (e["name"], e["code"]),
    )
    assert body(mine) == expected
    assert end(client_factory, g, cd.prone).status_code == 200
    assert [e["condition_id"] for e in body(listed(client_factory, player, g))] == [str(cd.blinded)]
    # campaign B's designation is not in A's list, and A's members cannot read B's list
    assert str(cd.prone) not in listed(client_factory, g.o1_user_id, g).text
    outsider = listed(client_factory, g.o1_user_id, g, other)
    assert code(outsider) in (403, 404)
    assert str(cd.prone) not in outsider.text
    stranger = listed(client_factory, _stranger(postgres_engine), g)
    assert code(stranger) in (403, 404)
    assert str(cd.blinded) not in stranger.text


def _stranger(engine: Engine) -> uuid.UUID:
    with engine.begin() as connection:
        return make_user(connection, "CD4 stranger")
