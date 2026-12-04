"""Per-character authoring responsibility for player characters (ADR 0021 §4.2-§4.4, §4.9; P15-C13-S02-T03).

ADR 0021 §4.2 separates two stored concepts from one computed one:

- **Stewardship.** World authority always governs a canonical character definition, under
  ADR 0020's two-key rule (world capability plus route-campaign `canon.edit`). It is computed,
  never stored.
- **Delegations.** Rows of `character.character_authoring_delegations`, one per (character,
  campaign, operation) grant. A live delegation lets that campaign's `canon.edit` holders perform
  exactly its operation's actions on that character without the world capability (OD-C13-2).
- **Origins.** A new player character created through a campaign route by a caller without
  `world.canon.edit` records its immutable origin in `character.character_authoring_origins`
  (ADR 0021 §4.4). Until the character's first publication (its first transition to `canon`), only
  the origin campaign authors it (OD-C13-7); the canon status never returns from `canon`, so "never
  published" is exactly a status in `NEVER_PUBLISHED_STATUSES`, and nothing later recreates the rights.

ADR 0021 amendment A-1 (pre-release data is disposable) withdrew the per-character legacy
compatibility exception: a player character with no origin and no delegation is stewardship-only.
Creator, subtype, first campaign, `player_user_id` and audit are never read to infer a delegation or
an origin.

`decide_player_character_action` is the one rule. Every caller already holds the route campaign's
`canon.edit`; this module decides only what the character adds on top. It is pure: the facts are
resolved by `dnd_ai.commands.character_authoring` (under lock for a command, at the R01 final instant
for the final check, fresh for a read).
"""

import enum
import uuid
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from .content_authoring import UPDATE
from .entity_lifecycle import (
    APPROVE,
    ARCHIVE,
    CANON_APPROVED,
    CANON_DRAFT,
    CANON_PROPOSED,
    CANON_REJECTED,
    DELETE_DRAFT,
    PUBLISH,
    REJECT,
    RESTORE,
    RETURN_TO_DRAFT,
    SUBMIT_FOR_REVIEW,
    SUPERSEDE,
)
from .world_authority import WORLD_CANON_EDIT, WORLD_CANON_READ_PRIVATE, WORLD_CANON_REVIEW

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


# --- The decided rule (OD-C13-2, OD-C13-7; owner-approved 2026-12-03) -------------------------------------------

READ_PRIVATE: Final = "read_private"
"""The private side of the definition (drafts, GM notes, revisions, the lifecycle panel): a pseudo-action."""

CREATE_BUILD_WORLD_SHARED: Final = "create_build_world_shared"
"""Create a `world_shared` build of the character (P15-C14-S01-T02; ADR 0021 §5)."""

CREATE_BUILD_CAMPAIGN: Final = "create_build_campaign"
"""Create a `campaign` build of the character, visible only in the route campaign (P15-C14-S01-T02; OD-C14-1)."""

#: The world capability stewardship needs for each action (ADR 0020 D6, `dnd_ai.domain.record_authoring`).
STEWARDSHIP_CAPABILITY: Final[Mapping[str, str]] = MappingProxyType(
    {
        READ_PRIVATE: WORLD_CANON_READ_PRIVATE,
        UPDATE: WORLD_CANON_EDIT,
        SUBMIT_FOR_REVIEW: WORLD_CANON_EDIT,
        RETURN_TO_DRAFT: WORLD_CANON_EDIT,
        DELETE_DRAFT: WORLD_CANON_EDIT,
        APPROVE: WORLD_CANON_REVIEW,
        REJECT: WORLD_CANON_REVIEW,
        PUBLISH: WORLD_CANON_REVIEW,
        SUPERSEDE: WORLD_CANON_REVIEW,
        ARCHIVE: WORLD_CANON_REVIEW,
        RESTORE: WORLD_CANON_REVIEW,
        CREATE_BUILD_WORLD_SHARED: WORLD_CANON_EDIT,
        CREATE_BUILD_CAMPAIGN: WORLD_CANON_EDIT,
    }
)
ACTIONS: Final[frozenset[str]] = frozenset(STEWARDSHIP_CAPABILITY)

#: OD-C13-2: the actions each delegated operation allows. `supersede` and `delete_draft` are stewardship only, and so
#: is a `world_shared` build; `build_create_campaign_scoped` allows a `campaign` build (P15-C14-S01-T02). Any live
#: delegation also allows the private read.
OPERATION_ACTIONS: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {
        IDENTITY_EDIT: frozenset({UPDATE}),
        LIFECYCLE_SUBMIT: frozenset({SUBMIT_FOR_REVIEW, RETURN_TO_DRAFT}),
        LIFECYCLE_PUBLISH: frozenset({APPROVE, REJECT, PUBLISH}),
        LIFECYCLE_ARCHIVE_RESTORE: frozenset({ARCHIVE, RESTORE}),
        BUILD_CREATE_CAMPAIGN_SCOPED: frozenset({CREATE_BUILD_CAMPAIGN}),
    }
)

