"""The per-character authoring manifest (P15-C13-S01-T02, plan §5.1 and §5.3: B1-B4, B8-B10).

Synthetic, committed fixtures on the per-session test database (`tests/authoring_manifest_support.py`);
the manifest reads its own read-only transaction on another connection. Prior access comes from the
production resolvers, and B3 ties it to the real commands, each run in a rolled-back transaction on a
separate writable connection.
"""

import json
import shutil
import tempfile
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from character_authoring_manifest import REPOSITORY_ROOT, main
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

import dnd_ai.queries.authoring_manifest as manifest_module
from dnd_ai.commands.character_builds import create_character_build
from dnd_ai.commands.character_public_profile import (
    release_character_public_profile,
    save_character_public_profile_draft,
)
from dnd_ai.commands.character_revelations import create_character_revelation
from dnd_ai.commands.entity_lifecycle import archive_entity, submit_entity_for_review
from dnd_ai.commands.npcs import update_character_identity
from dnd_ai.domain.authoring import (
    CampaignArchivedError,
    WorldArchivedError,
    WorldAuthorityRequiredError,
)
from dnd_ai.domain.authoring_responsibility import canonical_json, content_digest
from dnd_ai.domain.character_builds import BuildCharacterInvalidError, BuildInput
from dnd_ai.domain.errors import DomainAuthorizationError
from dnd_ai.queries.authoring_manifest import (
    ManifestRefusedError,
    build_manifest,
    read_only_snapshot,
)
from tests.authoring_manifest_support import Scene, seed_scene
from tests.factories import make_world_role_assignment
from tests.r01_support import fixture_plan

pytestmark = pytest.mark.database

# Every refusal is an authorization or not-found refusal. `BuildCharacterInvalidError` is the build
# command's not-found: Q and N are active and buildable on W, so it arises only for a campaign on
# another world, where `lock_entities` finds no target (as `EntityNotFoundError` does elsewhere).
REFUSALS = (
    BuildCharacterInvalidError,
    DomainAuthorizationError,
    WorldAuthorityRequiredError,
    CampaignArchivedError,
    WorldArchivedError,
)


def snapshot_manifest(engine: Engine) -> dict[str, Any]:
    with read_only_snapshot(engine) as connection:
        return build_manifest(connection)


@pytest.fixture(scope="module")
def scene(postgres_engine: Engine) -> Scene:
    return seed_scene(postgres_engine, "manifest")


@pytest.fixture(scope="module")
def manifest(postgres_engine: Engine, scene: Scene) -> dict[str, Any]:
    return snapshot_manifest(postgres_engine)


@pytest.fixture
def outside() -> Iterator[Path]:
    """A directory outside the repository working tree (pytest's own tmp_path is inside it)."""
    directory = Path(tempfile.mkdtemp(prefix="c13-manifest-")).resolve()
    assert REPOSITORY_ROOT not in directory.parents, directory
    yield directory
    shutil.rmtree(directory, ignore_errors=True)


def world_of(manifest: dict[str, Any], world_id: uuid.UUID) -> dict[str, Any]:
    return next(w for w in manifest["worlds"] if w["world_id"] == str(world_id))


def character_of(manifest: dict[str, Any], character_id: uuid.UUID) -> dict[str, Any]:
    return next(
        c
        for w in manifest["worlds"]
        for c in w["characters"]
        if c["character_id"] == str(character_id)
    )


# ---------------------------------------------------------------------------
# B1: coverage and markers
# ---------------------------------------------------------------------------


def test_b1_every_character_appears_exactly_once_with_its_markers(
    postgres_engine: Engine, scene: Scene, manifest: dict[str, Any]
) -> None:
    listed = [c["character_id"] for w in manifest["worlds"] for c in w["characters"]]
    assert len(listed) == len(set(listed))
    with postgres_engine.connect() as connection:
        stored = {
            str(r)
            for r in connection.execute(
                text("SELECT character_id FROM character.characters")
            ).scalars()
        }
    assert set(listed) == stored
    assert manifest["summary"]["characters"] == len(stored)
    for world in manifest["worlds"]:
        assert all(c["world_id"] == world["world_id"] for c in world["characters"])
    expected = {
        scene.p: ("player_character", False),
        scene.q: ("player_character", False),
        scene.n: ("npc", False),
        scene.x: ("neither", True),  # a bare character with no marker
    }
    for character_id, (marker, conflict) in expected.items():
        entry = character_of(manifest, character_id)
        assert entry["markers"]["class"] == marker, character_id
        assert entry["flags"]["marker_conflict"] is conflict, character_id


