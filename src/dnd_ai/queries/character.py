"""Audience-filtered effective character-state query.

`character.characters` and its ruleset-scoped references (`rules.species`,
...) describe what a character *is*; `campaign.campaign_character_state` (character core,
per campaign), `campaign.campaign_character_conditions` (conditions, per campaign),
`campaign.campaign_character_resources` (resources, per campaign) and
`campaign.character_location_history` (per timeline) describe what is currently true of it
(docs/architecture/DATABASE_MODEL.md §17).

Mixed families until P15-C18 (IF-C17-6; rules foundations §5.1). Since P15-C17-S01-T02 the core
fields (hit points, temporary hit points, exhaustion, death saves) come only from the route
campaign's own row (`queries.campaign_character_core`); a character uninitialized in this campaign
has them `null`, whatever the legacy timeline row or another campaign's row holds. Conditions and
resources still come from the legacy timeline tables until the G2 cutover. This module reassembles those into one effective
view, tiered by how much detail the caller is authorized to see — the
`character.view_summary`/`character.view_full` capability split this
codebase's own seed data (`database/seeds/security.capabilities.yaml`)
already names for exactly this purpose.

This module is framework-free and performs no authorization of its own:
`include_full` must already be an authorized decision
(`dnd_ai.api.access.resolve_character_view_tier`) by the time it reaches
here, the same "authorization happens at the API/access boundary, the
query only filters" split `dnd_ai.queries.dungeon` established.

`active_encounter_id` (Phase 11 workstream 5, "retrieve party-visible
state for the current location or encounter") is a plain, current-state
lookup gated behind the identical `include_full` tier rather than a new
capability or a separate endpoint. It is additionally scoped to the
requested campaign and to the encounter read policy of
`dnd_ai.queries.encounter` (DEF-009, P03-A slice A0): an encounter of another
campaign sharing the timeline, a campaign-less encounter, or one the caller's
audience could not discover is never returned, and a caller with no audience
context gets `None`. Deliberately just the id, not the encounter's own
content — a caller who needs the full encounter already has
`dnd_ai.api.encounters.get_encounter_endpoint` (already Foundry-reachable
since Phase 11 workstream 2), and duplicating that content here would be
exactly the kind of second copy of domain state `dnd_ai.queries.
integration`'s own docstring (workstream 4) already explains this
codebase avoids. A dedicated "current situation" endpoint was considered
and rejected: `current_location_id` already answers "where," so the only
genuinely missing piece was "what encounter, if any" — adding one field
to an existing, already-tiered, already-authorized query is smaller and
more consistent than a parallel resolver endpoint would have been.
"""

import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import Connection, text

from dnd_ai.domain.errors import DomainAuthorizationError

from .campaign_character_core import read_campaign_character_core
from .encounter import EncounterAudience, member_may_read_encounter
from .world_explorer import discoverable_entity_ids


class CharacterNotFoundError(DomainAuthorizationError):
    """Raised by `get_character_view()` for a nonexistent `character_id`,
    or one whose own world does not match the caller's `expected_world_id`
    — identically, so a caller can never distinguish "doesn't exist" from
    "belongs to a different world" (mirroring `dnd_ai.queries.dungeon.
    DungeonAreaNotFoundError`'s identical reasoning). The supplied
    character/world ids are included only in the constructor's `detail`
    argument (`str(self)`), never in `safe_message`."""


@dataclass(frozen=True)
class CharacterConditionView:
    condition_code: str
    source_description: str | None
    condition_id: uuid.UUID


@dataclass(frozen=True)
class CharacterResourceView:
    resource_code: str
    resource_definition_id: uuid.UUID
    current_amount: int
    maximum_amount: int


def character_kind_for_type_code(entity_type_code: str) -> str:
    """The audience-facing kind of a character entity: `npc`, `player_character`,
    or `character` for a bare `character` row. The same type code the World
    search card already returns to anyone who may discover the character."""
    return entity_type_code if entity_type_code in ("npc", "player_character") else "character"


