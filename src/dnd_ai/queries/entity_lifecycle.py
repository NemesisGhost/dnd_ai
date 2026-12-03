"""Entity canon-lifecycle read models and read-side visibility (Phase 14).

Two jobs:

1. **Read-side visibility** (`lifecycle_hidden_entity_ids`). The World Explorer's
   existing filters are built around a set of entity IDs the caller must not
   see (`dnd_ai.api.world_explorer`'s `denied_entity_ids`). Draft/published
   separation reuses that mechanism instead of duplicating predicates in every
   query: for entities of lifecycle-managed types
   (`ENTITY_LIFECYCLE_ELIGIBLE_TYPE_CODES`) the API adds the IDs this function
   returns to the denied set, so lists, search, detail routes, relationship
   participants, and event participants/locations all agree by construction.

   - **Reference mode** (detail routes, participants): a caller without
     `canon.edit` sees `canon`, `superseded`, and `deprecated` entities in any
     lifecycle except `deleted`, so archived and superseded definitions stay
     referenceable from history; a `canon.edit` caller sees everything except
     `deleted`.
   - **Browse mode** (lists and search): `canon` and `active` only, for every
     caller, unless a `canon.edit` caller opts into `include_noncanon` and/or
     `include_archived`. A non-`canon.edit` caller's flags are ignored
     silently, which discloses nothing.

2. **The lifecycle panel read model** (`get_entity_lifecycle`,
   `list_replacement_candidates`), with server-computed `available_actions` /
   `blocked_actions` from the same pure policy the commands enforce.
"""

import uuid
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import Connection, text

from dnd_ai.domain.authoring_responsibility import NEVER_PUBLISHED_STATUSES
from dnd_ai.domain.entity_lifecycle import (
    ENTITY_LIFECYCLE_ELIGIBLE_TYPE_CODES,
    BlockedAction,
    evaluate_actions,
    is_lifecycle_eligible,
)
from dnd_ai.domain.record_authoring import CAMPAIGN_ORIGINATED_TYPES, PER_CHARACTER_TYPES
from dnd_ai.domain.world_authority import WORLD_CANON_READ_PRIVATE
from dnd_ai.queries.character_private_read import Part, run_parts
from dnd_ai.queries.content_preconditions import (
    replacement_publish_blocked_reason,
    type_specific_blocks,
)
from dnd_ai.queries.world_authority import resolve_world_authority

REFERENCE_VISIBLE_CANON_STATUSES = ("canon", "superseded", "deprecated")