# ---------------------------------------------------------------------------
# B2: evidence is cited, never used to decide
# ---------------------------------------------------------------------------


def test_b2_each_evidence_source_appears_with_its_campaign_or_timeline(
    scene: Scene, manifest: dict[str, Any]
) -> None:
    evidence = character_of(manifest, scene.p)["evidence"]
    a, b = str(scene.a), str(scene.b)
    assert evidence["player_user_id"] == str(scene.player_user)
    assert {"campaign_id": a, "type_code": "primary_controller", "live": True} in evidence[
        "legacy_relationships"
    ]
    assert evidence["adr_2_10_candidates"] == [
        {"campaign_id": a, "type_code": "primary_controller", "live": True}
    ]
    assert evidence["control_assignments"] == [
        {"campaign_id": a, "type_code": "co_controller", "live": True}
    ]
    assert evidence["sessions"] == [{"campaign_id": a, "session_id": str(scene.session_id)}]
    assert evidence["encounters"] == [
        {
            "encounter_id": str(scene.encounter_id),
            "campaign_id": b,
            "timeline_id": str(scene.timeline_id),
        }
    ]
    assert evidence["events"] == [
        {"event_id": str(scene.event_id), "campaign_id": b, "timeline_id": str(scene.timeline_id)}
    ]
    [state] = evidence["state_timelines"]
    assert state["timeline_id"] == str(scene.timeline_id)
    assert {c["campaign_id"] for c in state["campaigns"]} == {
        str(x) for x in (scene.a, scene.b, scene.c, scene.d)
    }
    assert all(c["ruleset_version_id"] for c in state["campaigns"])
    assert evidence["campaign_records"]["player_profiles"] == {a: 1}
    assert evidence["campaign_records"]["resource_grants"] == {a: 1}
    assert evidence["builds"] == 1
    assert evidence["audit"] == [
        {"actor_user_id": str(scene.owner), "command_name": "update_character_identity", "rows": 1}
    ]
    assert character_of(manifest, scene.n)["evidence"]["portrayal_versions"] == 2
    # Evidence decides nothing: every player character's proposal is a pending exception, whatever
    # its evidence (P has plenty, Q none); no NPC or unmarked character gets one.
    assert character_of(manifest, scene.q)["flags"]["no_usage_evidence"] is True
    for character_id, pending in (
        (scene.p, True),
        (scene.q, True),
        (scene.n, False),
        (scene.x, False),
    ):
        assert character_of(manifest, character_id)["s02_would_write"] == {
            "pending_legacy_exception": pending
        }
    assert (
        character_of(manifest, scene.p)["prior_access"]
        == character_of(manifest, scene.q)["prior_access"]
    )


_PROFILE_TEXT = "C13-B2-PUBLIC-PROFILE-TEXT-7f3e"
_RELEASE_NOTE = "C13-B2-RELEASE-NOTE-7f3e"
_REVELATION_REASON = "C13-B2-REVELATION-REASON-7f3e"


