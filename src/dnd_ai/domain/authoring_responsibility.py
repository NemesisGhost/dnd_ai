"""Vocabulary of per-character authoring responsibility (ADR 0021 §4.2; P15-C13-S01-T01).

ADR 0021 §4.2 separates three concepts:

- **Stewardship.** World authority always governs a canonical character definition, under
  ADR 0020's two-key rule (world capability plus route-campaign `canon.edit`). It is computed,
  never stored.
- **Delegations.** Rows of `character.character_authoring_delegations`, one per (character,
  campaign, operation) grant. A delegation lets that campaign's `canon.edit` holders perform
  exactly its operation on that character without the world capability.
- **The legacy compatibility exception.** A row of
  `character.character_authoring_legacy_exceptions` for a player character that existed at the
  P03-C cutover. While its disposition is `pending` or `kept`, the character keeps ADR 0020
  decision 6: any campaign `canon.edit` holder on its world may author it.

A new player character created through a campaign route by a caller without the world capability
records its immutable origin in `character.character_authoring_origins` (ADR 0021 §4.4) and never
receives a legacy exception.

**Nothing here authorizes anything.** The module holds the codes the migration seeds (revision
153) and, since P15-C13-S01-T02, the pure *post-cutover* rule the effective-access diff applies to
a manifest: the provisional operation-to-action mapping, the owner's dispositions file and its
validation, and the diff itself. Only the read-only manifest tooling uses it (`queries/
authoring_manifest.py` and `scripts/character_authoring_manifest.py`). Until the P15-C13-S02
cutover, ADR 0020 decision 6 governs authoring unchanged, and no command, query or API reads or
writes the responsibility tables (plan RC-3; pinned by
`tests/unit/test_authoring_responsibility_not_consulted.py`).

The rule never infers a disposition: creator, subtype, first campaign, `player_user_id` and audit
are evidence in the manifest and are never read here. A character without an owner-authored entry
stays `pending`, and `pending` changes nothing.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from .content_authoring import UPDATE
from .entity_lifecycle import (
    APPROVE,
    ARCHIVE,
    DELETE_DRAFT,
    PUBLISH,
    REJECT,
    RESTORE,
    RETURN_TO_DRAFT,
    SUBMIT_FOR_REVIEW,
    SUPERSEDE,
)
from .record_authoring import LIFECYCLE_ACTION_CAPABILITIES
from .world_authority import WORLD_CANON_EDIT, WORLD_CANON_READ_PRIVATE

# --- Delegable operations (`character.authoring_operations`), in seeded order -----------------

IDENTITY_EDIT: Final = "identity_edit"
"""Edit the character's identity fields and read its private draft and revisions."""

LIFECYCLE_SUBMIT: Final = "lifecycle_submit"
"""Submit the character for world review and return it to draft."""

LIFECYCLE_PUBLISH: Final = "lifecycle_publish"
"""Approve, reject and publish the character into world canon."""

LIFECYCLE_ARCHIVE_RESTORE: Final = "lifecycle_archive_restore"
"""Archive and restore the character."""

BUILD_CREATE_CAMPAIGN_SCOPED: Final = "build_create_campaign_scoped"
"""Create a campaign-scoped build of the character (P15-C14)."""

AUTHORING_OPERATIONS: Final[tuple[str, ...]] = (
    IDENTITY_EDIT,
    LIFECYCLE_SUBMIT,
    LIFECYCLE_PUBLISH,
    LIFECYCLE_ARCHIVE_RESTORE,
    BUILD_CREATE_CAMPAIGN_SCOPED,
)
"""The closed set a delegation may carry (ADR 0021 §4.2), in `sort_order`."""

# --- Legacy-exception dispositions (`character.authoring_exception_dispositions`) -------------

DISPOSITION_PENDING: Final = "pending"
"""Not yet reviewed: the character keeps the ADR 0020 decision 6 rule."""

