"""NPC authoring read models (Phase 15.1).

For `canon.edit` holders only -- the route dependency enforces it first. The view
is the NPC's **identity**, including the GM-only `notes`; the audience-safe
character reads never select it.
"""

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import Connection, text

from dnd_ai.domain.content_authoring import evaluate_content_actions
from dnd_ai.domain.entity_lifecycle import BlockedAction
from dnd_ai.queries.character_private_read import Part, run_parts
from dnd_ai.queries.content_preconditions import type_specific_blocks
from dnd_ai.queries.organization_authoring import ReferenceSummary, _reference
from dnd_ai.queries.pc_visibility import (
    REFERENCE_VISIBLE_CANON_STATUSES,
    reference_hidden_sql,
    viewer_params,
)


@dataclass(frozen=True)
class SpeciesOption:
    species_id: uuid.UUID
    name: str
    ruleset_name: str


def list_species_options(connection: Connection, *, world_id: uuid.UUID) -> list[SpeciesOption]:
    """Canon species of the *current* version of every ruleset the world allows
    (`rules.world_rulesets`), by name. The command accepts any version of an
    allowed ruleset (what the database trigger enforces); the form offers the
    current one."""
    rows = connection.execute(
        text("""
            SELECT sp.species_id, sp.display_name, rs.display_name AS ruleset_name
            FROM rules.world_rulesets wr
            JOIN rules.rulesets rs ON rs.ruleset_id = wr.ruleset_id
            JOIN rules.ruleset_versions rv ON rv.ruleset_id = rs.ruleset_id AND rv.is_current
            JOIN rules.species sp ON sp.ruleset_version_id = rv.ruleset_version_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = sp.canon_status_id
            WHERE wr.world_id = :w AND cs.code = 'canon'
            ORDER BY lower(sp.display_name), sp.species_id
        """),
        {"w": world_id},
    ).all()
    return [
        SpeciesOption(
            species_id=row.species_id,
            name=str(row.display_name),
            ruleset_name=str(row.ruleset_name),
        )
        for row in rows
    ]


@dataclass(frozen=True)
class CharacterAuthoringView:
    character_id: uuid.UUID
    name: str
    summary: str | None
    species_id: uuid.UUID
    species_name: str
    size_category: str
    origin: ReferenceSummary | None
    background: str | None
    appearance: str | None
    notes: str | None
    canon_status: str
    lifecycle_status: str
    row_version: int
    available_actions: list[str]
    blocked_actions: list[BlockedAction]
    field_locks: list[str] = field(default_factory=list)


NpcAuthoringView = CharacterAuthoringView


def get_npc_authoring(
    connection: Connection, *, world_id: uuid.UUID, npc_id: uuid.UUID
) -> CharacterAuthoringView | None:
    """The authoring view of an NPC in `world_id`, or `None` if it does not exist
    there or is not an NPC (a player character is not edited here)."""
    return get_character_authoring(connection, world_id=world_id, character_id=npc_id, kind="npc")


_AUTHORING_HEAD_SQL = """
            SELECT e.canonical_name, e.summary, e.row_version,
                   cs.code AS canon_status, ls.code AS lifecycle_status,
                   c.species_id, sp.display_name AS species_name, c.size_category,
                   c.origin_location_id, d.background, d.appearance, d.notes
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = e.lifecycle_status_id
            JOIN character.characters c ON c.character_id = e.entity_id
            JOIN rules.species sp ON sp.species_id = c.species_id
            LEFT JOIN character.character_descriptions d ON d.character_id = e.entity_id
            WHERE e.entity_id = :n AND e.world_id = :w AND et.code = :kind
        """

#: The protected part of a character's identity authoring view (binds `n`, `w`, `kind`). A player character's is read and
#: authorized by one statement (`dnd_ai.queries.character_private_read`, P15-C13-S02-T03 correction F-3).
AUTHORING_PARTS: tuple[Part, ...] = (
    Part("head", _AUTHORING_HEAD_SQL, uuids=frozenset({"species_id", "origin_location_id"})),
)


#: P15-C13-S02-T03 correction F-3/C-1: the player character's linked origin location, read by the character's gated
#: private-read statement together with **that location's own** reference visibility (`reference_hidden_sql`, judged
#: on the statement's authority CTE `auth`). A delegated or origin reader of the character learns nothing about a
#: location the location's rule hides from them: no id, name or status.
def origin_location_part(bind: str) -> Part:
    """The gated origin location of the character bound as `:<bind>` (world `:w`)."""
    return Part(
        "origin_location",
        f"""
        SELECT l.entity_id, l.canonical_name, lcs.code AS canon_status, lls.code AS lifecycle_status,
               {reference_hidden_sql(source="auth", cs_code="lcs.code", ls_code="lls.code")} AS hidden
        FROM character.characters c
        JOIN core.entities l ON l.entity_id = c.origin_location_id
        JOIN core.canon_statuses lcs ON lcs.canon_status_id = l.canon_status_id
        JOIN core.lifecycle_statuses lls ON lls.lifecycle_status_id = l.lifecycle_status_id
        WHERE c.character_id = :{bind} AND l.world_id = :w
        """,
        uuids=frozenset({"entity_id"}),
    )


