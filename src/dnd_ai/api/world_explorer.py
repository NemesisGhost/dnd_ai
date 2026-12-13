"""World Explorer read endpoints (docs/reference/portal-behavior.md §5.4,
docs/api/READ_API.md §3).

One unified, cursor-paginated entity search/browse
(`GET /campaigns/{campaign_id}/world/search`), one relationship list
(`GET /campaigns/{campaign_id}/world/relationships`), and typed detail
routes for the three entity-rooted categories that previously had no
detail route at all — religions, item instances, historical events — plus
a generic `world.locations` detail with containment breadcrumbs. Character,
organization, relationship, and dungeon-area *detail* already exist on
their own routers and are reused; those routers gain a targeted
`campaign.view` deny check in this same workstream so list and detail can
never disagree on which resources an audience may see (the disclosure
class the quest-detail route was hardened against in Phase 13D —
docs/api/READ_API.md §4.2).

Every route requires the `campaign.view` role capability
(`dnd_ai.api.access.require_campaign_capability`), the read-only
counterpart every other query endpoint in this codebase uses. Visibility,
ordering, and pagination semantics are documented on
`dnd_ai.queries.world_explorer`. These are reads: no CSRF header, no
idempotency key, no `audit.change_log` row, no mutation.
"""

import uuid
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, Query
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from sqlalchemy import Connection

from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.world_authority import WORLD_CANON_READ_PRIVATE
from dnd_ai.queries.campaign_clock import resolve_effective_clock
from dnd_ai.queries.entity_lifecycle import (
    EntityStatusSummary,
    get_entity_status_summary,
    lifecycle_hidden_entity_ids,
)
from dnd_ai.queries.organization_members import read_latest_status
from dnd_ai.queries.pc_visibility import build_pc_gate
from dnd_ai.queries.world_authority import resolve_world_authority
from dnd_ai.queries.world_explorer import (
    ENTITY_SEARCH_KEYSET,
    LOCATION_CHILDREN_KEYSET,
    RELATIONSHIP_KEYSET,
    WORLD_CATEGORY_TYPE_CODES,
    CharacterVisibility,
    WorldEntityVisibility,
    count_world_entities,
    get_event_view,
    get_item_view,
    get_location_view,
    get_organization_detail_view,
    get_religion_view,
    item_instance_in_context,
    list_location_children,
    list_world_relationships,
    search_world_entities,
)

from ._shared import timeline_world_id
from .access import (
    RecordAuthoringResponse,
    record_authoring_response,
    require_campaign_capability,
)
from .deps import get_connection
from .event_explanations import EventExplanationResponse, explain_for_caller
from .pagination import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    build_page,
    decode_typed_cursor,
)

router = APIRouter(tags=["world-explorer"])

_VIEW_CAPABILITY = "campaign.view"
_GM_CAPABILITY = "canon.edit"

# The character-relationship capability tiers that make a character
# discoverable in the World Explorer (owner decision, 2026-09-09 — mirror
# the existing character-detail gate rather than invent a discovery table).
_DISCOVER_CAPABILITIES: tuple[str, ...] = (
    "character.discover",
    "character.view_summary",
    "character.view_full",
    _GM_CAPABILITY,
)

WorldCategory = Literal["location", "character", "organization", "religion", "item", "event"]

_MAX_QUERY_LEN = 200


# ---------------------------------------------------------------------------
# Visibility resolution
# ---------------------------------------------------------------------------


