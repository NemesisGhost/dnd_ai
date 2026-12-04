# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""A live controller edits the campaign player profile (P15-C12-S01-T02, plan section 5, B1 to B7 and B9).

`POST /campaigns/{id}/characters/{character_id}/player-profile` over real HTTP, on the Gate cast (an NPC with a
reveal-holding GM, two owners and plain players). The controllers are real control-assignment rows; revocation,
replacement and membership end go through the real C11 and membership routes. Every refusal is judged by what it
leaves behind: no head, no version, no audit row and no receipt. No profile marker may appear in a refusal body, an
audit row, a receipt or a DEBUG log.

The four races are in `test_player_profile_controller_edit_races.py`; the migration in
`test_controller_player_profiles_migration.py`.
"""

import json
import logging
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from dnd_ai.domain.player_profiles import PLAYER_PROFILE_FIELDS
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
from tests.database.test_player_profile_copy import profile_state
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_membership,
    make_character,
    make_control_assignment,
    make_membership_character_relationship,
    make_membership_role,
    make_resource_grant,
    make_user,
    make_world_time,
    relationship_type_id,
)
from tests.http_race_support import new_key
from tests.player_profile_support import markers, seed_player_profile

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]
COMMAND = "edit_character_player_profile"


@pytest.fixture(autouse=True)
def _tidy_assignments(postgres_engine: Engine, g: Gate) -> Iterator[None]:
    """`drop_gate` deletes with triggers off, so a control assignment this module made (a dated one names world times)
    would outlive its campaign and its world and break a later test that updates every relationship row. For the same
    reason the campaign receipts this module's edits stored (`security.idempotent_requests`, whose `ON DELETE CASCADE`
    does not fire with triggers off) would outlive their campaigns: they are deleted here, only those of campaigns on
    this gate's timeline (PR #84 CI run 47243537130, where one reached the completion scenario's receipt guard)."""
    yield
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        cleanup.execute(
            text("DELETE FROM security.membership_character_relationships WHERE campaign_id = :c"),
            {"c": g.campaign_id},
        )
        cleanup.execute(
            text(
                "DELETE FROM security.idempotent_requests WHERE campaign_id IN "
                "(SELECT campaign_id FROM campaign.campaigns WHERE timeline_id = :t)"
            ),
            {"t": g.timeline_id},
        )


# --- the cast and the requests -----------------------------------------------------------------------------------


def person(engine: Engine, g: Gate, label: str) -> tuple[uuid.UUID, uuid.UUID]:
    """A plain player: (user id, campaign membership id)."""
    with engine.begin() as connection:
        user = make_user(connection, f"T02 {label}")
        membership = make_campaign_membership(connection, g.campaign_id, user)
        make_membership_role(connection, membership, g.player_role_id)
    return user, membership


def assign(
    engine: Engine,
    g: Gate,
    membership: uuid.UUID,
    character: uuid.UUID,
    role: str = "co_controller",
    kind: str = "ongoing",
    **kwargs: Any,
) -> uuid.UUID:
    with engine.begin() as connection:
        return make_control_assignment(
            connection, membership, character, role, kind, campaign_id=g.campaign_id, **kwargs
        )


def url(g: Gate, character: uuid.UUID) -> str:
    return f"/campaigns/{g.campaign_id}/characters/{character}/player-profile"


def edit(
    factory: Factory,
    user: uuid.UUID,
    g: Gate,
    character: uuid.UUID,
    token: int | None,
    *,
    key: str | None = None,
    extra: dict[str, Any] | None = None,
    **fields: Any,
) -> Any:
    headers = {"Idempotency-Key": key} if key else {}
    payload = {"expected_row_version": token, **fields, **(extra or {})}
    with factory(user) as client:
        return client.post(url(g, character), json=payload, headers=headers)


def read(factory: Factory, user: uuid.UUID, g: Gate, character: uuid.UUID) -> Any:
    with factory(user) as client:
        return client.get(url(g, character))


def versions(engine: Engine, g: Gate, character: uuid.UUID) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT v.profile_row_version, v.edited_by_campaign_membership_id AS editor, "
                + ", ".join(f"v.{code_}" for code_ in PLAYER_PROFILE_FIELDS)
                + " FROM campaign.character_player_profile_versions v "  # noqa: S608
                "WHERE v.campaign_id = :c AND v.character_id = :ch ORDER BY v.profile_row_version"
            ),
            {"c": g.campaign_id, "ch": character},
        ).mappings()
        return [dict(r) for r in rows]


def audit_rows(engine: Engine, g: Gate) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT l.changed_fields, a.code AS action, l.record_id FROM audit.change_log l "
                "JOIN audit.change_actions a ON a.change_action_id = l.change_action_id "
                "WHERE l.world_id = :w AND l.command_name = :n ORDER BY l.change_log_id"
            ),
            {"w": g.world_id, "n": COMMAND},
        ).mappings()
        return [dict(r) for r in rows]


def receipts(engine: Engine, key: str) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT completed_at IS NOT NULL AS completed, "
                "response_status_code, response_body::text AS response_body "
                "FROM security.idempotent_requests WHERE idempotency_key = :k"
            ),
            {"k": key},
        ).mappings()
        return [dict(r) for r in rows]


def written(engine: Engine, g: Gate, character: uuid.UUID) -> tuple[Any, int, int]:
    """(head state, audit rows, versions): what a refused edit must leave unchanged."""
    return (
        profile_state(engine, g, character),
        len(audit_rows(engine, g)),
        len(versions(engine, g, character)),
    )


def stripped(response: Any) -> dict[str, Any]:
    data = dict(response.json())
    if isinstance(data.get("error"), dict):
        data["error"].pop("correlation_id", None)
    return data


def footprint(engine: Engine, character: uuid.UUID, other_campaign: uuid.UUID) -> dict[str, str]:
    """Every row about the character outside the profile tables: its `core.entities` row, every `campaign` and
    `character` schema row keyed by the character (or its NPC id), and campaign B's profile."""
    snapshot: dict[str, str] = {}
    with engine.connect() as connection:
        tables = connection.execute(
            text("""
                SELECT DISTINCT c.table_schema, c.table_name, c.column_name
                FROM information_schema.columns c
                JOIN information_schema.tables t
                  ON t.table_schema = c.table_schema AND t.table_name = c.table_name
                WHERE t.table_type = 'BASE TABLE' AND c.table_schema IN ('campaign', 'character')
                  AND c.column_name IN ('character_id', 'npc_id')
                  AND c.table_name NOT IN ('character_player_profiles',
                                           'character_player_profile_versions')
                ORDER BY 1, 2
            """)
        ).all()
        for schema, table, column in tables:
            snapshot[f"{schema}.{table}"] = str(
                connection.execute(
                    text(
                        f"SELECT coalesce(string_agg(row_to_json(t)::text, '|' "  # noqa: S608
                        f"ORDER BY row_to_json(t)::text), '') FROM {schema}.{table} t "
                        f"WHERE t.{column} = :c"
                    ),
                    {"c": character},
                ).scalar_one()
            )
        snapshot["core.entities"] = str(
            connection.execute(
                text("SELECT row_to_json(e)::text FROM core.entities e WHERE entity_id = :c"),
                {"c": character},
            ).scalar_one()
        )
        snapshot["campaign B profile"] = str(
            connection.execute(
                text("""
                    SELECT coalesce(string_agg(row_to_json(t)::text, '|' ORDER BY row_to_json(t)::text), '')
                    FROM (
                        SELECT h.row_version, v.* FROM campaign.character_player_profiles h
                        JOIN campaign.character_player_profile_versions v
                          ON v.character_player_profile_id = h.character_player_profile_id
                        WHERE h.campaign_id = :b AND h.character_id = :c
                    ) t
                """),
                {"b": other_campaign, "c": character},
            ).scalar_one()
        )
    return snapshot