DISPOSITION_KEPT: Final = "kept"
"""Reviewed and kept: the character keeps the ADR 0020 decision 6 rule."""

DISPOSITION_REPLACED: Final = "replaced"
"""Reviewed and replaced by stewardship and explicit delegations to named campaigns."""

AUTHORING_EXCEPTION_DISPOSITIONS: Final[tuple[str, ...]] = (
    DISPOSITION_PENDING,
    DISPOSITION_KEPT,
    DISPOSITION_REPLACED,
)
"""The dispositions of ADR 0021 §4.2, in `sort_order`. A disposed exception never returns to
`pending`."""

# --- Legacy-exception basis --------------------------------------------------------------------

LEGACY_EXCEPTION_BASIS: Final = "adr0020_d6_player_character"
"""The only basis of a legacy exception: ADR 0020 decision 6's player-character rule."""

# --- The manifest's operations (prior access is reported for each) -----------------------------

READ_PRIVATE: Final = "read_private"
"""Reading the character's private side: drafts, revisions and the lifecycle view."""

BUILD_CREATE: Final = "build_create"
"""Creating a build of the character (`create_character_build`). Reported, not changed, in C13 (G5)."""

LIFECYCLE_ACTIONS: Final[tuple[str, ...]] = (
    SUBMIT_FOR_REVIEW,
    RETURN_TO_DRAFT,
    DELETE_DRAFT,
    APPROVE,
    REJECT,
    PUBLISH,
    SUPERSEDE,
    ARCHIVE,
    RESTORE,
)

MANIFEST_ACTIONS: Final[tuple[str, ...]] = (UPDATE, *LIFECYCLE_ACTIONS, READ_PRIVATE, BUILD_CREATE)
"""Every operation whose prior access the manifest reports (plan §5.1)."""

# --- The provisional operation-to-action mapping (plan §4.4; OD-C13-2 undecided) --------------

MAPPING_STATUS: Final = "provisional"
MAPPING_DECISION: Final = "OD-C13-2"

PROVISIONAL_ACTION_MAPPING: Final[Mapping[str, tuple[str, ...]]] = {
    IDENTITY_EDIT: (UPDATE, READ_PRIVATE),
    LIFECYCLE_SUBMIT: (SUBMIT_FOR_REVIEW, RETURN_TO_DRAFT),
    LIFECYCLE_PUBLISH: (APPROVE, REJECT, PUBLISH),
    LIFECYCLE_ARCHIVE_RESTORE: (ARCHIVE, RESTORE),
    # Campaign-scoped builds are P15-C14's; prior build-create access is reported, not changed (G5).
    BUILD_CREATE_CAMPAIGN_SCOPED: (),
}
"""The actions each delegable operation covers, **provisional until OD-C13-2 is decided**. Every
diff names it as such. `supersede` and `delete_draft` are stewardship only."""


def steward_capability(action: str) -> str:
    """The world capability stewardship needs for `action` (ADR 0020's two-key rule, the rule a
    non-campaign-originated record follows): editing and the private read are `world.canon.edit` and
    `world.canon.read_private`; a lifecycle action is its `LIFECYCLE_ACTION_CAPABILITIES` entry."""
    if action == UPDATE:
        return WORLD_CANON_EDIT
    if action == READ_PRIVATE:
        return WORLD_CANON_READ_PRIVATE
    return LIFECYCLE_ACTION_CAPABILITIES[action]


# --- Canonical JSON and digests ------------------------------------------------------------------


def canonical_json(value: object) -> bytes:
    """The one serialization every digest covers: sorted keys, no whitespace, ASCII only."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def content_digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value)).hexdigest()


# --- Dispositions (owner-authored input) ---------------------------------------------------------

KEEP: Final = "keep"
REPLACE: Final = "replace"
STEWARD_ONLY: Final = "steward_only"
"""A proposal only: its storage is OD-C13-3's (plan §7.2 G1)."""