def resolve_world_character_visibility(access: AccessContext) -> CharacterVisibility:
    """Turn the caller's resolved `AccessContext` into the SQL-ready
    `CharacterVisibility` bundle — see that dataclass's docstring.

    `discover_all` is a pure baseline (role) check. `force_visible` /
    `force_hidden` are resolved per character for every character the
    caller has an explicit relationship or resource grant for, applying
    `AccessContext.has_capability`'s own deny-overrides-allow-overrides-
    baseline precedence per capability: a character with *any* surviving
    discover path is force-visible, one with *none* is force-hidden.
    """
    discover_all = any(access.has_capability(cap) for cap in _DISCOVER_CAPABILITIES)

    # A revealed character must be tested even when the caller has no relationship or grant for it
    # (P03-A A3b, plan section 10.6). The whole-character `campaign.view` deny and the lifecycle
    # filter still override `force_visible` in SQL (`cv_denied`).
    mentioned: set[uuid.UUID] = set(access.character_capabilities) | set(access.revelations)
    for cap in _DISCOVER_CAPABILITIES:
        denied, allowed = access.resource_grant_targets(cap, "character_id")
        mentioned |= denied | allowed

    force_visible: set[uuid.UUID] = set()
    force_hidden: set[uuid.UUID] = set()
    for character_id in mentioned:
        if any(
            access.has_capability(cap, character_id=character_id) for cap in _DISCOVER_CAPABILITIES
        ):
            force_visible.add(character_id)
        else:
            force_hidden.add(character_id)

    # D5-c: a reader whose only path to a revealed character is a revelation is shown the
    # deliberately released summary, never the canonical one. "Only path" asks every discovery-tier
    # capability again with revelations excluded, denies applied as usual.
    released_summary_ids = frozenset(
        character_id
        for character_id in access.revelations
        if character_id in force_visible
        and not any(
            access.has_capability(cap, character_id=character_id, include_revelations=False)
            for cap in _DISCOVER_CAPABILITIES
        )
    )

    return CharacterVisibility(
        discover_all=discover_all,
        force_visible=frozenset(force_visible),
        force_hidden=frozenset(force_hidden),
        released_summary_ids=released_summary_ids,
        campaign_id=access.campaign_id,
    )


def _grant_denied_entity_ids(access: AccessContext) -> frozenset[uuid.UUID]:
    """Every entity the caller holds a `campaign.view` deny for — resolved
    across both the `entity_id` and `event_id` grant target columns, since
    an event is an entity and a deny may be recorded against either."""
    entity_denied, _ = access.resource_grant_targets(_VIEW_CAPABILITY, "entity_id")
    event_denied, _ = access.resource_grant_targets(_VIEW_CAPABILITY, "event_id")
    return entity_denied | event_denied


def _may_preview_unpublished(access: AccessContext, connection: Connection) -> bool:
    """Whether the caller may see *unpublished* world definitions (drafts, proposed,
    approved, rejected): campaign `canon.edit` **and** `world.canon.read_private` on
    the world (docs/adr/0020-scoped-system-world-and-campaign-roles.md, D6). Another
    campaign's GM on the same world sees published canon only."""
    if not access.has_capability(_GM_CAPABILITY):
        return False
    authority = resolve_world_authority(
        connection,
        user_id=access.user_id,
        world_id=timeline_world_id(connection, access.timeline_id),
    )
    return authority is not None and authority.has_capability(WORLD_CANON_READ_PRIVATE)


def item_origin_notes_visible(
    access: AccessContext, connection: Connection, item_instance_id: uuid.UUID
) -> bool:
    """Whether the caller may read the GM-only `origin_notes` of an item instance. Instances are
    world rows with no campaign column, so campaign `canon.edit` alone would show one campaign's
    notes to every other campaign on the world: the notes need the instance to belong to the
    caller's own context (`item_instance_in_context`), or `world.canon.read_private` on the world
    (decision D8, E2)."""
    if not access.has_capability(_GM_CAPABILITY):
        return False
    return item_instance_in_context(
        connection,
        campaign_id=access.campaign_id,
        timeline_id=access.timeline_id,
        item_instance_id=item_instance_id,
        user_id=access.user_id,
    ) or _may_preview_unpublished(access, connection)


def _campaign_view_denied_entity_ids(
    access: AccessContext, connection: Connection, *, reader_only: bool = False
) -> frozenset[uuid.UUID]:
    """Reference-mode denied set: grant denies plus the lifecycle-managed
    entities the caller may not reference at all (draft/proposed/approved/
    rejected definitions for a caller without `canon.edit`; deleted ones for
    everyone). Used by every detail route and participant projection, so
    archived and superseded definitions stay referenceable from history while
    unpublished drafts never leak (docs/PLAN.md Phase 14, D6)."""
    return _grant_denied_entity_ids(access) | lifecycle_hidden_entity_ids(
        connection,
        world_id=timeline_world_id(connection, access.timeline_id),
        mode="reference",
        viewer_user_id=access.user_id,
        campaign_id=access.campaign_id,
        can_edit_canon=access.has_capability(_GM_CAPABILITY) and not reader_only,
    )