def test_b2_a_public_profile_and_a_revelation_appear_by_campaign_without_their_text(
    postgres_engine: Engine, scene: Scene
) -> None:
    """B2 (Luna §10.4, D-7): one public-profile row and one revelation, written by the production
    commands in campaign C, are cited under P's evidence by character and campaign, and none of
    their text reaches the manifest. The rows are never committed: they are written in one
    transaction that then becomes READ ONLY, the real loader reads it there (read committed sees
    its own uncommitted rows), and the transaction is rolled back, which removes every fixture row
    and touches nothing else."""
    with postgres_engine.connect() as connection:
        transaction = connection.begin()
        try:
            owner_membership = connection.execute(
                text(
                    "SELECT campaign_membership_id FROM security.campaign_memberships "
                    "WHERE campaign_id = :c AND user_id = :u"
                ),
                {"c": scene.c, "u": scene.owner},
            ).scalar_one()
            save_character_public_profile_draft(
                connection,
                campaign_id=scene.c,
                character_id=scene.p,
                actor_user_id=scene.owner,
                expected_row_version=None,
                fields={"public_summary": _PROFILE_TEXT, "public_appearance": _PROFILE_TEXT},
                plan=fixture_plan(connection, scene.c),
            )
            release_character_public_profile(
                connection,
                campaign_id=scene.c,
                character_id=scene.p,
                actor_membership_id=owner_membership,
                expected_draft_row_version=1,
                release_note=_RELEASE_NOTE,
                plan=fixture_plan(connection, scene.c),
            )
            revelation = create_character_revelation(
                connection,
                campaign_id=scene.c,
                character_id=scene.p,
                actor_membership_id=owner_membership,
                audience_kind="campaign_current",
                target_campaign_membership_id=None,
                target_access_group_id=None,
                reason=_REVELATION_REASON,
                reserve=lambda: False,
                plan=fixture_plan(connection, scene.c),
            )
            assert revelation is not None and revelation.created
            seeded = connection.execute(
                text("""
                    SELECT (SELECT count(*) FROM campaign.character_public_profiles
                            WHERE character_id = :p AND campaign_id = :c),
                           (SELECT count(*) FROM security.character_revelations
                            WHERE character_id = :p AND campaign_id = :c)
                """),
                {"p": scene.p, "c": scene.c},
            ).one()
            assert tuple(seeded) == (1, 1)
            connection.execute(text("SET TRANSACTION READ ONLY"))
            body = build_manifest(connection)
        finally:
            transaction.rollback()

    c = str(scene.c)
    records = character_of(body, scene.p)["evidence"]["campaign_records"]
    assert records["public_profiles"] == {c: 1}
    assert records["revelations"] == {c: 1}
    # The other per-campaign sources keep their own campaign (A), so the rows are not misfiled.
    assert records["player_profiles"] == {str(scene.a): 1}
    assert records["resource_grants"] == {str(scene.a): 1}
    # No other character is credited with them.
    for other in (scene.q, scene.n, scene.x):
        other_records = character_of(body, other)["evidence"]["campaign_records"]
        assert other_records["public_profiles"] == {} and other_records["revelations"] == {}
    serialized = canonical_json(body).decode()
    for excluded in (
        _PROFILE_TEXT,
        _RELEASE_NOTE,
        _REVELATION_REASON,
        str(revelation.character_revelation_id),
    ):
        assert excluded not in serialized, excluded
    # Rolled back: nothing was committed.
    with postgres_engine.connect() as connection:
        left = connection.execute(
            text("""
                SELECT (SELECT count(*) FROM campaign.character_public_profiles WHERE character_id = :p)
                     + (SELECT count(*) FROM campaign.character_public_profile_releases WHERE character_id = :p)
                     + (SELECT count(*) FROM security.character_revelations WHERE character_id = :p)
            """),
            {"p": scene.p},
        ).scalar_one()
    assert left == 0


# ---------------------------------------------------------------------------
# B4: the T26 shape
# ---------------------------------------------------------------------------


def test_b4_a_player_characters_prior_authors_are_every_campaign_on_its_world(
    scene: Scene, manifest: dict[str, Any]
) -> None:
    update = character_of(manifest, scene.p)["prior_access"]["update"]
    assert update["world_capability"] is None
    assert set(update["campaigns"]) == {str(x) for x in (scene.a, scene.b, scene.c, scene.d)}
    assert str(scene.e) not in update["campaigns"]
    assert update["future_campaigns_on_world"] is True
    assert set(update["users"]) == {
        str(u) for u in (scene.owner, scene.gm_plain, scene.gm_editor, scene.gm_reviewer)
    }
    lifecycles = {
        c["campaign_id"]: c["lifecycle"] for c in world_of(manifest, scene.world_id)["campaigns"]
    }
    assert lifecycles[str(scene.d)] == "archived"
    # An NPC's authoring is stewardship: no campaign confers it without the world capability.
    npc_update = character_of(manifest, scene.n)["prior_access"]["update"]
    assert npc_update["world_capability"] == "world.canon.edit"
    assert npc_update["campaigns"] == [] and npc_update["future_campaigns_on_world"] is False
    assert set(npc_update["users"]) == {str(scene.owner), str(scene.gm_editor)}


# ---------------------------------------------------------------------------
# B3: prior parity with the real commands
# ---------------------------------------------------------------------------

_ACTIONS = ("update", "submit_for_review", "archive", "build_create")


