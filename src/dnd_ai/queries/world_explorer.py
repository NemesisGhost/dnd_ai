"""Audience-filtered browse/search/detail reads for the Phase 13D World
Explorer screen (docs/reference/portal-behavior.md §5.4, docs/api/READ_API.md
§3/§9).

Every existing world read in this codebase is a single-resource "get by
id" (`dnd_ai.queries.dungeon`/`.character`/`.organization`/`.relationship`);
none can *enumerate* or *search*. This module adds exactly the enumeration
and search the World Explorer needs, plus typed detail views for the three
entity-rooted categories that had no detail route at all
(`world.religions`, `world.item_instances`, `narrative.events`) and for a
non-dungeon `world.locations` row. Character, organization, relationship,
and dungeon-area detail already exist and are reused unchanged (their
routes gain a targeted-deny check for list/detail agreement — see
`dnd_ai.api.world_explorer`).

## Visibility model (owner decision, 2026-09-09)

The schema has **no entity-level discovery/knowledge gating** for world
locations, organizations, items, historical events, relationships, or
religions — discovery state exists only for dungeon structural children
(`is_hidden` + `knowledge.party_discoveries`) and `knowledge.knowledge_items`
(the Knowledge screen's own domain). So World Explorer visibility
deliberately **mirrors what the existing single-resource detail endpoints
already disclose**, rather than inventing a speculative discovery
mechanism:

- **Baseline** for every category is the `campaign.view` role capability
  already required to reach any of these routes.
- **Per-resource `campaign.view` deny** (`security.resource_grants`,
  `entity_id` target — resolved by the caller via
  `AccessContext.resource_grant_targets("campaign.view", "entity_id")`)
  removes a specific entity from *both* the list and its own detail route,
  the same deny-overrides-baseline precedence
  `dnd_ai.queries.quest`/`.session` already apply for their own targets.
  There is no `allowed` counterpart: baseline visibility is already `True`
  for every `campaign.view` holder, so there is no default-hidden state
  for an explicit allow to add back (same reasoning
  `list_campaign_quests`/`list_campaign_sessions` document).
- **GM-only *fields*** (e.g. `world.organizations.internal_description`,
  `campaign.relationship_state` subjective rows) stay gated by `canon.edit`
  inside the reused detail queries — unchanged.
- **Characters** (NPCs and player characters) are the one category with a
  stricter existing gate: the character-relationship capability tiers this
  codebase's own seed data already defines
  (`character.discover`/`.view_summary`/`.view_full`, or `canon.edit`).
  A character appears in the World Explorer only when the caller holds one
  of those for it — campaign-wide (a role capability) or per-character (a
  `security.membership_character_relationships` row, or a
  `security.resource_grants` allow), minus any per-character deny. See
  `dnd_ai.api.world_explorer.resolve_world_character_visibility`.
- **Events** additionally honor `narrative.events` timeline scope and the
  `draft`/`voided` status split `dnd_ai.queries.summary` already
  established: a `voided` event is never listed for anyone; a `draft`
  event only for a `canon.edit` caller (or one holding a `canon.edit`
  allow targeting that `event_id`), never for a plain `campaign.view`
  member.

All filtering happens **in SQL, before pagination and before the response
is built** — no route ever fetches unfiltered rows and hides them
afterward. An inaccessible or nonexistent detail resource raises the same
fixed, non-disclosing `WorldResourceNotFoundError` (mapped to the
repository's standard 404), so "doesn't exist", "different world",
"different timeline" (events), and "denied to you" are indistinguishable.

## Ordering and pagination

Entity-rooted browse results are ordered `(lower(canonical_name),
entity_id)` — deterministic, stable across inserts/deletes, and the exact
keyset the opaque `dnd_ai.api.pagination` cursor carries. Relationships
(not entity-rooted, no name) order by `relationship_id` alone. No total
count is computed for any browse result (docs/reference/portal-behavior.md §9).

`world.relationships` (list and detail) is returned only when *every*
participant is independently discoverable by the caller under the rules
above — `_entity_discoverable_expr` / `discoverable_entity_ids`, the same
predicate `search_world_entities` applies. A relationship with any
`campaign.view`-denied, undiscoverable-character, cross-world/wrong-
timeline-event, `voided`/unauthorized-`draft`-event, or
non-browsable-type participant is suppressed whole — never returned with
the inaccessible id redacted or the edge partly shown, and never in a way
that reveals a relationship or participant was filtered (Issue 1). The
list applies this in SQL before `LIMIT` so pagination stays exact; detail
raises the standard non-disclosing 404. `world.relationships` itself has
no `security.resource_grants` target column, so suppression is entirely
participant-driven.

This module is framework-free and performs no authorization of its own:
every visibility parameter (`campaign_view_denied_entity_ids`,
`character_*`, `include_draft_events`, ...) must already be an authorized,
resolved decision by the time it reaches here — the same split every other
query module in this package follows.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field

from sqlalchemy import Connection, text

from dnd_ai.domain.errors import DomainAuthorizationError

from .campaign_clock import world_time_point
from .effect_disclosure import CAMPAIGN_PARAM, event_visible_sql
from .pc_visibility import PcGate, pc_gate_params, pc_gate_sql
from .timeline_history import inherited_sql, timeline_history_sql

# ---------------------------------------------------------------------------
# Category vocabulary
# ---------------------------------------------------------------------------

# The World Explorer's browsable categories -> the `core.entity_types.code`
# values that belong to each. Every code here is a real seeded row
# (`database/seeds`/migration 004+); a category maps to the CTI leaf types
# that share one browse/detail treatment. `relationship` is deliberately
# absent — `world.relationships` is not entity-rooted and has its own
# dedicated list function below.
WORLD_CATEGORY_TYPE_CODES: dict[str, tuple[str, ...]] = {
    "location": (
        "location",
        "settlement",
        "building",
        "dungeon",
        "dungeon_area",
        "plane",
        "continent",
        "nation",
        "region",
        "district",
        "geographic_feature",
        "realm",
    ),
    "character": ("character", "npc", "player_character"),
    "organization": (
        "organization",
        "business",
        "government",
        "religious_organization",
        "military_unit",
        "political_faction",
    ),
    "religion": ("religion",),
    "item": ("item_instance",),
    "event": ("event",),
}

WORLD_CATEGORIES: tuple[str, ...] = tuple(WORLD_CATEGORY_TYPE_CODES)

_CHARACTER_TYPE_CODES: tuple[str, ...] = WORLD_CATEGORY_TYPE_CODES["character"]

# The entity-code -> category reverse map, for tagging a result row.
_TYPE_CODE_TO_CATEGORY: dict[str, str] = {
    code: category for category, codes in WORLD_CATEGORY_TYPE_CODES.items() for code in codes
}


def world_category_for_type_code(entity_type_code: str) -> str | None:
    """The World Explorer category an entity type browses under, or `None`
    for a type with no World Explorer surface (a quest, a knowledge item)."""
    return _TYPE_CODE_TO_CATEGORY.get(entity_type_code)


# Cursor keyset names (bind a cursor to the endpoint family that issued it
# — see `dnd_ai.api.pagination`).
ENTITY_SEARCH_KEYSET = "world_entities"
RELATIONSHIP_KEYSET = "world_relationships"
LOCATION_CHILDREN_KEYSET = "world_location_children"


class WorldResourceNotFoundError(DomainAuthorizationError):
    """Raised by every `get_*_view` in this module for a nonexistent
    resource, one in a different world (or, for an event, a different
    timeline) than the caller's own, or one removed by a targeted
    `campaign.view` deny — all identically, so a caller can never
    distinguish which applied (docs/architecture/DATABASE_MODEL.md §19.7,
    the same reasoning `dnd_ai.queries.dungeon.DungeonAreaNotFoundError`
    and the quest/session detail routes already apply). The supplied ids
    appear only in the constructor's `detail` (`str(self)`), never in
    `safe_message`."""


# ---------------------------------------------------------------------------
# Character-visibility parameter bundle
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CharacterVisibility:
    """The already-resolved answer to "which characters may this caller
    discover in the World Explorer" — computed once per request by
    `dnd_ai.api.world_explorer.resolve_world_character_visibility` from the
    caller's `AccessContext`, then pushed into SQL so character rows are
    filtered before pagination.

    `discover_all` is `True` when the caller holds any of
    `character.discover`/`.view_summary`/`.view_full`/`canon.edit` as a
    *baseline* (role) capability — it can then see every character in the
    world except those in `force_hidden`. `force_visible`/`force_hidden`
    carry the per-character resolution for every character the caller has
    an explicit relationship or resource grant for (deny-overrides-allow-
    overrides-baseline already applied per capability): a character in
    `force_visible` is shown regardless of `discover_all`, one in
    `force_hidden` is hidden regardless of it.
    """

    discover_all: bool
    force_visible: frozenset[uuid.UUID] = field(default_factory=frozenset)
    force_hidden: frozenset[uuid.UUID] = field(default_factory=frozenset)
    # D5-c (P03-A A3b): the caller's revelation-only characters, whose summary is the latest
    # deliberately released one in `campaign_id`, never the canonical `core.entities.summary`.
    released_summary_ids: frozenset[uuid.UUID] = field(default_factory=frozenset)
    campaign_id: uuid.UUID | None = None


# ---------------------------------------------------------------------------
# Unified entity search / browse
# ---------------------------------------------------------------------------


# `core.entities.canonical_name` is up to 500 characters (migration 004's
# `ck_entities_canonical_name_length`); a name of non-ASCII characters
# escapes to ~6 bytes each in the opaque `dnd_ai.api.pagination` cursor,
# so carrying a whole name could push the encoded cursor past that
# module's size bound. Search therefore sorts by, and carries in the
# cursor, only a bounded lower-cased prefix of the name. `(prefix,
# entity_id)` is still a strict total order — `entity_id` is unique — so
# keyset paging over it never skips or repeats a row; the SQL computes the
# prefix (`lower(left(canonical_name, N))`) and it is echoed back verbatim
# so the value compared on the next request is exactly what the previous
# page emitted. (The same treatment `dnd_ai.queries.knowledge_browse`
# applies to its statement sort key.)
_NAME_SORT_PREFIX = 200


@dataclass(frozen=True)
class WorldEntityCard:
    """One compact, uniform search/browse result — enough to render a card
    and link to the typed detail route, nothing sensitive. `name`/`summary`
    are `core.entities` fields a `campaign.view` caller is already entitled
    to for any entity that survived the visibility filter.

    `name_sort` is the bounded, case-folded ordering key the SQL produced
    for this row — the value the pagination cursor carries, never
    recomputed in Python (see `_NAME_SORT_PREFIX`)."""

    entity_id: uuid.UUID
    category: str
    entity_type_code: str
    name: str
    summary: str | None
    name_sort: str
    canon_status: str
    lifecycle_status: str


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# The visibility/search filter shared by the result list and the category
# counts, so a count can never disagree with the rows it counts. Callers bind
# the parameters built by `_search_params`.
# The summary the caller is entitled to see (D5-c, P03-A A3b): for a character the caller reaches
# only through a revelation, the latest release's `public_summary` (NULL when that release has
# none, or none exists), never the canonical `core.entities.summary`; for everything else the
# canonical summary. Used for the card, the search match and so the counts, from one definition.
_PROJECTED_SUMMARY_SQL = (
    "CASE WHEN e.entity_id = ANY(CAST(:released_summary_ids AS uuid[])) "
    "THEN latest.public_summary ELSE e.summary END"
)

_VISIBLE_ENTITIES_SQL = f"""
FROM core.entities e
JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
JOIN core.lifecycle_statuses lst ON lst.lifecycle_status_id = e.lifecycle_status_id
LEFT JOIN narrative.events ev ON ev.event_id = e.entity_id
LEFT JOIN narrative.event_statuses es
       ON es.event_status_id = ev.event_status_id
