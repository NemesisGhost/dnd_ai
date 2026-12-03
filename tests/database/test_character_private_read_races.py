# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C13-S02-T03 correction F-3: a player character's private read is authorized by the statement that discloses it.

Controlled concurrency on committed fixtures (the R01 S3 world `w` and its one-connection guarded pool), with the
existing statement gate. The reader, a campaign GM without a world role, is paused immediately before the statement
that reads the protected content (the gate matches that content's `SELECT`, whether it runs alone or inside the gated
statement); a change is committed from another connection; then the reader is released.

- A revocation committed before that statement refuses the read (404), and so does the first publication for a reader
  whose access was the origin campaign's.
- With unchanged authority the same pause returns the content (control).
- A revocation committed **after** the disclosing statement, while the request is paused at a later statement, does not
  retract the read already authorized (statement-snapshot ordering).
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Engine, text

from tests.database.test_r01_s2_profile_routes import (  # noqa: F401 - fixtures used by name
    idle_in_transaction,
    pooled,
    pooled_factory,
)
from tests.database.test_r01_s3_authoring_routes import (  # noqa: F401 - fixture used by name
    Factory,
    World,
    code,
    w,
)
from tests.factories import (
    make_campaign_membership,
    make_character,
    make_membership_role,
    make_user,
)
from tests.http_race_support import StatementGate, run_in_thread

pytestmark = pytest.mark.database

#: The authoring view's protected content (`queries.npc_authoring._AUTHORING_HEAD_SQL`).
_AUTHORING_CONTENT = r"SELECT e\.canonical_name, e\.summary, e\.row_version"
#: A statement the lifecycle panel runs after its disclosing statement (the eligibility flags' facts).
_AFTER_PANEL = (
    r"LEFT JOIN character\.character_authoring_origins o ON o\.character_id = e\.entity_id"
)


@dataclass
class Scene:
    delegate: uuid.UUID
    pc: uuid.UUID


def _player_character(w: World, name: str, *, canon: str = "canon") -> uuid.UUID:
    with w.engine.begin() as connection:
        character = make_character(
            connection, w.world_id, name=name, entity_type_code="player_character"
        )
        connection.execute(
            text("INSERT INTO character.player_characters (player_character_id) VALUES (:c)"),
            {"c": character},
        )
        connection.execute(
            text("""
                UPDATE core.entities SET canon_status_id =
                    (SELECT canon_status_id FROM core.canon_statuses WHERE code = :s)
                WHERE entity_id = :c
            """),
            {"c": character, "s": canon},
        )
    return character


@pytest.fixture
def s(w: World) -> Iterator[Scene]:
    with w.engine.begin() as connection:
        delegate = make_user(connection, "Delegate GM")
        membership = make_campaign_membership(connection, w.campaign_id, delegate)
        gm_role = connection.execute(
            text("SELECT role_id FROM security.roles WHERE code = 'gm' AND campaign_id IS NULL")
        ).scalar_one()
        make_membership_role(connection, membership, gm_role)
    pc = _player_character(w, "Private Hero")
    try:
        yield Scene(delegate=delegate, pc=pc)
    finally:
        with w.engine.begin() as connection:
            connection.execute(
                text("""
                    DELETE FROM character.character_authoring_delegations
                    WHERE campaign_id = :campaign
                """),
                {"campaign": w.campaign_id},
            )


def _delegate(w: World, character: uuid.UUID) -> uuid.UUID:
    with w.engine.begin() as connection:
        return uuid.UUID(
            str(
                connection.execute(
                    text("""
                        INSERT INTO character.character_authoring_delegations
                            (character_id, campaign_id, authoring_operation_id, granted_by_user_id, reason)
                        VALUES (:c, :a, (SELECT authoring_operation_id FROM character.authoring_operations
                                         WHERE code = 'identity_edit'), :u, 'race')
                        RETURNING character_authoring_delegation_id
                    """),
                    {"c": character, "a": w.campaign_id, "u": w.gm_user},
                ).scalar_one()
            )
        )


