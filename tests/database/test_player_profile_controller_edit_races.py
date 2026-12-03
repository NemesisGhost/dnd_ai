# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""Four representative races of the controller profile edit, over real HTTP (P15-C12-S01-T02, plan section 5, R1 to R4).

Every request runs through `TestClient` and the real routes on its own thread and connection.
`tests/http_race_support.py::StatementGate` stops the *first* request at a named statement, before it executes, so it
holds every lock it took earlier and none it would take next; the test then observes through `pg_blocking_pids` that the
second request is genuinely waiting on that session (`run_gated`, never a sleep) and only then releases it. Each case
asserts the status codes, the committed rows (head, versions), the audit rows and the receipts, and that the
database's deadlock counter did not move.

- R1: the editor's own assignment is revoked against an edit, in both orders.
- R2: two controllers edit with the same token.
- R3: a keyed GM copy against an edit.
- R4: a role revocation against a keyed edit.
"""

import re
import threading
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, text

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
    assign,
    audit_rows,
    edit,
    person,
    versions,
)
from tests.database.test_player_profile_copy import (  # noqa: F401 - fixture
    copy_audit,
    copy_pp,
    draft,
    profile_state,
    source,
    view,
)
from tests.database.test_player_profile_copy_races import (
    completed_receipts_for,
    receipts_for,
    revoke_role,
    role_revoked,
    run_gated,
)
from tests.http_race_support import deadlock_count, new_key

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]

# Statements the gates stop at (whitespace-normalised, bind markers are `%(name)s`).
EDIT_HEAD_LOCK = r"FROM campaign\.character_player_profiles WHERE campaign_id = .* FOR UPDATE"
VERSION_INSERT = r"INSERT INTO campaign\.character_player_profile_versions"
DRAFT_INSERT = r"INSERT INTO campaign\.character_public_profiles"
AUDIT_INSERT = r"^INSERT INTO audit\.change_log"
ROLE_REVOKE = r"UPDATE security\.membership_roles SET revoked_at"


@contextmanager
def watching(engine: Engine, pattern: str) -> Iterator[list[str]]:
    """The statements any connection of `engine` executes that match `pattern` (whitespace-normalised)."""
    seen: list[str] = []
    lock = threading.Lock()
    expression = re.compile(pattern)

    def hook(_conn: Any, _cursor: Any, statement: Any, *_: Any) -> None:
        text_ = " ".join(str(statement).split())
        if expression.search(text_):
            with lock:
                seen.append(text_[:120])

    event.listen(engine, "before_cursor_execute", hook)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", hook)


def revoke_assignment(factory: Factory, g: Gate, assignment: uuid.UUID) -> Callable[[], Any]:
    def run() -> Any:
        with factory(g.o1_user_id) as client:
            return client.post(
                f"/campaigns/{g.campaign_id}/control-assignments/{assignment}/revoke",
                json={"reason": "the table changed"},
            )

    return run


def assignment_revoked(engine: Engine, assignment: uuid.UUID) -> bool:
    with engine.connect() as connection:
        return bool(
            connection.execute(
                text(
                    "SELECT revoked_at IS NOT NULL FROM security.membership_character_relationships "
                    "WHERE membership_character_relationship_id = :a"
                ),
                {"a": assignment},
            ).scalar_one()
        )


def editor(
    factory: Factory,
    user: uuid.UUID,
    g: Gate,
    character: uuid.UUID,
    token: int,
    *,
    key: str | None = None,
    **fields: Any,
) -> Callable[[], Any]:
    return lambda: edit(factory, user, g, character, token, key=key, **fields)


# --- R1: revocation of the editor's assignment against an edit -----------------------------------------------------


def test_r1_edit_first_the_revocation_waits_and_both_commit(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID, source: dict[str, str]
) -> None:  # fmt: skip
    user, membership = person(postgres_engine, g, "R1a")
    assignment = assign(postgres_engine, g, membership, npc, "primary_controller")
    edited, revoked, baseline = run_gated(
        postgres_engine,
        EDIT_HEAD_LOCK,  # the edit holds its assignment rows and the campaign, and has not yet taken the head
        editor(client_factory, user, g, npc, 1, personality="PP-R1A-EDIT"),
        revoke_assignment(client_factory, g, assignment),
    )
    assert code(edited) == 200, body(edited)
    assert code(revoked) == 200, body(revoked)
    assert assignment_revoked(postgres_engine, assignment)
    assert [(v["profile_row_version"], v["editor"]) for v in versions(postgres_engine, g, npc)] == [
        (1, g.o1),
        (2, membership),
    ]
    assert [r["action"] for r in audit_rows(postgres_engine, g)] == ["updated"]
    assert deadlock_count(postgres_engine) == baseline
    # and the next edit by the same person is refused
    after = edit(client_factory, user, g, npc, 2, personality="after the revocation")
    assert code(after) == 404
    assert profile_state(postgres_engine, g, npc) == (2, 2)


def test_r1_revocation_first_the_edit_waits_then_is_refused_and_writes_nothing(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID, source: dict[str, str]
) -> None:  # fmt: skip
    user, membership = person(postgres_engine, g, "R1b")
    assignment = assign(postgres_engine, g, membership, npc, "primary_controller")
    with watching(
        postgres_engine,
        r"^(INSERT INTO|UPDATE) campaign\.character_player_profile(s|_versions)",
    ) as profile_writes:
        revoked, edited, baseline = run_gated(
            postgres_engine,
            AUDIT_INSERT,  # the revocation holds the assignment row, its entity and the campaign, and has not audited
            revoke_assignment(client_factory, g, assignment),
            editor(client_factory, user, g, npc, 1, personality="PP-R1B-EDIT"),
        )
    # The request is unkeyed so that its first wait is the command's own lock prefix (a keyed request waits earlier,
    # on the plan's campaign evidence, and would be judged afresh after it whatever the command did).
    # The edit re-read its authority under the locks it waited for and was refused BEFORE it wrote: no profile
    # statement ran at all (a refusal at the final check alone would also roll the writes back, but would have run them).
    assert profile_writes == []
    assert code(revoked) == 200, body(revoked)
    assert code(edited) == 404, body(edited)
    assert "PP-R1B-EDIT" not in edited.text
    assert assignment_revoked(postgres_engine, assignment)
    assert profile_state(postgres_engine, g, npc) == (1, 1)  # the profile did not change
    assert audit_rows(postgres_engine, g) == []
    assert deadlock_count(postgres_engine) == baseline


# --- R2: two controllers with the same token -----------------------------------------------------------------------


def test_r2_two_controllers_with_the_same_token_the_second_waits_on_the_head_and_is_stale(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID, source: dict[str, str]
) -> None:  # fmt: skip
    first_user, first = person(postgres_engine, g, "R2a")
    second_user, second = person(postgres_engine, g, "R2b")
    assign(postgres_engine, g, first, npc, "primary_controller")
    assign(postgres_engine, g, second, npc, "co_controller")
    a, b, baseline = run_gated(
        postgres_engine,
        VERSION_INSERT,  # the first holds the head `FOR UPDATE` (and has bumped it), and has not written its version
        editor(client_factory, first_user, g, npc, 1, personality="PP-R2-FIRST"),
        editor(client_factory, second_user, g, npc, 1, personality="PP-R2-SECOND"),
    )
    assert code(a) == 200, body(a)
    assert (code(b), error_code(b)) == (409, "stale_write")
    stored = versions(postgres_engine, g, npc)
    assert [(v["profile_row_version"], v["editor"]) for v in stored] == [(1, g.o1), (2, first)]
    assert stored[-1]["personality"] == "PP-R2-FIRST"
    assert [r["action"] for r in audit_rows(postgres_engine, g)] == [
        "updated"
    ]  # the loser audited nothing
    assert "PP-R2-SECOND" not in str([dict(v) for v in stored])
    assert deadlock_count(postgres_engine) == baseline


# --- R3: a keyed GM copy against an edit ----------------------------------------------------------------------------


def test_r3_copy_first_the_edit_waits_the_copy_cites_the_old_version_and_the_read_flags_it(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID, source: dict[str, str]
) -> None:  # fmt: skip
    user, membership = person(postgres_engine, g, "R3")
    assign(postgres_engine, g, membership, npc, "co_controller")
    key = new_key()
    copied, edited, baseline = run_gated(
        postgres_engine,
        DRAFT_INSERT,  # the copy holds the profile head `FOR SHARE` and has not written the draft
        lambda: copy_pp(client_factory, g.o1_user_id, g, npc, key=key),
        editor(client_factory, user, g, npc, 1, personality="PP-R3-NEWER"),
    )
    assert code(copied) == 201, body(copied)
    assert code(edited) == 200, body(edited)
    row = draft(postgres_engine, g, npc)
    assert row is not None and row["public_background"] == source["personality"]
    assert (row["b_version"], row["b_field"], row["b_mark"]) == (
        1,
        "personality",
        1,
    )  # the OLD version
    assert completed_receipts_for(postgres_engine, key) == 1
    assert len(copy_audit(postgres_engine, g)) == 1
    assert profile_state(postgres_engine, g, npc) == (2, 2)
    flagged = view(client_factory, g.o1_user_id, g, npc)["draft"]
    assert flagged["public_background_player_profile_source_changed"] is True
    assert "PP-R3-NEWER" not in str(flagged)
    assert deadlock_count(postgres_engine) == baseline


# --- R4: a role revocation against a keyed edit -----------------------------------------------------------------------


def test_r4_role_revocation_first_the_keyed_edit_is_refused_stores_no_receipt_and_no_deadlock(
    client_factory: Factory, postgres_engine: Engine, g: Gate, npc: uuid.UUID, source: dict[str, str]
) -> None:  # fmt: skip
    user, membership = person(postgres_engine, g, "R4")
    assign(postgres_engine, g, membership, npc, "primary_controller")
    with postgres_engine.connect() as connection:
        role = connection.execute(
            text(
                "SELECT membership_role_id FROM security.membership_roles "
                "WHERE campaign_membership_id = :m AND revoked_at IS NULL"
            ),
            {"m": membership},
        ).scalar_one()
    key = new_key()
    revoked, edited, baseline = run_gated(
        postgres_engine,
        ROLE_REVOKE,  # the revocation holds the editor's role row and has not yet taken the campaign
        revoke_role(client_factory, g, role),
        editor(client_factory, user, g, npc, 1, key=key, personality="PP-R4-EDIT"),
    )
    assert code(revoked) == 200, body(revoked)
    assert code(edited) == 404, body(edited)
    assert role_revoked(postgres_engine, role)
    assert profile_state(postgres_engine, g, npc) == (1, 1)
    assert audit_rows(postgres_engine, g) == []
    assert receipts_for(postgres_engine, key) == 0
    assert deadlock_count(postgres_engine) == baseline