LEFT JOIN LATERAL (
    SELECT r.public_summary
    FROM campaign.character_public_profiles p
    JOIN campaign.character_public_profile_releases r
      ON r.character_public_profile_id = p.character_public_profile_id
    WHERE e.entity_id = ANY(CAST(:released_summary_ids AS uuid[]))
      AND p.campaign_id = CAST(:released_campaign_id AS uuid)
      AND p.character_id = e.entity_id
    ORDER BY r.version_number DESC
    LIMIT 1
) latest ON TRUE
WHERE e.world_id = :world_id
  AND et.code = ANY(CAST(:type_codes AS text[]))
  AND (
        CAST(:like_pattern AS text) IS NULL
        OR e.canonical_name ILIKE CAST(:like_pattern AS text) ESCAPE '\\'
        OR ({_PROJECTED_SUMMARY_SQL}) ILIKE CAST(:like_pattern AS text) ESCAPE '\\'
      )
  AND NOT (e.entity_id = ANY(CAST(:cv_denied AS uuid[])))
  AND NOT {pc_gate_sql(e="e", et="et")}
  AND (CAST(:canon_statuses AS text[]) IS NULL
       OR cs.code = ANY(CAST(:canon_statuses AS text[])))
  AND (
    CASE
      WHEN et.code = ANY(CAST(:character_codes AS text[])) THEN
        (CAST(:discover_all AS boolean)
         AND NOT (e.entity_id = ANY(CAST(:char_hidden AS uuid[]))))
        OR e.entity_id = ANY(CAST(:char_visible AS uuid[]))
      WHEN et.code = 'event' THEN
        ev.event_id IS NOT NULL
        AND {timeline_history_sql("ev", "es", "timeline_id")}
        AND {event_visible_sql("ev")}
        AND es.code <> 'voided'
        AND (
          es.code <> 'draft'
          OR (
            NOT (e.entity_id = ANY(CAST(:draft_denied AS uuid[])))
            AND (
              CAST(:include_draft AS boolean)
              OR e.entity_id = ANY(CAST(:draft_allowed AS uuid[]))
            )
          )
        )
      ELSE TRUE
    END
  )