def _revoke(w: World, delegation: uuid.UUID) -> None:
    with w.engine.begin() as connection:
        connection.execute(
            text("""
                UPDATE character.character_authoring_delegations
                SET revoked_by_user_id = :u, revoked_at = now()
                WHERE character_authoring_delegation_id = :d
            """),
            {"u": w.gm_user, "d": delegation},
        )


def _paused(pooled: Engine, pattern: str, request: Any, between: Any) -> Any:
    """Run `request` paused before the first statement matching `pattern`; commit `between`; release."""
    with StatementGate(pooled, pattern) as gate:
        worker = run_in_thread("private-read", request)
        gate.wait_reached()
        between()
        gate.release()
        return worker.wait("the paused read finishes")


def _view(w: World, factory: Factory, user: uuid.UUID, character: uuid.UUID) -> Any:
    with factory(user) as client:
        return client.get(f"{w.base}/authoring/player-characters/{character}")


def test_f3_a_revocation_committed_before_the_disclosing_statement_refuses_the_read(
    w: World, s: Scene, pooled: Engine, pooled_factory: Factory
) -> None:
    delegation = _delegate(w, s.pc)
    response = _paused(
        pooled,
        _AUTHORING_CONTENT,
        lambda: _view(w, pooled_factory, s.delegate, s.pc),
        lambda: _revoke(w, delegation),
    )
    assert code(response) == 404, response.text
    assert "Private Hero" not in response.text
    assert idle_in_transaction(w.engine) == 0


def test_f3_first_publication_committed_before_the_disclosing_statement_ends_origin_access(
    w: World, s: Scene, pooled: Engine, pooled_factory: Factory
) -> None:
    draft = _player_character(w, "Origin Draft", canon="draft")
    with w.engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO character.character_authoring_origins
                    (character_id, origin_campaign_id, created_by_user_id)
                VALUES (:c, :a, :u)
            """),
            {"c": draft, "a": w.campaign_id, "u": s.delegate},
        )

    def publish() -> None:
        with w.engine.begin() as connection:
            connection.execute(
                text("""
                    UPDATE core.entities SET canon_status_id =
                        (SELECT canon_status_id FROM core.canon_statuses WHERE code = 'canon')
                    WHERE entity_id = :c
                """),
                {"c": draft},
            )

    assert code(_view(w, pooled_factory, s.delegate, draft)) == 200  # origin access before
    response = _paused(
        pooled, _AUTHORING_CONTENT, lambda: _view(w, pooled_factory, s.delegate, draft), publish
    )
    assert code(response) == 404, response.text
    assert "Origin Draft" not in response.text


@pytest.mark.parametrize("kind", ("delegation", "origin"))
def test_f3_with_unchanged_authority_the_paused_read_discloses(
    kind: str, w: World, s: Scene, pooled: Engine, pooled_factory: Factory
) -> None:
    character = s.pc
    if kind == "delegation":
        _delegate(w, character)
    else:
        character = _player_character(w, "Origin Draft", canon="draft")
        with w.engine.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO character.character_authoring_origins
                        (character_id, origin_campaign_id, created_by_user_id)
                    VALUES (:c, :a, :u)
                """),
                {"c": character, "a": w.campaign_id, "u": s.delegate},
            )

    def unrelated() -> None:
        with w.engine.begin() as connection:
            connection.execute(text("SELECT 1"))

    response = _paused(
        pooled,
        _AUTHORING_CONTENT,
        lambda: _view(w, pooled_factory, s.delegate, character),
        unrelated,
    )
    assert code(response) == 200, response.text
    assert response.json()["player_character_id"] == str(character)


def test_f3_a_revocation_after_the_disclosing_statement_does_not_retract_the_read(
    w: World, s: Scene, pooled: Engine, pooled_factory: Factory
) -> None:
    delegation = _delegate(w, s.pc)

    def panel() -> Any:
        with pooled_factory(s.delegate) as client:
            return client.get(f"{w.base}/entities/{s.pc}/lifecycle")

    response = _paused(pooled, _AFTER_PANEL, panel, lambda: _revoke(w, delegation))
    assert code(response) == 200, response.text
    body = response.json()
    assert body["entity_id"] == str(s.pc) and body["canonical_name"] == "Private Hero"
    # the eligibility preview, read after the revocation, no longer offers the private side
    assert body["authoring"]["can_read_private"] is False