def lifecycle_hidden_entity_ids(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    mode: Literal["reference", "browse"],
    viewer_user_id: uuid.UUID,
    campaign_id: uuid.UUID | None,
    can_edit_canon: bool,
    include_noncanon: bool = False,
    include_archived: bool = False,
) -> frozenset[uuid.UUID]:
    """IDs of lifecycle-managed entities in `world_id` the caller must not see
    in `mode`. Bounded by the number of non-published/archived definitions in
    one world; one query per request.

    `can_edit_canon` is the caller's *campaign* capability to see unpublished
    definitions; it only takes effect while `viewer_user_id` also holds
    `world.canon.read_private` on `world_id` (docs/adr/0020-scoped-system-world-and-
    campaign-roles.md, D6). Drafts belong to the world, so a GM of another campaign
    on the same world never sees them; every caller passes its own user, so no
    call site can skip the world check. The campaign-originated records
    (`dnd_ai.domain.record_authoring.CAMPAIGN_ORIGINATED_TYPES`: item instances,
    decision E2) are the exception: the campaign capability alone shows their
    unpublished versions, as it alone authors them.

    A player character follows its own rule through the route campaign `campaign_id`
    (P15-C13-S02-T03, ADR 0021 §4.4, `dnd_ai.domain.authoring_responsibility`): with the
    campaign capability, its unpublished versions show to its origin campaign before
    first publication, to a world private reader once it is submitted, and otherwise to
    a world private reader or a campaign holding a live delegation of it. Other
    campaigns neither see nor reference a pending draft. With `None` (no campaign) no
    unpublished player character shows."""
    campaign_can_edit = can_edit_canon
    if can_edit_canon:
        authority = resolve_world_authority(connection, user_id=viewer_user_id, world_id=world_id)
        can_edit_canon = authority is not None and authority.has_capability(
            WORLD_CANON_READ_PRIVATE
        )
    # Per row: the campaign-originated types follow the campaign capability, a player character its own rule
    # (`decide_player_character_action`'s private read), everything else the world-checked one.
    pending = (
        "(o.origin_campaign_id IS NOT NULL AND cs.code = ANY(CAST(:never_published AS text[])))"
    )
    character_ok = f"""COALESCE(CAST(:campaign_can_edit AS boolean) AND (
            ({pending} AND o.origin_campaign_id = CAST(:campaign_id AS uuid))
            OR ({pending} AND o.origin_campaign_id <> CAST(:campaign_id AS uuid)
                AND cs.code <> 'draft' AND CAST(:can_edit AS boolean))
            OR (NOT {pending} AND (
                CAST(:can_edit AS boolean)
                OR EXISTS (
                    SELECT 1 FROM character.character_authoring_delegations d
                    WHERE d.character_id = e.entity_id
                      AND d.campaign_id = CAST(:campaign_id AS uuid)
                      AND d.revoked_at IS NULL
                )
            ))
        ), FALSE)"""
    edit_ok = (
        "(CASE WHEN et.code = ANY(CAST(:originated AS text[])) "
        "THEN CAST(:campaign_can_edit AS boolean) "
        f"WHEN et.code = ANY(CAST(:per_character AS text[])) THEN {character_ok} "
        "ELSE CAST(:can_edit AS boolean) END)"
    )
    rows = connection.execute(
        text(f"""
            SELECT e.entity_id
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = e.lifecycle_status_id
            LEFT JOIN character.character_authoring_origins o ON o.character_id = e.entity_id
            WHERE e.world_id = :world_id
              AND et.code = ANY(CAST(:eligible AS text[]))
              AND (
                    ls.code = 'deleted'
                    OR (
                        :mode = 'reference'
                        AND NOT {edit_ok}
                        AND NOT (cs.code = ANY(CAST(:reference_visible AS text[])))
                    )
                    OR (
                        :mode = 'browse'
                        AND NOT (
                            (cs.code = 'canon'
                             OR ({edit_ok} AND CAST(:inc_noncanon AS boolean)))
                            AND (ls.code = 'active'
                                 OR ({edit_ok} AND CAST(:inc_archived AS boolean)))
                        )
                    )
                  )
        """),
        {
            "world_id": world_id,
            "eligible": sorted(ENTITY_LIFECYCLE_ELIGIBLE_TYPE_CODES),
            "originated": sorted(CAMPAIGN_ORIGINATED_TYPES),
            "per_character": sorted(PER_CHARACTER_TYPES),
            "never_published": sorted(NEVER_PUBLISHED_STATUSES),
            "campaign_id": campaign_id,
            "mode": mode,
            "can_edit": can_edit_canon,
            "campaign_can_edit": campaign_can_edit,
            "inc_noncanon": include_noncanon,
            "inc_archived": include_archived,
            "reference_visible": list(REFERENCE_VISIBLE_CANON_STATUSES),
        },
    ).scalars()
    return frozenset(rows)


ARCHIVE_HISTORY_CANON_STATUSES = REFERENCE_VISIBLE_CANON_STATUSES


@dataclass(frozen=True)
class ArchiveScope:
    """What an archive-browsing list adds to or removes from its candidates: `only` restricts the
    list to exactly these ids (`None` = no restriction) and `hidden` removes ids from it."""

    only: frozenset[uuid.UUID] | None
    hidden: frozenset[uuid.UUID]


def knowledge_archive_scope(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    lifecycle: Literal["archived", "all"],
) -> ArchiveScope:
    """The Knowledge archive-browse scope for a caller already known to be eligible (baseline
    campaign `canon.edit` and `world.canon.read_private`; the API decides that).

    * `archived`: operationally archived claims whose canon status is `canon`.
    * `all`: every published-history claim (canon status `canon`, `superseded` or `deprecated`),
      active or archived. Unpublished claims (draft, proposed, approved, rejected) never appear in
      archive browsing whatever their lifecycle, since they live in the review views; deleted
      claims never appear. Unlike `active`, `all` does not include the editor's unpublished claims.
    """
    if lifecycle == "archived":
        rows = connection.execute(
            text("""
                SELECT e.entity_id
                FROM core.entities e
                JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
                JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
                JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = e.lifecycle_status_id
                WHERE e.world_id = :world_id
                  AND et.code = 'knowledge_item'
                  AND ls.code = 'archived'
                  AND cs.code = 'canon'
            """),
            {"world_id": world_id},
        ).scalars()
        return ArchiveScope(only=frozenset(rows), hidden=frozenset())

    # `all` is published history in either operational state: canon status and lifecycle status
    # are independent, so an active draft is excluded exactly like an archived one.
    not_history = connection.execute(
        text("""
            SELECT e.entity_id
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = e.lifecycle_status_id
            WHERE e.world_id = :world_id
              AND et.code = 'knowledge_item'
              AND NOT (
                    cs.code = ANY(CAST(:history AS text[]))
                    AND ls.code IN ('active', 'archived')
                  )
        """),
        {"world_id": world_id, "history": list(ARCHIVE_HISTORY_CANON_STATUSES)},
    ).scalars()
    return ArchiveScope(only=None, hidden=frozenset(not_history))


