"""Audience-filtered knowledge query endpoints.

`GET /campaigns/{campaign_id}/knowledge` (Phase 13D — new) is the
audience-filtered discovery/list side of the Knowledge screen
(docs/reference/portal-behavior.md §5.6): given a `view` and an authorized perspective, it
returns the knowledge records the caller may see, cursor-paginated, with
enough per-record data to render a compact item and navigate to detail.
Visibility, the `view` vocabulary, ordering, and the GM-vs-perspective
split are all documented on `dnd_ai.queries.knowledge_browse`.

`GET /campaigns/{campaign_id}/knowledge/{knowledge_item_id}` is the
pre-existing single-item read (`dnd_ai.queries.knowledge.
get_knowledge_view`), unchanged for its existing GM / party-perspective
callers and extended to resolve a player's character perspective the way
the list does (`resolve_member_knowledge_perspective`): the selected
character's own `knowledge.entity_knowledge` belief, else a party belief
(the chosen party, or the character's eligible parties when none is
chosen), else public lore.

Authorization: every route requires `campaign.view`. Whether the caller
may *discover* an item is `campaign.view` (a targeted deny hides it from
list and detail alike); whether the caller may see an item's *canonical /
GM-only fields* is a separate, per-item `canon.edit` decision (baseline, or
a targeted allow, minus a targeted deny) — a `canon.edit` deny only strips
those fields, it never hides an item the caller could otherwise see
(`dnd_ai.queries.knowledge_browse` documents the split). Anyone without
ground truth for an item must hold `character.view_knowledge` for the
named character; a party then counts only as an authorized pair
(`dnd_ai.api.access.resolve_party_perspective` — membership in effect at the
campaign's effective time in a party of this campaign), named explicitly or, with no party filter, each
such eligible party. A party with no character is ignored. An omitted perspective
contributes no audience-specific records to a list page, or — for the
detail route — yields the identical fixed, non-disclosing 404 a nonexistent
item produces (a knowledge item's own existence can be sensitive). Public
knowledge (`knowledge.public_knowledge`) needs no perspective: the list
includes it in every view unless the caller passes `include_public=false`,
and the detail route falls back to it. The
list's `subject_entity_id`/`source_event_id`/`source_interaction_id` are
each returned only when the caller can independently discover that
resource (`_resolve_related_id_redaction`). List and detail both carry an
optional `subject` summary (name, category, type) for display and
navigation, returned only when the caller may open the subject itself —
`resolve_subject_summaries`, which also decides the list's
`subject_entity_id`. These are reads: no idempotency
key, no `audit.change_log` row, no mutation.
"""

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import Connection, text

from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.world_authority import WORLD_CANON_READ_PRIVATE
from dnd_ai.queries.entity_lifecycle import (
    knowledge_archive_scope,
    lifecycle_hidden_entity_ids,
)
from dnd_ai.queries.knowledge import KnowledgeNotAuthorizedError, get_knowledge_view
from dnd_ai.queries.knowledge import KnowledgeView as KnowledgeViewResult
from dnd_ai.queries.knowledge_authoring import knowledge_definition_states
from dnd_ai.queries.knowledge_browse import (
    KNOWLEDGE_VIEWS,
    KNOWN_KEYSET,
    RECENT_KEYSET,
    KnowledgeListItem,
    KnowledgePublication,
    list_knowledge,
)
from dnd_ai.queries.party_membership_period import (
    CURRENT_PARTY_MEMBERSHIP_SQL,
    MembershipClock,
    membership_clock_params,
    resolve_membership_clock,
)
from dnd_ai.queries.quest import audience_tracked_quest_ids
from dnd_ai.queries.world_authority import resolve_world_authority
from dnd_ai.queries.world_explorer import discoverable_entity_ids, world_category_for_type_code

from ._shared import timeline_world_id
from .access import (
    PartyPerspectiveNotAuthorizedError,
    RecordAuthoringResponse,
    record_authoring_response,
    require_campaign_capability,
    resolve_party_perspective,
)
from .deps import get_connection
from .errors import (
    ArchiveBrowseForbiddenError,
    CursorFilterMismatchError,
    NotFoundError,
    PublicationBrowseForbiddenError,
    PublicationLifecycleConflictError,
)
from .pagination import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    CursorFieldType,
    build_page,
    decode_typed_cursor,
    peek_cursor_keyset,
)
from .world_explorer import resolve_world_entity_visibility

router = APIRouter(tags=["knowledge"])

_KNOWLEDGE_VIEW_CAPABILITY = "campaign.view"
_KNOWLEDGE_GROUND_TRUTH_CAPABILITY = "canon.edit"
_CHARACTER_KNOWLEDGE_CAPABILITY = "character.view_knowledge"

KnowledgeView = Literal["known", "rumors", "party_shared", "character_private", "recent", "public"]

KnowledgeLifecycle = Literal["active", "archived", "all"]

# `KnowledgePublication` (`published` | `unpublished`) is defined beside the query that applies it.

_MAX_QUERY_LEN = 200


# ---------------------------------------------------------------------------
# Response contracts
# ---------------------------------------------------------------------------


SubjectCategory = Literal[
    "location", "character", "organization", "religion", "item", "event", "quest"
]


class KnowledgeSubjectResponse(BaseModel):
    """What a claim is *about*, returned only when this caller may open the
    subject itself (`resolve_subject_summaries`). `category` picks the
    destination route — a World Explorer category or `quest`;
    `entity_type_code` is the finer type for the label."""

    entity_id: uuid.UUID
    name: str
    category: SubjectCategory
    entity_type_code: str