"""


def _search_params(
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    category_type_codes: Sequence[str],
    query_text: str | None,
    campaign_view_denied_entity_ids: frozenset[uuid.UUID],
    character_visibility: CharacterVisibility,
    include_draft_events: bool,
    draft_event_allowed_ids: frozenset[uuid.UUID],
    draft_event_denied_ids: frozenset[uuid.UUID],
    canon_status_codes: Sequence[str] | None,
    pc_gate: PcGate | None = None,
) -> dict[str, object]:
    return {
        **pc_gate_params(pc_gate),
        "world_id": world_id,
        "timeline_id": timeline_id,
        "type_codes": list(category_type_codes),
        "character_codes": list(_CHARACTER_TYPE_CODES),
        "like_pattern": f"%{_escape_like(query_text)}%" if query_text else None,
        "cv_denied": list(campaign_view_denied_entity_ids),
        "discover_all": character_visibility.discover_all,
        "char_visible": list(character_visibility.force_visible),
        "char_hidden": list(character_visibility.force_hidden),
        "released_summary_ids": list(character_visibility.released_summary_ids),
        "released_campaign_id": character_visibility.campaign_id,
        "include_draft": include_draft_events,
        "draft_allowed": list(draft_event_allowed_ids),
        "draft_denied": list(draft_event_denied_ids),
        "canon_statuses": list(canon_status_codes) if canon_status_codes else None,
        # P15-C16-S02-T02: events are filtered by the origin-aware disclosure rule for the route campaign.
        CAMPAIGN_PARAM: character_visibility.campaign_id,
    }


def count_world_entities(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    category_type_codes: Sequence[str],
    query_text: str | None,
    campaign_view_denied_entity_ids: frozenset[uuid.UUID],
    character_visibility: CharacterVisibility,
    include_draft_events: bool,
    draft_event_allowed_ids: frozenset[uuid.UUID],
    draft_event_denied_ids: frozenset[uuid.UUID],
    canon_status_codes: Sequence[str] | None = None,
    pc_gate: PcGate | None = None,
) -> dict[str, int]:
    """The complete number of entities `search_world_entities` would list over
    every page, per World category (a category with none is `0`). It applies
    the identical visibility and search filter (one shared SQL fragment) and
    never looks at a cursor, so the counts are authorized totals."""
    params = _search_params(
        world_id=world_id,
        timeline_id=timeline_id,
        category_type_codes=category_type_codes,
        query_text=query_text,
        campaign_view_denied_entity_ids=campaign_view_denied_entity_ids,
        character_visibility=character_visibility,
        include_draft_events=include_draft_events,
        draft_event_allowed_ids=draft_event_allowed_ids,
        draft_event_denied_ids=draft_event_denied_ids,
        canon_status_codes=canon_status_codes,
        pc_gate=pc_gate,
    )
    rows = connection.execute(
        text(f"""
            SELECT et.code AS entity_type_code, count(*) AS total
            {_VISIBLE_ENTITIES_SQL}
            GROUP BY et.code
        """),
        params,
    ).mappings()
    counts = dict.fromkeys(WORLD_CATEGORY_TYPE_CODES, 0)
    for row in rows:
        counts[_TYPE_CODE_TO_CATEGORY[row["entity_type_code"]]] += int(row["total"])
    return counts


def search_world_entities(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    category_type_codes: Sequence[str],
    query_text: str | None,
    campaign_view_denied_entity_ids: frozenset[uuid.UUID],
    character_visibility: CharacterVisibility,
    include_draft_events: bool,
    draft_event_allowed_ids: frozenset[uuid.UUID],
    draft_event_denied_ids: frozenset[uuid.UUID],
    limit: int,
    after_name: str | None,
    after_entity_id: uuid.UUID | None,
    canon_status_codes: Sequence[str] | None = None,
    pc_gate: PcGate | None = None,
) -> tuple[WorldEntityCard, ...]:
    """Up to `limit + 1` visible world entities of the requested categories,
    ordered `(lower(left(canonical_name, N)), entity_id)` — a bounded name
    prefix (`_NAME_SORT_PREFIX`) plus the unique entity id, a strict total
    order that keeps the pagination cursor small regardless of name length.
    The caller passes `limit + 1` and uses the presence of the extra row as
    the "has next page" signal (`dnd_ai.api.pagination.build_page`).

    `after_name`/`after_entity_id` are the keyset from the previous page's
    last row (both `None` on the first page). `query_text`, when set, is a
    bounded case-insensitive substring match over `canonical_name` and
    `summary` only — never over `core.entity_names` aliases, some of which
    (`secret`, `mistaken`) would themselves be a disclosure.
    """
    params = _search_params(
        world_id=world_id,
        timeline_id=timeline_id,
        category_type_codes=category_type_codes,
        query_text=query_text,
        campaign_view_denied_entity_ids=campaign_view_denied_entity_ids,
        character_visibility=character_visibility,
        include_draft_events=include_draft_events,
        draft_event_allowed_ids=draft_event_allowed_ids,
        draft_event_denied_ids=draft_event_denied_ids,
        canon_status_codes=canon_status_codes,
        pc_gate=pc_gate,
    )
    params.update(
        {
            "limit_plus_one": limit + 1,
            "after_name": after_name,
            "after_entity_id": after_entity_id,
            "has_cursor": after_name is not None and after_entity_id is not None,
        }
    )

    rows = connection.execute(
        text(f"""
            SELECT e.entity_id, e.canonical_name, {_PROJECTED_SUMMARY_SQL} AS shown_summary,
                   et.code AS entity_type_code,
                   lower(left(e.canonical_name, {_NAME_SORT_PREFIX})) AS name_sort,
                   cs.code AS canon_status, lst.code AS lifecycle_status
            {_VISIBLE_ENTITIES_SQL}
              AND (
                    NOT CAST(:has_cursor AS boolean)
                    OR (lower(left(e.canonical_name, {_NAME_SORT_PREFIX})), e.entity_id)
                       > (CAST(:after_name AS text), CAST(:after_entity_id AS uuid))
                  )
            ORDER BY lower(left(e.canonical_name, {_NAME_SORT_PREFIX})), e.entity_id
            LIMIT :limit_plus_one
        """),
        params,
    ).mappings()

    return tuple(
        WorldEntityCard(
            entity_id=row["entity_id"],
            category=_TYPE_CODE_TO_CATEGORY[row["entity_type_code"]],
            entity_type_code=row["entity_type_code"],
            name=row["canonical_name"],
            summary=row["shown_summary"],
            name_sort=row["name_sort"],
            canon_status=row["canon_status"],
            lifecycle_status=row["lifecycle_status"],
        )
        for row in rows
    )


# ---------------------------------------------------------------------------
# Shared entity-discoverability rule (Issue 1 — related-resource disclosure)
# ---------------------------------------------------------------------------

# Every `core.entity_types.code` that belongs to a browsable World Explorer
# category. An entity of any *other* type (a quest, a knowledge item, an
# interaction, ...) has no World Explorer surface at all and is treated as
# not-discoverable when it appears as a related resource — the conservative
# choice, so a relationship never leaks an id the audience has no route to.
_BROWSABLE_TYPE_CODES: tuple[str, ...] = tuple(_TYPE_CODE_TO_CATEGORY)


@dataclass(frozen=True)
class WorldEntityVisibility:
    """Everything the discoverability rule needs, resolved once from the
    caller's `AccessContext` (`dnd_ai.api.world_explorer.
    resolve_world_entity_visibility`) and reused wherever a *related*
    resource id might otherwise be disclosed — the relationship list and
    detail (Issue 1). It carries the identical inputs
    `search_world_entities` already applies, so "may I see this entity in
    /world/search" and "may this relationship name this participant" can
    never disagree."""

    campaign_view_denied_entity_ids: frozenset[uuid.UUID]
    character_visibility: CharacterVisibility
    include_draft_events: bool
    draft_event_allowed_ids: frozenset[uuid.UUID]
    draft_event_denied_ids: frozenset[uuid.UUID]
    #: P15-C13-S02-T03 correction F-3/C-3: the caller's player-character visibility, decided inside each statement
    #: that embeds `_entity_discoverable_expr` (`dnd_ai.queries.pc_visibility`). `None` only without a campaign.
    pc_gate: PcGate | None = None


# A SQL boolean that is TRUE exactly when the entity joined as `{e}` (with
# its `core.entity_types` row `{et}` and its LEFT-JOINed `narrative.events`
# `{ev}` / `narrative.event_statuses` `{es}` rows) is discoverable by the
# caller under `search_world_entities`'s own rules: a browsable type in the
# caller's world, not `campaign.view`-denied, characters gated by the
# discover tiers, events in the timeline's history (its own, and its ancestors'
# through the branch point: `timeline_history_sql`) with the draft/voided split. Kept
# byte-for-byte aligned with `search_world_entities`'s WHERE clause.
def _entity_discoverable_expr(*, e: str, et: str, ev: str, es: str) -> str:
    return f"""(
        {e}.world_id = :disc_world_id
        AND {et}.code = ANY(CAST(:disc_browsable_codes AS text[]))
        AND NOT ({e}.entity_id = ANY(CAST(:disc_cv_denied AS uuid[])))
        AND NOT {pc_gate_sql(e=e, et=et)}
        AND (
          CASE
            WHEN {et}.code = ANY(CAST(:disc_character_codes AS text[])) THEN
              (CAST(:disc_discover_all AS boolean)
               AND NOT ({e}.entity_id = ANY(CAST(:disc_char_hidden AS uuid[]))))
              OR {e}.entity_id = ANY(CAST(:disc_char_visible AS uuid[]))
            WHEN {et}.code = 'event' THEN
              {ev}.event_id IS NOT NULL
              AND {timeline_history_sql(ev, es, "disc_timeline_id")}
              AND {event_visible_sql(ev)}
              AND {es}.code <> 'voided'
              AND (
                {es}.code <> 'draft'
                OR (
                  NOT ({e}.entity_id = ANY(CAST(:disc_draft_denied AS uuid[])))
                  AND (
                    CAST(:disc_include_draft AS boolean)
                    OR {e}.entity_id = ANY(CAST(:disc_draft_allowed AS uuid[]))
                  )
                )
              )
            ELSE TRUE
          END
        )
    )"""


def _entity_visibility_params(
    *, world_id: uuid.UUID, timeline_id: uuid.UUID, visibility: WorldEntityVisibility
) -> dict[str, object]:
    return {
        **pc_gate_params(visibility.pc_gate),
        "disc_world_id": world_id,
        "disc_timeline_id": timeline_id,
        "disc_browsable_codes": list(_BROWSABLE_TYPE_CODES),
        "disc_character_codes": list(_CHARACTER_TYPE_CODES),
        "disc_cv_denied": list(visibility.campaign_view_denied_entity_ids),
        "disc_discover_all": visibility.character_visibility.discover_all,
        "disc_char_visible": list(visibility.character_visibility.force_visible),
        "disc_char_hidden": list(visibility.character_visibility.force_hidden),
        "disc_include_draft": visibility.include_draft_events,
        "disc_draft_allowed": list(visibility.draft_event_allowed_ids),
        "disc_draft_denied": list(visibility.draft_event_denied_ids),
        # P15-C16-S02-T02: an event is discoverable only when it is visible to the route campaign.
        CAMPAIGN_PARAM: visibility.character_visibility.campaign_id,
    }


def discoverable_entity_names(
    connection: Connection,
    candidate_ids: Sequence[uuid.UUID],
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    visibility: WorldEntityVisibility,
) -> dict[uuid.UUID, str]:
    """`discoverable_entity_ids` with each discoverable entity's canonical name **from the same statement** (P15-C13-S02-T03
    correction F-3, C-3): a projection that names what it may disclose takes the name from here, so the identity it
    returns was authorized by the statement that read it (the player-character gate is embedded)."""
    if not candidate_ids:
        return {}
    params = _entity_visibility_params(
        world_id=world_id, timeline_id=timeline_id, visibility=visibility
    )
    params["candidate_ids"] = list(candidate_ids)
    rows = connection.execute(
        text(f"""
            SELECT e.entity_id, e.canonical_name
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            LEFT JOIN narrative.events ev ON ev.event_id = e.entity_id
            LEFT JOIN narrative.event_statuses es ON es.event_status_id = ev.event_status_id
            WHERE e.entity_id = ANY(CAST(:candidate_ids AS uuid[]))
              AND {_entity_discoverable_expr(e="e", et="et", ev="ev", es="es")}
        """),
        params,
    ).all()
    return {row.entity_id: str(row.canonical_name) for row in rows}


def discoverable_entity_ids(
    connection: Connection,
    candidate_ids: Sequence[uuid.UUID],
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    visibility: WorldEntityVisibility,
) -> frozenset[uuid.UUID]:
    """The subset of `candidate_ids` the caller is independently authorized
    to discover in the World Explorer — used by the relationship *detail*
    route to decide whether returning a relationship would disclose an
    inaccessible participant. The list route pushes the identical predicate
    into SQL before pagination (`list_world_relationships`)."""
    if not candidate_ids:
        return frozenset()
    params = _entity_visibility_params(
        world_id=world_id, timeline_id=timeline_id, visibility=visibility
    )
    params["candidate_ids"] = list(candidate_ids)
    rows = connection.execute(
        text(f"""
            SELECT e.entity_id
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            LEFT JOIN narrative.events ev ON ev.event_id = e.entity_id
            LEFT JOIN narrative.event_statuses es ON es.event_status_id = ev.event_status_id
            WHERE e.entity_id = ANY(CAST(:candidate_ids AS uuid[]))
              AND {_entity_discoverable_expr(e="e", et="et", ev="ev", es="es")}
        """),
        params,
    ).scalars()
    return frozenset(rows)


# ---------------------------------------------------------------------------
# Relationships list (not entity-rooted)
# ---------------------------------------------------------------------------


# The reader rule for a relationship definition (ADR 0017 decision 2), as one SQL boolean over
# `world.relationships r`: lifecycle `active`, and no subtype row marking the edge non-public
# (`ownership_relationships.is_public`, `organization_memberships.is_public`,
# `route_relationships.is_hidden`). Not time-based: an ended or not-yet-started edge is still
# returned. Shared by the world relationship list, the relationship detail route and the
# character page's Relationships section so the three cannot drift.
READER_RELATIONSHIP_VISIBLE_SQL = """(
    NOT EXISTS (
        SELECT 1 FROM core.lifecycle_statuses rls
        WHERE rls.lifecycle_status_id = r.lifecycle_status_id
          AND rls.code <> 'active'
    )
    AND NOT EXISTS (
        SELECT 1 FROM world.ownership_relationships orl
        WHERE orl.relationship_id = r.relationship_id AND NOT orl.is_public
    )
    AND NOT EXISTS (
        SELECT 1 FROM world.organization_memberships oml
        WHERE oml.relationship_id = r.relationship_id AND NOT oml.is_public
    )
    AND NOT EXISTS (
        SELECT 1 FROM world.route_relationships rrl
        WHERE rrl.relationship_id = r.relationship_id AND rrl.is_hidden
    )
)"""


def all_participants_discoverable_sql() -> str:
    """A SQL boolean over `world.relationships r`: TRUE when *every* participant is independently
    discoverable by the caller (`_entity_discoverable_expr`). One undiscoverable participant
    suppresses the whole relationship, leaving no trace of it. Needs the `disc_*` parameters from
    `_entity_visibility_params`."""
    return f"""NOT EXISTS (
        SELECT 1
        FROM world.relationship_participants rpv
        JOIN core.entities pe ON pe.entity_id = rpv.entity_id
        JOIN core.entity_types pet ON pet.entity_type_id = pe.entity_type_id
        LEFT JOIN narrative.events pev ON pev.event_id = rpv.entity_id
        LEFT JOIN narrative.event_statuses pes ON pes.event_status_id = pev.event_status_id
        WHERE rpv.relationship_id = r.relationship_id
          AND NOT {_entity_discoverable_expr(e="pe", et="pet", ev="pev", es="pes")}
    )"""


@dataclass(frozen=True)
class RelationshipCard:
    relationship_id: uuid.UUID
    relationship_type_code: str
    description: str | None
    participant_entity_ids: tuple[uuid.UUID, ...]


def list_world_relationships(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    query_text: str | None,
    relationship_type_code: str | None,
    related_entity_id: uuid.UUID | None,
    visibility: WorldEntityVisibility,
    limit: int,
    after_relationship_id: uuid.UUID | None,
    include_private: bool = False,
) -> tuple[RelationshipCard, ...]:
    """Up to `limit + 1` relationships in the world, ordered by
    `relationship_id`.

    **Visibility (Issue 1 correction — related-resource disclosure):** a
    relationship is returned only when *every* one of its participant
    entities is independently discoverable by this caller under the World
    Explorer's own rules (`discoverable_entity_ids` / the shared
    `_entity_discoverable_expr` predicate). If any participant is
    `campaign.view`-denied, an undiscoverable character, a cross-world or
    wrong-timeline event, a `voided`/unauthorized-`draft` event, or an
    entity of a type the World Explorer does not browse at all, the whole
    relationship is suppressed — a card never carries a
    `participant_entity_id` the audience has no route to, and never reveals
    that a relationship or a participant was filtered out. The predicate is
    applied in SQL *before* `LIMIT`, so keyset pagination stays exact.
    `world.relationships` itself is not entity-rooted and has no
    `security.resource_grants` target column, so there is no
    per-relationship deny; suppression is entirely driven by participant
    discoverability. `query_text` (case-insensitive substring over
    `description`), `relationship_type_code`, and `related_entity_id` filter
    further; filtering by a `related_entity_id` the caller cannot discover
    simply yields relationships that are then all suppressed (an empty
    list, not an error — non-disclosing)."""
    params: dict[str, object] = {
        "world_id": world_id,
        "like_pattern": f"%{_escape_like(query_text)}%" if query_text else None,
        "type_code": relationship_type_code,
        "related_entity_id": related_entity_id,
        "limit_plus_one": limit + 1,
        "after_relationship_id": after_relationship_id,
        "has_cursor": after_relationship_id is not None,
        "include_private": include_private,
        **_entity_visibility_params(
            world_id=world_id, timeline_id=timeline_id, visibility=visibility
        ),
    }

    rows = connection.execute(
        text(f"""
            SELECT r.relationship_id, rt.code AS type_code, r.description
            FROM world.relationships r
            JOIN world.relationship_types rt
              ON rt.relationship_type_id = r.relationship_type_id
            WHERE r.world_id = :world_id
              AND (
                    CAST(:include_private AS boolean)
                    OR {READER_RELATIONSHIP_VISIBLE_SQL}
                  )
              AND (CAST(:type_code AS text) IS NULL OR rt.code = CAST(:type_code AS text))
              AND (
                    CAST(:like_pattern AS text) IS NULL
                    OR r.description ILIKE CAST(:like_pattern AS text) ESCAPE '\\'
                  )
              AND (
                    NOT CAST(:has_cursor AS boolean)
                    OR r.relationship_id > CAST(:after_relationship_id AS uuid)
                  )
              AND (
                CAST(:related_entity_id AS uuid) IS NULL
                OR EXISTS (
                  SELECT 1 FROM world.relationship_participants rp
                  WHERE rp.relationship_id = r.relationship_id
                    AND rp.entity_id = CAST(:related_entity_id AS uuid)
                )
              )
              AND {all_participants_discoverable_sql()}
            ORDER BY r.relationship_id
            LIMIT :limit_plus_one
        """),
        params,
    ).mappings()

    cards: list[RelationshipCard] = []
    for row in rows:
        participant_ids = tuple(
            connection.execute(
                text("""
                    SELECT entity_id FROM world.relationship_participants
                    WHERE relationship_id = :r
                    ORDER BY relationship_participant_id
                """),
                {"r": row["relationship_id"]},
            ).scalars()
        )
        cards.append(
            RelationshipCard(
                relationship_id=row["relationship_id"],
                relationship_type_code=row["type_code"],
                description=row["description"],
                participant_entity_ids=participant_ids,
            )
        )
    return tuple(cards)


# ---------------------------------------------------------------------------
# Detail: location (any world.locations row, including a dungeon area's
# basic view — structural children stay on the dedicated dungeon-areas
# route)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LocationCrumb:
    location_id: uuid.UUID
    name: str
    location_type_code: str


@dataclass(frozen=True)
class LocationDetailView:
    location_id: uuid.UUID
    name: str
    summary: str | None
    location_type_code: str
    parent_location_id: uuid.UUID | None
    """`None` when the containing location is itself denied to the caller —
    the breadcrumb trail is truncated there rather than naming a hidden
    ancestor."""
    breadcrumbs: tuple[LocationCrumb, ...]
    population: int | None
    building_use: str | None
    danger_level: int | None
    # Current timeline state (`campaign.location_state`), None when no row.
    is_searched: bool | None
    is_destroyed: bool | None
    alarm_level: int | None
    condition_notes: str | None


def get_location_view(
    connection: Connection,
    *,
    location_id: uuid.UUID,
    timeline_id: uuid.UUID,
    expected_world_id: uuid.UUID,
    denied_entity_ids: frozenset[uuid.UUID],
) -> LocationDetailView:
    """One `world.locations` row's definition, its subtype fields, current
    `campaign.location_state`, and its containment breadcrumbs (authorized
    ancestors only). Raises `WorldResourceNotFoundError` for a nonexistent
    location, one in another world, or one in `denied_entity_ids`."""
    if location_id in denied_entity_ids:
        raise WorldResourceNotFoundError(f"location {location_id} denied to caller")

    row = (
        connection.execute(
            text("""
                SELECT l.location_id, e.world_id, e.canonical_name, e.summary,
                       et.code AS location_type_code, l.parent_location_id,
                       s.population, b.building_use, d.danger_level,
                       ls.is_searched, ls.is_destroyed, ls.alarm_level, ls.condition_notes
                FROM world.locations l
                JOIN core.entities e ON e.entity_id = l.location_id
                JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
                LEFT JOIN world.settlements s ON s.settlement_id = l.location_id
                LEFT JOIN world.buildings b ON b.building_id = l.location_id
                LEFT JOIN world.dungeons d ON d.dungeon_id = l.location_id
                LEFT JOIN campaign.location_state ls
                       ON ls.timeline_id = :timeline AND ls.location_id = l.location_id
                WHERE l.location_id = :location
            """),
            {"location": location_id, "timeline": timeline_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None or row["world_id"] != expected_world_id:
        raise WorldResourceNotFoundError(f"location {location_id} not in world {expected_world_id}")

    breadcrumbs: list[LocationCrumb] = []
    parent_id = row["parent_location_id"]
    parent_visible = parent_id is not None and parent_id not in denied_entity_ids
    current = parent_id
    seen: set[uuid.UUID] = {location_id}
    while current is not None and current not in denied_entity_ids and current not in seen:
        seen.add(current)
        ancestor = (
            connection.execute(
                text("""
                    SELECT l.location_id, e.canonical_name, et.code AS location_type_code,
                           l.parent_location_id
                    FROM world.locations l
                    JOIN core.entities e ON e.entity_id = l.location_id
                    JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
                    WHERE l.location_id = :location
                """),
                {"location": current},
            )
            .mappings()
            .one_or_none()
        )
        if ancestor is None:
            break
        breadcrumbs.append(
            LocationCrumb(
                location_id=ancestor["location_id"],
                name=ancestor["canonical_name"],
                location_type_code=ancestor["location_type_code"],
            )
        )
        current = ancestor["parent_location_id"]
    breadcrumbs.reverse()  # root -> immediate parent

    return LocationDetailView(
        location_id=row["location_id"],
        name=row["canonical_name"],
        summary=row["summary"],
        location_type_code=row["location_type_code"],
        parent_location_id=parent_id if parent_visible else None,
        breadcrumbs=tuple(breadcrumbs),
        population=row["population"],
        building_use=row["building_use"],
        danger_level=row["danger_level"],
        is_searched=row["is_searched"],
        is_destroyed=row["is_destroyed"],
        alarm_level=row["alarm_level"],
        condition_notes=row["condition_notes"],
    )


# ---------------------------------------------------------------------------
# Children of a place: bounded navigation and search below it (P15-C08-S01)
# ---------------------------------------------------------------------------

# Defensive only: the containment triggers already forbid cycles. A place deeper than this below the
# searched one is not returned by a search from it, but stays reachable by navigation.
_MAX_CHILD_DEPTH = 64


@dataclass(frozen=True)
class LocationChildCard:
    """One visible place below the parent. `path` holds the visible intermediate places between the
    parent (excluded) and the place (excluded), top to bottom; empty for a direct child. `name_sort`
    is the SQL's own ordering key, echoed into the pagination cursor (see `_NAME_SORT_PREFIX`)."""

    location_id: uuid.UUID
    name: str
    location_type_code: str
    summary: str | None
    name_sort: str
    canon_status: str
    lifecycle_status: str
    path: tuple[LocationCrumb, ...]


def list_location_children(
    connection: Connection,
    *,
    parent_location_id: uuid.UUID,
    world_id: uuid.UUID,
    parent_denied_entity_ids: frozenset[uuid.UUID],
    hidden_entity_ids: frozenset[uuid.UUID],
    query_text: str | None,
    limit: int,
    after_name: str | None,
    after_location_id: uuid.UUID | None,
) -> tuple[LocationChildCard, ...]:
    """Up to `limit + 1` visible places below `parent_location_id`, ordered `(lower(left(name, N)),
    location_id)` like `search_world_entities`.

    The parent must pass the detail route's own test: in `world_id` and not in
    `parent_denied_entity_ids` (the reference-mode denied set). Otherwise
    `WorldResourceNotFoundError`, the detail route's identical answer.

    A place is listed only when it is in `world_id` and not in `hidden_entity_ids` (the browse-mode
    denied set). Without `query_text` those are the direct children. With it, the places reachable
    through visible places only (the traversal never enters a hidden place, so nothing below one is
    reached through it, to `_MAX_CHILD_DEPTH` levels) whose name or summary contains the text. All
    filtering is in SQL, before ordering and `LIMIT`."""
    if parent_location_id in parent_denied_entity_ids:
        raise WorldResourceNotFoundError(f"location {parent_location_id} denied to caller")
    parent_world = connection.execute(
        text("""
            SELECT e.world_id
            FROM world.locations l
            JOIN core.entities e ON e.entity_id = l.location_id
            WHERE l.location_id = :parent
        """),
        {"parent": parent_location_id},
    ).scalar()
    if parent_world != world_id:
        raise WorldResourceNotFoundError(f"location {parent_location_id} not in world {world_id}")

    rows = (
        connection.execute(
            text(f"""
                WITH RECURSIVE reach AS (
                    SELECT l.location_id, 1 AS depth, ARRAY[]::uuid[] AS path_ids
                    FROM world.locations l
                    JOIN core.entities pe ON pe.entity_id = l.location_id
                    WHERE l.parent_location_id = :parent
                      AND pe.world_id = :world_id
                      AND NOT (l.location_id = ANY(CAST(:hidden AS uuid[])))
                  UNION ALL
                    SELECT l.location_id, r.depth + 1, r.path_ids || r.location_id
                    FROM reach r
                    JOIN world.locations l ON l.parent_location_id = r.location_id
                    JOIN core.entities pe ON pe.entity_id = l.location_id
                    WHERE CAST(:descend AS boolean)
                      AND r.depth < {_MAX_CHILD_DEPTH}
                      AND pe.world_id = :world_id
                      AND NOT (l.location_id = ANY(CAST(:hidden AS uuid[])))
                )
                SELECT e.entity_id, e.canonical_name, e.summary, et.code AS location_type_code,
                       lower(left(e.canonical_name, {_NAME_SORT_PREFIX})) AS name_sort,
                       cs.code AS canon_status, lst.code AS lifecycle_status, r.path_ids
                FROM reach r
                JOIN core.entities e ON e.entity_id = r.location_id
                JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
                JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
                JOIN core.lifecycle_statuses lst ON lst.lifecycle_status_id = e.lifecycle_status_id
                WHERE (
                        CAST(:like_pattern AS text) IS NULL
                        OR e.canonical_name ILIKE CAST(:like_pattern AS text) ESCAPE '\\'
                        OR e.summary ILIKE CAST(:like_pattern AS text) ESCAPE '\\'
                      )
                  AND (
                        NOT CAST(:has_cursor AS boolean)
                        OR (lower(left(e.canonical_name, {_NAME_SORT_PREFIX})), e.entity_id)
                           > (CAST(:after_name AS text), CAST(:after_location_id AS uuid))
                      )
                ORDER BY lower(left(e.canonical_name, {_NAME_SORT_PREFIX})), e.entity_id
                LIMIT :limit_plus_one
            """),
            {
                "parent": parent_location_id,
                "world_id": world_id,
                "hidden": list(hidden_entity_ids),
                "descend": bool(query_text),
                "like_pattern": f"%{_escape_like(query_text)}%" if query_text else None,
                "has_cursor": after_name is not None and after_location_id is not None,
                "after_name": after_name,
                "after_location_id": after_location_id,
                "limit_plus_one": limit + 1,
            },
        )
        .mappings()
        .all()
    )

    # One bounded follow-up for the names on the page's paths. Every id is a place the traversal
    # entered, so it is visible by construction.
    crumb_ids = {crumb for row in rows for crumb in row["path_ids"]}
    crumbs: dict[uuid.UUID, LocationCrumb] = {}
    if crumb_ids:
        for crumb in (
            connection.execute(
                text("""
                    SELECT e.entity_id, e.canonical_name, et.code AS location_type_code
                    FROM core.entities e
                    JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
                    WHERE e.entity_id = ANY(CAST(:ids AS uuid[]))
                """),
                {"ids": list(crumb_ids)},
            )
            .mappings()
            .all()
        ):
            crumbs[crumb["entity_id"]] = LocationCrumb(
                location_id=crumb["entity_id"],
                name=crumb["canonical_name"],
                location_type_code=crumb["location_type_code"],
            )

    return tuple(
        LocationChildCard(
            location_id=row["entity_id"],
            name=row["canonical_name"],
            location_type_code=row["location_type_code"],
            summary=row["summary"],
            name_sort=row["name_sort"],
            canon_status=row["canon_status"],
            lifecycle_status=row["lifecycle_status"],
            path=tuple(crumbs[crumb_id] for crumb_id in row["path_ids"]),
        )
        for row in rows
    )


# ---------------------------------------------------------------------------
# Detail: religion
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ReligionDetailView:
    religion_id: uuid.UUID
    name: str
    summary: str | None
    pantheon_structure: str | None
    serving_organization_ids: tuple[uuid.UUID, ...]
    """`world.religious_organizations` rows pointing at this religion whose
    organization entity is not `campaign.view`-denied to the caller."""


def get_religion_view(
    connection: Connection,
    *,
    religion_id: uuid.UUID,
    expected_world_id: uuid.UUID,
    denied_entity_ids: frozenset[uuid.UUID],
) -> ReligionDetailView:
    if religion_id in denied_entity_ids:
        raise WorldResourceNotFoundError(f"religion {religion_id} denied to caller")
    row = (
        connection.execute(
            text("""
                SELECT r.religion_id, e.world_id, e.canonical_name, e.summary,
                       r.pantheon_structure
                FROM world.religions r
                JOIN core.entities e ON e.entity_id = r.religion_id
                WHERE r.religion_id = :religion
            """),
            {"religion": religion_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None or row["world_id"] != expected_world_id:
        raise WorldResourceNotFoundError(f"religion {religion_id} not in world {expected_world_id}")

    serving = tuple(
        connection.execute(
            text("""
                SELECT ro.religious_organization_id
                FROM world.religious_organizations ro
                WHERE ro.religion_id = :religion
                  AND NOT (ro.religious_organization_id = ANY(CAST(:denied AS uuid[])))
                ORDER BY ro.religious_organization_id
            """),
            {"religion": religion_id, "denied": list(denied_entity_ids)},
        ).scalars()
    )

    return ReligionDetailView(
        religion_id=row["religion_id"],
        name=row["canonical_name"],
        summary=row["summary"],
        pantheon_structure=row["pantheon_structure"],
        serving_organization_ids=serving,
    )


# ---------------------------------------------------------------------------
# Detail: organization (Phase 15.1)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OrganizationLink:
    entity_id: uuid.UUID
    name: str


@dataclass(frozen=True)
class OrganizationDetailView:
    organization_id: uuid.UUID
    name: str
    summary: str | None
    kind_code: str
    organization_type_code: str
    public_description: str | None
    parent: OrganizationLink | None
    headquarters: OrganizationLink | None
    religion: OrganizationLink | None
    status_code: str | None
    """The organization's current operational status on the caller's
    timeline (`campaign.organization_state`), if one is recorded."""
    founded: str | None = None
    dissolved: str | None = None
    """Founding and dissolution as display text (never a world-time id)."""
    government_form: str | None = None
    ideology: str | None = None
    """The `PUBLIC_WORLD` subtype text of a government or a political faction.
    The `STRUCTURAL` business and military-unit columns are not projected."""


def _visible_link(
    connection: Connection, entity_id: uuid.UUID | None, denied: frozenset[uuid.UUID]
) -> OrganizationLink | None:
    """A named link to another record, only if the caller may see it: a draft
    parent or an unseen headquarters is not named, so a published organization
    never discloses an unpublished record through its own detail."""
    if entity_id is None or entity_id in denied:
        return None
    name = connection.execute(
        text("SELECT canonical_name FROM core.entities WHERE entity_id = :e"), {"e": entity_id}
    ).scalar()
    return None if name is None else OrganizationLink(entity_id=entity_id, name=str(name))


def get_organization_detail_view(
    connection: Connection,
    *,
    organization_id: uuid.UUID,
    timeline_id: uuid.UUID,
    expected_world_id: uuid.UUID,
    denied_entity_ids: frozenset[uuid.UUID],
) -> OrganizationDetailView:
    """The audience-safe organization detail. `internal_description` is never
    selected here: the GM-only text is returned only by the `canon.edit`
    authoring read."""
    if organization_id in denied_entity_ids:
        raise WorldResourceNotFoundError(f"organization {organization_id} denied to caller")
    row = (
        connection.execute(
            text("""
                SELECT e.world_id, e.canonical_name, e.summary, et.code AS kind_code,
                       ot.code AS organization_type_code, o.public_description,
                       o.parent_organization_id, o.headquarters_location_id,
                       o.founded_world_time_id, o.dissolved_world_time_id,
                       g.government_form, pf.ideology,
                       ro.religion_id, os.code AS status_code
                FROM world.organizations o
                JOIN core.entities e ON e.entity_id = o.organization_id
                JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
                JOIN world.organization_types ot
                  ON ot.organization_type_id = o.organization_type_id
                LEFT JOIN world.religious_organizations ro
                  ON ro.religious_organization_id = o.organization_id
                LEFT JOIN world.governments g ON g.government_id = o.organization_id
                LEFT JOIN world.political_factions pf
                  ON pf.political_faction_id = o.organization_id
                LEFT JOIN campaign.organization_state ost
                  ON ost.timeline_id = :timeline AND ost.organization_id = o.organization_id
                LEFT JOIN campaign.organization_statuses os
                  ON os.organization_status_id = ost.organization_status_id
                WHERE o.organization_id = :organization
            """),
            {"organization": organization_id, "timeline": timeline_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None or row["world_id"] != expected_world_id:
        raise WorldResourceNotFoundError(
            f"organization {organization_id} not in world {expected_world_id}"
        )
    return OrganizationDetailView(
        organization_id=organization_id,
        name=row["canonical_name"],
        summary=row["summary"],
        kind_code=row["kind_code"],
        organization_type_code=row["organization_type_code"],
        public_description=row["public_description"],
        parent=_visible_link(connection, row["parent_organization_id"], denied_entity_ids),
        headquarters=_visible_link(connection, row["headquarters_location_id"], denied_entity_ids),
        religion=_visible_link(connection, row["religion_id"], denied_entity_ids),
        status_code=row["status_code"],
        founded=_time_text(connection, row["founded_world_time_id"]),
        dissolved=_time_text(connection, row["dissolved_world_time_id"]),
        government_form=row["government_form"],
        ideology=row["ideology"],
    )


def _time_text(connection: Connection, world_time_id: uuid.UUID | None) -> str | None:
    if world_time_id is None:
        return None
    return world_time_point(connection, world_time_id)[1]


# ---------------------------------------------------------------------------
# Detail: item instance
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ItemDetailView:
    item_instance_id: uuid.UUID
    name: str
    summary: str | None
    item_definition_id: uuid.UUID | None
    origin_notes: str | None
    # The route campaign's `campaign.campaign_item_state` (None when the campaign has no row for the item).
    quantity: int | None
    condition_percentage: int | None
    charges_current: int | None
    charges_maximum: int | None
    is_equipped: bool | None
    is_destroyed: bool | None


def item_instance_in_context(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    timeline_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    user_id: uuid.UUID,
) -> bool:
    """Whether the item instance belongs to the caller's own context (plan P15-C19 R7): the route
    campaign has a recorded item state or a place for it, or the shared timeline has an owner for it,
    or the caller created it and no campaign has a state or place for it yet. Item instances are world
    rows with no campaign column, so this is the only record of which campaign an instance was created
    or awarded in. Another campaign on the same world sees the shared definition but not this
    campaign's GM-only `origin_notes` (decision D8, E2) unless it has its own row for the item.
    Authorship is used only to keep an author's own not-yet-awarded notes readable; it grants no
    authority over anything."""
    return bool(
        connection.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1 FROM campaign.campaign_item_state
                    WHERE campaign_id = :c AND item_instance_id = :i
                    UNION ALL
                    SELECT 1 FROM campaign.campaign_inventory_entries
                    WHERE campaign_id = :c AND item_instance_id = :i
                    UNION ALL
                    SELECT 1 FROM campaign.item_ownership
                    WHERE timeline_id = :t AND item_instance_id = :i
                    UNION ALL
                    SELECT 1 FROM core.entities e
                    WHERE e.entity_id = :i AND e.created_by_user_id = :u
                      AND NOT EXISTS (SELECT 1 FROM campaign.campaign_item_state s
                                      WHERE s.item_instance_id = :i)
                      AND NOT EXISTS (SELECT 1 FROM campaign.campaign_inventory_entries x
                                      WHERE x.item_instance_id = :i)
                )
            """),
            {"c": campaign_id, "t": timeline_id, "i": item_instance_id, "u": user_id},
        ).scalar()
    )


def get_item_view(
    connection: Connection,
    *,
    item_instance_id: uuid.UUID,
    campaign_id: uuid.UUID,
    expected_world_id: uuid.UUID,
    denied_entity_ids: frozenset[uuid.UUID],
) -> ItemDetailView:
    """One `world.item_instances` row plus the route campaign's `campaign.campaign_item_state`
    (the definition defaults, as `None`s, when the campaign has no row; no other campaign's row is read).
    Ownership/inventory (who currently holds it) is deliberately deferred —
    it needs its own audience design (docs/api/READ_API.md
    §9.3) and no World Explorer bullet requires it for the MVP."""
    if item_instance_id in denied_entity_ids:
        raise WorldResourceNotFoundError(f"item {item_instance_id} denied to caller")
    row = (
        connection.execute(
            text("""
                SELECT ii.item_instance_id, e.world_id, e.canonical_name, e.summary,
                       ii.item_definition_id, ii.origin_notes,
                       ist.quantity, ist.condition_percentage, ist.charges_current,
                       ist.charges_maximum, ist.is_equipped, ist.is_destroyed
                FROM world.item_instances ii
                JOIN core.entities e ON e.entity_id = ii.item_instance_id
                LEFT JOIN campaign.campaign_item_state ist
                       ON ist.campaign_id = :campaign
                      AND ist.item_instance_id = ii.item_instance_id
                WHERE ii.item_instance_id = :item
            """),
            {"item": item_instance_id, "campaign": campaign_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None or row["world_id"] != expected_world_id:
        raise WorldResourceNotFoundError(
            f"item {item_instance_id} not in world {expected_world_id}"
        )
    return ItemDetailView(
        item_instance_id=row["item_instance_id"],
        name=row["canonical_name"],
        summary=row["summary"],
        item_definition_id=row["item_definition_id"],
        origin_notes=row["origin_notes"],
        quantity=row["quantity"],
        condition_percentage=row["condition_percentage"],
        charges_current=row["charges_current"],
        charges_maximum=row["charges_maximum"],
        is_equipped=row["is_equipped"],
        is_destroyed=row["is_destroyed"],
    )


# ---------------------------------------------------------------------------
# Detail: historical event
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EventParticipantView:
    entity_id: uuid.UUID
    role_code: str | None


@dataclass(frozen=True)
class EventLocationView:
    location_id: uuid.UUID
    role: str | None


@dataclass(frozen=True)
class EventDetailView:
    event_id: uuid.UUID
    name: str
    summary: str | None
    event_type_code: str
    event_status_code: str
    world_time_id: uuid.UUID
    details: str | None
    session_id: uuid.UUID | None
    participants: tuple[EventParticipantView, ...]
    locations: tuple[EventLocationView, ...]


def get_event_view(
    connection: Connection,
    *,
    event_id: uuid.UUID,
    timeline_id: uuid.UUID,
    expected_world_id: uuid.UUID,
    denied_entity_ids: frozenset[uuid.UUID],
    include_draft: bool,
    draft_allowed: bool,
    draft_denied: bool,
    character_visibility: CharacterVisibility,
    pc_gate: PcGate | None = None,
) -> EventDetailView:
    """One `narrative.events` row visible to the caller: in the timeline's history
    (its own, or an ancestor's through the branch point, `timeline_history_sql`), not
    `voided`, and — for a `draft` — only with `include_draft`/`draft_allowed`
    and not `draft_denied`. Participants and event locations are each
    independently filtered (a `campaign.view`-denied entity, or an
    undiscoverable character, is omitted from the participant list without
    a placeholder). Raises `WorldResourceNotFoundError` otherwise."""
    if event_id in denied_entity_ids:
        raise WorldResourceNotFoundError(f"event {event_id} denied to caller")
    row = (
        connection.execute(
            text(f"""
                SELECT ev.event_id, e.world_id, e.canonical_name, e.summary,
                       et.code AS event_type_code, es.code AS event_status_code,
                       ev.world_time_id, ev.details, ev.session_id,
                       {inherited_sql("ev", "timeline")} AS inherited
                FROM narrative.events ev
                JOIN core.entities e ON e.entity_id = ev.event_id
                JOIN narrative.event_types et ON et.event_type_id = ev.event_type_id
                JOIN narrative.event_statuses es ON es.event_status_id = ev.event_status_id
                WHERE ev.event_id = :event
                  AND {timeline_history_sql("ev", "es", "timeline")}
                  AND {event_visible_sql("ev")}
            """),
            # P15-C16-S02-T02: an event not visible to the route campaign is the same 404 as a missing one.
            # P15-C22-S02-T26: so is one outside this timeline's history (after the branch point, or never inherited).
            {
                "event": event_id,
                "timeline": timeline_id,
                CAMPAIGN_PARAM: character_visibility.campaign_id,
            },
        )
        .mappings()
        .one_or_none()
    )
    if row is None or row["world_id"] != expected_world_id or row["event_status_code"] == "voided":
        raise WorldResourceNotFoundError(f"event {event_id} not visible in this campaign")
    if row["event_status_code"] == "draft" and not (
        draft_allowed or (include_draft and not draft_denied)
    ):
        raise WorldResourceNotFoundError(f"draft event {event_id} not visible to caller")

    participants = tuple(
        EventParticipantView(entity_id=p["participant_entity_id"], role_code=p["role_code"])
        for p in connection.execute(
            text(f"""
                SELECT ep.participant_entity_id, pr.code AS role_code
                FROM narrative.event_participants ep
                JOIN core.entities pe ON pe.entity_id = ep.participant_entity_id
                JOIN core.entity_types pet ON pet.entity_type_id = pe.entity_type_id
                LEFT JOIN narrative.event_participant_roles pr
                       ON pr.event_participant_role_id = ep.participant_role_id
                WHERE ep.event_id = :event
                  AND NOT (ep.participant_entity_id = ANY(CAST(:denied AS uuid[])))
                  AND NOT {pc_gate_sql(e="pe", et="pet")}
                  AND (
                    NOT (pet.code = ANY(:character_codes))
                    OR (:discover_all AND NOT (pe.entity_id = ANY(CAST(:char_hidden AS uuid[]))))
                    OR pe.entity_id = ANY(CAST(:char_visible AS uuid[]))
                  )
                ORDER BY ep.event_participant_id
            """),
            {
                **pc_gate_params(pc_gate),
                "event": event_id,
                "denied": list(denied_entity_ids),
                "character_codes": list(_CHARACTER_TYPE_CODES),
                "discover_all": character_visibility.discover_all,
                "char_hidden": list(character_visibility.force_hidden),
                "char_visible": list(character_visibility.force_visible),
            },
        ).mappings()
    )

    locations = tuple(
        EventLocationView(location_id=loc["location_id"], role=loc["event_location_role"])
        for loc in connection.execute(
            text("""
                SELECT el.location_id, el.event_location_role
                FROM narrative.event_locations el
                WHERE el.event_id = :event
                  AND NOT (el.location_id = ANY(CAST(:denied AS uuid[])))
                ORDER BY el.event_location_id
            """),
            {"event": event_id, "denied": list(denied_entity_ids)},
        ).mappings()
    )

    return EventDetailView(
        event_id=row["event_id"],
        name=row["canonical_name"],
        summary=row["summary"],
        event_type_code=row["event_type_code"],
        event_status_code=row["event_status_code"],
        world_time_id=row["world_time_id"],
        details=row["details"],
        # An inherited event's session belongs to the campaign that recorded it, never to this one.
        session_id=None if row["inherited"] else row["session_id"],
        participants=participants,
        locations=locations,
    )
