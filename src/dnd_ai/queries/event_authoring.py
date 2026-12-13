"""Event read model for the correction surface (Phase 15 checkpoint 15.2E-1).

For `canon.edit` holders only (the route enforces it first). Events of the campaign's own
timeline only: an ancestor's or a sibling's event is absent here, the same as a missing one.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import Connection, Row, text

from dnd_ai.domain.character_builds import BUILD_COMPONENT
from dnd_ai.domain.party_authoring import PARTY_MEMBERSHIP_COMPONENT

from .campaign_clock import clock_display, world_time_point
from .effect_disclosure import disclosure_params, effect_visible_sql, event_visible_sql
from .timeline_history import inherited_sql, timeline_history_sql

_LOCATION_COMPONENT = "current_location_id"
_CLOCK_COMPONENT = "current_world_time_id"
# Components whose value is an object holding record ids, worded by `_describe`.
_OBJECT_COMPONENTS = frozenset(
    {
        "item_state",
        "item_ownership",
        "item_attuned",
        "item_attunement_ended",
        "inventory_entries.location",
        "knowledge_learned",
        "knowledge_public",
    }
)
# The keys of those objects that name a record of the world (an entity).
_ENTITY_KEYS = (
    "holder_entity_id",
    "container_id",
    "location_id",
    "owner_entity_id",
    "character_id",
    "knowledge_item_id",
)
_PLACEMENTS = (
    ("holder_entity_id", "Carried by"),
    ("container_id", "Inside"),
    ("location_id", "Lying at"),
)
_UNAVAILABLE_RECORD = "an unavailable record"

# How each id-valued effect component is named for a reader (portal reference §5.11: an id is never
# printed). Every statement is bounded to the event's world, or for a party to the route campaign.
_NAME_SQL: dict[str, str] = {
    _LOCATION_COMPONENT: (
        "SELECT entity_id AS id, canonical_name AS name FROM core.entities "
        "WHERE entity_id = ANY(CAST(:ids AS uuid[])) AND world_id = :w"
    ),
    PARTY_MEMBERSHIP_COMPONENT: (
        "SELECT p.party_id AS id, p.name FROM campaign.parties p "
        "JOIN campaign.campaign_parties cp ON cp.party_id = p.party_id "
        "WHERE cp.campaign_id = :c AND p.party_id = ANY(CAST(:ids AS uuid[]))"
    ),
    BUILD_COMPONENT: (
        "SELECT b.character_build_id AS id, COALESCE(b.label, 'Unlabeled build') AS name "
        "FROM character.character_builds b "
        "JOIN core.entities ce ON ce.entity_id = b.character_id "
        "WHERE b.character_build_id = ANY(CAST(:ids AS uuid[])) AND ce.world_id = :w"
    ),
    "condition_id": (
        "SELECT c.condition_id AS id, c.display_name AS name FROM rules.conditions c "
        "JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = c.ruleset_version_id "
        "JOIN rules.world_rulesets wr ON wr.ruleset_id = rv.ruleset_id "
        "WHERE c.condition_id = ANY(CAST(:ids AS uuid[])) AND wr.world_id = :w"
    ),
}


def _effect_names(
    connection: Connection,
    wanted: dict[str, set[uuid.UUID]],
    *,
    campaign_id: uuid.UUID,
    world_id: uuid.UUID,
) -> dict[tuple[str, uuid.UUID], str]:
    names: dict[tuple[str, uuid.UUID], str] = {}
    for component, ids in wanted.items():
        if component == _CLOCK_COMPONENT:
            for time_id in connection.execute(
                text(
                    "SELECT world_time_id FROM core.world_times "
                    "WHERE world_time_id = ANY(CAST(:ids AS uuid[])) AND world_id = :w"
                ),
                {"ids": sorted(ids), "w": world_id},
            ).scalars():
                names[component, time_id] = clock_display(connection, time_id)
            continue
        for r in connection.execute(
            text(_NAME_SQL[component]), {"ids": sorted(ids), "c": campaign_id, "w": world_id}
        ):
            names[component, r.id] = str(r.name)
    return names


def _describe(component: str, value: object, names: dict[uuid.UUID, str]) -> str | None:
    """An object-valued effect in words; `None` for any other value (portal reference §5.11)."""
    if component not in _OBJECT_COMPONENTS or not isinstance(value, dict):
        return None

    def name(key: str) -> str:
        entity_id = _as_uuid(value.get(key))
        return (
            _UNAVAILABLE_RECORD if entity_id is None else names.get(entity_id, _UNAVAILABLE_RECORD)
        )

    if component == "item_state":
        condition = value.get("condition_percentage")
        parts = [
            f"Quantity {value.get('quantity')}",
            "no damage recorded" if condition is None else f"condition {condition}%",
            "equipped" if value.get("is_equipped") else "not equipped",
        ]
        if value.get("is_destroyed"):
            parts.append("destroyed")
        return ", ".join(parts)
    if component == "item_ownership":
        return "no owner" if value.get("owner_entity_id") is None else name("owner_entity_id")
    if component in ("item_attuned", "item_attunement_ended"):
        return name("character_id")
    if component == "inventory_entries.location":
        for key, words in _PLACEMENTS:
            if value.get(key) is not None:
                return f"{words} {name(key)}"
        return "Not placed"
    level = str(value.get("awareness_level", "")).replace("_", " ").capitalize()
    if component == "knowledge_public":
        return f"{level} at {name('location_id')}"
    return f"{level}: {name('knowledge_item_id')}"


def _entity_names(
    connection: Connection, effect_rows: Sequence[Row[Any]], world_id: uuid.UUID
) -> dict[uuid.UUID, str]:
    ids = {
        entity_id
        for f in effect_rows
        if str(f.target_component) in _OBJECT_COMPONENTS
        for value in (f.previous_value, f.new_value)
        if isinstance(value, dict)
        for key in _ENTITY_KEYS
        if (entity_id := _as_uuid(value.get(key))) is not None
    }
    if not ids:
        return {}
    rows = connection.execute(
        text(
            "SELECT entity_id, canonical_name FROM core.entities "
            "WHERE entity_id = ANY(CAST(:ids AS uuid[])) AND world_id = :w"
        ),
        {"ids": sorted(ids), "w": world_id},
    )
    return {r.entity_id: str(r.canonical_name) for r in rows}


def _as_uuid(value: object) -> uuid.UUID | None:
    if not isinstance(value, str):
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


@dataclass(frozen=True)
class EventParticipantView:
    entity_id: uuid.UUID
    name: str
    role: str


@dataclass(frozen=True)
class EventEffectView:
    component: str
    target_entity_id: uuid.UUID | None
    previous: object
    new: object
    application_status: str
    # Words for an effect whose values are ids or objects holding ids: a place, a clock time, a party,
    # a build, or an item or knowledge change (None otherwise, or when a single id does not resolve
    # here). The raw values above are unchanged.
    target_name: str | None = None
    previous_name: str | None = None
    new_name: str | None = None


@dataclass(frozen=True)
class EventCorrectionView:
    kind: str
    reason: str
    correcting_event_id: uuid.UUID
    replacement_event_id: uuid.UUID | None


@dataclass(frozen=True)
class EventAuthoringView:
    event_id: uuid.UUID
    name: str
    event_type_code: str
    status: str
    world_time_id: uuid.UUID
    world_time: str
    session_id: uuid.UUID | None
    details: str | None
    participants: list[EventParticipantView] = field(default_factory=list)
    effects: list[EventEffectView] = field(default_factory=list)
    correction: EventCorrectionView | None = None
    # When this event is itself a correction or a replacement: the event it concerns.
    corrects_event_id: uuid.UUID | None = None
    # Recorded on an ancestor timeline before the branch point (P15-C22-S02-T27): readable, never correctable here.
    inherited: bool = False


def get_event_authoring_view(
    connection: Connection, *, timeline_id: uuid.UUID, campaign_id: uuid.UUID, event_id: uuid.UUID
) -> EventAuthoringView | None:
    """The GM's view of one event of the campaign's timeline, under the origin-aware disclosure rule (P15-C16-S02-T02,
    plan §3.4): an event not visible to `campaign_id` (the route campaign) is `None`, the same 404 as a missing one;
    only the effects visible to that campaign are listed, each judged on its own; and a correction, correcting or
    replacement link to an event the campaign cannot see is left out (RC9).

    P15-C22-S02-T27 (F-C22-037): an event of the timeline's history is readable, including an ancestor's through the
    branch point (`timeline_history_sql`); it is marked `inherited`, its session (another campaign's) is not returned,
    and a link to an event outside that history is left out like an invisible one. The correction commands keep their
    own-timeline rule, so an inherited event stays read-only here."""
    disclosure = disclosure_params(campaign_id)
    row = connection.execute(
        text(f"""
            SELECT e.event_id, ce.canonical_name, et.code AS type_code, es.code AS status_code,
                   e.world_time_id, e.details, ce.world_id,
                   {inherited_sql("e", "t")} AS inherited,
                   (SELECT s.session_id FROM campaign.sessions s
                    WHERE s.session_id = e.session_id AND s.campaign_id = :route_campaign) AS session_id
            FROM narrative.events e
            JOIN core.entities ce ON ce.entity_id = e.event_id
            JOIN narrative.event_types et ON et.event_type_id = e.event_type_id
            JOIN narrative.event_statuses es ON es.event_status_id = e.event_status_id
            WHERE e.event_id = :e AND {timeline_history_sql("e", "es", "t")}
              AND {event_visible_sql("e")}
        """),
        {"e": event_id, "t": timeline_id, "route_campaign": campaign_id, **disclosure},
    ).one_or_none()
    if row is None:
        return None
    _, display = world_time_point(connection, row.world_time_id)
    participants = [
        EventParticipantView(entity_id=p.participant_entity_id, name=str(p.name), role=str(p.role))
        for p in connection.execute(
            text("""
                SELECT ep.participant_entity_id, pe.canonical_name AS name, r.code AS role
                FROM narrative.event_participants ep
                JOIN core.entities pe ON pe.entity_id = ep.participant_entity_id
                JOIN narrative.event_participant_roles r
                  ON r.event_participant_role_id = ep.participant_role_id
                WHERE ep.event_id = :e ORDER BY lower(pe.canonical_name), ep.participant_entity_id
            """),
            {"e": event_id},
        )
    ]
    effect_rows = connection.execute(
        text(f"""
            SELECT ee.target_component, ee.target_entity_id, ee.previous_value, ee.new_value,
                   ee.application_status
            FROM narrative.event_effects ee
            WHERE ee.event_id = :e AND {effect_visible_sql("ee")}
            ORDER BY ee.created_at, ee.event_effect_id
        """),
        {"e": event_id, **disclosure},
    ).all()
    wanted: dict[str, set[uuid.UUID]] = {}
    for f in effect_rows:
        component = str(f.target_component)
        if component != _CLOCK_COMPONENT and component not in _NAME_SQL:
            continue
        ids = [_as_uuid(f.previous_value), _as_uuid(f.new_value)]
        if component == _LOCATION_COMPONENT:
            ids.append(f.target_entity_id)
        wanted.setdefault(component, set()).update(i for i in ids if i is not None)
    names = _effect_names(connection, wanted, campaign_id=campaign_id, world_id=row.world_id)

    entities = _entity_names(connection, effect_rows, row.world_id)

    def named(entity_id: uuid.UUID | None, component: object) -> str | None:
        return None if entity_id is None else names.get((str(component), entity_id))

    def worded(value: object, component: object) -> str | None:
        return named(_as_uuid(value), component) or _describe(str(component), value, entities)

    effects = [
        EventEffectView(
            component=str(f.target_component),
            target_entity_id=f.target_entity_id,
            previous=f.previous_value,
            new=f.new_value,
            application_status=str(f.application_status),
            target_name=named(f.target_entity_id, f.target_component)
            if f.target_component == _LOCATION_COMPONENT
            else None,
            previous_name=worded(f.previous_value, f.target_component),
            new_name=worded(f.new_value, f.target_component),
        )
        for f in effect_rows
    ]
    correction_row = connection.execute(
        text(
            "SELECT correction_kind, reason, correcting_event_id, replacement_event_id "
            "FROM narrative.event_corrections WHERE corrected_event_id = :e"
        ),
        {"e": event_id},
    ).one_or_none()
    corrects = connection.execute(
        text(
            "SELECT corrected_event_id FROM narrative.event_corrections "
            "WHERE correcting_event_id = :e OR replacement_event_id = :e LIMIT 1"
        ),
        {"e": event_id},
    ).scalar()
    linked = {
        i
        for i in (
            corrects,
            None if correction_row is None else correction_row.correcting_event_id,
            None if correction_row is None else correction_row.replacement_event_id,
        )
        if i is not None
    }
    visible_links: set[uuid.UUID] = set()
    if linked:
        visible_links = set(
            connection.execute(
                text(f"""
                    SELECT ev.event_id FROM narrative.events ev
                    JOIN narrative.event_statuses es ON es.event_status_id = ev.event_status_id
                    WHERE ev.event_id = ANY(CAST(:ids AS uuid[])) AND {event_visible_sql("ev")}
                      AND {timeline_history_sql("ev", "es", "t")}
                """),
                {"ids": sorted(linked), "t": timeline_id, **disclosure},
            ).scalars()
        )
    if corrects not in visible_links:
        corrects = None
    if correction_row is not None and correction_row.correcting_event_id not in visible_links:
        # The correcting event names this one; when the campaign cannot see it the link is left out entirely
        # (`correction` is nullable; the event's own status still says it was corrected).
        correction_row = None
    return EventAuthoringView(
        event_id=event_id,
        name=str(row.canonical_name),
        event_type_code=str(row.type_code),
        status=str(row.status_code),
        world_time_id=row.world_time_id,
        world_time=display,
        session_id=row.session_id,
        details=row.details,
        participants=participants,
        effects=effects,
        correction=(
            None
            if correction_row is None
            else EventCorrectionView(
                kind=str(correction_row.correction_kind),
                reason=str(correction_row.reason),
                correcting_event_id=correction_row.correcting_event_id,
                replacement_event_id=(
                    correction_row.replacement_event_id
                    if correction_row.replacement_event_id in visible_links
                    else None
                ),
            )
        ),
        corrects_event_id=corrects,
        inherited=bool(row.inherited),
    )