KnowledgePath = Literal["character", "party", "public"]


class CharacterKnowledgeResponse(BaseModel):
    """How the *selected character* knows a claim — present only when a valid
    knowledge path exists (`get_knowledge_view` with the player perspective),
    never merely because the caller may view the claim. `path` says where the
    knowledge comes from: the character's own record, an eligible party's
    record, or public lore. The personal fields are exactly what that record
    holds; public lore has no personal record, so only its awareness is set and
    confidence / willingness to share stay `null` — they are never invented."""

    path: KnowledgePath
    awareness_level: str | None
    confidence: int | None
    willing_to_share: bool | None


class KnowledgeResponse(BaseModel):
    knowledge_item_id: uuid.UUID
    # What the *route's* caller may do to this claim's definition. Set only by the detail route
    # (never by a member preview, whose subject has its own audience).
    authoring: RecordAuthoringResponse | None = None
    knowledge_type_code: str
    statement: str
    truth_status_code: str | None
    sensitivity: str | None
    awareness_level: str | None
    confidence: int | None
    willing_to_share: bool | None
    # The authorized subject summary, or `null` — for no subject and for one
    # this caller may not open alike (the two are indistinguishable).
    subject: KnowledgeSubjectResponse | None = None
    # Which path produced the statement above (the list's `scope`).
    scope: str = "canonical"
    # How the selected character knows this claim, or `null` when no
    # character is selected or none of its knowledge paths covers it.
    character_knowledge: CharacterKnowledgeResponse | None = None


class KnowledgeListItemResponse(BaseModel):
    knowledge_item_id: uuid.UUID
    knowledge_type_code: str
    statement: str
    truth_status_code: str | None
    sensitivity: str | None
    awareness_level: str | None
    confidence: int | None
    willing_to_share: bool | None
    scope: str
    discovery_world_time_id: uuid.UUID | None
    # `subject_entity_id` / `source_event_id` / `source_interaction_id` are
    # returned only when this caller can *independently* discover that
    # resource — the subject/source entity under the shared World Explorer
    # discoverability rule, the interaction only when it is on the caller's
    # own campaign timeline. Otherwise `null` (Issue 1 — returning the id is
    # a disclosure; the knowledge item itself stays visible either way).
    source_event_id: uuid.UUID | None
    source_interaction_id: uuid.UUID | None
    subject_entity_id: uuid.UUID | None
    # The same authorization decision as `subject_entity_id`, with the name
    # and category a card needs to label and link it (`KnowledgeResponse`).
    subject: KnowledgeSubjectResponse | None = None
    # Authoring state, present only for `canon.edit` holders (Phase 15.1).
    canon_status: str | None = None
    lifecycle_status: str | None = None


class KnowledgeListResponse(BaseModel):
    items: list[KnowledgeListItemResponse]
    next_cursor: str | None
    # Whether this caller may request `lifecycle=archived|all`: baseline campaign `canon.edit`
    # and `world.canon.read_private`. Server-computed; a member preview is always `false`.
    archive_browse_available: bool = False
    # Whether this caller may send an explicit `publication` filter -- the same standing as
    # `archive_browse_available`, computed by the same predicate. A member preview is always `false`.
    publication_browse_available: bool = False


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


def _denied_item_ids(access: AccessContext) -> frozenset[uuid.UUID]:
    """Items removed from the list entirely — a targeted `campaign.view`
    deny only. A targeted `canon.edit` deny is deliberately **not** folded
    in here: it strips an item's ground-truth fields (below), it does not
    hide an otherwise-visible item (Issue 4 — this route used to conflate
    the two, so a `canon.edit` deny made an item vanish from every caller's
    list, including a player whose party legitimately believes it, and
    disagreed with the detail route which never did this)."""
    view_denied, _ = access.resource_grant_targets(_KNOWLEDGE_VIEW_CAPABILITY, "knowledge_item_id")
    return view_denied


def _ground_truth_item_targets(
    access: AccessContext,
) -> tuple[frozenset[uuid.UUID], frozenset[uuid.UUID]]:
    """`(allowed, denied)` `knowledge_item_id` targets of a `canon.edit`
    resource grant — layered over baseline `canon.edit` per item exactly as
    `AccessContext.has_capability(..., knowledge_item_id=...)` does for the
    detail route, so list and detail agree on which items show ground truth.
    (`resource_grant_targets` itself returns `(denied, allowed)`; this flips
    to `(allowed, denied)` to match `list_knowledge`'s parameter order.)"""
    denied, allowed = access.resource_grant_targets(
        _KNOWLEDGE_GROUND_TRUTH_CAPABILITY, "knowledge_item_id"
    )
    return allowed, denied