def resolve_world_entity_visibility(
    access: AccessContext, connection: Connection, *, reader_only: bool = False
) -> WorldEntityVisibility:
    """The full discoverability bundle for the caller — the same inputs
    `search_world_entities` applies, packaged so a *second* consumer (the
    relationship list and detail, Issue 1) decides "may this relationship
    name this participant" the identical way. `reader_only` resolves the
    audience as a reader without `canon.edit` even for a caller who holds it
    (unpublished definitions and draft events stay hidden) — the character
    page's Relationships section is the same view for everyone."""
    draft_denied, draft_allowed = access.resource_grant_targets(_GM_CAPABILITY, "event_id")
    return WorldEntityVisibility(
        campaign_view_denied_entity_ids=_campaign_view_denied_entity_ids(
            access, connection, reader_only=reader_only
        ),
        character_visibility=resolve_world_character_visibility(access),
        include_draft_events=access.has_capability(_GM_CAPABILITY) and not reader_only,
        draft_event_allowed_ids=draft_allowed,
        draft_event_denied_ids=draft_denied,
        # P15-C13-S02-T03 correction F-3/C-3: a player character's visibility is decided again inside each statement
        # that discloses it (the precomputed set above can only be stricter)
        pc_gate=build_pc_gate(
            user_id=access.user_id,
            campaign_id=access.campaign_id,
            world_id=timeline_world_id(connection, access.timeline_id),
            capability=_GM_CAPABILITY,
            mode="reference",
            reader_only=reader_only,
        ),
    )


def _status_fields(summary: EntityStatusSummary) -> dict[str, Any]:
    return {
        "canon_status": summary.canon_status,
        "lifecycle_status": summary.lifecycle_status,
        "superseded_by": (
            None
            if summary.superseded_by_entity_id is None
            else SupersededByResponse(
                entity_id=summary.superseded_by_entity_id, name=summary.superseded_by_name
            )
        ),
    }


# ---------------------------------------------------------------------------
# Response contracts
# ---------------------------------------------------------------------------


class WorldEntityCardResponse(BaseModel):
    entity_id: uuid.UUID
    category: WorldCategory
    entity_type_code: str
    name: str
    summary: str | None
    canon_status: str
    lifecycle_status: str


class WorldEntitySearchResponse(BaseModel):
    items: list[WorldEntityCardResponse]
    next_cursor: str | None


class WorldCategoryCountsResponse(BaseModel):
    """Authorized totals per World category for the same search, over every
    page — never a count of what is loaded."""

    counts: dict[WorldCategory, int]
    total: int


class RelationshipCardResponse(BaseModel):
    relationship_id: uuid.UUID
    relationship_type_code: str
    description: str | None
    participant_entity_ids: list[uuid.UUID]


class RelationshipListResponse(BaseModel):
    items: list[RelationshipCardResponse]
    next_cursor: str | None


class SupersededByResponse(BaseModel):
    entity_id: uuid.UUID
    name: str | None


class LocationCrumbResponse(BaseModel):
    location_id: uuid.UUID
    name: str
    location_type_code: str


class LocationDetailResponse(BaseModel):
    authoring: RecordAuthoringResponse
    location_id: uuid.UUID
    name: str
    summary: str | None
    location_type_code: str
    parent_location_id: uuid.UUID | None
    breadcrumbs: list[LocationCrumbResponse]
    population: int | None
    building_use: str | None
    danger_level: int | None
    is_searched: bool | None
    is_destroyed: bool | None
    alarm_level: int | None
    condition_notes: str | None
    canon_status: str
    lifecycle_status: str
    superseded_by: "SupersededByResponse | None" = None


class LocationChildResponse(BaseModel):
    location_id: uuid.UUID
    name: str
    location_type_code: str
    summary: str | None
    canon_status: str
    lifecycle_status: str
    # The visible places between the parent (excluded) and this place (excluded), top to bottom.
    path: list[LocationCrumbResponse]


class LocationChildrenResponse(BaseModel):
    items: list[LocationChildResponse]
    next_cursor: str | None


class ReligionDetailResponse(BaseModel):
    authoring: RecordAuthoringResponse
    religion_id: uuid.UUID
    name: str
    summary: str | None
    pantheon_structure: str | None
    serving_organization_ids: list[uuid.UUID]
    canon_status: str
    lifecycle_status: str
    superseded_by: "SupersededByResponse | None" = None


class OrganizationLinkResponse(BaseModel):
    entity_id: uuid.UUID
    name: str


