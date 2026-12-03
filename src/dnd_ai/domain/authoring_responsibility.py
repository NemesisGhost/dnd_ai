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
a manifest. T02's first commit adds the manifest's operation list and its canonical digest; the
dispositions, their validation and the diff follow in the second. Only the read-only manifest tooling uses it (`queries/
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
from typing import Final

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

# --- Canonical JSON and digests ------------------------------------------------------------------


def canonical_json(value: object) -> bytes:
    """The one serialization every digest covers: sorted keys, no whitespace, ASCII only."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def content_digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value)).hexdigest()