@dataclass(frozen=True)
class CharacterView:
    """`current_hit_points` through `resources` are always `None` when the
    caller was authorized only for the summary tier (`include_full=False`)
    — the query never even fetches this data in that case, rather than
    fetching and withholding it."""

    character_id: uuid.UUID
    name: str
    character_kind: str
    species_code: str
    size_category: str
    current_hit_points: int | None
    maximum_hit_points: int | None
    temporary_hit_points: int | None
    exhaustion_level: int | None
    death_save_successes: int | None
    death_save_failures: int | None
    current_location_id: uuid.UUID | None
    active_encounter_id: uuid.UUID | None
    conditions: tuple[CharacterConditionView, ...] | None
    resources: tuple[CharacterResourceView, ...] | None


UNFILTERED_ENCOUNTER_READER: Literal["unfiltered"] = "unfiltered"
"""The `encounter_reader` for a caller holding `canon.edit`, who reads
encounters without an audience projection (`api.encounters.get_encounter_endpoint`)."""

EncounterReader = EncounterAudience | Literal["unfiltered"] | None


def _may_reference_active_encounter(
    connection: Connection, *, character_id: uuid.UUID, encounter_reader: EncounterReader
) -> bool:
    """Whether this caller may be handed an encounter id on the character's page,
    by the same rule the encounter detail route applies: an unfiltered
    (`canon.edit`) reader always; an audience reader only when an active
    encounter is member-readable (`member_may_read_encounter`) and the
    audience can discover the character, since the member projection of that
    encounter would otherwise not name it. A caller with no audience context
    (`None`) is never given the id."""
    if encounter_reader is None:
        return False
    if encounter_reader == UNFILTERED_ENCOUNTER_READER:
        return True
    assert isinstance(encounter_reader, EncounterAudience)
    if not member_may_read_encounter("active", None):
        return False
    return character_id in discoverable_entity_ids(
        connection,
        [character_id],
        world_id=encounter_reader.world_id,
        timeline_id=encounter_reader.timeline_id,
        visibility=encounter_reader.visibility,
    )