class OrganizationDetailResponse(BaseModel):
    authoring: RecordAuthoringResponse
    organization_id: uuid.UUID
    name: str
    summary: str | None
    kind_code: str
    organization_type_code: str
    public_description: str | None
    parent: OrganizationLinkResponse | None
    headquarters: OrganizationLinkResponse | None
    religion: OrganizationLinkResponse | None
    status_code: str | None
    status_effective: str | None = None
    status_takes_effect_later: bool = False
    founded: str | None = None
    dissolved: str | None = None
    government_form: str | None = None
    ideology: str | None = None
    canon_status: str
    lifecycle_status: str
    superseded_by: "SupersededByResponse | None" = None


class ItemDetailResponse(BaseModel):
    authoring: RecordAuthoringResponse
    item_instance_id: uuid.UUID
    name: str
    summary: str | None
    item_definition_id: uuid.UUID | None
    origin_notes: str | None
    quantity: int | None
    condition_percentage: int | None
    charges_current: int | None
    charges_maximum: int | None
    is_equipped: bool | None
    is_destroyed: bool | None


class EventParticipantResponse(BaseModel):
    entity_id: uuid.UUID
    role_code: str | None


class EventLocationResponse(BaseModel):
    location_id: uuid.UUID
    role: str | None


class EventDetailResponse(BaseModel):
    event_id: uuid.UUID
    name: str
    summary: str | None
    event_type_code: str
    event_status_code: str
    world_time_id: uuid.UUID
    details: str | None
    session_id: uuid.UUID | None
    participants: list[EventParticipantResponse]
    locations: list[EventLocationResponse]
    # What happened, to whom, and when (CP-9a); null for an event with nothing to add.
    explanation: EventExplanationResponse | None = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get(
    "/campaigns/{campaign_id}/world/search",
    response_model=WorldEntitySearchResponse,
    status_code=200,
)
def search_world_entities_endpoint(
    # campaign_id is bound from the path by require_campaign_capability's own
    # dependency; this handler never needs it directly.
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
    category: Annotated[list[WorldCategory] | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=_MAX_QUERY_LEN)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[str | None, Query()] = None,
    include_noncanon: Annotated[bool, Query()] = False,
    include_archived: Annotated[bool, Query()] = False,
    canon_status: Annotated[
        list[Literal["draft", "proposed", "approved", "rejected", "canon", "superseded"]] | None,
        Query(),
    ] = None,
    character_type: Annotated[Literal["npc", "player_character"] | None, Query()] = None,
    entity_type: Annotated[list[str] | None, Query()] = None,
) -> WorldEntitySearchResponse:
    """Type-filtered, text-searchable, cursor-paginated browse over every
    authorized entity-rooted World Explorer category. `category` may be
    repeated (`?category=location&category=item`); omitted means every
    category. `q` is a bounded case-insensitive substring match over name
    and summary. By default only `canon`, active definitions are listed;
    a `canon.edit` holder may add `include_noncanon` and/or `include_archived`
    (GM preview) — for anyone else the flags are silently ignored. `canon_status`
    (repeatable) narrows the result to those statuses and is likewise
    honoured only for a `canon.edit` holder. An empty result — including for an authorized search with
    no visible matches — returns `items: []`, never an existence hint.
    `character_type` (`npc` or `player_character`) narrows the `character`
    category to that one type before pagination; it is only accepted when
    `category=character` is the sole category (422 otherwise). It changes no
    visibility rule. `entity_type` (repeatable) generalizes it: every value must be a type code
    of a requested category (any category when `category` is omitted), otherwise 422; it
    narrows the listing before pagination and changes no visibility rule."""
    categories = list(category) if category else list(WORLD_CATEGORY_TYPE_CODES)
    if character_type is not None and categories != ["character"]:
        # The same fixed 422 FastAPI's own query validation produces.
        raise RequestValidationError(
            [
                {
                    "type": "value_error",
                    "loc": ("query", "character_type"),
                    "msg": "character_type requires category=character as the only category.",
                    "input": character_type,
                }
            ]
        )
    type_codes: list[str] = []
    for cat in categories:
        type_codes.extend(WORLD_CATEGORY_TYPE_CODES[cat])
    if character_type is not None:
        type_codes = [character_type]
    if entity_type:
        outside = [t for t in entity_type if t not in type_codes]
        if outside:
            raise RequestValidationError(
                [
                    {
                        "type": "value_error",
                        "loc": ("query", "entity_type"),
                        "msg": "entity_type must be a type of a requested category.",
                        "input": outside[0],
                    }
                ]
            )
        type_codes = [t for t in type_codes if t in entity_type]

    keyset = decode_typed_cursor(cursor, keyset=ENTITY_SEARCH_KEYSET, fields=("str", "uuid"))
    after_name = cast(str, keyset[0]) if keyset is not None else None
    after_entity_id = cast(uuid.UUID, keyset[1]) if keyset is not None else None

    draft_denied, draft_allowed = access.resource_grant_targets(_GM_CAPABILITY, "event_id")

    cards = search_world_entities(
        connection,
        world_id=timeline_world_id(connection, access.timeline_id),
        timeline_id=access.timeline_id,
        category_type_codes=type_codes,
        query_text=q,
        campaign_view_denied_entity_ids=_grant_denied_entity_ids(access)
        | lifecycle_hidden_entity_ids(
            connection,
            world_id=timeline_world_id(connection, access.timeline_id),
            mode="browse",
            viewer_user_id=access.user_id,
            campaign_id=access.campaign_id,
            can_edit_canon=access.has_capability(_GM_CAPABILITY),
            include_noncanon=include_noncanon,
            include_archived=include_archived,
        ),
        character_visibility=resolve_world_character_visibility(access),
        include_draft_events=access.has_capability(_GM_CAPABILITY),
        draft_event_allowed_ids=draft_allowed,
        draft_event_denied_ids=draft_denied,
        # correction F-3/C-3: the player-character rule judged inside the content statement itself
        pc_gate=build_pc_gate(
            user_id=access.user_id,
            campaign_id=access.campaign_id,
            world_id=timeline_world_id(connection, access.timeline_id),
            capability=_GM_CAPABILITY,
            mode="browse",
            include_noncanon=include_noncanon,
            include_archived=include_archived,
        ),
        limit=limit,
        after_name=after_name,
        after_entity_id=after_entity_id,
        canon_status_codes=(
            list(canon_status)
            if canon_status and _may_preview_unpublished(access, connection)
            else None
        ),
    )

    page = build_page(
        cards,
        limit=limit,
        keyset=ENTITY_SEARCH_KEYSET,
        cursor_key=lambda card: [card.name_sort, card.entity_id],
    )
    return WorldEntitySearchResponse(
        items=[
            WorldEntityCardResponse(
                entity_id=card.entity_id,
                category=card.category,  # type: ignore[arg-type]
                entity_type_code=card.entity_type_code,
                name=card.name,
                summary=card.summary,
                canon_status=card.canon_status,
                lifecycle_status=card.lifecycle_status,
            )
            for card in page.items
        ],
        next_cursor=page.next_cursor,
    )


