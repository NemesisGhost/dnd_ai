"""Per-character authoring manifest and effective-access diff (P15-C13-S01-T02).

Read-only operator tooling for the [character-manifest] gate. Run it only against an
owner-provisioned **restored copy**, never the live database
(docs/operations/character-authoring-manifest.md).

Usage (from the repository root):

    uv run python scripts/character_authoring_manifest.py manifest --output OUT.json
    uv run python scripts/character_authoring_manifest.py diff --manifest OUT.json \
        [--dispositions DISPOSITIONS.json] --output DIFF.json

`manifest` reads one READ COMMITTED, READ ONLY transaction (a build during which a write
transaction starts or ends is repeated, up to three times, then refused) of the database named by
DND_AI_DATABASE_URL (or DATABASE_URL) and refuses a database whose revision is not the code's
head. `diff` reads no database: it applies the owner's dispositions file to a manifest with the
post-cutover rule, the operation mapping labelled provisional while OD-C13-2 is undecided, and
prints a text summary. Without a dispositions file every character stays `pending` and the diff is
empty.

Every output path must lie outside this repository's working tree (operator data stays out of Git,
plan RC-9). Exit status: 0 on success; 2 when the command is refused, with every problem listed.
"""

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine

from dnd_ai.domain.authoring_responsibility import (
    canonical_json,
    content_digest,
    diff_summary_text,
    effective_access_diff,
    validate_dispositions,
)
from dnd_ai.queries.authoring_manifest import (
    TOOL_VERSION,
    ManifestRefusedError,
    build_manifest,
    read_only_snapshot,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class Refused(Exception):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def outside_working_tree(path: str) -> Path:
    """The resolved output path, refused when it lies inside the repository's working tree."""
    target = Path(path).resolve()
    if target == REPOSITORY_ROOT or REPOSITORY_ROOT in target.parents:
        raise Refused([f"output path {target} is inside the working tree {REPOSITORY_ROOT}"])
    return target


def envelope(body: dict[str, Any]) -> dict[str, Any]:
    """The body, its content digest, and the generation time and tool version the digest excludes."""
    return {
        "body": body,
        "content_digest": content_digest(body),
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "tool_version": TOOL_VERSION,
    }


def _write(target: Path, document: dict[str, Any]) -> None:
    target.write_bytes(canonical_json(document) + b"\n")


def _load(path: str, what: str) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refused([f"cannot read the {what} {path}: {error}"]) from error


def run_manifest(output: str, database_url: str | None) -> dict[str, Any]:
    target = outside_working_tree(output)
    if not database_url:
        raise Refused(["set DND_AI_DATABASE_URL or DATABASE_URL"])
    engine = create_engine(database_url)
    try:
        with read_only_snapshot(engine) as connection:
            body = build_manifest(connection)
    except ManifestRefusedError as error:
        raise Refused([str(error)]) from error
    finally:
        engine.dispose()
    document = envelope(body)
    _write(target, document)
    return document


def run_diff(manifest_path: str, dispositions_path: str | None, output: str) -> dict[str, Any]:
    target = outside_working_tree(output)
    manifest = _load(manifest_path, "manifest")
    if not isinstance(manifest, dict) or "body" not in manifest:
        raise Refused(["the manifest file is not a manifest envelope"])
    body = manifest["body"]
    digest = content_digest(body)
    if manifest.get("content_digest") != digest:
        raise Refused(["the manifest body does not match its recorded content digest"])
    dispositions = []
    dispositions_digest = None
    if dispositions_path is not None:
        raw = _load(dispositions_path, "dispositions file")
        dispositions, problems = validate_dispositions(raw, body, digest)
        if problems:
            raise Refused(problems)
        dispositions_digest = content_digest(raw)
    document = envelope(effective_access_diff(body, digest, dispositions, dispositions_digest))
    _write(target, document)
    return document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    manifest = sub.add_parser("manifest", help="write the per-character manifest")
    manifest.add_argument("--output", required=True)
    diff = sub.add_parser("diff", help="apply dispositions to a manifest and write the diff")
    diff.add_argument("--manifest", required=True)
    diff.add_argument("--dispositions")
    diff.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "manifest":
            url = os.environ.get("DND_AI_DATABASE_URL") or os.environ.get("DATABASE_URL")
            document = run_manifest(args.output, url)
            summary = document["body"]["summary"]
            print(
                f"Manifest {document['content_digest']}: {summary['characters']} characters on "
                f"{summary['worlds']} worlds, {summary['pending_exceptions_s02_would_write']} "
                f"pending exceptions S02 would write; flags {summary['flags']}."
            )
        else:
            document = run_diff(args.manifest, args.dispositions, args.output)
            print(diff_summary_text(document["body"]), end="")
            print(f"Diff {document['content_digest']}.")
    except Refused as refused:
        for problem in refused.problems:
            print(f"refused: {problem}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