#: ADR §4.4, OD-C13-7 and OD-C14-1: what the origin campaign may do before first publication (`update` only while
#: `draft`; a `campaign` build at any never-published status, subject to the command's active-lifecycle rule).
ORIGIN_ACTIONS: Final[frozenset[str]] = frozenset(
    {READ_PRIVATE, UPDATE, SUBMIT_FOR_REVIEW, RETURN_TO_DRAFT, DELETE_DRAFT, CREATE_BUILD_CAMPAIGN}
)

#: ADR §4.4: what a steward acting through **another** campaign may do to a never-published originated character, and
#: only once it is submitted ("world reviewers see it under the existing lifecycle review rules once it is submitted";
#: "other campaigns on the world neither see nor edit it"). Publication itself is stewardship.
SUBMITTED_REVIEW_ACTIONS: Final[frozenset[str]] = frozenset(
    {READ_PRIVATE, APPROVE, REJECT, PUBLISH}
)

#: The canon statuses of a character that has never been published. The lifecycle never returns `canon` to any of them.
NEVER_PUBLISHED_STATUSES: Final[frozenset[str]] = frozenset(
    {CANON_DRAFT, CANON_PROPOSED, CANON_APPROVED, CANON_REJECTED}
)


class Decision(enum.Enum):
    """`ALLOW`; `DENY` (403 `world_authority_required`, the response a caller without the capability gets for any
    id); `HIDDEN` (404, the response a caller with the capability gets for an unknown id)."""

    ALLOW = "allow"
    DENY = "deny"
    HIDDEN = "hidden"


def never_published(canon_status: str | None) -> bool:
    """`None` is a row that no longer exists: only a draft or rejected record is ever physically deleted."""
    return canon_status is None or canon_status in NEVER_PUBLISHED_STATUSES


def decide_player_character_action(
    action: str,
    *,
    route_campaign_id: uuid.UUID,
    world_capabilities: frozenset[str],
    live_operations: frozenset[str],
    origin_campaign_id: uuid.UUID | None,
    canon_status: str | None,
) -> Decision:
    """Whether a caller who holds the route campaign's `canon.edit` may perform `action` on one player character.

    - **Origin, before first publication.** The origin campaign holds `ORIGIN_ACTIONS` (`update` while `draft`);
      stewardship through that campaign holds everything else. Through another campaign the character is hidden
      until submitted, and then only a steward's `SUBMITTED_REVIEW_ACTIONS` apply. A delegation is inert.
    - **Otherwise** (published, or no origin): stewardship (the action's world capability), or a live delegation
      to the route campaign whose operation covers the action; any live delegation allows the private read.

    Raises `KeyError` for an action outside `ACTIONS`."""
    capability = STEWARDSHIP_CAPABILITY[action]
    steward = capability in world_capabilities
    if origin_campaign_id is not None and never_published(canon_status):
        if origin_campaign_id == route_campaign_id:
            if action in ORIGIN_ACTIONS and (action != UPDATE or canon_status == CANON_DRAFT):
                return Decision.ALLOW
            return Decision.ALLOW if steward else Decision.DENY
        submitted = canon_status is not None and canon_status != CANON_DRAFT
        if not (submitted and WORLD_CANON_READ_PRIVATE in world_capabilities):
            return Decision.HIDDEN if steward else Decision.DENY
        return Decision.ALLOW if steward and action in SUBMITTED_REVIEW_ACTIONS else Decision.DENY
    if steward:
        return Decision.ALLOW
    if action == READ_PRIVATE:
        return Decision.ALLOW if live_operations else Decision.DENY
    if any(action in OPERATION_ACTIONS[operation] for operation in live_operations):
        return Decision.ALLOW
    return Decision.DENY


def decide_across(
    action: str,
    *,
    route_campaign_id: uuid.UUID,
    world_capabilities: frozenset[str],
    live_operations: frozenset[str],
    origin_campaign_id: uuid.UUID | None,
    statuses: tuple[str | None, ...],
) -> Decision:
    """The decision at every given canon status (the one captured under the character's lock, then the final
    instant's): `ALLOW` only when every status allows, else the first refusal. A later status can therefore only
    narrow the decision: a request's own write never authorizes it."""
    for status in statuses:
        decision = decide_player_character_action(
            action,
            route_campaign_id=route_campaign_id,
            world_capabilities=world_capabilities,
            live_operations=live_operations,
            origin_campaign_id=origin_campaign_id,
            canon_status=status,
        )
        if decision is not Decision.ALLOW:
            return decision
    return Decision.ALLOW


def allowed_actions(
    *,
    route_campaign_id: uuid.UUID,
    world_capabilities: frozenset[str],
    live_operations: frozenset[str],
    origin_campaign_id: uuid.UUID | None,
    canon_status: str | None,
) -> frozenset[str]:
    """Every action `decide_player_character_action` allows: the per-character portal eligibility."""
    return frozenset(
        action
        for action in ACTIONS
        if decide_player_character_action(
            action,
            route_campaign_id=route_campaign_id,
            world_capabilities=world_capabilities,
            live_operations=live_operations,
            origin_campaign_id=origin_campaign_id,
            canon_status=canon_status,
        )
        is Decision.ALLOW
    )
