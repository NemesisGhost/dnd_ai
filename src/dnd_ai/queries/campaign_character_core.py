"""Campaign-keyed character core: the route campaign's own row, and its active build (P15-C17-S01-T01, staged).

Plan: docs/delivery/p15-c17-character-core-cutover-plan.md §3.2 and §6.1; ADR 0021 §3.4, §3.5 and §3.7, amendment A-1;
the C15 initialization contract (p15-c15-campaign-state-staging-plan.md §3.3).

Character-core state (hit points, temporary hit points, exhaustion, death saves, initiative, transformation and the
active build) is kept per campaign in `campaign.campaign_character_state`, keyed `(campaign_id, character_id)` (OD-1).
This module reads exactly that one row:

- **Initialized** means the campaign's row exists. Its values are authoritative, including
  `character_build_id IS NULL` ("explicitly no active build").
- **Uninitialized** means no row: `read_campaign_character_core` returns `None`.
- **Nothing else is consulted, for any caller.** Not the legacy timeline-keyed `campaign.character_state` row, not
  another campaign's row on the same timeline, not an ancestor timeline's row or events, and no inferred default
  (A-1; ADR §3.4, T24). There is no GM-only fallback.

**Staged.** No command, query, route or script imports this module until the G1 switch (S01-T02); the staging guard
(`tests/unit/test_campaign_state_staged_only.py`) enforces it. Authorization is the caller's: each route's
authorization, visibility and player-character gates run before any read here, so an unauthorized caller never
learns whether a row exists.
"""

import uuid
from dataclasses import dataclass
from typing import Final, Literal

from sqlalchemy import Connection, text

from ..domain.character_builds import BUILD_SCOPE_CAMPAIGN, BUILD_SCOPE_WORLD_SHARED

#: The active-build outcomes (plan §3.2). Only `usable` names a build; every other status reads as no active build.
ActiveBuildStatus = Literal["usable", "none", "incompatible_ruleset_version", "out_of_scope"]
ACTIVE_BUILD_USABLE: Final = "usable"
ACTIVE_BUILD_NONE: Final = "none"
#: Defensive: the row's build is not of the campaign's pinned ruleset version. No command can produce it under A-1
#: with lineage disabled (activation's X4 refuses it); only an administrator statement can, such as a pin change.
ACTIVE_BUILD_INCOMPATIBLE_RULESET_VERSION: Final = "incompatible_ruleset_version"
#: Defensive: the row's build is another campaign's `campaign` build. No command can produce it (activation finds
#: only `world_shared` builds and the route campaign's own); only an administrator statement can.
ACTIVE_BUILD_OUT_OF_SCOPE: Final = "out_of_scope"


@dataclass(frozen=True)
class CampaignCharacterCore:
    """The campaign's `campaign_character_state` row. `last_event_id` is this campaign's own token (E1)."""

    campaign_id: uuid.UUID
    timeline_id: uuid.UUID
    character_id: uuid.UUID
    current_hit_points: int
    maximum_hit_points: int
    temporary_hit_points: int
    exhaustion_level: int
    death_save_successes: int
    death_save_failures: int
    initiative: int | None
    transformed_into_id: uuid.UUID | None
    character_build_id: uuid.UUID | None
    last_event_id: uuid.UUID | None


@dataclass(frozen=True)
class ActiveBuildResolution:
    """`character_build_id` is set only when `status` is `usable`: a non-usable build is never offered as active."""

    status: ActiveBuildStatus
    character_build_id: uuid.UUID | None = None


def read_campaign_character_core(
    connection: Connection, *, campaign_id: uuid.UUID, character_id: uuid.UUID
) -> CampaignCharacterCore | None:
    """The campaign's own row for the character, or `None` when the character is uninitialized in this campaign."""
    row = (
        connection.execute(
            text("""
                SELECT campaign_id, timeline_id, character_id, current_hit_points, maximum_hit_points,
                       temporary_hit_points, exhaustion_level, death_save_successes, death_save_failures,
                       initiative, transformed_into_id, character_build_id, last_event_id
                FROM campaign.campaign_character_state
                WHERE campaign_id = :campaign AND character_id = :character
            """),
            {"campaign": campaign_id, "character": character_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    return CampaignCharacterCore(**dict(row))


def resolve_campaign_active_build(
    connection: Connection, *, campaign_id: uuid.UUID, character_id: uuid.UUID
) -> ActiveBuildResolution:
    """The campaign's active build for the character, re-checked against scope and the campaign's ruleset pin.

    - `none`: no row (uninitialized), or the row's `character_build_id IS NULL`.
    - `usable`: the row's build is `world_shared`, or a `campaign` build whose origin is this campaign, and its
      version equals the campaign's pin.
    - `out_of_scope`: the build is another campaign's `campaign` build. Checked before the version, as activation
      answers an unknown build before X4.
    - `incompatible_ruleset_version`: the build's version differs from the campaign's pin.
    """
    core = read_campaign_character_core(
        connection, campaign_id=campaign_id, character_id=character_id
    )
    if core is None or core.character_build_id is None:
        return ActiveBuildResolution(status=ACTIVE_BUILD_NONE)
    build = connection.execute(
        text("""
            SELECT s.code AS build_scope, b.origin_campaign_id, b.ruleset_version_id,
                   c.ruleset_version_id AS pinned_version_id
            FROM character.character_builds b
            JOIN character.build_scopes s ON s.build_scope_id = b.build_scope_id
            CROSS JOIN campaign.campaigns c
            WHERE b.character_build_id = :build AND c.campaign_id = :campaign
        """),
        {"build": core.character_build_id, "campaign": campaign_id},
    ).one()
    in_scope = build.build_scope == BUILD_SCOPE_WORLD_SHARED or (
        build.build_scope == BUILD_SCOPE_CAMPAIGN and build.origin_campaign_id == campaign_id
    )
    if not in_scope:
        return ActiveBuildResolution(status=ACTIVE_BUILD_OUT_OF_SCOPE)
    if build.ruleset_version_id != build.pinned_version_id:
        return ActiveBuildResolution(status=ACTIVE_BUILD_INCOMPATIBLE_RULESET_VERSION)
    return ActiveBuildResolution(
        status=ACTIVE_BUILD_USABLE, character_build_id=core.character_build_id
    )