def _manifest_allows_now(
    manifest: dict[str, Any],
    character_id: uuid.UUID,
    user_id: uuid.UUID,
    campaign_id: uuid.UUID,
    action: str,
) -> bool:
    character = character_of(manifest, character_id)
    world = world_of(manifest, uuid.UUID(character["world_id"]))
    capability = character["prior_access"][action]["world_capability"]
    user = next((u for u in world["users"] if u["user_id"] == str(user_id)), None)
    campaign = next((c for c in world["campaigns"] if c["campaign_id"] == str(campaign_id)), None)
    if user is None or campaign is None:
        return False
    eligible = str(campaign_id) in user["canon_edit_campaigns"] and (
        capability is None or capability in user["world_capabilities"]
    )
    return (
        eligible
        and campaign["lifecycle"] == "active"
        and world["lifecycle"] == "active"
        and user["account"] == "active"
    )


def _run(
    connection: Connection,
    action: str,
    character_id: uuid.UUID,
    kind: str,
    user: uuid.UUID,
    campaign: uuid.UUID,
) -> None:
    row = connection.execute(
        text("""
            SELECT e.row_version, c.species_id FROM core.entities e
            JOIN character.characters c ON c.character_id = e.entity_id WHERE e.entity_id = :c
        """),
        {"c": character_id},
    ).one()
    plan = fixture_plan(connection, campaign)
    if action == "update":
        update_character_identity(
            connection,
            kind=kind,  # type: ignore[arg-type]
            campaign_id=campaign,
            character_id=character_id,
            actor_user_id=user,
            expected_row_version=row.row_version,
            name="Parity rename",
            summary=None,
            species_id=row.species_id,
            size_category="medium",
            plan=plan,
        )
    elif action == "submit_for_review":
        submit_entity_for_review(
            connection,
            campaign_id=campaign,
            entity_id=character_id,
            actor_user_id=user,
            expected_row_version=row.row_version,
            plan=plan,
        )
    elif action == "archive":
        archive_entity(
            connection,
            campaign_id=campaign,
            entity_id=character_id,
            actor_user_id=user,
            expected_row_version=row.row_version,
            plan=plan,
        )
    else:
        create_character_build(
            connection,
            campaign_id=campaign,
            actor_user_id=user,
            character_id=character_id,
            build=BuildInput(label="Parity build"),
            plan=plan,
        )


def test_b3_the_manifests_prior_verdict_equals_the_real_commands_outcome(
    postgres_engine: Engine, scene: Scene, manifest: dict[str, Any]
) -> None:
    mismatches = []
    allowed_cases = 0
    with postgres_engine.connect() as connection:
        for character_id, kind in ((scene.q, "player_character"), (scene.n, "npc")):
            for user_name, user in scene.users.items():
                for campaign_name, campaign in scene.campaigns.items():
                    for action in _ACTIONS:
                        expected = _manifest_allows_now(
                            manifest, character_id, user, campaign, action
                        )
                        transaction = connection.begin()
                        try:
                            _run(connection, action, character_id, kind, user, campaign)
                            actual = True
                        except REFUSALS:
                            actual = False
                        finally:
                            transaction.rollback()
                        allowed_cases += actual
                        if actual != expected:
                            mismatches.append(
                                (kind, user_name, campaign_name, action, expected, actual)
                            )
    assert not mismatches, mismatches
    # The matrix exercised both outcomes for every kind of principal it names.
    assert 0 < allowed_cases < 2 * len(scene.users) * len(scene.campaigns) * len(_ACTIONS)


# ---------------------------------------------------------------------------
# B9: read-only, revision and drift
# ---------------------------------------------------------------------------


def test_b9_the_build_runs_read_only_and_refuses_writes_and_a_writable_transaction(
    postgres_engine: Engine, scene: Scene
) -> None:
    with read_only_snapshot(postgres_engine) as connection:
        assert connection.execute(text("SHOW transaction_read_only")).scalar() == "on"
        build_manifest(connection)
        with pytest.raises(DBAPIError, match="read-only transaction"):
            connection.execute(
                text("UPDATE core.entities SET canonical_name = 'x' WHERE entity_id = :p"),
                {"p": scene.p},
            )
    with (
        postgres_engine.connect() as connection,
        connection.begin(),
        pytest.raises(ManifestRefusedError, match="READ ONLY"),
    ):
        build_manifest(connection)