# --- B1 (T85): create, update, attribution, and nothing else changes ---------------------------------------------------


def test_the_primary_creates_and_a_co_controller_updates_each_version_is_attributed_and_nothing_else_changes(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID
) -> None:
    primary_user, primary = person(postgres_engine, g, "Primary")
    co_user, co = person(postgres_engine, g, "Co")
    assign(postgres_engine, g, primary, npc, "primary_controller")
    assign(postgres_engine, g, co, npc, "co_controller")
    with postgres_engine.begin() as connection:
        other = make_campaign(connection, g.timeline_id, "Campaign B")
        other_owner = make_campaign_membership(
            connection, other, make_user(connection, "T02 Owner B")
        )
        make_membership_role(connection, other_owner, g.owner_role_id)
    seed_player_profile(
        postgres_engine,
        campaign_id=other,
        character_id=npc,
        editor_membership_id=other_owner,
        fields=markers("B"),
    )
    before = footprint(postgres_engine, npc, other)
    one, two = markers("ONE"), markers("TWO")

    created = edit(
        client_factory,
        primary_user,
        g,
        npc,
        None,
        personality=one["personality"],
        goals=one["goals"],
    )
    assert code(created) == 201, body(created)
    assert set(body(created)) == {
        "character_player_profile_id",
        "character_id",
        "row_version",
        "created",
        "changed",
        "changed_fields",
    }
    assert (body(created)["row_version"], body(created)["created"], body(created)["changed"]) == (
        1,
        True,
        True,
    )
    assert body(created)["changed_fields"] == ["personality", "goals"]

    updated = edit(client_factory, co_user, g, npc, 1, goals=two["goals"])
    assert code(updated) == 200, body(updated)
    assert (
        body(updated)["row_version"],
        body(updated)["created"],
        body(updated)["changed_fields"],
    ) == (
        2,
        False,
        ["goals"],
    )

    stored = versions(postgres_engine, g, npc)
    assert [(v["profile_row_version"], v["editor"]) for v in stored] == [(1, primary), (2, co)]
    assert (stored[0]["personality"], stored[0]["goals"]) == (one["personality"], one["goals"])
    assert (stored[1]["personality"], stored[1]["goals"]) == (one["personality"], two["goals"])
    assert all(
        stored[1][c] is None for c in PLAYER_PROFILE_FIELDS if c not in ("personality", "goals")
    )
    # The GET shows who made the current version.
    current = read(client_factory, primary_user, g, npc)
    assert code(current) == 200 and body(current)["profile"]["edited_by"] == "T02 Co"
    assert body(current)["profile"]["fields"]["goals"] == two["goals"]
    # Nothing about the character outside its profile changed: definition, entity row, mechanical state, campaign B.
    assert footprint(postgres_engine, npc, other) == before