def _subject_summaries(
    connection: Connection,
    subject_ids: set[uuid.UUID],
    *,
    discoverable_world_ids: frozenset[uuid.UUID],
    access: AccessContext,
    world_id: uuid.UUID,
    quest_party_id: uuid.UUID | None,
) -> dict[uuid.UUID, KnowledgeSubjectResponse]:
    """The summaries for those of `subject_ids` the caller may open, given
    the already-resolved World Explorer discoverable set. See
    `resolve_subject_summaries`. A fixed number of queries regardless of page
    size (one when no subject is a quest)."""
    if not subject_ids:
        return {}
    rows = connection.execute(
        text(
            "SELECT e.entity_id, e.canonical_name, et.code AS entity_type_code "
            "FROM core.entities e "
            "JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id "
            "WHERE e.entity_id = ANY(CAST(:ids AS uuid[])) AND e.world_id = :world"
        ),
        {"ids": list(subject_ids), "world": world_id},
    ).mappings()
    summaries: dict[uuid.UUID, KnowledgeSubjectResponse] = {}
    quest_names: dict[uuid.UUID, str] = {}
    for row in rows:
        category = world_category_for_type_code(row["entity_type_code"])
        if category is not None:
            if row["entity_id"] in discoverable_world_ids:
                summaries[row["entity_id"]] = KnowledgeSubjectResponse(
                    entity_id=row["entity_id"],
                    name=row["canonical_name"],
                    category=cast(SubjectCategory, category),
                    entity_type_code=row["entity_type_code"],
                )
        elif row["entity_type_code"] == "quest":
            quest_names[row["entity_id"]] = row["canonical_name"]
        # Any other type has no detail route a subject could link to.

    if quest_names:
        # The quest detail route's own contract (`dnd_ai.api.quests.
        # resolve_quest_response`): no per-quest `campaign.view` deny, not
        # lifecycle-hidden by reference, and tracked on this timeline for
        # this audience — a GM any party's row, anyone else a campaign-wide
        # row or their own authorized party's.
        is_gm = access.has_capability(_KNOWLEDGE_GROUND_TRUTH_CAPABILITY)
        hidden = lifecycle_hidden_entity_ids(
            connection,
            world_id=world_id,
            mode="reference",
            viewer_user_id=access.user_id,
            campaign_id=access.campaign_id,
            can_edit_canon=is_gm,
        )
        candidates = [
            quest_id
            for quest_id in quest_names
            if quest_id not in hidden
            and access.has_capability(_KNOWLEDGE_VIEW_CAPABILITY, quest_id=quest_id)
        ]
        for quest_id in audience_tracked_quest_ids(
            connection,
            candidates,
            timeline_id=access.timeline_id,
            world_id=world_id,
            party_id=None if is_gm else quest_party_id,
            include_all_parties=is_gm,
        ):
            summaries[quest_id] = KnowledgeSubjectResponse(
                entity_id=quest_id,
                name=quest_names[quest_id],
                category="quest",
                entity_type_code="quest",
            )
    return summaries


def resolve_subject_summaries(
    connection: Connection,
    subject_ids: set[uuid.UUID],
    *,
    access: AccessContext,
    world_id: uuid.UUID,
    quest_party_id: uuid.UUID | None,
) -> dict[uuid.UUID, KnowledgeSubjectResponse]:
    """`{subject_entity_id: summary}` for the subjects this caller may open
    — never for one they may not. Knowing a claim grants nothing about its
    subject: a World subject must be independently discoverable under the
    World Explorer rule (`discoverable_entity_ids` — characters gated by the
    discover tiers, per-entity `campaign.view` denies, unpublished
    definitions, event timeline/draft scope), and a quest subject must pass
    the quest detail route's own visibility contract under the caller's
    authorized party perspective (`quest_party_id`). A subject in another
    world, of a type with no detail route, hidden, or nonexistent is simply
    absent, so a response can never distinguish "no subject" from "a
    subject you may not see"."""
    if not subject_ids:
        return {}
    discoverable = discoverable_entity_ids(
        connection,
        list(subject_ids),
        world_id=world_id,
        timeline_id=access.timeline_id,
        visibility=resolve_world_entity_visibility(access, connection),
    )
    summaries = _subject_summaries(
        connection,
        subject_ids,
        discoverable_world_ids=discoverable,
        access=access,
        world_id=world_id,
        quest_party_id=quest_party_id,
    )
    # P15-C13-S02-T03 correction F-3/C-3: the world subjects about to be disclosed are judged again by one statement
    # (the player-character gate embedded) after their summaries were read; a subject no longer discoverable is dropped.
    world_subjects = [subject for subject in summaries if subject in discoverable]
    if world_subjects:
        still = discoverable_entity_ids(
            connection,
            world_subjects,
            world_id=world_id,
            timeline_id=access.timeline_id,
            visibility=resolve_world_entity_visibility(access, connection),
        )
        summaries = {
            subject: summary
            for subject, summary in summaries.items()
            if subject not in discoverable or subject in still
        }
    return summaries


@dataclass(frozen=True)
class _RelatedIdRedaction:
    """The per-page allow-lists for a `KnowledgeListItem`'s optional related
    ids. An id absent from its set is redacted to `null` in the response
    (Issue 1) — a knowledge item stays visible with its own content, but a
    `subject_entity_id` / `source_event_id` / `source_interaction_id` is
    returned only when this caller could independently discover that
    resource. Returning the id is itself a disclosure; it cannot be
    deferred to "the caller re-authorizes it on the next request"."""

    discoverable_entities: frozenset[uuid.UUID]
    visible_interactions: frozenset[uuid.UUID]
    subjects: dict[uuid.UUID, KnowledgeSubjectResponse]

    def subject(self, item: KnowledgeListItem) -> KnowledgeSubjectResponse | None:
        sid = item.subject_entity_id
        return self.subjects.get(sid) if sid is not None else None

    def source_event(self, item: KnowledgeListItem) -> uuid.UUID | None:
        eid = item.source_event_id
        return eid if eid is not None and eid in self.discoverable_entities else None

    def source_interaction(self, item: KnowledgeListItem) -> uuid.UUID | None:
        iid = item.source_interaction_id
        return iid if iid is not None and iid in self.visible_interactions else None