PC_ORIGIN_LOCATION_PART = origin_location_part("n")
PC_AUTHORING_PARTS: tuple[Part, ...] = (*AUTHORING_PARTS, PC_ORIGIN_LOCATION_PART)


def linked_location_params() -> dict[str, Any]:
    """The viewer binds of `origin_location_part` (the location's own rule)."""
    return {
        **viewer_params(capability="canon.edit"),
        "pcg_reference_visible": list(REFERENCE_VISIBLE_CANON_STATUSES),
    }


def pc_authoring_params(world_id: uuid.UUID, character_id: uuid.UUID) -> dict[str, Any]:
    """The binds of `PC_AUTHORING_PARTS` (the location rule's viewer binds included)."""
    return {
        **authoring_params(world_id, character_id, "player_character"),
        **linked_location_params(),
    }


def linked_origin_hidden(parts: dict[str, Any], denied_entity_ids: frozenset[uuid.UUID]) -> bool:
    """Whether the character links an origin location its reader may not see (correction C-1): then nothing derived
    from that location may be disclosed either, so the publish preview, whose block reason reports the reference's
    state, is omitted (publication is impossible while the reference is unpublished, and a published one is visible)."""
    location = parts.get("origin_location")
    return location is not None and _visible_origin(location, denied_entity_ids) is None


def without_publish_preview(
    available: list[str], blocked: list[Any]
) -> tuple[list[str], list[Any]]:
    return (
        [a for a in available if a != "publish"],
        [b for b in blocked if getattr(b, "action", None) != "publish"],
    )


def authoring_params(world_id: uuid.UUID, character_id: uuid.UUID, kind: str) -> dict[str, Any]:
    return {"n": character_id, "w": world_id, "kind": kind}


def build_character_authoring(
    connection: Connection,
    *,
    character_id: uuid.UUID,
    kind: str,
    parts: dict[str, Any],
    denied_entity_ids: frozenset[uuid.UUID] = frozenset(),
) -> CharacterAuthoringView | None:
    """The view from its protected part. The statements this runs read only the action previews' precondition
    reasons and the origin location's reference, never the character's private fields."""
    row = parts["head"]
    if row is None:
        return None
    extra_blocked = type_specific_blocks(connection, entity_id=character_id, entity_type_code=kind)
    available, blocked = evaluate_content_actions(
        entity_type_code=kind,
        canon_status=str(row.canon_status),
        lifecycle_status=str(row.lifecycle_status),
        extra_blocked=extra_blocked or None,
    )
    if linked_origin_hidden(parts, denied_entity_ids):
        available, blocked = without_publish_preview(list(available), list(blocked))
    return CharacterAuthoringView(
        character_id=character_id,
        name=str(row.canonical_name),
        summary=row.summary,
        species_id=row.species_id,
        species_name=str(row.species_name),
        size_category=str(row.size_category),
        origin=(
            _visible_origin(parts["origin_location"], denied_entity_ids)
            if "origin_location" in parts
            else _reference(connection, row.origin_location_id)
        ),
        background=row.background,
        appearance=row.appearance,
        notes=row.notes,
        canon_status=str(row.canon_status),
        lifecycle_status=str(row.lifecycle_status),
        row_version=int(row.row_version),
        available_actions=available,
        blocked_actions=blocked,
    )


def _visible_origin(
    location: Any, denied_entity_ids: frozenset[uuid.UUID]
) -> ReferenceSummary | None:
    """The gated origin location, or nothing when its own rule hides it (lifecycle, or a `campaign.view` deny)."""
    if location is None or location.hidden or location.entity_id in denied_entity_ids:
        return None
    return ReferenceSummary(
        entity_id=location.entity_id,
        name=str(location.canonical_name),
        canon_status=str(location.canon_status),
        lifecycle_status=str(location.lifecycle_status),
    )


def get_character_authoring(
    connection: Connection, *, world_id: uuid.UUID, character_id: uuid.UUID, kind: str
) -> CharacterAuthoringView | None:
    """The identity authoring view of a character of `kind` (`npc` or
    `player_character`), or `None` when it does not exist in `world_id` or is a
    different kind -- so each kind's route reaches only its own records."""
    return build_character_authoring(
        connection,
        character_id=character_id,
        kind=kind,
        parts=run_parts(
            connection, AUTHORING_PARTS, authoring_params(world_id, character_id, kind)
        ),
    )