@dataclass(frozen=True)
class EntityLifecycleView:
    entity_id: uuid.UUID
    entity_type_code: str
    canonical_name: str
    canon_status: str
    lifecycle_status: str
    row_version: int
    lifecycle_managed: bool
    superseded_by_entity_id: uuid.UUID | None
    superseded_by_name: str | None
    available_actions: list[str]
    blocked_actions: list[BlockedAction]


_LIFECYCLE_HEAD_SQL = """
            SELECT e.entity_id, et.code AS entity_type_code, e.canonical_name,
                   cs.code AS canon_status, ls.code AS lifecycle_status, e.row_version,
                   e.superseded_by_entity_id, r.canonical_name AS replacement_name
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = e.lifecycle_status_id
            LEFT JOIN core.entities r ON r.entity_id = e.superseded_by_entity_id
            WHERE e.entity_id = :e AND e.world_id = :w
        """

#: The protected part of the lifecycle panel (binds `e`, `w`). A player character's is read and authorized by one
#: statement (`dnd_ai.queries.character_private_read`, P15-C13-S02-T03 correction F-3).
LIFECYCLE_PARTS: tuple[Part, ...] = (
    Part("head", _LIFECYCLE_HEAD_SQL, uuids=frozenset({"entity_id", "superseded_by_entity_id"})),
)


def lifecycle_params(world_id: uuid.UUID, entity_id: uuid.UUID) -> dict[str, Any]:
    return {"e": entity_id, "w": world_id}


def build_entity_lifecycle(
    connection: Connection, *, entity_id: uuid.UUID, parts: dict[str, Any]
) -> EntityLifecycleView | None:
    """The panel from its protected part; the statements this runs read only the action previews' precondition
    reasons."""
    row = parts["head"]
    if row is None:
        return None
    extra_blocked = type_specific_blocks(
        connection, entity_id=entity_id, entity_type_code=str(row.entity_type_code)
    )
    available, blocked = evaluate_actions(
        entity_type_code=str(row.entity_type_code),
        canon_status=str(row.canon_status),
        lifecycle_status=str(row.lifecycle_status),
        extra_blocked=extra_blocked or None,
    )
    return EntityLifecycleView(
        entity_id=row.entity_id,
        entity_type_code=str(row.entity_type_code),
        canonical_name=str(row.canonical_name),
        canon_status=str(row.canon_status),
        lifecycle_status=str(row.lifecycle_status),
        row_version=int(row.row_version),
        lifecycle_managed=is_lifecycle_eligible(str(row.entity_type_code)),
        superseded_by_entity_id=row.superseded_by_entity_id,
        superseded_by_name=row.replacement_name,
        available_actions=available,
        blocked_actions=blocked,
    )


def get_entity_lifecycle(
    connection: Connection, *, world_id: uuid.UUID, entity_id: uuid.UUID
) -> EntityLifecycleView | None:
    """The lifecycle panel's read model, only for an entity *in `world_id`*
    (target binding); `None` otherwise. `superseded_by` is included only when
    the replacement is itself in the same world (it always is, by trigger) and
    not deleted."""
    return build_entity_lifecycle(
        connection,
        entity_id=entity_id,
        parts=run_parts(connection, LIFECYCLE_PARTS, lifecycle_params(world_id, entity_id)),
    )


@dataclass(frozen=True)
class ReplacementCandidate:
    entity_id: uuid.UUID
    canonical_name: str
    canon_status: str
    row_version: int
    name_sort: str
    entity_type_code: str


