# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""A live controller applies and removes designated conditions (P15-C20-S02-T02; plan §4.1.5, CD5 to CD11).

`POST /campaigns/{id}/characters/{cid}/controller/conditions` and `.../conditions/{condition_id}/remove` over real HTTP
on the Gate cast with a campaign clock. The GM designates through the designation routes (the real writer). Every
refusal is judged by what it leaves behind: no event, effect, attribution, audit row or receipt, and the condition
rows unchanged. The races (CD3, CD9) are in `test_controller_conditions_races.py`.
"""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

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
from tests.database.test_controller_hit_points import (
    assert_attributed_to,
    assert_refusal_body,
    attributions_of,
    controller,
)
from tests.database.test_player_profile_controller_edit import (  # noqa: F401 - the autouse fixture
    _tidy_assignments,
    assign,
    person,
)
from tests.database.test_self_manageable_conditions import (  # noqa: F401 - fixtures used by name
    Conditions,
    cd,
    designate,
    end,
)
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_character_condition,
    make_campaign_membership,
    make_control_assignment,
    make_membership_character_relationship,
    make_membership_role,
    make_resource_grant,
    relationship_type_id,
)
from tests.http_race_support import new_key

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]
APPLY = "controller_apply_character_condition"
REMOVE = "controller_remove_character_condition"
_CONDITIONS = "campaign.campaign_character_conditions"


# --- requests and probes -------------------------------------------------------------------------------------------


def apply_url(g: Gate, character: uuid.UUID, campaign: uuid.UUID | None = None) -> str:
    return f"/campaigns/{campaign or g.campaign_id}/characters/{character}/controller/conditions"


def remove_url(
    g: Gate, character: uuid.UUID, condition: uuid.UUID, campaign: uuid.UUID | None = None
) -> str:
    return f"{apply_url(g, character, campaign)}/{condition}/remove"


def post(
    factory: Factory, user: uuid.UUID, target: str, payload: dict[str, Any], key: str | None = None
) -> Any:
    headers = {"Idempotency-Key": key} if key else {}
    with factory(user) as client:
        return client.post(target, json=payload, headers=headers)


def do_apply(
    factory: Factory,
    user: uuid.UUID,
    g: Gate,
    cd: Conditions,
    condition: uuid.UUID,
    *,
    character: uuid.UUID | None = None,
    key: str | None = None,
    campaign: uuid.UUID | None = None,
    **extra: Any,
) -> Any:
    payload = {"condition_id": str(condition), **extra}
    return post(factory, user, apply_url(g, character or cd.npc, campaign), payload, key)


def do_remove(
    factory: Factory,
    user: uuid.UUID,
    g: Gate,
    cd: Conditions,
    condition: uuid.UUID,
    *,
    character: uuid.UUID | None = None,
    key: str | None = None,
    campaign: uuid.UUID | None = None,
    **extra: Any,
) -> Any:
    return post(
        factory, user, remove_url(g, character or cd.npc, condition, campaign), dict(extra), key
    )


def applied(
    engine: Engine, g: Gate, character: uuid.UUID, campaign: uuid.UUID | None = None
) -> list[uuid.UUID]:
    with engine.connect() as connection:
        return list(
            connection.execute(
                text(
                    f"SELECT condition_id FROM {_CONDITIONS} "  # noqa: S608
                    "WHERE campaign_id = :c AND character_id = :k ORDER BY condition_id"
                ),
                {"c": campaign or g.campaign_id, "k": character},
            ).scalars()
        )


def footprint(engine: Engine, g: Gate, character: uuid.UUID) -> dict[str, Any]:
    """What a refused request must leave unchanged: the condition rows, events, effects, attributions, audit, receipts."""
    with engine.connect() as connection:

        def scalar(sql: str) -> Any:
            return connection.execute(
                text(sql), {"c": g.campaign_id, "k": character, "w": g.world_id}
            ).scalar_one()

        return {
            "rows": scalar(
                "SELECT coalesce(json_agg(row_to_json(r) ORDER BY condition_id)::text, '') "
                f"FROM {_CONDITIONS} r WHERE campaign_id = :c AND character_id = :k"  # noqa: S608
            ),
            "events": scalar("SELECT count(*) FROM narrative.events WHERE campaign_id = :c"),
            "effects": scalar(
                "SELECT count(*) FROM narrative.event_effects WHERE target_entity_id = :k"
            ),
            "attributions": scalar(
                "SELECT count(*) FROM campaign.event_effect_attributions a JOIN narrative.events e "
                "ON e.event_id = a.event_id WHERE e.campaign_id = :c"
            ),
            "audit": scalar("SELECT count(*) FROM audit.change_log WHERE world_id = :w"),
            "receipts": scalar(
                "SELECT count(*) FROM security.idempotent_requests WHERE campaign_id = :c"
            ),
        }


def events_of(engine: Engine, g: Gate, character: uuid.UUID) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("""
                SELECT et.code AS event_type, f.target_component, e.world_time_id, e.campaign_id,
                       f.previous_value, f.new_value
                FROM narrative.events e
                JOIN narrative.event_types et ON et.event_type_id = e.event_type_id
                JOIN narrative.event_effects f ON f.event_id = e.event_id
                WHERE e.campaign_id = :c AND f.target_entity_id = :k
                ORDER BY e.created_at
            """),
            {"c": g.campaign_id, "k": character},
        ).mappings()
        return [dict(r) for r in rows]


def audit_commands(engine: Engine, g: Gate) -> list[tuple[str, str]]:
    with engine.connect() as connection:
        return [
            (r[0], r[1])
            for r in connection.execute(
                text(
                    "SELECT command_name, table_name FROM audit.change_log "
                    "WHERE world_id = :w AND table_name <> 'campaign_self_manageable_conditions' "
                    "ORDER BY change_log_id"
                ),
                {"w": g.world_id},
            )
        ]


def gm_applies(
    engine: Engine,
    g: Gate,
    cd: Conditions,
    condition: uuid.UUID,
    character: uuid.UUID | None = None,
) -> None:
    """The GM's own application: a row the controller did not make (the canonical writer's end state)."""
    with engine.begin() as connection:
        make_campaign_character_condition(
            connection,
            g.campaign_id,
            character or cd.npc,
            condition,
            source_description="the GM",
        )


# --- CD5: apply and remove a designated condition -------------------------------------------------------------------


def test_cd5_a_controller_applies_and_removes_a_designated_condition_with_event_attribution_and_audit(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    user, _ = controller(postgres_engine, g, cd.npc, "CD5")
    before = footprint(postgres_engine, g, cd.npc)
    put = do_apply(
        client_factory, user, g, cd, cd.prone, key=new_key(), source_description="slipped"
    )
    assert code(put) == 200, body(put)
    assert body(put)["changed"] is True and body(put)["event_id"] is not None
    assert applied(postgres_engine, g, cd.npc) == [cd.prone]
    with postgres_engine.connect() as connection:
        source = connection.execute(
            text(f"SELECT source_description FROM {_CONDITIONS} WHERE character_id = :k"),  # noqa: S608
            {"k": cd.npc},
        ).scalar_one()
    assert source == "slipped"
    again = do_apply(client_factory, user, g, cd, cd.prone)
    assert (code(again), body(again)["changed"], body(again)["event_id"]) == (200, False, None)
    after_apply = footprint(postgres_engine, g, cd.npc)
    assert after_apply["events"] == before["events"] + 1
    assert after_apply["effects"] == before["effects"] + 1
    assert after_apply["attributions"] == before["attributions"] + 1
    gone = do_remove(client_factory, user, g, cd, cd.prone, key=new_key())
    assert code(gone) == 200, body(gone)
    assert body(gone)["changed"] is True
    assert applied(postgres_engine, g, cd.npc) == []
    nothing = do_remove(client_factory, user, g, cd, cd.prone)
    assert (code(nothing), body(nothing)["changed"]) == (200, False)
    events = events_of(postgres_engine, g, cd.npc)
    assert [(e["event_type"], e["target_component"]) for e in events] == [
        ("condition_applied", "condition_id"),
        ("condition_removed", "condition_id"),
    ]
    assert [(e["previous_value"], e["new_value"]) for e in events] == [
        (None, str(cd.prone)),
        (str(cd.prone), None),
    ]
    assert {e["world_time_id"] for e in events} == {cd.now}
    assert {e["campaign_id"] for e in events} == {g.campaign_id}
    assert audit_commands(postgres_engine, g) == [
        (APPLY, "campaign_character_conditions"),
        (REMOVE, "campaign_character_conditions"),
    ]
    assert_attributed_to(
        postgres_engine, g, cd.npc, [user, user], others={g.o1_user_id, g.o2_user_id}
    )


# --- CD6: an undesignated condition is never self-manageable ---------------------------------------------------------


def test_cd6_an_undesignated_unknown_or_foreign_condition_is_refused_for_apply_and_remove(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    user, _ = controller(postgres_engine, g, cd.npc, "CD6")
    gm_applies(postgres_engine, g, cd, cd.blinded)  # the GM applied an undesignated condition
    before = footprint(postgres_engine, g, cd.npc)
    # nothing is designated at all; then only `prone` is, and the others stay refused
    for designated_first in (False, True):
        if designated_first:
            assert code(designate(client_factory, g, cd.prone)) == 200
            before = footprint(postgres_engine, g, cd.npc)
        for condition in (
            cd.prone if not designated_first else cd.blinded,
            cd.blinded,
            uuid.uuid4(),
            cd.foreign,
        ):
            for response in (
                do_apply(client_factory, user, g, cd, condition),
                do_remove(client_factory, user, g, cd, condition),
            ):
                assert (code(response), error_code(response)) == (
                    403,
                    "condition_not_self_manageable",
                ), (designated_first, condition, body(response))
                assert_refusal_body(response, 403, (0, 1))
            assert footprint(postgres_engine, g, cd.npc) == before
    assert applied(postgres_engine, g, cd.npc) == [
        cd.blinded
    ]  # the GM's undesignated condition is untouched


# --- CD7: campaign isolation -------------------------------------------------------------------------------------------


def test_cd7_a_designation_or_assignment_in_one_campaign_gives_nothing_in_another(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    user, membership = controller(postgres_engine, g, cd.npc, "CD7")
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
        other_membership = make_campaign_membership(connection, other, user)
        make_membership_role(connection, other_membership, g.player_role_id)
        # B needs an access manager to be active (the same two owners as A, who also designate for B)
        for owner in (g.o1_user_id, g.o2_user_id):
            owner_membership = make_campaign_membership(connection, other, owner)
            make_membership_role(connection, owner_membership, g.owner_role_id)
        connection.execute(
            text(
                "UPDATE campaign.campaigns SET lifecycle_status_id = "
                "(SELECT lifecycle_status_id FROM core.lifecycle_statuses WHERE code = 'active') "
                "WHERE campaign_id = :c"
            ),
            {"c": other},
        )
    # in B the same person is a member with no assignment: nothing is allowed, and A is untouched
    refused = do_apply(client_factory, user, g, cd, cd.prone, campaign=other)
    assert code(refused) in (403, 404)
    assert applied(postgres_engine, g, cd.npc, other) == []
    # given an assignment in B, B still has no designation of its own
    with postgres_engine.begin() as connection:
        make_control_assignment(
            connection,
            other_membership,
            cd.npc,
            "primary_controller",
            "ongoing",
            campaign_id=other,
        )
    no_designation = do_apply(client_factory, user, g, cd, cd.prone, campaign=other)
    assert (code(no_designation), error_code(no_designation)) == (
        403,
        "condition_not_self_manageable",
    )
    assert applied(postgres_engine, g, cd.npc, other) == []
    # A works, and its application is invisible in B
    assert code(do_apply(client_factory, user, g, cd, cd.prone)) == 200
    assert applied(postgres_engine, g, cd.npc) == [cd.prone]
    assert applied(postgres_engine, g, cd.npc, other) == []
    assert attributions_of(postgres_engine, g, cd.npc, other) == []
    # B's GM designates for B: it governs B only, and ending A's designation leaves B's standing
    assert code(designate(client_factory, g, cd.prone, campaign=other)) == 200
    assert code(end(client_factory, g, cd.prone)) == 200
    assert code(do_remove(client_factory, user, g, cd, cd.prone)) == 403  # A's designation ended
    assert applied(postgres_engine, g, cd.npc) == [cd.prone]
    assert code(do_apply(client_factory, user, g, cd, cd.prone, campaign=other)) == 200
    assert applied(postgres_engine, g, cd.npc, other) == [cd.prone]
    assert attributions_of(postgres_engine, g, cd.npc, other) != []
    del membership


# --- CD8: ending a designation ------------------------------------------------------------------------------------------


def test_cd8_ending_a_designation_leaves_the_applied_condition_the_controller_is_refused_and_the_gm_may_remove(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    user, _ = controller(postgres_engine, g, cd.npc, "CD8")
    assert code(do_apply(client_factory, user, g, cd, cd.prone)) == 200
    assert code(end(client_factory, g, cd.prone)) == 200
    assert applied(postgres_engine, g, cd.npc) == [cd.prone]  # the fiction is unchanged
    before = footprint(postgres_engine, g, cd.npc)
    refused = do_remove(client_factory, user, g, cd, cd.prone)
    assert (code(refused), error_code(refused)) == (403, "condition_not_self_manageable")
    assert footprint(postgres_engine, g, cd.npc) == before
    gm = post(
        client_factory,
        g.o1_user_id,
        f"/campaigns/{g.campaign_id}/characters/{cd.npc}/conditions/{cd.prone}/remove",
        {"world_time_id": str(cd.now)},
    )
    assert code(gm) == 200 and body(gm)["changed"] is True, body(gm)
    assert applied(postgres_engine, g, cd.npc) == []


def test_cd8_a_controller_removes_a_designated_condition_the_gm_applied(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    """C20-R12, the recorded default: designation governs removal whoever applied the condition."""
    assert code(designate(client_factory, g, cd.prone)) == 200
    gm_applies(postgres_engine, g, cd, cd.prone)
    user, _ = controller(postgres_engine, g, cd.npc, "CD8gm")
    gone = do_remove(client_factory, user, g, cd, cd.prone)
    assert code(gone) == 200 and body(gone)["changed"] is True, body(gone)
    assert applied(postgres_engine, g, cd.npc) == []
    assert_attributed_to(postgres_engine, g, cd.npc, [user], others={g.o1_user_id})


# --- CD10: the refusal matrix, replay and a stale designation -------------------------------------------------------------


def test_cd10_roles_legacy_rows_grants_canon_edit_and_denies_confer_nothing_for_conditions(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions, m: Members
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    gm_applies(postgres_engine, g, cd, cd.prone)
    before = footprint(postgres_engine, g, cd.npc)
    plain, _ = person(postgres_engine, g, "CD10plain")
    legacy, legacy_membership = person(postgres_engine, g, "CD10legacy")
    granted, granted_membership = person(postgres_engine, g, "CD10grant")
    revoked, revoked_membership = person(postgres_engine, g, "CD10revoked")
    with postgres_engine.begin() as connection:
        make_membership_character_relationship(
            connection,
            legacy_membership,
            cd.npc,
            relationship_type_id(connection, "primary_controller"),
        )
        make_resource_grant(
            connection,
            g.campaign_id,
            lookup_id(
                connection,
                "security",
                "capabilities",
                "capability_id",
                "character.edit_mechanical_state",
            ),
            grantee_campaign_membership_id=granted_membership,
            character_id=cd.npc,
            granted_by_membership_id=g.o1,
        )
        make_control_assignment(
            connection,
            revoked_membership,
            cd.npc,
            "primary_controller",
            "ongoing",
            campaign_id=g.campaign_id,
            revoked=True,
        )
    for who in (plain, legacy, granted, revoked, g.o1_user_id, m.gm_user_id):
        for response in (
            do_apply(client_factory, who, g, cd, cd.blinded),
            do_remove(client_factory, who, g, cd, cd.prone),
        ):
            assert code(response) in (403, 404), (who, body(response))
            assert body(response)["error"]["code"] != "condition_not_self_manageable"
            assert_refusal_body(response, code(response), (0, 1))
    assert footprint(postgres_engine, g, cd.npc) == before
    # a capability deny is 403 and a whole-character deny 404, for both intents
    user, membership = controller(postgres_engine, g, cd.npc, "CD10deny", "co_controller")
    with postgres_engine.begin() as connection:
        deny = make_resource_grant(
            connection,
            g.campaign_id,
            lookup_id(
                connection,
                "security",
                "capabilities",
                "capability_id",
                "character.edit_mechanical_state",
            ),
            grantee_campaign_membership_id=membership,
            character_id=cd.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    for response in (
        do_apply(client_factory, user, g, cd, cd.prone),
        do_remove(client_factory, user, g, cd, cd.prone),
    ):
        assert (code(response), error_code(response)) == (403, "controller_operation_denied")
    assert footprint(postgres_engine, g, cd.npc) == before
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.resource_grants SET revoked_at = now() WHERE resource_grant_id = :d"
            ),
            {"d": deny},
        )
        make_resource_grant(
            connection,
            g.campaign_id,
            lookup_id(connection, "security", "capabilities", "capability_id", "campaign.view"),
            grantee_campaign_membership_id=membership,
            entity_id=cd.npc,
            effect="deny",
            granted_by_membership_id=g.o1,
        )
    for response in (
        do_apply(client_factory, user, g, cd, cd.prone),
        do_remove(client_factory, user, g, cd, cd.prone),
    ):
        assert code(response) == 404
    assert footprint(postgres_engine, g, cd.npc) == before


def test_cd10_replay_is_the_stored_receipt_refused_after_revocation_and_not_a_new_write_after_the_designation_ends(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions
) -> None:
    assert code(designate(client_factory, g, cd.prone)) == 200
    user, membership = person(postgres_engine, g, "CD10replay")
    assignment = assign(postgres_engine, g, membership, cd.npc, "primary_controller")
    apply_key, remove_key = new_key(), new_key()
    first = do_apply(client_factory, user, g, cd, cd.prone, key=apply_key)
    assert code(first) == 200, body(first)
    before = footprint(postgres_engine, g, cd.npc)
    again = do_apply(client_factory, user, g, cd, cd.prone, key=apply_key)
    assert code(again) == 200 and body(again) == body(first)
    assert footprint(postgres_engine, g, cd.npc) == before
    removed = do_remove(client_factory, user, g, cd, cd.prone, key=remove_key)
    assert code(removed) == 200, body(removed)
    before = footprint(postgres_engine, g, cd.npc)
    # the GM ends the designation: a stored receipt replays (it names only an event id and a flag and writes nothing),
    # while a new request with a new key is refused
    assert code(end(client_factory, g, cd.prone)) == 200
    before = footprint(postgres_engine, g, cd.npc)
    replay = do_remove(client_factory, user, g, cd, cd.prone, key=remove_key)
    assert code(replay) == 200 and body(replay) == body(removed)
    assert footprint(postgres_engine, g, cd.npc) == before
    fresh = do_apply(client_factory, user, g, cd, cd.prone, key=new_key())
    assert (code(fresh), error_code(fresh)) == (403, "condition_not_self_manageable")
    assert footprint(postgres_engine, g, cd.npc) == before
    # revocation: the same stored receipt is now refused, with no event id in the body
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.membership_character_relationships SET revoked_at = now() "
                "WHERE membership_character_relationship_id = :a"
            ),
            {"a": assignment},
        )
    refused = do_apply(client_factory, user, g, cd, cd.prone, key=apply_key)
    assert code(refused) in (403, 404)
    assert "event_id" not in refused.text
    refused_remove = do_remove(client_factory, user, g, cd, cd.prone, key=remove_key)
    assert code(refused_remove) in (403, 404) and "event_id" not in refused_remove.text
    assert footprint(postgres_engine, g, cd.npc) == before


# --- CD11: the read -------------------------------------------------------------------------------------------------------


def test_cd11_the_read_names_the_condition_id_and_offers_both_codes_only_to_a_controller(
    client_factory: Factory, postgres_engine: Engine, g: Gate, cd: Conditions, m: Members
) -> None:
    user, _ = controller(postgres_engine, g, cd.npc, "CD11")
    plain, _ = person(postgres_engine, g, "CD11plain")
    gm_applies(postgres_engine, g, cd, cd.blinded)

    def read(who: uuid.UUID) -> Any:
        with client_factory(who) as client:
            return client.get(f"/campaigns/{g.campaign_id}/characters/{cd.npc}")

    mine = read(user)
    assert code(mine) == 200, body(mine)
    operations = body(mine)["controller_operations"]
    assert {"apply_character_condition", "remove_character_condition"} <= set(operations)
    assert operations == sorted(operations)  # offered whether or not any condition is designated
    assert [c["condition_id"] for c in body(mine)["conditions"]] == [str(cd.blinded)]
    for who in (g.o1_user_id, m.gm_user_id, plain):
        response = read(who)
        if code(response) == 200 and "controller_operations" in body(response):
            assert body(response)["controller_operations"] == [], who