@router.get(
    "/campaigns/{campaign_id}/world/search/counts",
    response_model=WorldCategoryCountsResponse,
    status_code=200,
)
def count_world_entities_endpoint(
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
    q: Annotated[str | None, Query(max_length=_MAX_QUERY_LEN)] = None,
    include_noncanon: Annotated[bool, Query()] = False,
    include_archived: Annotated[bool, Query()] = False,
) -> WorldCategoryCountsResponse:
    """The complete number of entries per World category (every category is
    present, `0` included) and in total for the same search, under exactly the
    visibility `GET .../world/search` applies — the same campaign and timeline,
    per-entity denies, character tiers, event scope and the `canon.edit`-only
    draft/archived preview flags. Each category is counted independently of
    any selected category, and the total is the sum, so "All entries" equals
    the result set a client would page through."""
    world_id = timeline_world_id(connection, access.timeline_id)
    draft_denied, draft_allowed = access.resource_grant_targets(_GM_CAPABILITY, "event_id")
    type_codes = [code for codes in WORLD_CATEGORY_TYPE_CODES.values() for code in codes]
    counts = count_world_entities(
        connection,
        world_id=world_id,
        timeline_id=access.timeline_id,
        category_type_codes=type_codes,
        query_text=q,
        campaign_view_denied_entity_ids=_grant_denied_entity_ids(access)
        | lifecycle_hidden_entity_ids(
            connection,
            world_id=world_id,
            mode="browse",
            viewer_user_id=access.user_id,
            campaign_id=access.campaign_id,
            can_edit_canon=access.has_capability(_GM_CAPABILITY),
            include_noncanon=include_noncanon,
            include_archived=include_archived,
        ),
        character_visibility=resolve_world_character_visibility(access),
        include_draft_events=access.has_capability(_GM_CAPABILITY),
        draft_event_allowed_ids=draft_allowed,
        draft_event_denied_ids=draft_denied,
        # correction F-3/C-3: the player-character rule judged inside the count statement itself
        pc_gate=build_pc_gate(
            user_id=access.user_id,
            campaign_id=access.campaign_id,
            world_id=world_id,
            capability=_GM_CAPABILITY,
            mode="browse",
            include_noncanon=include_noncanon,
            include_archived=include_archived,
        ),
    )
    return WorldCategoryCountsResponse(
        counts=counts,  # type: ignore[arg-type]
        total=sum(counts.values()),
    )