def _resolve_related_id_redaction(
    connection: Connection,
    items: tuple[KnowledgeListItem, ...],
    *,
    access: AccessContext,
    timeline_id: uuid.UUID,
    world_id: uuid.UUID,
    quest_party_id: uuid.UUID | None,
) -> _RelatedIdRedaction:
    subject_candidates = {i.subject_entity_id for i in items if i.subject_entity_id is not None}
    entity_candidates = subject_candidates | {
        i.source_event_id for i in items if i.source_event_id is not None
    }
    discoverable = (
        discoverable_entity_ids(
            connection,
            list(entity_candidates),
            world_id=world_id,
            timeline_id=timeline_id,
            visibility=resolve_world_entity_visibility(access, connection),
        )
        if entity_candidates
        else frozenset()
    )
    interaction_candidates = [
        i.source_interaction_id for i in items if i.source_interaction_id is not None
    ]
    # `interaction.interactions` has no browse/detail endpoint and no
    # resource-grant target column — the only independent "may I see this"
    # signal is that the interaction happened on the caller's own resolved
    # campaign timeline (its own events are already visible to a
    # `campaign.view` member). A cross-timeline reference is redacted.
    visible_interactions: frozenset[uuid.UUID] = frozenset()
    if interaction_candidates:
        visible_interactions = frozenset(
            connection.execute(
                text(
                    "SELECT interaction_id FROM interaction.interactions "
                    "WHERE interaction_id = ANY(CAST(:ids AS uuid[])) AND timeline_id = :timeline"
                ),
                {"ids": interaction_candidates, "timeline": timeline_id},
            ).scalars()
        )
    return _RelatedIdRedaction(
        discoverable_entities=discoverable,
        visible_interactions=visible_interactions,
        subjects=_subject_summaries(
            connection,
            subject_candidates,
            discoverable_world_ids=discoverable,
            access=access,
            world_id=world_id,
            quest_party_id=quest_party_id,
        ),
    )


@dataclass(frozen=True)
class MemberKnowledgePerspective:
    """The audience a player's Knowledge request resolves to (see
    `resolve_member_knowledge_perspective`). Every id is already authorized."""

    party_id: uuid.UUID | None
    """The explicit party filter, authorized as a `(character, party)` pair."""
    eligible_party_ids: tuple[uuid.UUID, ...]
    """With no party filter: every party the character may be seen through."""
    knower_id: uuid.UUID | None
    """The selected character, when the caller holds `character.view_knowledge`."""


_NO_MEMBER_PERSPECTIVE = MemberKnowledgePerspective(None, (), None)


def _eligible_party_ids(
    connection: Connection,
    *,
    access: AccessContext,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    membership_clock: MembershipClock,
) -> tuple[uuid.UUID, ...]:
    """The parties `character_id` is currently a member of on the caller's
    timeline (the effective campaign clock lies in the membership's half-open
    period; no clock means none) and that belong to `campaign_id` — the
    per-party checks of `resolve_party_perspective`, and the session
    bootstrap's `authorized_parties` derivation, for every party at once. The
    caller has already proven `character.view_knowledge` for the character."""
    return tuple(
        connection.execute(
            text(f"""
                SELECT DISTINCT pm.party_id
                FROM campaign.party_memberships pm
                JOIN campaign.campaign_parties cp
                  ON cp.party_id = pm.party_id AND cp.campaign_id = :campaign
                WHERE pm.timeline_id = :timeline
                  AND pm.member_entity_id = :character
                  AND {CURRENT_PARTY_MEMBERSHIP_SQL}
                ORDER BY pm.party_id
            """),
            {
                "campaign": campaign_id,
                "timeline": access.timeline_id,
                "character": character_id,
                **membership_clock_params(membership_clock),
            },
        ).scalars()
    )


def resolve_member_knowledge_perspective(
    connection: Connection,
    *,
    access: AccessContext,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID | None,
    party_id: uuid.UUID | None,
    membership_clock: MembershipClock | None = None,
) -> MemberKnowledgePerspective:
    """The player Knowledge perspective: the selected character is the
    perspective and a party only *filters* its party-derived part.

    - No character: no audience at all (public only) — a leftover `party_id`
      is ignored, never trusted on its own.
    - Character and party: `resolve_party_perspective` authorizes the pair
      (an unauthorized pair is its fixed, non-disclosing 404); the
      character's own knowledge stays in view.
    - Character only: if the caller holds `character.view_knowledge` for it,
      the character's own knowledge plus that of its eligible parties
      (`_eligible_party_ids`); otherwise nothing audience-specific, exactly as
      an omitted perspective."""
    if character_id is None:
        return _NO_MEMBER_PERSPECTIVE
    # One effective clock for every membership decision of this call (and of the caller's, when
    # it passes one in).
    clock = membership_clock or resolve_membership_clock(connection, timeline_id=access.timeline_id)
    if party_id is not None:
        authorized_party_id = resolve_party_perspective(
            connection,
            access=access,
            campaign_id=campaign_id,
            character_id=character_id,
            party_id=party_id,
            membership_clock=clock,
        )
        return MemberKnowledgePerspective(authorized_party_id, (), character_id)
    if access.denies_whole_character(character_id) or not access.has_capability(
        _CHARACTER_KNOWLEDGE_CAPABILITY, character_id=character_id
    ):
        return _NO_MEMBER_PERSPECTIVE
    return MemberKnowledgePerspective(
        None,
        _eligible_party_ids(
            connection,
            access=access,
            campaign_id=campaign_id,
            character_id=character_id,
            membership_clock=clock,
        ),
        character_id,
    )