# --- B2: field semantics -------------------------------------------------------------------------------------------


def test_omitted_fields_keep_null_and_blank_clear_the_limits_hold_and_all_eleven_are_editable(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID
) -> None:
    user, membership = person(postgres_engine, g, "Fields")
    assign(postgres_engine, g, membership, npc, "primary_controller")
    full = markers("ALL")
    first = edit(client_factory, user, g, npc, None, **full)
    assert code(first) == 201, body(first)
    assert body(first)["changed_fields"] == list(PLAYER_PROFILE_FIELDS)

    def current() -> dict[str, Any]:
        return versions(postgres_engine, g, npc)[-1]

    # omitted fields are untouched; an explicit null clears; blank text clears
    step = edit(client_factory, user, g, npc, 1, personality=None, goals="   ", fears="kept-new")
    assert code(step) == 200 and body(step)["changed_fields"] == ["personality", "goals", "fears"]
    row = current()
    assert (row["personality"], row["goals"], row["fears"]) == (None, None, "kept-new")
    assert row["ideals"] == full["ideals"] and row["profile_notes"] == full["profile_notes"]
    # exactly 4000 characters are accepted, 4001 are refused and write nothing
    limit = edit(client_factory, user, g, npc, 2, boundaries="x" * 4000)
    assert code(limit) == 200 and len(current()["boundaries"]) == 4000
    state = written(postgres_engine, g, npc)
    over = edit(client_factory, user, g, npc, 3, boundaries="x" * 4001)
    assert code(over) == 422, body(over)
    # an unknown key, an extra key and a body that names no field are 422, and nothing is written
    unknown = edit(client_factory, user, g, npc, 3, extra={"secret_notes": "x"})
    extra = edit(client_factory, user, g, npc, 3, personality="p", extra={"character_id": str(npc)})
    empty = edit(client_factory, user, g, npc, 3)
    assert [code(r) for r in (unknown, extra, empty)] == [422, 422, 422]
    assert written(postgres_engine, g, npc) == state
    # all eleven are editable in one request
    fresh = markers("FRESH")
    everything = edit(client_factory, user, g, npc, 3, **fresh)
    assert code(everything) == 200
    assert body(everything)["changed_fields"] == list(PLAYER_PROFILE_FIELDS)
    assert {k: current()[k] for k in PLAYER_PROFILE_FIELDS} == fresh