@router.get(
    "/campaigns/{campaign_id}/world/relationships",
    response_model=RelationshipListResponse,
    status_code=200,
)
def list_world_relationships_endpoint(
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
    q: Annotated[str | None, Query(max_length=_MAX_QUERY_LEN)] = None,
    type: Annotated[str | None, Query(max_length=64)] = None,
    related_entity_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[str | None, Query()] = None,
) -> RelationshipListResponse:
    """Relationships in the campaign's world, cursor-paginated. A
    relationship is returned only when every participant is independently
    discoverable by the caller (Issue 1 — a card never carries a
    participant id the audience has no route to, and this route agrees with
    `GET /campaigns/{id}/relationships/{id}`). Filtered further by `q`
    (substring over description), `type`, and `related_entity_id`. See
    `dnd_ai.queries.world_explorer.list_world_relationships`."""
    keyset = decode_typed_cursor(cursor, keyset=RELATIONSHIP_KEYSET, fields=("uuid",))
    after_relationship_id = cast(uuid.UUID, keyset[0]) if keyset is not None else None

    cards = list_world_relationships(
        connection,
        world_id=timeline_world_id(connection, access.timeline_id),
        timeline_id=access.timeline_id,
        query_text=q,
        relationship_type_code=type,
        related_entity_id=related_entity_id,
        visibility=resolve_world_entity_visibility(access, connection),
        limit=limit,
        after_relationship_id=after_relationship_id,
        include_private=access.has_capability("canon.edit"),
    )

    page = build_page(
        cards,
        limit=limit,
        keyset=RELATIONSHIP_KEYSET,
        cursor_key=lambda card: [card.relationship_id],
    )
    return RelationshipListResponse(
        items=[
            RelationshipCardResponse(
                relationship_id=card.relationship_id,
                relationship_type_code=card.relationship_type_code,
                description=card.description,
                participant_entity_ids=list(card.participant_entity_ids),
            )
            for card in page.items
        ],
        next_cursor=page.next_cursor,
    )


@router.get(
    "/campaigns/{campaign_id}/world/locations/{location_id}",
    response_model=LocationDetailResponse,
    status_code=200,
)
def get_location_endpoint(
    location_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
) -> LocationDetailResponse:
    denied = _campaign_view_denied_entity_ids(access, connection)
    view = get_location_view(
        connection,
        location_id=location_id,
        timeline_id=access.timeline_id,
        expected_world_id=timeline_world_id(connection, access.timeline_id),
        denied_entity_ids=denied,
    )
    return LocationDetailResponse(
        authoring=record_authoring_response(connection, access=access, entity_type_code="location"),
        location_id=view.location_id,
        name=view.name,
        summary=view.summary,
        location_type_code=view.location_type_code,
        parent_location_id=view.parent_location_id,
        breadcrumbs=[
            LocationCrumbResponse(
                location_id=c.location_id, name=c.name, location_type_code=c.location_type_code
            )
            for c in view.breadcrumbs
        ],
        population=view.population,
        building_use=view.building_use,
        # Editors only (owner decision D1): a dungeon's danger rating is GM-facing. A member
        # without canon.edit receives null, the same answer as for an unrated dungeon.
        danger_level=view.danger_level if access.has_capability(_GM_CAPABILITY) else None,
        is_searched=view.is_searched,
        is_destroyed=view.is_destroyed,
        alarm_level=view.alarm_level,
        # GM-only (D-3, data class GM_ONLY): never projected to a member without canon.edit.
        condition_notes=view.condition_notes if access.has_capability(_GM_CAPABILITY) else None,
        **_status_fields(
            get_entity_status_summary(connection, entity_id=location_id, hidden_entity_ids=denied)
        ),
    )