@router.get(
    "/campaigns/{campaign_id}/knowledge",
    response_model=KnowledgeListResponse,
    status_code=200,
)
def list_knowledge_endpoint(
    campaign_id: uuid.UUID,
    access: Annotated[
        AccessContext, Depends(require_campaign_capability(_KNOWLEDGE_VIEW_CAPABILITY))
    ],
    connection: Annotated[Connection, Depends(get_connection)],
    view: Annotated[KnowledgeView, Query()] = "known",
    character_id: Annotated[uuid.UUID | None, Query()] = None,
    party_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=_MAX_QUERY_LEN)] = None,
    type: Annotated[str | None, Query(max_length=64)] = None,
    include_public: Annotated[bool, Query()] = True,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[str | None, Query()] = None,
    lifecycle: Annotated[KnowledgeLifecycle, Query()] = "active",
    publication: Annotated[KnowledgePublication | None, Query()] = None,
) -> KnowledgeListResponse:
    """The audience-filtered Knowledge screen list. See
    `dnd_ai.queries.knowledge_browse` for the `view` vocabulary and
    semantics. `character_id` is the perspective and `party_id` an
    optional filter of its party-derived part (`resolve_member_knowledge_
    perspective`); a GM still selects a party view only by an authorized
    `(character_id, party_id)` pair. Public knowledge needs no perspective and is
    included in every view by default — an omitted perspective yields just
    the public items, never an error or an existence hint. `include_public=
    false` is the explicit opt-out; `view=public` is the public-only
    filter. An item both public and in the caller's audience is listed once,
    in its audience-specific projection."""
    return resolve_knowledge_list(
        connection,
        access=access,
        campaign_id=campaign_id,
        view=view,
        character_id=character_id,
        party_id=party_id,
        q=q,
        type=type,
        include_public=include_public,
        limit=limit,
        cursor=cursor,
        lifecycle=lifecycle,
        publication=publication,
    )


def can_author_browse_knowledge(
    connection: Connection, *, access: AccessContext, world_id: uuid.UUID
) -> bool:
    """The one author-browse standing behind both `lifecycle=archived|all` (DR-5) and an explicit
    `publication` filter (C21): the **baseline** campaign `canon.edit` (a claim-targeted grant is
    never baseline) and `world.canon.read_private` on the campaign's world. Independent of the
    historical direct read by id, which stays open to every caller who can see published history."""
    if not access.has_capability(_KNOWLEDGE_GROUND_TRUTH_CAPABILITY):
        return False
    authority = resolve_world_authority(connection, user_id=access.user_id, world_id=world_id)
    return authority is not None and authority.has_capability(WORLD_CANON_READ_PRIVATE)