# --- B3: the token and the no-op ---------------------------------------------------------------------------------


def test_the_token_outcomes_and_a_no_op_writes_no_version_and_no_audit_row(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID
) -> None:
    user, membership = person(postgres_engine, g, "Token")
    assign(postgres_engine, g, membership, npc, "primary_controller")
    with postgres_engine.begin() as connection:
        bare = make_character(connection, g.world_id, name="T02 Bare")
    assign(postgres_engine, g, membership, bare, "co_controller")
    base = markers("TOK")
    assert code(edit(client_factory, user, g, npc, None, **base)) == 201

    # null when a profile exists, and an old number, are both stale_write
    state = written(postgres_engine, g, npc)
    for token in (None, 7):
        stale = edit(client_factory, user, g, npc, token, personality="changed")
        assert (code(stale), error_code(stale)) == (409, "stale_write"), token
    assert written(postgres_engine, g, npc) == state
    # an integer when no profile exists is player_profile_missing
    missing = edit(client_factory, user, g, bare, 1, personality="x")
    assert (code(missing), error_code(missing)) == (409, "player_profile_missing")
    assert profile_state(postgres_engine, g, bare) is None
    # a creation that sets nothing writes nothing
    nothing = edit(client_factory, user, g, bare, None, personality=None, goals="  ")
    assert (
        code(nothing) == 200
        and body(nothing)["changed"] is False
        and body(nothing)["created"] is False
    )
    assert (
        body(nothing)["character_player_profile_id"] is None
        and body(nothing)["row_version"] is None
    )
    assert profile_state(postgres_engine, g, bare) is None
    # identical values are a no-op: 200, changed false, no version and no audit row
    same = edit(
        client_factory, user, g, npc, 1, personality=base["personality"], goals=base["goals"]
    )
    assert code(same) == 200 and (body(same)["changed"], body(same)["row_version"]) == (False, 1)
    assert body(same)["changed_fields"] == []
    assert written(postgres_engine, g, npc) == state


# --- B4: who may edit (the edit column of plan section 2.2) ----------------------------------------------------------


