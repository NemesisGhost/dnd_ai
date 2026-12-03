# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C14-S02-T02 correction F-1 (plan §10.8): a draft player character deleted between the portrayal write's
unlocked kind lookup and its character lock gets the unknown-id answer.

The documented refusal (ACCESS_CONTROL §3ad): a caller without the world capability gets 403
`world_authority_required` for an unknown id and for a player character it may not write. The write reads the
character's kind unlocked (an entity's type never changes), takes the authoring scope with campaign `canon.edit` only
for a player character, then locks the row. If another transaction deletes the draft in between, the lock finds no row;
that request must still answer the 403 an unknown id gets, never the 404 a world steward gets, or the status would
disclose that the id was a character that existed a moment ago.

Ordering, with the existing race mechanisms (`StatementGate` on the guarded pool, the committed R01 S3 world `w`):
the write by a campaign GM without a world role reaches its character lock (`SELECT … FOR UPDATE OF e`) and is held
there, so its kind lookup has already run; the steward deletes the draft through the real delete-draft route on the
other pool and that commits; the gate is released; the write runs its lock on the deleted row. Controls: the same
caller on an unknown id, and on an unchanged draft it may not write. Every answer carries the same status, code and
message, none carries the portrayal text or the character's name or id, and the refused request leaves no profile
version, audit row or idempotency receipt.
"""

import uuid
from typing import Any

import pytest
from sqlalchemy import Engine, text

from tests.database.test_r01_s2_profile_routes import (  # noqa: F401 - fixtures used by name
    idle_in_transaction,
    pooled,
    pooled_factory,
    wait_lapsed,
)
from tests.database.test_r01_s3_authoring_routes import (  # noqa: F401 - fixture used by name
    Factory,
    World,
    code,
    w,
)
from tests.database.test_r01_s5e2_membership_routes import (  # noqa: F401 - fixtures used by name
    pooled2,
    pooled2_factory,
    waiting_statement,
)
from tests.factories import make_campaign_membership, make_membership_role, make_user
from tests.http_race_support import StatementGate, run_in_thread

pytestmark = pytest.mark.database

#: The write's character lock (`dnd_ai.commands._content.lock_entities`, `FOR UPDATE`), whitespace-normalized.
_CHARACTER_LOCK = (
    r"FROM core\.entities e WHERE e\.entity_id = \S+ AND e\.world_id = \S+ FOR UPDATE OF e"
)
_SECRET = "Fears the deep water"


def _plain_gm(w: World) -> uuid.UUID:
    """A campaign GM of `w`'s campaign without any world role (no delegation, no origin)."""
    with w.engine.begin() as connection:
        user = make_user(connection, "Plain Portrayal GM")
        membership = make_campaign_membership(connection, w.campaign_id, user)
        gm_role = connection.execute(
            text("SELECT role_id FROM security.roles WHERE code = 'gm' AND campaign_id IS NULL")
        ).scalar_one()
        make_membership_role(connection, membership, gm_role)
    return user


def _draft(w: World, factory: Factory, name: str) -> dict[str, Any]:
    """A draft player character created by the steward (no origin), with a portrayal version holding the secret."""
    with factory(w.gm_user) as client:
        species = client.get(f"{w.base}/authoring/player-characters/options").json()["species"][0][
            "species_id"
        ]
        created = client.post(
            f"{w.base}/authoring/player-characters",
            json={"name": name, "species_id": species, "size_category": "medium"},
        )
        assert code(created) == 201, created.text
        character = created.json()["player_character_id"]
        saved = client.post(
            f"{w.base}/authoring/characters/{character}/portrayal",
            json={"expected_version": 0, "emotional_baseline": _SECRET},
        )
        assert code(saved) == 200, saved.text
    return {"id": character, "name": name}


