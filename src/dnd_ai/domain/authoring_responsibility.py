"""Vocabulary of per-character authoring responsibility (ADR 0021 §4.2; P15-C13-S01-T01, P15-C13-S02-T01).

ADR 0021 §4.2 separates two stored concepts from one computed one:

- **Stewardship.** World authority always governs a canonical character definition, under
  ADR 0020's two-key rule (world capability plus route-campaign `canon.edit`). It is computed,
  never stored.
- **Delegations.** Rows of `character.character_authoring_delegations`, one per (character,
  campaign, operation) grant. A delegation lets that campaign's `canon.edit` holders perform
  exactly its operation on that character without the world capability.
- **Origins.** A new player character created through a campaign route by a caller without the
  world capability records its immutable origin in `character.character_authoring_origins`
  (ADR 0021 §4.4).

ADR 0021 amendment A-1 (pre-release data is disposable) withdrew the per-character legacy
compatibility exception, its dispositions and the effective-access manifest; revision 154 dropped
their tables.

**Nothing here authorizes anything.** The module holds only the operation codes revision 153 seeds
into `character.authoring_operations`. Until the P15-C13-S02 cutover, ADR 0020 decision 6 governs
authoring unchanged, and no command, query or API reads the responsibility tables to decide access
(pinned by `tests/unit/test_authoring_responsibility_not_consulted.py`). Creator, subtype, first
campaign, `player_user_id` and audit are never read to infer a delegation or an origin.
"""

from typing import Final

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