def list_replacement_candidates(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    entity_id: uuid.UUID,
    query_text: str | None,
    limit: int,
    after: tuple[str, uuid.UUID] | None,
) -> list[ReplacementCandidate]:
    """Entities that could replace `entity_id`: same world, same entity type,
    `approved` or `canon`, active, excluding itself, and (for an `approved` one,
    which supersession publishes) passing the same publish preconditions the
    command enforces. Fetches up to `limit + 1` rows ordered
    `(lower(name), entity_id)` for keyset paging, scanning past unusable ones."""
    usable: list[ReplacementCandidate] = []
    cursor = after
    while len(usable) <= limit:
        batch = _candidate_batch(
            connection,
            world_id=world_id,
            entity_id=entity_id,
            query_text=query_text,
            limit=limit,
            after=cursor,
        )
        for candidate in batch:
            if candidate.canon_status == "approved" and replacement_publish_blocked_reason(
                connection,
                superseded_id=entity_id,
                replacement_id=candidate.entity_id,
                replacement_type_code=candidate.entity_type_code,
                replacement_canon_status="approved",
            ):
                continue
            usable.append(candidate)
            if len(usable) > limit:
                break
        if len(batch) <= limit or not batch:
            break
        cursor = (batch[-1].name_sort, batch[-1].entity_id)
    return usable[: limit + 1]


def _candidate_batch(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    entity_id: uuid.UUID,
    query_text: str | None,
    limit: int,
    after: tuple[str, uuid.UUID] | None,
) -> list[ReplacementCandidate]:
    like = None
    if query_text:
        escaped = query_text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
    rows = connection.execute(
        text("""
            SELECT c.entity_id, c.canonical_name, cs.code AS canon_status, c.row_version,
                   (SELECT code FROM core.entity_types WHERE entity_type_id = c.entity_type_id)
                       AS type_code,
                   lower(left(c.canonical_name, 200)) AS name_sort
            FROM core.entities self
            JOIN core.entities c ON c.world_id = self.world_id
                                AND c.entity_type_id = self.entity_type_id
                                AND c.entity_id <> self.entity_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = c.canon_status_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = c.lifecycle_status_id
            WHERE self.entity_id = :e AND self.world_id = :w
              AND cs.code IN ('approved', 'canon')
              AND ls.code = 'active'
              AND (CAST(:like AS text) IS NULL
                   OR c.canonical_name ILIKE CAST(:like AS text) ESCAPE '\\')
              AND (CAST(:after_name AS text) IS NULL
                   OR (lower(left(c.canonical_name, 200)), c.entity_id)
                      > (CAST(:after_name AS text), CAST(:after_id AS uuid)))
            ORDER BY lower(left(c.canonical_name, 200)), c.entity_id
            LIMIT :limit
        """),
        {
            "e": entity_id,
            "w": world_id,
            "like": like,
            "after_name": None if after is None else after[0],
            "after_id": None if after is None else after[1],
            "limit": limit + 1,
        },
    ).all()
    return [
        ReplacementCandidate(
            entity_id=row.entity_id,
            canonical_name=str(row.canonical_name),
            canon_status=str(row.canon_status),
            row_version=int(row.row_version),
            name_sort=str(row.name_sort),
            entity_type_code=str(row.type_code),
        )
        for row in rows
    ]


@dataclass(frozen=True)
class EntityStatusSummary:
    canon_status: str
    lifecycle_status: str
    superseded_by_entity_id: uuid.UUID | None
    superseded_by_name: str | None


def get_entity_status_summary(
    connection: Connection, *, entity_id: uuid.UUID, hidden_entity_ids: frozenset[uuid.UUID]
) -> EntityStatusSummary:
    """Status fields a World Explorer detail response adds (Phase 14). The
    replacement of a superseded entity is named only when it is itself visible
    to the caller (`hidden_entity_ids` is the caller's reference-mode set)."""
    row = connection.execute(
        text("""
            SELECT cs.code AS canon_status, ls.code AS lifecycle_status,
                   e.superseded_by_entity_id, r.canonical_name AS replacement_name
            FROM core.entities e
            JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = e.lifecycle_status_id
            LEFT JOIN core.entities r ON r.entity_id = e.superseded_by_entity_id
            WHERE e.entity_id = :e
        """),
        {"e": entity_id},
    ).one()
    visible = (
        row.superseded_by_entity_id is not None
        and row.superseded_by_entity_id not in hidden_entity_ids
    )
    return EntityStatusSummary(
        canon_status=str(row.canon_status),
        lifecycle_status=str(row.lifecycle_status),
        superseded_by_entity_id=row.superseded_by_entity_id if visible else None,
        superseded_by_name=row.replacement_name if visible else None,
    )