def test_only_a_live_controller_edits_a_gm_is_told_403_and_everyone_else_gets_the_generic_404(
    client_factory: Factory, postgres_engine: Engine, g: Gate, m: Members, npc: uuid.UUID
) -> None:
    seed_player_profile(
        postgres_engine,
        campaign_id=g.campaign_id,
        character_id=npc,
        editor_membership_id=g.o1,
        fields=markers("B4"),
    )
    reference = stripped(read(client_factory, g.player_user_id, g, npc))
    assert reference["error"]["code"] == "not_found"
    state = written(postgres_engine, g, npc)

    def refused(user: uuid.UUID, label: str, status: int, error: str | None = None) -> None:
        response = edit(client_factory, user, g, npc, 1, personality=f"by {label}")
        assert code(response) == status, (label, body(response))
        if error is not None:
            assert error_code(response) == error, label
        else:
            assert stripped(response) == reference, label
        assert written(postgres_engine, g, npc) == state, label

    # a GM with canon.edit and no assignment: 403; every other reader or outsider: the generic 404
    refused(g.o1_user_id, "owner", 403, "player_profile_edit_denied")
    refused(m.gm_user_id, "gm", 403, "player_profile_edit_denied")
    refused(g.player_user_id, "player", 404)
    legacy_user, legacy = person(postgres_engine, g, "Legacy")
    with postgres_engine.begin() as connection:
        make_membership_character_relationship(
            connection,
            legacy,
            npc,
            relationship_type_id(connection, "primary_controller"),
            timeline_id=g.timeline_id,
        )
    refused(legacy_user, "legacy relationship row", 404)
    dated_user, dated = person(postgres_engine, g, "Dated")
    with postgres_engine.begin() as connection:
        start = make_world_time(connection, g.world_id, 10)
        end = make_world_time(connection, g.world_id, 20)
    assign(postgres_engine, g, dated, npc, "co_controller", "dated", from_time=start, to_time=end)
    refused(dated_user, "dated assignment with no campaign clock", 404)
    # a whole-character deny removes a live controller
    denied_user, denied = person(postgres_engine, g, "Denied")
    assign(postgres_engine, g, denied, npc, "co_controller")
    with postgres_engine.begin() as connection:
        make_resource_grant(
            connection,
            g.campaign_id,
            lookup_id(connection, "security", "capabilities", "capability_id", "campaign.view"),
            timeline_id=g.timeline_id,
            grantee_campaign_membership_id=denied,
            effect="deny",
            entity_id=npc,
        )
    refused(denied_user, "whole-character deny", 404)

    # a live controller who also carries a canon.edit deny is accepted, and so is a GM who controls the character
    ok_user, ok = person(postgres_engine, g, "Controller")
    assign(postgres_engine, g, ok, npc, "co_controller")
    with postgres_engine.begin() as connection:
        make_resource_grant(
            connection,
            g.campaign_id,
            lookup_id(connection, "security", "capabilities", "capability_id", "canon.edit"),
            timeline_id=g.timeline_id,
            grantee_campaign_membership_id=ok,
            effect="deny",
            entity_id=npc,
        )
    allowed = edit(
        client_factory, ok_user, g, npc, 1, personality="controller with a canon.edit deny"
    )
    assert code(allowed) == 200, body(allowed)
    assign(postgres_engine, g, m.gm, npc, "co_controller")
    gm_controller = edit(
        client_factory, m.gm_user_id, g, npc, 2, goals="a GM who controls the character"
    )
    assert code(gm_controller) == 200, body(gm_controller)
    assert [v["profile_row_version"] for v in versions(postgres_engine, g, npc)] == [1, 2, 3]


# --- B5: authority lost before the edit ----------------------------------------------------------------------------


def test_a_revocation_a_replacement_or_a_membership_end_committed_before_the_edit_refuses_it(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID
) -> None:
    seed_player_profile(
        postgres_engine,
        campaign_id=g.campaign_id,
        character_id=npc,
        editor_membership_id=g.o1,
        fields=markers("B5"),
    )
    primary_user, primary = person(postgres_engine, g, "Primary")
    co_user, co = person(postgres_engine, g, "Co")
    ending_user, ending = person(postgres_engine, g, "Ending")
    new_user, new = person(postgres_engine, g, "New primary")
    old_primary = assign(postgres_engine, g, primary, npc, "primary_controller")
    co_assignment = assign(postgres_engine, g, co, npc, "co_controller")
    assign(postgres_engine, g, ending, npc, "co_controller")
    state = written(postgres_engine, g, npc)
    base = f"/campaigns/{g.campaign_id}"

    def attempt(user: uuid.UUID, label: str) -> None:
        response = edit(client_factory, user, g, npc, 1, personality=f"after {label}")
        assert code(response) == 404, (label, body(response))
        assert written(postgres_engine, g, npc) == state, label

    with client_factory(g.o1_user_id) as owner:
        revoked = owner.post(
            f"{base}/control-assignments/{co_assignment}/revoke", json={"reason": "stepping back"}
        )
        assert code(revoked) == 200, revoked.text
        attempt(co_user, "a revocation")
        replaced = owner.post(
            f"{base}/characters/{npc}/control-assignments/replace-primary",
            json={"campaign_membership_id": str(new), "assignment_period_kind": "ongoing"},
        )
        assert code(replaced) == 201, replaced.text
        assert replaced.json()["revoked_control_assignment_id"] == str(old_primary)
        attempt(primary_user, "a primary replacement")
        ended = owner.post(f"{base}/memberships/{ending}/end")
        assert code(ended) == 200, ended.text
        attempt(ending_user, "a membership end")
    # the new primary edits at once
    assert code(edit(client_factory, new_user, g, npc, 1, personality="new primary")) == 200


