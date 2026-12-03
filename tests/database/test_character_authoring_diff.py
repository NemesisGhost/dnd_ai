"""Owner dispositions and the effective-access diff (P15-C13-S01-T02, plan §5.1 and §5.3: B5-B7, B8's
digest binding).

The diff applies the post-cutover rule of ADR 0021 §4.2/§4.4 with the **provisional** §4.4 mapping
(OD-C13-2 undecided) to a manifest built from synthetic committed fixtures
(`tests/authoring_manifest_support.py`). It reads no database itself.
"""

import copy
import json
import shutil
import tempfile
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from character_authoring_manifest import REPOSITORY_ROOT, envelope, main
from sqlalchemy import Engine

from dnd_ai.domain.authoring_responsibility import (
    AUTHORING_OPERATIONS,
    MANIFEST_ACTIONS,
    PROVISIONAL_ACTION_MAPPING,
    content_digest,
    effective_access_diff,
    validate_dispositions,
)
from dnd_ai.queries.authoring_manifest import build_manifest, read_only_snapshot
from tests.authoring_manifest_support import Scene, seed_scene

pytestmark = pytest.mark.database


@pytest.fixture(scope="module")
def scene(postgres_engine: Engine) -> Scene:
    return seed_scene(postgres_engine, "diff")


@pytest.fixture(scope="module")
def manifest(postgres_engine: Engine, scene: Scene) -> dict[str, Any]:
    with read_only_snapshot(postgres_engine) as connection:
        return build_manifest(connection)


@pytest.fixture
def outside() -> Iterator[Path]:
    directory = Path(tempfile.mkdtemp(prefix="c13-diff-")).resolve()
    assert REPOSITORY_ROOT not in directory.parents, directory
    yield directory
    shutil.rmtree(directory, ignore_errors=True)


def entry(scene: Scene, kind: str, **extra: object) -> dict[str, object]:
    return {"character_id": str(scene.p), "disposition": kind, "reason": "Owner review", **extra}


def dispositions_file(manifest: dict[str, Any], *entries: dict[str, object]) -> dict[str, object]:
    return {"manifest_digest": content_digest(manifest), "dispositions": list(entries)}


def diff_for(manifest: dict[str, Any], raw: dict[str, object]) -> dict[str, Any]:
    digest = content_digest(manifest)
    parsed, problems = validate_dispositions(raw, manifest, digest)
    assert problems == []
    return effective_access_diff(manifest, digest, parsed, content_digest(raw))


def row(diff: dict[str, Any], character_id: uuid.UUID) -> dict[str, Any]:
    return next(r for r in diff["characters"] if r["character_id"] == str(character_id))


def changes(diff: dict[str, Any], character_id: uuid.UUID) -> dict[str, dict[str, Any]]:
    return {c["action"]: c for c in row(diff, character_id)["changes"]}


# ---------------------------------------------------------------------------
# B5: all pending
# ---------------------------------------------------------------------------