def _delete(w: World, factory: Factory, character: str) -> Any:
    with w.engine.connect() as connection:
        version = connection.execute(
            text("SELECT row_version FROM core.entities WHERE entity_id = :c"), {"c": character}
        ).scalar_one()
    with factory(w.gm_user) as client:
        return client.post(
            f"{w.base}/entities/{character}/lifecycle/delete-draft",
            json={"expected_row_version": version, "reason": "Removed during the race"},
        )


def _write(factory: Factory, user: uuid.UUID, w: World, character: str, key: str) -> Any:
    with factory(user) as client:
        return client.post(
            f"{w.base}/authoring/characters/{character}/portrayal",
            json={"expected_version": 1, "voice": "Intruder"},
            headers={"Idempotency-Key": key},
        )


def _answer(response: Any) -> tuple[int, str, str]:
    error = response.json()["error"]
    return response.status_code, error["code"], error["message"]


def _effects(w: World, user: uuid.UUID, character: str, key: str) -> tuple[int, int, int]:
    """(profile versions of the character, portrayal audit rows by the caller, the caller's receipts for the key)."""
    with w.engine.connect() as connection:
        versions = connection.execute(
            text("SELECT count(*) FROM character.npc_portrayal_profiles WHERE character_id = :c"),
            {"c": character},
        ).scalar_one()
        audit = connection.execute(
            text(
                "SELECT count(*) FROM audit.change_log WHERE actor_user_id = :u "
                "AND command_name = 'save_character_portrayal_profile'"
            ),
            {"u": user},
        ).scalar_one()
        receipts = connection.execute(
            text(
                "SELECT count(*) FROM security.idempotent_requests "
                "WHERE actor_user_id = :u AND idempotency_key = :k"
            ),
            {"u": user, "k": key},
        ).scalar_one()
    return int(versions), int(audit), int(receipts)


def _undisclosed(response: Any, target: dict[str, Any]) -> None:
    body = response.text
    assert _SECRET not in body and target["name"] not in body and target["id"] not in body, body


def test_f1_a_draft_deleted_between_kind_lookup_and_lock_gets_the_unknown_id_403(
    w: World, pooled_factory: Factory, pooled2: Engine, pooled2_factory: Factory
) -> None:
    caller = _plain_gm(w)
    raced = _draft(w, pooled_factory, "Raced Draft")
    unchanged = _draft(w, pooled_factory, "Unchanged Draft")
    unknown = str(uuid.uuid4())

    # Controls: an unknown id, and an unchanged draft the caller may not write.
    unknown_answer = _write(pooled2_factory, caller, w, unknown, "f1-unknown")
    unchanged_answer = _write(pooled2_factory, caller, w, unchanged["id"], "f1-unchanged")
    assert _answer(unknown_answer) == _answer(unchanged_answer)
    assert _answer(unknown_answer)[:2] == (403, "world_authority_required")
    _undisclosed(unchanged_answer, unchanged)
    assert _effects(w, caller, unchanged["id"], "f1-unchanged") == (1, 0, 0)

    # The race: the write is held at its character lock (its kind lookup has run), the draft is deleted and that
    # commits, then the write locks the deleted row.
    with StatementGate(pooled2, _CHARACTER_LOCK) as gate:
        writing = run_in_thread(
            "write", lambda: _write(pooled2_factory, caller, w, raced["id"], "f1-raced")
        )
        gate.wait_reached()
        deleted = _delete(w, pooled_factory, raced["id"])
        assert code(deleted) == 200, deleted.text
        gate.release()
        refused = writing.wait("the write finishes after the deletion")
    # the gate's pattern requires `FOR UPDATE OF e`; `matched` keeps only the statement's first 150 characters
    assert gate.matched is not None and gate.matched.startswith("SELECT e.entity_id, e.world_id")
    assert _answer(refused) == _answer(unknown_answer), refused.text
    _undisclosed(refused, raced)
    assert _effects(w, caller, raced["id"], "f1-raced") == (0, 0, 0)
    assert idle_in_transaction(w.engine) == 0

    assert code(_delete(w, pooled_factory, unchanged["id"])) == 200  # tidy the committed world