# --- B6: idempotency ----------------------------------------------------------------------------------------------


def test_a_keyed_replay_returns_the_receipt_after_revocation_it_is_refused_and_refusals_store_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID
) -> None:
    user, membership = person(postgres_engine, g, "Keyed")
    assignment = assign(postgres_engine, g, membership, npc, "primary_controller")
    key = new_key()
    marker = markers("B6")["personality"]
    first = edit(client_factory, user, g, npc, None, key=key, personality=marker)
    assert code(first) == 201, body(first)
    state = written(postgres_engine, g, npc)
    assert state[2] == 1
    # a replay returns the receipt and writes no second version, row or audit entry
    replay = edit(client_factory, user, g, npc, None, key=key, personality=marker)
    # The receipt contract (plan 2.4, review F1): the replay repeats the whole fresh receipt, `changed_fields`
    # included, and the stored receipt holds the field codes and never the text.
    assert code(replay) == 201
    assert body(replay) == body(first)
    assert body(replay)["changed_fields"] == ["personality"]
    assert written(postgres_engine, g, npc) == state
    stored = receipts(postgres_engine, key)
    assert [(r["completed"], r["response_status_code"]) for r in stored] == [(True, 201)]
    assert json.loads(stored[0]["response_body"]) == body(first)
    assert marker not in stored[0]["response_body"] and marker not in replay.text
    # the same key with a different body is the idempotency conflict, not a replay
    other_body = edit(client_factory, user, g, npc, None, key=key, personality="another")
    assert code(other_body) == 409 and error_code(other_body) != "stale_write"
    assert written(postgres_engine, g, npc) == state
    # a refused keyed request stores no receipt
    refused_key = new_key()
    stale = edit(client_factory, user, g, npc, 9, key=refused_key, goals="x")
    assert (code(stale), error_code(stale)) == (409, "stale_write")
    assert receipts(postgres_engine, refused_key) == []
    # a replay after revocation is refused before the lookup and discloses nothing
    with client_factory(g.o1_user_id) as owner:
        revoked = owner.post(
            f"/campaigns/{g.campaign_id}/control-assignments/{assignment}/revoke",
            json={"reason": "no longer plays"},
        )
        assert code(revoked) == 200, revoked.text
    lost = edit(client_factory, user, g, npc, None, key=key, personality=marker)
    assert code(lost) == 404 and marker not in lost.text
    assert written(postgres_engine, g, npc) == state


# --- B7: nothing but codes in an audit row, a receipt, an error or a log ---------------------------------------------


def test_audit_rows_hold_field_codes_only_and_no_receipt_error_or_log_carries_profile_text(
    client_factory: Factory,
    postgres_engine: Engine,
    caplog: pytest.LogCaptureFixture,
    g: Gate,
    npc: uuid.UUID,
) -> None:
    caplog.set_level(logging.DEBUG)
    user, membership = person(postgres_engine, g, "Disclosure")
    assign(postgres_engine, g, membership, npc, "primary_controller")
    text_by_field = markers("B7")
    key = new_key()
    created = edit(client_factory, user, g, npc, None, key=key, **text_by_field)
    assert code(created) == 201, body(created)
    leaked: list[str] = [created.text]
    for response in (
        edit(client_factory, user, g, npc, 5, personality=text_by_field["personality"]),  # stale
        edit(client_factory, user, g, npc, 1, personality="x" * 4001),  # too long
        edit(
            client_factory, g.player_user_id, g, npc, 1, personality=text_by_field["goals"]
        ),  # 404
        edit(client_factory, g.o1_user_id, g, npc, 1, personality=text_by_field["goals"]),  # 403
    ):
        leaked.append(response.text)
    rows = audit_rows(postgres_engine, g)
    assert len(rows) == 1 and rows[0]["action"] == "created"
    assert rows[0]["changed_fields"] == {
        "changed_field_names": list(PLAYER_PROFILE_FIELDS),
        "row_version": 1,
    }
    audit_text = json.dumps(rows, default=str)
    receipt_text = json.dumps(receipts(postgres_engine, key), default=str)
    logs = "\n".join(f"{record.name} {record.getMessage()}" for record in caplog.records)
    for marker in text_by_field.values():
        for blob in (audit_text, receipt_text, logs, *leaked):
            assert marker not in blob, marker
    assert "x" * 100 not in logs