def test_b5_without_dispositions_no_character_changes_npcs_included(
    scene: Scene, manifest: dict[str, Any], outside: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diff = effective_access_diff(manifest, content_digest(manifest), [], None)
    assert diff["summary"]["with_differences"] == 0
    assert diff["summary"]["characters"] == manifest["summary"]["characters"] > 0
    assert all(r["changes"] == [] and r["disposition"] == "pending" for r in diff["characters"])
    assert {row(diff, c)["disposition"] for c in (scene.p, scene.n, scene.x)} == {"pending"}
    assert diff["mapping"]["status"] == "provisional" and diff["mapping"]["decision"] == "OD-C13-2"
    # The same through the CLI, from a manifest file.
    (outside / "manifest.json").write_text(json.dumps(envelope(manifest)), encoding="utf-8")
    assert (
        main(
            [
                "diff",
                "--manifest",
                str(outside / "manifest.json"),
                "--output",
                str(outside / "d.json"),
            ]
        )
        == 0
    )
    written = json.loads((outside / "d.json").read_text(encoding="utf-8"))["body"]
    assert written["summary"]["with_differences"] == 0
    out = capsys.readouterr().out
    assert "provisional until OD-C13-2" in out and "0 with differences" in out


# ---------------------------------------------------------------------------
# B6: replace, keep and steward_only
# ---------------------------------------------------------------------------


def test_b6_replace_removes_exactly_the_unnamed_principals_for_the_mapped_actions(
    scene: Scene, manifest: dict[str, Any]
) -> None:
    a, b, c, d = (str(x) for x in (scene.a, scene.b, scene.c, scene.d))
    raw = dispositions_file(
        manifest, entry(scene, "replace", campaign_ids=[a], operations=list(AUTHORING_OPERATIONS))
    )
    diff = diff_for(manifest, raw)
    found = changes(diff, scene.p)
    mapped = {action for actions in PROVISIONAL_ACTION_MAPPING.values() for action in actions}
    for action in mapped:
        change = found[action]
        assert change["removed_campaigns"] == sorted([b, c, d]), action
        assert change["removed_future_campaigns_on_world"] is True, action
    # Users who keep a path: stewards with the action's world capability and A's canon.edit holders.
    assert found["update"]["removed_users"] == [
        str(scene.gm_reviewer)
    ]  # no world.canon.edit, not in A
    assert found["approve"]["removed_users"] == [
        str(scene.gm_editor)
    ]  # no world.canon.review, not in A
    # Stewardship-only actions lose every campaign, A included; build creation is unchanged (G5).
    assert found["supersede"]["removed_campaigns"] == sorted([a, b, c, d])
    assert "build_create" not in found
    assert row(diff, scene.p)["reason"] == "Owner review"
    assert all(r["changes"] == [] for r in diff["characters"] if r["character_id"] != str(scene.p))


def test_b6_keep_changes_nothing_and_steward_only_removes_every_non_steward(
    scene: Scene, manifest: dict[str, Any]
) -> None:
    kept = diff_for(manifest, dispositions_file(manifest, entry(scene, "keep")))
    assert kept["summary"]["with_differences"] == 0
    assert row(kept, scene.p)["disposition"] == "keep"
    steward = diff_for(manifest, dispositions_file(manifest, entry(scene, "steward_only")))
    update = changes(steward, scene.p)["update"]
    assert update["removed_campaigns"] == sorted(
        str(x) for x in (scene.a, scene.b, scene.c, scene.d)
    )
    assert update["removed_future_campaigns_on_world"] is True
    assert update["removed_users"] == sorted([str(scene.gm_plain), str(scene.gm_reviewer)])
    assert set(changes(steward, scene.p)) == set(MANIFEST_ACTIONS) - {"build_create"}


# ---------------------------------------------------------------------------
# B7: validation, one case per refusal
# ---------------------------------------------------------------------------


def _widening(scene: Scene, manifest: dict[str, Any]) -> tuple[dict[str, Any], dict[str, object]]:
    """A synthetic manifest whose prior identity edit for P lacks campaign A: replacing with A would
    add a principal. (Real data cannot produce it; the refusal must still hold.)"""
    altered = copy.deepcopy(manifest)
    p = next(
        c for w in altered["worlds"] for c in w["characters"] if c["character_id"] == str(scene.p)
    )
    p["prior_access"]["update"]["campaigns"] = [str(scene.b)]
    raw = dispositions_file(
        altered, entry(scene, "replace", campaign_ids=[str(scene.a)], operations=["identity_edit"])
    )
    return altered, raw


_Case = Callable[[Scene, dict[str, Any]], tuple[dict[str, Any], dict[str, object]]]

CASES: dict[str, tuple[_Case, str]] = {
    "npc": (
        lambda s, m: (m, dispositions_file(m, {**entry(s, "keep"), "character_id": str(s.n)})),
        "not a player character",
    ),
    "unknown character": (
        lambda s, m: (
            m,
            dispositions_file(m, {**entry(s, "keep"), "character_id": str(uuid.uuid4())}),
        ),
        "unknown character",
    ),
    "campaign on another world": (
        lambda s, m: (
            m,
            dispositions_file(
                m, entry(s, "replace", campaign_ids=[str(s.e)], operations=["identity_edit"])
            ),
        ),
        "not on the character's world",
    ),
    "unknown operation": (
        lambda s, m: (
            m,
            dispositions_file(
                m, entry(s, "replace", campaign_ids=[str(s.a)], operations=["identity_rewrite"])
            ),
        ),
        "unknown operation",
    ),
    "missing reason": (
        lambda s, m: (
            m,
            dispositions_file(m, {k: v for k, v in entry(s, "keep").items() if k != "reason"}),
        ),
        "non-empty reason",
    ),
    "empty reason": (
        lambda s, m: (m, dispositions_file(m, {**entry(s, "keep"), "reason": "   "})),
        "non-empty reason",
    ),
    "duplicate": (
        lambda s, m: (m, dispositions_file(m, entry(s, "keep"), entry(s, "steward_only"))),
        "duplicate entry",
    ),
    "world-wide key": (
        lambda s, m: (m, {**dispositions_file(m, entry(s, "keep")), "world_id": str(s.world_id)}),
        "bulk or world-wide form",
    ),
    "bulk entry key": (
        lambda s, m: (
            m,
            dispositions_file(m, {**entry(s, "keep"), "character_ids": [str(s.p), str(s.q)]}),
        ),
        "bulk or world-wide form",
    ),
    "wildcard character": (
        lambda s, m: (m, dispositions_file(m, {**entry(s, "keep"), "character_id": "*"})),
        "bulk or wildcard form",
    ),
    "wildcard campaign": (
        lambda s, m: (
            m,
            dispositions_file(
                m, entry(s, "replace", campaign_ids=["all"], operations=["identity_edit"])
            ),
        ),
        "wildcard campaign",
    ),
    "stale digest": (
        lambda s, m: (
            m,
            {**dispositions_file(m, entry(s, "keep")), "manifest_digest": "sha256:" + "0" * 64},
        ),
        "stale or missing manifest digest",
    ),
    "widening": (_widening, "would add a principal"),
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_b7_each_refusal(case: str, scene: Scene, manifest: dict[str, Any]) -> None:
    build, expected = CASES[case]
    body, raw = build(scene, manifest)
    _parsed, problems = validate_dispositions(raw, body, content_digest(body))
    assert any(expected in p for p in problems), problems


def test_b7_the_cli_refuses_with_exit_status_2_and_lists_every_problem(
    scene: Scene, manifest: dict[str, Any], outside: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (outside / "manifest.json").write_text(json.dumps(envelope(manifest)), encoding="utf-8")
    raw = dispositions_file(
        manifest,
        {**entry(scene, "keep"), "character_id": str(scene.n)},
        entry(scene, "replace", campaign_ids=[str(scene.e)], operations=["identity_rewrite"]),
    )
    raw["manifest_digest"] = "sha256:" + "1" * 64  # also stale: B8's digest binding
    (outside / "dispositions.json").write_text(json.dumps(raw), encoding="utf-8")
    status = main(
        [
            "diff",
            "--manifest", str(outside / "manifest.json"),
            "--dispositions", str(outside / "dispositions.json"),
            "--output", str(outside / "diff.json"),
        ]
    )  # fmt: skip
    assert status == 2
    assert not (outside / "diff.json").exists()
    err = capsys.readouterr().err
    for expected in (
        "stale or missing manifest digest",
        "not a player character",
        "not on the character's world",
        "unknown operation",
    ):
        assert expected in err, err