@router.get(
    "/campaigns/{campaign_id}/world/locations/{location_id}/children",
    response_model=LocationChildrenResponse,
    status_code=200,
)
def list_location_children_endpoint(
    location_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
    q: Annotated[str | None, Query(max_length=_MAX_QUERY_LEN)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[str | None, Query()] = None,
    include_noncanon: Annotated[bool, Query()] = False,
    include_archived: Annotated[bool, Query()] = False,
) -> LocationChildrenResponse:
    """The visible places directly inside a place, a page at a time, or (with `q`) the visible places
    reachable below it through visible places only whose name or summary contains `q`. The parent must
    pass the location detail route's own test (same world, not denied in reference mode), otherwise
    the same 404. A listed place passes `/world/search`'s browse visibility: grant denies plus the
    lifecycle filter, with `include_noncanon` / `include_archived` honoured only for a `canon.edit`
    holder that also holds `world.canon.read_private`. Hidden places are removed in SQL before
    paging. No totals, no child counts and no "has children" flag."""
    keyset = decode_typed_cursor(cursor, keyset=LOCATION_CHILDREN_KEYSET, fields=("str", "uuid"))
    after_name = cast(str, keyset[0]) if keyset is not None else None
    after_location_id = cast(uuid.UUID, keyset[1]) if keyset is not None else None

    world_id = timeline_world_id(connection, access.timeline_id)
    cards = list_location_children(
        connection,
        parent_location_id=location_id,
        world_id=world_id,
        parent_denied_entity_ids=_campaign_view_denied_entity_ids(access, connection),
        hidden_entity_ids=_grant_denied_entity_ids(access)
        | lifecycle_hidden_entity_ids(
            connection,
            world_id=world_id,
            mode="browse",
            viewer_user_id=access.user_id,
            campaign_id=access.campaign_id,
            can_edit_canon=access.has_capability(_GM_CAPABILITY),
            include_noncanon=include_noncanon,
            include_archived=include_archived,
        ),
        query_text=q,
        limit=limit,
        after_name=after_name,
        after_location_id=after_location_id,
    )
    page = build_page(
        cards,
        limit=limit,
        keyset=LOCATION_CHILDREN_KEYSET,
        cursor_key=lambda card: [card.name_sort, card.location_id],
    )
    return LocationChildrenResponse(
        items=[
            LocationChildResponse(
                location_id=card.location_id,
                name=card.name,
                location_type_code=card.location_type_code,
                summary=card.summary,
                canon_status=card.canon_status,
                lifecycle_status=card.lifecycle_status,
                path=[
                    LocationCrumbResponse(
                        location_id=c.location_id,
                        name=c.name,
                        location_type_code=c.location_type_code,
                    )
                    for c in card.path
                ],
            )
            for card in page.items
        ],
        next_cursor=page.next_cursor,
    )


@router.get(
    "/campaigns/{campaign_id}/world/religions/{religion_id}",
    response_model=ReligionDetailResponse,
    status_code=200,
)
def get_religion_endpoint(
    religion_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
) -> ReligionDetailResponse:
    denied = _campaign_view_denied_entity_ids(access, connection)
    view = get_religion_view(
        connection,
        religion_id=religion_id,
        expected_world_id=timeline_world_id(connection, access.timeline_id),
        denied_entity_ids=denied,
    )
    return ReligionDetailResponse(
        authoring=record_authoring_response(connection, access=access, entity_type_code="religion"),
        religion_id=view.religion_id,
        name=view.name,
        summary=view.summary,
        pantheon_structure=view.pantheon_structure,
        serving_organization_ids=list(view.serving_organization_ids),
        **_status_fields(
            get_entity_status_summary(connection, entity_id=religion_id, hidden_entity_ids=denied)
        ),
    )


@router.get(
    "/campaigns/{campaign_id}/world/organizations/{organization_id}",
    response_model=OrganizationDetailResponse,
    status_code=200,
)
def get_organization_detail_endpoint(
    organization_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
) -> OrganizationDetailResponse:
    denied = _campaign_view_denied_entity_ids(access, connection)
    view = get_organization_detail_view(
        connection,
        organization_id=organization_id,
        timeline_id=access.timeline_id,
        expected_world_id=timeline_world_id(connection, access.timeline_id),
        denied_entity_ids=denied,
    )

    clock = resolve_effective_clock(connection, timeline_id=access.timeline_id)
    latest = read_latest_status(
        connection,
        timeline_id=access.timeline_id,
        organization_id=organization_id,
        clock_key=None if clock is None else clock.sort_key,
    )

    def link(value: Any) -> OrganizationLinkResponse | None:
        return (
            None
            if value is None
            else OrganizationLinkResponse(entity_id=value.entity_id, name=value.name)
        )

    return OrganizationDetailResponse(
        authoring=record_authoring_response(
            connection, access=access, entity_type_code="organization"
        ),
        organization_id=view.organization_id,
        name=view.name,
        summary=view.summary,
        kind_code=view.kind_code,
        organization_type_code=view.organization_type_code,
        public_description=view.public_description,
        parent=link(view.parent),
        headquarters=link(view.headquarters),
        religion=link(view.religion),
        status_code=view.status_code,
        status_effective=latest.effective,
        status_takes_effect_later=latest.takes_effect_later,
        founded=view.founded,
        dissolved=view.dissolved,
        government_form=view.government_form,
        ideology=view.ideology,
        **_status_fields(
            get_entity_status_summary(
                connection, entity_id=organization_id, hidden_entity_ids=denied
            )
        ),
    )


@router.get(
    "/campaigns/{campaign_id}/world/items/{item_instance_id}",
    response_model=ItemDetailResponse,
    status_code=200,
)
def get_item_endpoint(
    item_instance_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
) -> ItemDetailResponse:
    denied = _campaign_view_denied_entity_ids(access, connection)
    view = get_item_view(
        connection,
        item_instance_id=item_instance_id,
        campaign_id=access.campaign_id,
        expected_world_id=timeline_world_id(connection, access.timeline_id),
        denied_entity_ids=denied,
    )
    return ItemDetailResponse(
        authoring=record_authoring_response(
            connection, access=access, entity_type_code="item_instance"
        ),
        item_instance_id=view.item_instance_id,
        name=view.name,
        summary=view.summary,
        item_definition_id=view.item_definition_id,
        # GM-only (D-3, data class GM_ONLY).
        origin_notes=(
            view.origin_notes
            if item_origin_notes_visible(access, connection, item_instance_id)
            else None
        ),
        quantity=view.quantity,
        condition_percentage=view.condition_percentage,
        charges_current=view.charges_current,
        charges_maximum=view.charges_maximum,
        is_equipped=view.is_equipped,
        is_destroyed=view.is_destroyed,
    )


@router.get(
    "/campaigns/{campaign_id}/world/events/{event_id}",
    response_model=EventDetailResponse,
    status_code=200,
)
def get_event_endpoint(
    event_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
) -> EventDetailResponse:
    denied = _campaign_view_denied_entity_ids(access, connection)
    draft_denied, draft_allowed = access.resource_grant_targets(_GM_CAPABILITY, "event_id")
    view = get_event_view(
        connection,
        event_id=event_id,
        timeline_id=access.timeline_id,
        expected_world_id=timeline_world_id(connection, access.timeline_id),
        denied_entity_ids=denied,
        include_draft=access.has_capability(_GM_CAPABILITY),
        draft_allowed=event_id in draft_allowed,
        draft_denied=event_id in draft_denied,
        character_visibility=resolve_world_character_visibility(access),
        # correction F-3/C-3: participants that are player characters are judged inside the participant statement
        pc_gate=build_pc_gate(
            user_id=access.user_id,
            campaign_id=access.campaign_id,
            world_id=timeline_world_id(connection, access.timeline_id),
            capability=_GM_CAPABILITY,
            mode="reference",
        ),
    )
    return EventDetailResponse(
        event_id=view.event_id,
        name=view.name,
        summary=view.summary,
        event_type_code=view.event_type_code,
        event_status_code=view.event_status_code,
        world_time_id=view.world_time_id,
        # GM-only (D-3, data class GM_ONLY): the free-form event record is not a recap.
        details=view.details if access.has_capability(_GM_CAPABILITY) else None,
        # A session the caller may not view is not named, here or in the explanation.
        session_id=(
            view.session_id
            if view.session_id is not None
            and access.has_capability(_VIEW_CAPABILITY, session_id=view.session_id)
            else None
        ),
        participants=[
            EventParticipantResponse(entity_id=p.entity_id, role_code=p.role_code)
            for p in view.participants
        ],
        locations=[
            EventLocationResponse(location_id=loc.location_id, role=loc.role)
            for loc in view.locations
        ],
        explanation=explain_for_caller(access, connection, [view.event_id]).get(view.event_id),
    )