def get_character_view(
    connection: Connection,
    *,
    character_id: uuid.UUID,
    timeline_id: uuid.UUID,
    expected_world_id: uuid.UUID,
    include_full: bool,
    campaign_id: uuid.UUID,
    encounter_reader: EncounterReader = None,
) -> CharacterView:
    """The effective, tier-filtered state of one character. Raises
    `CharacterNotFoundError` for a nonexistent character or one belonging
    to a different world than `expected_world_id` (always the caller's own
    resolved-timeline world — `dnd_ai.api._shared.timeline_world_id`, never
    caller-supplied).

    `active_encounter_id` (full tier only) is an active encounter of
    `campaign_id` the caller may discover: `encounter_reader` is the
    caller's `EncounterAudience`, `UNFILTERED_ENCOUNTER_READER` for a
    `canon.edit` holder, or `None` (the default) for a caller with no
    audience context — such as AI context assembly — which gets `None`."""
    row = (
        connection.execute(
            text("""
            SELECT c.character_id, e.world_id, e.canonical_name, sp.code AS species_code,
                   c.size_category, et.code AS entity_type_code
            FROM character.characters c
            JOIN core.entities e ON e.entity_id = c.character_id
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN rules.species sp ON sp.species_id = c.species_id
            WHERE c.character_id = :character
        """),
            {"character": character_id},
        )
        .mappings()
        .one_or_none()
    )

    if row is None or row["world_id"] != expected_world_id:
        raise CharacterNotFoundError(
            f"character {character_id} does not exist in world {expected_world_id} "
            f"(actual world: {row['world_id'] if row is not None else None})"
        )

    if not include_full:
        return CharacterView(
            character_id=row["character_id"],
            name=row["canonical_name"],
            character_kind=character_kind_for_type_code(row["entity_type_code"]),
            species_code=row["species_code"],
            size_category=row["size_category"],
            current_hit_points=None,
            maximum_hit_points=None,
            temporary_hit_points=None,
            exhaustion_level=None,
            death_save_successes=None,
            death_save_failures=None,
            current_location_id=None,
            active_encounter_id=None,
            conditions=None,
            resources=None,
        )

    core = read_campaign_character_core(
        connection, campaign_id=campaign_id, character_id=character_id
    )

    current_location_id = connection.execute(
        text("""
            SELECT location_id FROM campaign.character_location_history
            WHERE timeline_id = :timeline AND character_id = :character
              AND departed_at_world_time_id IS NULL
        """),
        {"timeline": timeline_id, "character": character_id},
    ).scalar()

    # The character's currently active encounter in this campaign, if any —
    # deterministic via world_time_id even in the edge case of more than one
    # active encounter naming this character as a participant (nothing in
    # this domain model prevents that, unlike character_location_history's
    # own EXCLUDE constraint for location). The campaign and audience
    # filters are decided before the query, so they apply ahead of
    # ORDER BY/LIMIT: another campaign's later encounter on a shared
    # timeline can never displace this campaign's.
    active_encounter_id = None
    if _may_reference_active_encounter(
        connection, character_id=character_id, encounter_reader=encounter_reader
    ):
        active_encounter_id = connection.execute(
            text("""
                SELECT e.encounter_id
                FROM narrative.encounters e
                JOIN narrative.encounter_participants ep ON ep.encounter_id = e.encounter_id
                WHERE ep.participant_entity_id = :character
                  AND e.timeline_id = :timeline
                  AND e.campaign_id = :campaign
                  AND e.status = 'active'
                ORDER BY e.world_time_id DESC
                LIMIT 1
            """),
            {"timeline": timeline_id, "character": character_id, "campaign": campaign_id},
        ).scalar()

    condition_rows = connection.execute(
        text("""
            SELECT rc.code AS condition_code, cc.condition_id, cc.source_description
            FROM campaign.campaign_character_conditions cc
            JOIN rules.conditions rc ON rc.condition_id = cc.condition_id
            WHERE cc.campaign_id = :campaign AND cc.character_id = :character
            ORDER BY rc.code
        """),
        {"campaign": campaign_id, "character": character_id},
    ).mappings()
    conditions = tuple(
        CharacterConditionView(
            condition_code=cond_row["condition_code"],
            source_description=cond_row["source_description"],
            condition_id=cond_row["condition_id"],
        )
        for cond_row in condition_rows
    )

    resource_rows = connection.execute(
        text("""
            SELECT rr.code AS resource_code, cr.resource_definition_id, cr.current_amount,
                   cr.maximum_amount
            FROM campaign.campaign_character_resources cr
            JOIN rules.resource_definitions rr
                ON rr.resource_definition_id = cr.resource_definition_id
            WHERE cr.campaign_id = :campaign AND cr.character_id = :character
            ORDER BY rr.code
        """),
        {"campaign": campaign_id, "character": character_id},
    ).mappings()
    resources = tuple(
        CharacterResourceView(
            resource_code=res_row["resource_code"],
            resource_definition_id=res_row["resource_definition_id"],
            current_amount=res_row["current_amount"],
            maximum_amount=res_row["maximum_amount"],
        )
        for res_row in resource_rows
    )

    return CharacterView(
        character_id=row["character_id"],
        name=row["canonical_name"],
        character_kind=character_kind_for_type_code(row["entity_type_code"]),
        species_code=row["species_code"],
        size_category=row["size_category"],
        current_hit_points=core.current_hit_points if core is not None else None,
        maximum_hit_points=core.maximum_hit_points if core is not None else None,
        temporary_hit_points=core.temporary_hit_points if core is not None else None,
        exhaustion_level=core.exhaustion_level if core is not None else None,
        death_save_successes=core.death_save_successes if core is not None else None,
        death_save_failures=core.death_save_failures if core is not None else None,
        current_location_id=current_location_id,
        active_encounter_id=active_encounter_id,
        conditions=conditions,
        resources=resources,
    )
