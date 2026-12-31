# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C22 release contract (V-REL-02, register group-race, R03 / DEF-017): an access group's deactivation against a late writer.

Accepted expectation: in both orders, **a writer that arrives behind a deactivation is refused because the group is not active
(409), not because it is missing (404); it leaves no partial grant or link, no audit row and no idempotency receipt**. A writer
that wins the group commits with its audit and receipt, and the deactivation then closes what it created.

The serialization and the cascade itself are already held by `test_r01_s5e5_group_interactions.py` and
`test_r01_s5e4_access_races.py`; this module asserts the refusal class, audit and receipt for the two orders, over real HTTP and
real connections. The harness parks one request at its final authority statement and observes the other waiting on it.

The last test holds the same expectation for the direct commands (finding F-C22-016, DEF-017): a command that waits behind an
uncommitted deactivation answers from the group's committed status.
"""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import Connection, Engine

from dnd_ai.commands.access_grants import create_resource_grant
from dnd_ai.commands.access_groups import (
    AccessGroupNotActiveError,
    add_access_group_members,
    deactivate_access_group,
    reactivate_access_group,
    update_access_group,
)
from tests.database.test_access_group_concurrency import (
    _AccessGroupFixture,
    _cleanup_access_group_fixture,
)
from tests.database.test_r01_s2_profile_routes import pooled, pooled_factory  # noqa: F401
from tests.database.test_r01_s3_authoring_routes import (  # noqa: F401 - fixture by name
    World,
    code,
    error_of,
    w,
)
from tests.database.test_r01_s5e2_lock_order import (  # noqa: F401 - fixture by name
    Pool,
    pool,
    post,
    rows,
)
from tests.database.test_r01_s5e2_membership_routes import (  # noqa: F401 - fixture by name
    Scene,
    m,
    s,
)
from tests.database.test_r01_s5e5_group_interactions import (
    ARRIVALS,
    assert_clean,
    group_status,
    open_rows_of_group,
    run,
)
from tests.database.test_r01_s5e5_group_routes import (  # noqa: F401 - fixtures by name
    GEnv,
    _tidy,
    e,
)
from tests.factories import make_character
from tests.http_race_support import new_key, run_in_thread, wait_until_pid_blocks

pytestmark = pytest.mark.database

WRITERS = ("grant", "add", "update")

#: writer -> (status when it wins the group, the audit `command_name` it records)
WRITER_CONTRACT = {
    "grant": (201, "create_resource_grant"),
    "add": (201, "add_access_group_member"),
    "update": (200, "update_access_group"),
}


def _writer(kind: str, s: Scene, e: GEnv, pool: Pool, key: str) -> Callable[[], Any]:
    base = s.w.base
    headers = {"Idempotency-Key": key}
    if kind == "grant":
        with s.w.engine.begin() as c:
            character = make_character(c, s.w.world_id, name=f"late {uuid.uuid4().hex[:6]}")
        body: dict[str, Any] = {
            "capability_code": "character.view_summary",
            "grantee_access_group_id": str(e.group),
            "character_id": str(character),
        }
        return lambda: post(pool, s.w.owner, f"{base}/resource-grants", body, **headers)
    if kind == "add":
        members = {"campaign_membership_ids": e.ids(1)}
        return lambda: post(
            pool, s.m.manager_user, f"{base}/access-groups/{e.group}/members", members, **headers
        )
    renamed = {"name": e.new_name, "description": "late"}
    return lambda: post(
        pool, s.m.manager_user, f"{base}/access-groups/{e.group}/update", renamed, **headers
    )


def _deactivate(s: Scene, e: GEnv, pool: Pool, key: str) -> Callable[[], Any]:
    path = f"{s.w.base}/access-groups/{e.group}/deactivate"
    return lambda: post(pool, s.m.manager_user, path, {}, **{"Idempotency-Key": key})


def _audit_count(s: Scene, command: str) -> int:
    return int(
        rows(
            s.w.engine,
            "SELECT count(*) AS n FROM audit.change_log WHERE world_id = :w AND command_name = :c",
            w=s.w.world_id,
            c=command,
        )[0]["n"]
    )


def _receipts(s: Scene, key: str) -> int:
    return int(
        rows(
            s.w.engine,
            "SELECT count(*) AS n FROM security.idempotent_requests "
            "WHERE campaign_id = :c AND idempotency_key = :k",
            c=s.w.campaign_id,
            k=key,
        )[0]["n"]
    )


def _group_name(s: Scene, group: uuid.UUID) -> str:
    return str(
        rows(
            s.w.engine,
            "SELECT name FROM security.access_groups WHERE access_group_id = :g",
            g=group,
        )[0]["name"]
    )


def _grants_to_group(s: Scene, group: uuid.UUID) -> int:
    return int(
        rows(
            s.w.engine,
            "SELECT count(*) AS n FROM security.resource_grants WHERE grantee_access_group_id = :g",
            g=group,
        )[0]["n"]
    )


def _links_of_group(s: Scene, group: uuid.UUID) -> int:
    return int(
        rows(
            s.w.engine,
            "SELECT count(*) AS n FROM security.access_group_memberships WHERE access_group_id = :g",
            g=group,
        )[0]["n"]
    )


@pytest.mark.parametrize("arrival", ARRIVALS)
@pytest.mark.parametrize("writer", WRITERS)
def test_a_late_writer_is_refused_as_not_active_and_an_early_one_is_closed_by_the_deactivation(
    writer: str, arrival: str, s: Scene, e: GEnv, pool: Pool
) -> None:
    deactivate_key, writer_key = new_key(), new_key()
    won_status, command = WRITER_CONTRACT[writer]
    grants_before, links_before = _grants_to_group(s, e.group), _links_of_group(s, e.group)
    name_before = _group_name(s, e.group)
    audit_before = _audit_count(s, command)
    deactivate_audit_before = _audit_count(s, "deactivate_access_group")

    outcome, deactivated, written = run(
        s,
        pool,
        arrival,
        _deactivate(s, e, pool, deactivate_key),
        _writer(writer, s, e, pool, writer_key),
    )

    assert_clean(outcome)
    assert outcome.blocked, f"the second request never waited on the first: {outcome.summary()}"
    assert code(deactivated) == 200, outcome.summary()
    assert group_status(s, e.group) == "archived"
    assert open_rows_of_group(s, e.group) == {"links": 0, "grants": 0, "revelations": 0}
    assert _audit_count(s, "deactivate_access_group") == deactivate_audit_before + 1
    assert _receipts(s, deactivate_key) == 1

    if arrival == "group_parked":  # the deactivation holds the group first: the writer is late
        assert code(written) == 409, f"{writer}: {code(written)} {written.text}"
        assert error_of(written) == "conflict"
        assert _grants_to_group(s, e.group) == grants_before
        assert _links_of_group(s, e.group) == links_before
        assert _group_name(s, e.group) == name_before
        assert _audit_count(s, command) == audit_before
        assert _receipts(s, writer_key) == 0
    else:  # the writer holds the group first: it commits, then the deactivation closes it
        assert code(written) == won_status, f"{writer}: {code(written)} {written.text}"
        assert _grants_to_group(s, e.group) == grants_before + (1 if writer == "grant" else 0)
        assert _links_of_group(s, e.group) == links_before + (1 if writer == "add" else 0)
        assert _audit_count(s, command) == audit_before + 1
        assert _receipts(s, writer_key) == 1


@pytest.mark.parametrize("writer", WRITERS)
def test_a_writer_of_an_already_deactivated_group_is_refused_the_same_way_and_keeps_its_key(
    writer: str, s: Scene, e: GEnv, pool: Pool
) -> None:
    """The uncontended control: the refusal is the same 409 without a wait, and the unconsumed key refuses again."""
    assert code(_deactivate(s, e, pool, new_key())()) == 200
    key = new_key()
    request = _writer(writer, s, e, pool, key)
    first, second = request(), request()
    assert (code(first), code(second)) == (409, 409), f"{first.text} {second.text}"
    assert error_of(first) == error_of(second) == "conflict"
    assert _receipts(s, key) == 0


DIRECT_COMMANDS = ("add", "update", "grant", "deactivate", "reactivate")


def _direct(name: str, fx: _AccessGroupFixture, connection: Connection) -> Any:
    group, campaign = fx.group_id, fx.campaign_id
    if name == "add":
        return add_access_group_members(
            connection,
            campaign_id=campaign,
            access_group_id=group,
            campaign_membership_ids=[fx.target_membership_id],
            added_by_membership_id=fx.manager_membership_id,
        )
    if name == "update":
        return update_access_group(
            connection,
            access_group_id=group,
            campaign_id=campaign,
            name="Renamed",
            description=None,
        )
    if name == "grant":
        return create_resource_grant(
            connection,
            campaign_id=campaign,
            capability_code="character.view_summary",
            granted_by_membership_id=fx.manager_membership_id,
            grantee_access_group_id=group,
            grantee_campaign_membership_id=None,
            effect="allow",
            expected_world_id=fx.world_id,
            character_id=fx.character_id,
        )
    if name == "deactivate":
        return deactivate_access_group(connection, access_group_id=group, campaign_id=campaign)
    return reactivate_access_group(connection, access_group_id=group, campaign_id=campaign)


@pytest.mark.parametrize("name", DIRECT_COMMANDS)
def test_a_direct_command_behind_a_deactivation_sees_the_group_as_archived_not_missing(
    name: str, postgres_engine: Engine
) -> None:
    with postgres_engine.begin() as connection:
        fx = _AccessGroupFixture(connection, f"release-{name}")

    def late() -> Any:
        try:
            with postgres_engine.begin() as connection:
                return _direct(name, fx, connection)
        except Exception as error:  # noqa: BLE001 - the refusal class is what is asserted
            return error

    try:
        with postgres_engine.connect() as holder:
            transaction = holder.begin()
            deactivate_access_group(holder, access_group_id=fx.group_id, campaign_id=fx.campaign_id)
            pid = holder.connection.driver_connection.info.backend_pid  # type: ignore[union-attr]
            thread = run_in_thread(f"release-{name}", late)
            wait_until_pid_blocks(postgres_engine, pid)
            transaction.commit()
        outcome = thread.wait("the waiting command finishes")
        if name == "deactivate":
            assert outcome.deactivated is False, repr(outcome)
        elif name == "reactivate":
            assert outcome.reactivated is True, repr(outcome)
        else:
            assert isinstance(outcome, AccessGroupNotActiveError), repr(outcome)
    finally:
        _cleanup_access_group_fixture(postgres_engine, fx.timeline_id, fx.world_id)