DISPOSITION_KINDS: Final[tuple[str, ...]] = (KEEP, REPLACE, STEWARD_ONLY)

_FILE_KEYS = frozenset({"manifest_digest", "dispositions"})
_ENTRY_KEYS = frozenset({"character_id", "disposition", "campaign_ids", "operations", "reason"})
_WILDCARDS = frozenset({"*", "all", "any", "every", "world"})
_REASON_MAX = 1000


@dataclass(frozen=True)
class Disposition:
    character_id: str
    kind: str
    campaign_ids: tuple[str, ...]
    operations: tuple[str, ...]
    reason: str


def _characters(manifest: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {
        character["character_id"]: character
        for world in manifest["worlds"]
        for character in world["characters"]
    }


def _worlds(manifest: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {world["world_id"]: world for world in manifest["worlds"]}


def validate_dispositions(
    raw: object, manifest: Mapping[str, Any], manifest_digest: str
) -> tuple[list[Disposition], list[str]]:
    """Parse the owner's dispositions file against the manifest it adjudicates. Returns the
    dispositions and **every** problem found (sorted); the caller refuses the file when any problem
    exists. Refused: a stale manifest digest; any world-wide, bulk or wildcard form (OD-19: one entry
    per character); an unknown or non-player character; a campaign that is not on the character's
    world; an unknown operation; a missing or empty reason; duplicate entries; and any entry that
    would add a principal (C13 never widens access)."""
    problems: list[str] = []
    if not isinstance(raw, dict):
        return [], ["the dispositions file must be a JSON object"]
    for key in sorted(set(raw) - _FILE_KEYS):
        problems.append(f"bulk or world-wide form refused: top-level key {key!r}")
    if raw.get("manifest_digest") != manifest_digest:
        problems.append(
            f"stale or missing manifest digest: the file names {raw.get('manifest_digest')!r}, "
            f"the manifest is {manifest_digest}"
        )
    entries = raw.get("dispositions")
    if not isinstance(entries, list):
        problems.append("'dispositions' must be a list with one entry per character")
        return [], sorted(problems)

    characters = _characters(manifest)
    worlds = _worlds(manifest)
    seen: set[str] = set()
    parsed: list[Disposition] = []
    for index, entry in enumerate(entries):
        where = f"entry {index}"
        if not isinstance(entry, dict):
            problems.append(f"{where}: must be an object")
            continue
        for key in sorted(set(entry) - _ENTRY_KEYS):
            problems.append(f"{where}: bulk or world-wide form refused: key {key!r}")
        character_id = entry.get("character_id")
        if not isinstance(character_id, str):
            problems.append(f"{where}: bulk or wildcard form refused: one character_id string")
            continue
        where = f"entry {index} ({character_id})"
        if character_id.lower() in _WILDCARDS:
            problems.append(f"{where}: bulk or wildcard form refused")
            continue
        if character_id in seen:
            problems.append(f"{where}: duplicate entry for this character")
            continue
        seen.add(character_id)
        character = characters.get(character_id)
        if character is None:
            problems.append(f"{where}: unknown character")
            continue
        if not character["markers"]["player_character"]:
            problems.append(f"{where}: not a player character (NPCs have no legacy exception)")
        kind = entry.get("disposition")
        if kind not in DISPOSITION_KINDS:
            problems.append(f"{where}: unknown disposition {kind!r}")
            continue
        reason = entry.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            problems.append(f"{where}: a non-empty reason is required")
        elif len(reason) > _REASON_MAX:
            problems.append(f"{where}: the reason exceeds {_REASON_MAX} characters")
        campaign_ids = entry.get("campaign_ids", [])
        operations = entry.get("operations", [])
        if not isinstance(campaign_ids, list) or not all(isinstance(c, str) for c in campaign_ids):
            problems.append(f"{where}: campaign_ids must be a list of campaign ids")
            campaign_ids = []
        if not isinstance(operations, list) or not all(isinstance(o, str) for o in operations):
            problems.append(f"{where}: operations must be a list of operation codes")
            operations = []
        world = worlds[character["world_id"]]
        world_campaigns = {campaign["campaign_id"] for campaign in world["campaigns"]}
        for campaign_id in campaign_ids:
            if campaign_id.lower() in _WILDCARDS:
                problems.append(f"{where}: wildcard campaign refused: {campaign_id!r}")
            elif campaign_id not in world_campaigns:
                problems.append(f"{where}: campaign {campaign_id} is not on the character's world")
        for operation in operations:
            if operation.lower() in _WILDCARDS:
                problems.append(f"{where}: wildcard operation refused: {operation!r}")
            elif operation not in AUTHORING_OPERATIONS:
                problems.append(f"{where}: unknown operation {operation!r}")
        if len(set(campaign_ids)) != len(campaign_ids) or len(set(operations)) != len(operations):
            problems.append(f"{where}: campaigns and operations must not repeat")
        if kind == REPLACE and (not campaign_ids or not operations):
            problems.append(f"{where}: replace names at least one campaign and one operation")
        if kind in (KEEP, STEWARD_ONLY) and (campaign_ids or operations):
            problems.append(f"{where}: {kind} names no campaign or operation")
        disposition = Disposition(
            character_id=character_id,
            kind=str(kind),
            campaign_ids=tuple(sorted(campaign_ids)),
            operations=tuple(sorted(operations)),
            reason=reason if isinstance(reason, str) else "",
        )
        parsed.append(disposition)
        if not any(p.startswith(where) for p in problems):
            for action in MANIFEST_ACTIONS:
                new = new_principals(character, world, disposition, action)
                prior = prior_principals(character, action)
                if not _subset(new, prior):
                    problems.append(
                        f"{where}: would add a principal for {action} (C13 never widens)"
                    )
    return parsed, sorted(problems)


# --- The rule: prior and new principals ----------------------------------------------------------


@dataclass(frozen=True)
class Principals:
    campaigns: frozenset[str]
    future_campaigns_on_world: bool
    users: frozenset[str]


def _subset(new: Principals, prior: Principals) -> bool:
    return (
        new.campaigns <= prior.campaigns
        and (prior.future_campaigns_on_world or not new.future_campaigns_on_world)
        and new.users <= prior.users
    )


def prior_principals(character: Mapping[str, Any], action: str) -> Principals:
    entry = character["prior_access"][action]
    return Principals(
        campaigns=frozenset(entry["campaigns"]),
        future_campaigns_on_world=bool(entry["future_campaigns_on_world"]),
        users=frozenset(entry["users"]),
    )


def _stewards(world: Mapping[str, Any], action: str) -> frozenset[str]:
    capability = steward_capability(action)
    return frozenset(
        user["user_id"]
        for user in world["users"]
        if capability in user["world_capabilities"] and user["canon_edit_campaigns"]
    )


def _canon_edit_holders(world: Mapping[str, Any], campaign_ids: frozenset[str]) -> frozenset[str]:
    return frozenset(
        user["user_id"]
        for user in world["users"]
        if campaign_ids & frozenset(user["canon_edit_campaigns"])
    )


def new_principals(
    character: Mapping[str, Any],
    world: Mapping[str, Any],
    disposition: Disposition | None,
    action: str,
) -> Principals:
    """Who may perform `action` after the cutover under ADR 0021 §4.2 and §4.4 with the provisional
    mapping. No disposition, `keep` (and the `pending` exception S02 writes for every player
    character) keep the prior rule exactly; so does every NPC, and build creation (G5). `replace`
    leaves stewardship plus the named campaigns' `canon.edit` holders for the actions their named
    operations cover; `steward_only` leaves stewardship alone."""
    prior = prior_principals(character, action)
    if disposition is None or disposition.kind == KEEP or action == BUILD_CREATE:
        return prior
    covered = (
        {
            campaign
            for operation in disposition.operations
            if action in PROVISIONAL_ACTION_MAPPING.get(operation, ())
            for campaign in disposition.campaign_ids
        }
        if disposition.kind == REPLACE
        else set()
    )
    campaigns = frozenset(covered)
    return Principals(
        campaigns=campaigns,
        future_campaigns_on_world=False,
        users=_stewards(world, action) | _canon_edit_holders(world, campaigns),
    )


# --- The effective-access diff -------------------------------------------------------------------


def effective_access_diff(
    manifest: Mapping[str, Any],
    manifest_digest: str,
    dispositions: Sequence[Disposition],
    dispositions_digest: str | None,
) -> dict[str, Any]:
    """For every character: its disposition (`pending` when the owner wrote none) and, per action,
    the principals the new rule removes. A character without an entry must show no difference; with
    no dispositions at all the diff is empty for every character."""
    by_character = {d.character_id: d for d in dispositions}
    worlds = _worlds(manifest)
    rows: list[dict[str, Any]] = []
    for character_id, character in sorted(_characters(manifest).items()):
        disposition = by_character.get(character_id)
        world = worlds[character["world_id"]]
        changes = []
        for action in MANIFEST_ACTIONS:
            prior = prior_principals(character, action)
            new = new_principals(character, world, disposition, action)
            removed_campaigns = sorted(prior.campaigns - new.campaigns)
            removed_future = prior.future_campaigns_on_world and not new.future_campaigns_on_world
            removed_users = sorted(prior.users - new.users)
            if removed_campaigns or removed_future or removed_users:
                changes.append(
                    {
                        "action": action,
                        "removed_campaigns": removed_campaigns,
                        "removed_future_campaigns_on_world": removed_future,
                        "removed_users": removed_users,
                    }
                )
        rows.append(
            {
                "character_id": character_id,
                "world_id": character["world_id"],
                "disposition": disposition.kind if disposition else DISPOSITION_PENDING,
                "campaign_ids": list(disposition.campaign_ids) if disposition else [],
                "operations": list(disposition.operations) if disposition else [],
                "reason": disposition.reason if disposition else None,
                "changes": changes,
            }
        )
    return {
        "format": "p15-c13-authoring-diff/1",
        "manifest_digest": manifest_digest,
        "dispositions_digest": dispositions_digest,
        "mapping": {
            "status": MAPPING_STATUS,
            "decision": MAPPING_DECISION,
            "operations": {op: list(actions) for op, actions in PROVISIONAL_ACTION_MAPPING.items()},
        },
        "characters": rows,
        "summary": {
            "characters": len(rows),
            "with_differences": sum(1 for row in rows if row["changes"]),
            "dispositions": len(dispositions),
        },
    }


def diff_summary_text(diff: Mapping[str, Any]) -> str:
    """A short human-readable summary of a diff (ids only)."""
    lines = [
        f"Manifest {diff['manifest_digest']}; dispositions {diff['dispositions_digest']}.",
        f"Operation mapping: {diff['mapping']['status']} until {diff['mapping']['decision']} is decided.",
        f"{diff['summary']['characters']} characters, {diff['summary']['dispositions']} dispositions, "
        f"{diff['summary']['with_differences']} with differences.",
    ]
    for row in diff["characters"]:
        if not row["changes"]:
            continue
        lines.append(f"{row['character_id']} ({row['disposition']}): {row['reason']}")
        for change in row["changes"]:
            removed = list(change["removed_campaigns"])
            if change["removed_future_campaigns_on_world"]:
                removed.append("future_campaigns_on_world")
            removed.extend(f"user:{user}" for user in change["removed_users"])
            lines.append(f"  {change['action']}: removes {', '.join(removed)}")
    return "\n".join(lines) + "\n"