def knowledge_cursor_keyset(
    *,
    base: str,
    surface: tuple[str, ...],
    campaign_id: uuid.UUID,
    view: str,
    character_id: uuid.UUID | None,
    party_id: uuid.UUID | None,
    q: str | None,
    type: str | None,
    include_public: bool,
    lifecycle: KnowledgeLifecycle,
    publication: KnowledgePublication | None,
) -> str:
    """`{base}:v2:{digest}`: a Knowledge cursor's keyset name, binding the cursor to the whole request
    scope it was issued under (C21 plan section 5.3). `base` is the sort family; the digest is the
    first 16 hex characters of SHA-256 over the canonical JSON of the surface (the list, or one
    member's preview), the campaign and every filter. It holds no user, role or authorization result:
    a cursor carries no authority, and every page re-runs every decision. `q` normalizes `""` to
    `None`; `publication` must already be normalized by the caller (`published` under an archived or
    `all` lifecycle is the same request as none)."""
    scope = {
        "surface": list(surface),
        "campaign_id": str(campaign_id),
        "view": view,
        "character_id": None if character_id is None else str(character_id),
        "party_id": None if party_id is None else str(party_id),
        "q": q or None,
        "type": type,
        "include_public": include_public,
        "lifecycle": lifecycle,
        "publication": publication,
    }
    canonical = json.dumps(scope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return f"{base}:v2:{digest}"


def _reject_mismatched_cursor(cursor: str | None, *, expected_keyset: str) -> None:
    """A well-formed cursor of this list's own families (`knowledge_by_statement` or
    `knowledge_recent`) under any other keyset name -- another filter, another campaign, another
    surface or a pre-C21 name -- is a safe 400: restart rather than page across filters. Anything
    else (malformed, or another endpoint's cursor) is left to `decode_typed_cursor`, the 422."""
    name = peek_cursor_keyset(cursor)
    if name is None or name == expected_keyset:
        return
    if name.split(":", 1)[0] in (KNOWN_KEYSET, RECENT_KEYSET):
        raise CursorFilterMismatchError()


def resolve_knowledge_list(
    connection: Connection,
    *,
    access: AccessContext,
    campaign_id: uuid.UUID,
    view: KnowledgeView,
    character_id: uuid.UUID | None,
    party_id: uuid.UUID | None,
    q: str | None,
    type: str | None,
    include_public: bool,
    limit: int,
    cursor: str | None,
    lifecycle: KnowledgeLifecycle = "active",
    publication: KnowledgePublication | None = None,
    allow_archive_browse: bool = True,
    cursor_surface: tuple[str, ...] = ("list",),
) -> KnowledgeListResponse:
    """The audience-filtered list for `access`. The one derivation behind both a member's own
    request and the audience preview (`dnd_ai.api.preview`), which passes the **subject's**
    resolved `AccessContext` in place of the actor's, no `publication` and its own `cursor_surface`.

    Check order: eligibility (403 `archive_browse_forbidden` for a lifecycle, then 403
    `publication_browse_forbidden`), the publication/lifecycle combination (422), then the cursor
    (400/422). An ineligible caller never reaches the combination check."""
    include_ground_truth = access.has_capability(_KNOWLEDGE_GROUND_TRUTH_CAPABILITY)
    world_id = timeline_world_id(connection, access.timeline_id)
    author_browse_available = allow_archive_browse and can_author_browse_knowledge(
        connection, access=access, world_id=world_id
    )
    if lifecycle != "active" and not author_browse_available:
        raise ArchiveBrowseForbiddenError()
    if publication is not None and not author_browse_available:
        raise PublicationBrowseForbiddenError()
    if publication == "unpublished" and lifecycle != "active":
        raise PublicationLifecycleConflictError()
    # Archive browsing is published history, so `published` there is the same request as none.
    effective_publication = None if lifecycle != "active" else publication

    eligible_party_ids: tuple[uuid.UUID, ...] = ()
    authorized_knower_id: uuid.UUID | None = None
    if include_ground_truth:
        # A GM's management views keep their own contract: an explicit pair
        # selects that party's view, otherwise the canonical projection.
        authorized_party_id = resolve_party_perspective(
            connection,
            access=access,
            campaign_id=campaign_id,
            character_id=character_id,
            party_id=party_id,
        )
        if character_id is not None and access.has_capability(
            _CHARACTER_KNOWLEDGE_CAPABILITY, character_id=character_id
        ):
            authorized_knower_id = character_id
    else:
        perspective = resolve_member_knowledge_perspective(
            connection,
            access=access,
            campaign_id=campaign_id,
            character_id=character_id,
            party_id=party_id,
        )
        authorized_party_id = perspective.party_id
        eligible_party_ids = perspective.eligible_party_ids
        authorized_knower_id = perspective.knower_id

    time_ordered = view == "recent"
    base_keyset = RECENT_KEYSET if time_ordered else KNOWN_KEYSET
    keyset_name = knowledge_cursor_keyset(
        base=base_keyset,
        surface=cursor_surface,
        campaign_id=campaign_id,
        view=view,
        character_id=character_id,
        party_id=party_id,
        q=q,
        type=type,
        include_public=include_public,
        lifecycle=lifecycle,
        publication=effective_publication,
    )
    # `recent` orders by an integer world-time sort key (nullable); every
    # other view orders by a bounded statement-prefix string. A cursor
    # shaped for the wrong one — or carrying a non-int / non-UUID / `null`
    # value — is rejected as `invalid_cursor` (422) here, never converted
    # with a bare `int()`/`uuid.UUID()` that would raise deeper (500).
    cursor_fields: tuple[CursorFieldType, ...] = (
        ("int_or_none", "uuid") if time_ordered else ("str", "uuid")
    )
    _reject_mismatched_cursor(cursor, expected_keyset=keyset_name)
    keyset = decode_typed_cursor(cursor, keyset=keyset_name, fields=cursor_fields)
    after_statement: str | None = None
    after_time_sort: int | None = None
    after_record_id: uuid.UUID | None = None
    if keyset is not None:
        after_record_id = cast(uuid.UUID, keyset[1])
        if time_ordered:
            after_time_sort = cast("int | None", keyset[0])
        else:
            after_statement = cast(str, keyset[0])

    ground_truth_allowed, ground_truth_denied = _ground_truth_item_targets(access)
    # Phase 15.1 draft/published separation: everyone sees only published, active
    # claims in lists; a `canon.edit` holder also sees unpublished ones. An eligible caller may
    # widen the list to archived published history (`lifecycle`), filtered here, before paging.
    only_item_ids: frozenset[uuid.UUID] | None = None
    if lifecycle == "active":
        lifecycle_hidden = lifecycle_hidden_entity_ids(
            connection,
            world_id=world_id,
            mode="browse",
            viewer_user_id=access.user_id,
            campaign_id=access.campaign_id,
            can_edit_canon=include_ground_truth,
            include_noncanon=include_ground_truth,
            include_archived=False,
        )
    else:
        scope = knowledge_archive_scope(connection, world_id=world_id, lifecycle=lifecycle)
        lifecycle_hidden = scope.hidden
        only_item_ids = scope.only
    items = list_knowledge(
        connection,
        view=view,
        timeline_id=access.timeline_id,
        world_id=timeline_world_id(connection, access.timeline_id),
        include_ground_truth=include_ground_truth,
        authorized_party_id=authorized_party_id,
        authorized_knower_id=authorized_knower_id,
        eligible_party_ids=eligible_party_ids,
        include_character_knowledge=not include_ground_truth,
        query_text=q,
        knowledge_type_code=type,
        denied_item_ids=_denied_item_ids(access) | lifecycle_hidden,
        ground_truth_allowed_item_ids=ground_truth_allowed,
        ground_truth_denied_item_ids=ground_truth_denied,
        limit=limit,
        after_statement=after_statement,
        after_time_sort=after_time_sort,
        after_record_id=after_record_id,
        include_public=include_public,
        only_item_ids=only_item_ids,
        publication=effective_publication,
    )

    if time_ordered:
        page = build_page(
            items,
            limit=limit,
            keyset=keyset_name,
            cursor_key=lambda item: [item.time_sort, item.record_id],
        )
    else:
        page = build_page(
            items,
            limit=limit,
            keyset=keyset_name,
            cursor_key=lambda item: [item.statement_sort, item.record_id],
        )

    redaction = _resolve_related_id_redaction(
        connection,
        tuple(page.items),
        access=access,
        timeline_id=access.timeline_id,
        world_id=world_id,
        quest_party_id=authorized_party_id,
    )

    states = (
        knowledge_definition_states(
            connection,
            world_id=world_id,
            knowledge_item_ids=[item.knowledge_item_id for item in page.items],
        )
        if include_ground_truth
        else {}
    )
    subjects = [redaction.subject(item) for item in page.items]
    return KnowledgeListResponse(
        items=[
            KnowledgeListItemResponse(
                knowledge_item_id=item.knowledge_item_id,
                knowledge_type_code=item.knowledge_type_code,
                statement=item.statement,
                truth_status_code=item.truth_status_code,
                sensitivity=item.sensitivity,
                awareness_level=item.awareness_level,
                confidence=item.confidence,
                willing_to_share=item.willing_to_share,
                scope=item.scope,
                discovery_world_time_id=item.discovery_world_time_id,
                source_event_id=redaction.source_event(item),
                source_interaction_id=redaction.source_interaction(item),
                subject_entity_id=None if subject is None else subject.entity_id,
                subject=subject,
                canon_status=states.get(item.knowledge_item_id, (None, None))[0],
                lifecycle_status=states.get(item.knowledge_item_id, (None, None))[1],
            )
            for item, subject in zip(page.items, subjects, strict=True)
        ],
        next_cursor=page.next_cursor,
        archive_browse_available=author_browse_available,
        publication_browse_available=author_browse_available,
    )


def resolve_knowledge_response(
    connection: Connection,
    *,
    access: AccessContext,
    campaign_id: uuid.UUID,
    knowledge_item_id: uuid.UUID,
    character_id: uuid.UUID | None,
    party_id: uuid.UUID | None,
) -> KnowledgeResponse | None:
    """The caller-facing response, carrying what the *caller's* access may do to the definition. A
    member preview passes the subject's access, so a preview stays byte-identical to the subject's
    own request."""
    response = _resolve_knowledge_response_inner(
        connection,
        access=access,
        campaign_id=campaign_id,
        knowledge_item_id=knowledge_item_id,
        character_id=character_id,
        party_id=party_id,
    )
    if response is not None:
        response.authoring = record_authoring_response(
            connection, access=access, entity_type_code="knowledge_item"
        )
    return response


def _resolve_knowledge_response_inner(
    connection: Connection,
    *,
    access: AccessContext,
    campaign_id: uuid.UUID,
    knowledge_item_id: uuid.UUID,
    character_id: uuid.UUID | None,
    party_id: uuid.UUID | None,
) -> KnowledgeResponse | None:
    """The exact audience-scoped `KnowledgeResponse` `access` would see for
    `knowledge_item_id` in `campaign_id`, or `None` for the identical non-
    disclosing "this caller may not see this item at all" case
    `get_knowledge_endpoint` itself used to raise `NotFoundError` for
    inline.

    Extracted (checkpoint 15, PHASE13E_REMAINING_IMPLEMENTATION_PLAN.md
    §8.4b) for the identical reason `dnd_ai.api.quests.
    resolve_quest_response` was — see that function's own docstring. Every
    line below is unchanged from the pre-checkpoint-15 body of
    `get_knowledge_endpoint`; only the 404 became a `None` return."""
    if not access.has_capability(_KNOWLEDGE_VIEW_CAPABILITY, knowledge_item_id=knowledge_item_id):
        # A per-item `campaign.view` deny — indistinguishable from a
        # nonexistent item, and keeps this route in agreement with the
        # Phase 13D `GET /campaigns/{id}/knowledge` list, which excludes a
        # denied `knowledge_item_id` in SQL.
        return None

    include_ground_truth = access.has_capability(
        _KNOWLEDGE_GROUND_TRUTH_CAPABILITY,
        knowledge_item_id=knowledge_item_id,
    )
    # Phase 15.1: an unpublished claim is the same "not visible" answer for a
    # caller without `canon.edit`; archived and superseded stay readable by id.
    if knowledge_item_id in lifecycle_hidden_entity_ids(
        connection,
        world_id=timeline_world_id(connection, access.timeline_id),
        mode="reference",
        viewer_user_id=access.user_id,
        campaign_id=access.campaign_id,
        can_edit_canon=include_ground_truth,
    ):
        return None
    # The same player perspective the list resolves: the character's own
    # belief, then its (filtered or eligible) parties', then public lore.
    perspective = (
        _NO_MEMBER_PERSPECTIVE
        if include_ground_truth
        else resolve_member_knowledge_perspective(
            connection,
            access=access,
            campaign_id=campaign_id,
            character_id=character_id,
            party_id=party_id,
        )
    )
    authorized_party_id = perspective.party_id

    view = get_knowledge_view(
        connection,
        knowledge_item_id=knowledge_item_id,
        timeline_id=access.timeline_id,
        expected_world_id=timeline_world_id(connection, access.timeline_id),
        party_id=authorized_party_id,
        include_ground_truth=include_ground_truth,
        knower_entity_id=perspective.knower_id,
        allow_public=True,
        eligible_party_ids=perspective.eligible_party_ids,
    )

    subject: KnowledgeSubjectResponse | None = None
    if view.subject_entity_id is not None:
        subject = resolve_subject_summaries(
            connection,
            {view.subject_entity_id},
            access=access,
            world_id=timeline_world_id(connection, access.timeline_id),
            quest_party_id=_subject_quest_party(
                connection,
                access=access,
                campaign_id=campaign_id,
                character_id=character_id,
                party_id=party_id,
                resolved_party_id=authorized_party_id,
                resolved=not include_ground_truth,
            ),
        ).get(view.subject_entity_id)

    character_knowledge = _character_knowledge(
        connection,
        access=access,
        campaign_id=campaign_id,
        knowledge_item_id=knowledge_item_id,
        character_id=character_id,
        party_id=party_id,
        view=view,
        perspective=perspective,
        include_ground_truth=include_ground_truth,
    )

    return KnowledgeResponse(
        knowledge_item_id=view.knowledge_item_id,
        knowledge_type_code=view.knowledge_type_code,
        statement=view.statement,
        truth_status_code=view.truth_status_code,
        sensitivity=view.sensitivity,
        awareness_level=view.awareness_level,
        confidence=view.confidence,
        willing_to_share=view.willing_to_share,
        subject=subject,
        scope=view.scope,
        character_knowledge=character_knowledge,
    )


def _character_knowledge(
    connection: Connection,
    *,
    access: AccessContext,
    campaign_id: uuid.UUID,
    knowledge_item_id: uuid.UUID,
    character_id: uuid.UUID | None,
    party_id: uuid.UUID | None,
    view: KnowledgeViewResult,
    perspective: MemberKnowledgePerspective,
    include_ground_truth: bool,
) -> CharacterKnowledgeResponse | None:
    """How the selected character knows the claim, by the same resolution the
    list uses (`get_knowledge_view` with a player perspective).

    A player's own view *is* that resolution, so it is reused as-is; a caller
    shown ground truth (a GM / owner) gets the character's answer resolved
    separately, so their canonical view never reads as "the character knows
    nothing". Authorization is unchanged: the character counts only when the
    caller holds `character.view_knowledge` for it (`perspective.knower_id`),
    and an unauthorized party pair is ignored here rather than failing a
    canonical read the caller is otherwise entitled to."""
    if character_id is None:
        return None
    if include_ground_truth:
        # One effective clock for both resolutions below.
        clock = resolve_membership_clock(connection, timeline_id=access.timeline_id)
        try:
            perspective = resolve_member_knowledge_perspective(
                connection,
                access=access,
                campaign_id=campaign_id,
                character_id=character_id,
                party_id=party_id,
                membership_clock=clock,
            )
        except PartyPerspectiveNotAuthorizedError:
            perspective = resolve_member_knowledge_perspective(
                connection,
                access=access,
                campaign_id=campaign_id,
                character_id=character_id,
                party_id=None,
                membership_clock=clock,
            )
        if perspective.knower_id is None:
            return None
        try:
            view = get_knowledge_view(
                connection,
                knowledge_item_id=knowledge_item_id,
                timeline_id=access.timeline_id,
                expected_world_id=timeline_world_id(connection, access.timeline_id),
                party_id=perspective.party_id,
                include_ground_truth=False,
                knower_entity_id=perspective.knower_id,
                allow_public=True,
                eligible_party_ids=perspective.eligible_party_ids,
            )
        except KnowledgeNotAuthorizedError:
            return None
    elif perspective.knower_id is None:
        return None
    if view.scope not in ("character", "party", "public"):
        return None
    return CharacterKnowledgeResponse(
        path=cast(KnowledgePath, view.scope),
        awareness_level=view.awareness_level,
        confidence=view.confidence,
        willing_to_share=view.willing_to_share,
    )


def _subject_quest_party(
    connection: Connection,
    *,
    access: AccessContext,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID | None,
    party_id: uuid.UUID | None,
    resolved_party_id: uuid.UUID | None,
    resolved: bool,
) -> uuid.UUID | None:
    """The party perspective a quest subject is checked under — the one the
    quest detail route would resolve for the same `character_id`/`party_id`.
    The knowledge detail skips resolving it for a caller with ground truth on
    this item; a baseline GM needs none (they see every party's tracking),
    but a non-GM holding only an item-targeted `canon.edit` allow still does.
    An unauthorized pair there yields no perspective rather than an error,
    so naming a subject never changes whether the knowledge item itself is
    returned."""
    if resolved or access.has_capability(_KNOWLEDGE_GROUND_TRUTH_CAPABILITY):
        return resolved_party_id
    try:
        return resolve_party_perspective(
            connection,
            access=access,
            campaign_id=campaign_id,
            character_id=character_id,
            party_id=party_id,
        )
    except PartyPerspectiveNotAuthorizedError:
        return None


@router.get(
    "/campaigns/{campaign_id}/knowledge/{knowledge_item_id}",
    response_model=KnowledgeResponse,
    status_code=200,
)
def get_knowledge_endpoint(
    campaign_id: uuid.UUID,
    knowledge_item_id: uuid.UUID,
    access: Annotated[
        AccessContext, Depends(require_campaign_capability(_KNOWLEDGE_VIEW_CAPABILITY))
    ],
    connection: Annotated[Connection, Depends(get_connection)],
    character_id: uuid.UUID | None = None,
    party_id: uuid.UUID | None = None,
) -> KnowledgeResponse:
    response = resolve_knowledge_response(
        connection,
        access=access,
        campaign_id=campaign_id,
        knowledge_item_id=knowledge_item_id,
        character_id=character_id,
        party_id=party_id,
    )
    if response is None:
        raise NotFoundError()
    return response


# A module-level guard so a typo in `KnowledgeView` above cannot silently
# drift from the query layer's own view vocabulary.
assert set(KnowledgeView.__args__) == set(KNOWLEDGE_VIEWS)  # type: ignore[attr-defined]