# --- B9: a failure at COMMIT leaves nothing --------------------------------------------------------------------------


def test_a_commit_time_failure_leaves_no_head_version_audit_row_or_receipt_and_answers_5xx(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID
) -> None:
    """P3's technique: a deferred constraint trigger on the audit insert raises when the request commits."""
    user, membership = person(postgres_engine, g, "Failing")
    assign(postgres_engine, g, membership, npc, "primary_controller")
    with postgres_engine.begin() as connection:
        connection.execute(
            text("""
                CREATE FUNCTION audit.t02_commit_failure() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.command_name = 'edit_character_player_profile' THEN
                        RAISE EXCEPTION 'p3 test commit failure' USING ERRCODE = '23000';
                    END IF;
                    RETURN NULL;
                END $$
            """)
        )
        connection.execute(
            text("""
                CREATE CONSTRAINT TRIGGER t02_commit_failure AFTER INSERT ON audit.change_log
                DEFERRABLE INITIALLY DEFERRED
                FOR EACH ROW EXECUTE FUNCTION audit.t02_commit_failure()
            """)
        )
    key = new_key()
    try:
        failed = edit(client_factory, user, g, npc, None, key=key, **markers("B9"))
    finally:
        with postgres_engine.begin() as connection:
            connection.execute(
                text("DROP TRIGGER IF EXISTS t02_commit_failure ON audit.change_log")
            )
            connection.execute(text("DROP FUNCTION IF EXISTS audit.t02_commit_failure()"))
    assert code(failed) >= 500, body(failed)
    assert profile_state(postgres_engine, g, npc) is None
    assert versions(postgres_engine, g, npc) == []
    assert audit_rows(postgres_engine, g) == []
    assert receipts(postgres_engine, key) == []


# --- R01: the requirements the route registers, fresh and replayed ----------------------------------------------------


def test_the_route_registers_the_route_requirement_then_the_edit_rule_for_a_write_and_for_its_replay(
    client_factory: Factory,
    postgres_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    g: Gate,
    npc: uuid.UUID,
) -> None:
    """A fresh keyed write and its replay both finalize the plan with `route.campaign.view`, the caller's active
    account (registered before the idempotency lookup, review F2), then the controller edit rule: a caller who lost
    control or whose account was disabled is refused at the replay as well (B6), and the edit rule is not a
    `canon.edit` requirement."""
    from dnd_ai.domain.authorization import AuthorizationPlan

    seen: list[list[str]] = []
    original = AuthorizationPlan.finalize

    def spy(plan: AuthorizationPlan, connection: Any) -> Any:
        result = original(plan, connection)
        seen.append([requirement.name for requirement in plan.requirements])
        return result

    monkeypatch.setattr(AuthorizationPlan, "finalize", spy)
    user, membership = person(postgres_engine, g, "Requirements")
    assign(postgres_engine, g, membership, npc, "primary_controller")
    key = new_key()
    assert code(edit(client_factory, user, g, npc, None, key=key, goals="g")) == 201
    assert code(edit(client_factory, user, g, npc, None, key=key, goals="g")) == 201
    expected = ["route.campaign.view", "account.active", "player_profile.controller_edit"]
    assert seen == [expected, expected]