def test_b9_a_revision_mismatch_and_a_concurrent_write_are_refused(
    postgres_engine: Engine, scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(manifest_module, "code_head_revision", lambda: "999_not_the_head")
        with pytest.raises(ManifestRefusedError, match="999_not_the_head"):
            snapshot_manifest(postgres_engine)
    # A write during every attempt is refused; one during a single attempt is retried, and the body
    # returned comes from an attempt that saw none.
    calls = iter(range(1_000))
    with monkeypatch.context() as patch:
        patch.setattr(manifest_module, "_write_horizon", lambda _c: str(next(calls)))
        with pytest.raises(ManifestRefusedError, match="changed during each of 3 builds"):
            snapshot_manifest(postgres_engine)
    horizons = iter(["1:1:", "1:2:", "1:2:", "1:2:"])
    with monkeypatch.context() as patch:
        patch.setattr(manifest_module, "_write_horizon", lambda _c: next(horizons))
        assert snapshot_manifest(postgres_engine)["format"] == manifest_module.MANIFEST_FORMAT
        assert next(horizons, None) is None  # exactly two attempts


def _row_counts(connection: Connection) -> dict[str, int]:
    tables = connection.execute(
        text("""
            SELECT schemaname || '.' || tablename FROM pg_tables
            WHERE schemaname IN ('core', 'character', 'campaign', 'security', 'narrative', 'audit')
            ORDER BY 1
        """)
    ).scalars()
    return {
        t: int(connection.execute(text(f"SELECT count(*) FROM {t}")).scalar_one()) for t in tables
    }  # noqa: S608


def test_b9_a_cli_run_changes_no_row_and_refuses_a_revision_mismatch(
    postgres_engine: Engine,
    scene: Scene,
    outside: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv(
        "DND_AI_DATABASE_URL", postgres_engine.url.render_as_string(hide_password=False)
    )
    with postgres_engine.connect() as connection:
        before = _row_counts(connection)
    assert main(["manifest", "--output", str(outside / "manifest.json")]) == 0
    with postgres_engine.connect() as connection:
        assert _row_counts(connection) == before
    document = json.loads((outside / "manifest.json").read_text(encoding="utf-8"))
    assert document["content_digest"] == content_digest(document["body"])
    monkeypatch.setattr(manifest_module, "code_head_revision", lambda: "999_not_the_head")
    assert main(["manifest", "--output", str(outside / "stale.json")]) == 2
    assert not (outside / "stale.json").exists()
    assert "999_not_the_head" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# B10: privacy
# ---------------------------------------------------------------------------

_SENSITIVE = ("email", "password", "token", "credential", "secret", "hash")


def _keys(value: object) -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _keys(item)


def test_b10_no_personal_or_credential_column_and_no_output_inside_the_working_tree(
    postgres_engine: Engine, scene: Scene, outside: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = f"c13-{uuid.uuid4().hex}@example.invalid"
    with postgres_engine.begin() as connection:
        connection.execute(
            text("UPDATE security.users SET email = :e WHERE user_id = :u"),
            {"e": marker, "u": scene.gm_plain},
        )
    body = snapshot_manifest(postgres_engine)
    serialized = canonical_json(body).decode()
    assert marker not in serialized
    assert not [k for k in set(_keys(body)) if any(s in k.lower() for s in _SENSITIVE)]
    monkeypatch.setenv(
        "DND_AI_DATABASE_URL", postgres_engine.url.render_as_string(hide_password=False)
    )
    inside = REPOSITORY_ROOT / ".tmp" / f"c13-refused-{uuid.uuid4().hex}.json"
    assert main(["manifest", "--output", str(inside)]) == 2
    assert not inside.exists()
    assert main(["manifest", "--output", str(REPOSITORY_ROOT)]) == 2


# ---------------------------------------------------------------------------
# B8: reproducibility (last: it changes committed rows of its own scene)
# ---------------------------------------------------------------------------


def test_b8_an_unchanged_database_reproduces_the_body_and_a_change_moves_the_digest(
    postgres_engine: Engine,
) -> None:
    own = seed_scene(postgres_engine, "reproduce")
    first = snapshot_manifest(postgres_engine)
    second = snapshot_manifest(postgres_engine)
    assert canonical_json(first) == canonical_json(second)
    assert content_digest(first) == content_digest(second)
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO campaign.session_participants (session_id, character_id, participation_role) "
                "VALUES (:s, :c, 'player_character')"
            ),
            {"s": own.session_id, "c": own.q},
        )
    evidence_changed = snapshot_manifest(postgres_engine)
    assert content_digest(evidence_changed) != content_digest(first)
    with postgres_engine.begin() as connection:
        make_world_role_assignment(connection, own.world_id, own.gm_plain, "world_editor")
    role_changed = snapshot_manifest(postgres_engine)
    assert content_digest(role_changed) != content_digest(evidence_changed)
