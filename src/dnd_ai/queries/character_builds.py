"""Build authoring read models (Phase 15 checkpoint 15.2B-2).

For `canon.edit` holders only (the route dependency enforces it first). Everything
is read from the authored build records and the campaign's pinned ruleset version.

P15-C17-S01-T02 (plan §3.2): the starting state and the active build are the route campaign's own
`campaign_character_state` row (`queries.campaign_character_core`); with no row the character is
uninitialized here, and only a `usable` build is the active one. No legacy row, other campaign or
ancestor timeline is read.

P15-C14-S01-T02 (plan §3.2): any character entity of the world is listed; a player
character must be visible through the route campaign, decided by the C13 in-statement
gate (`dnd_ai.queries.pc_visibility`) in the statement that reads its name; and another
campaign's `campaign` builds are absent (no id, no count).
"""

import uuid
from dataclasses import dataclass, field

from sqlalchemy import Connection, text

from dnd_ai.domain.character_builds import BUILD_ELIGIBLE_TYPE_CODES, BUILD_SCOPE_WORLD_SHARED

from .campaign_character_core import read_campaign_character_core, resolve_campaign_active_build
from .pc_visibility import PcGate, pc_gate_params, pc_gate_sql


@dataclass(frozen=True)
class RuleOption:
    id: uuid.UUID
    name: str
    code: str
    extra: dict[str, object] = field(default_factory=dict)


def _options(connection: Connection, sql: str, ruleset_version_id: uuid.UUID) -> list[RuleOption]:
    rows = connection.execute(text(sql), {"rv": ruleset_version_id}).mappings().all()
    return [
        RuleOption(
            id=row["id"],
            name=str(row["display_name"]),
            code=str(row["code"]),
            extra={k: v for k, v in row.items() if k not in {"id", "display_name", "code"}},
        )
        for row in rows
    ]


_CANON = (
    "JOIN core.canon_statuses cs ON cs.canon_status_id = t.canon_status_id AND cs.code = 'canon'"
)


def get_build_options(
    connection: Connection, *, ruleset_version_id: uuid.UUID
) -> dict[str, list[RuleOption]]:
    """Canon rules content of one ruleset version, by family."""
    return {
        "abilities": _options(
            connection,
            f"SELECT t.ability_id AS id, t.display_name, t.code FROM rules.abilities t {_CANON} "
            "WHERE t.ruleset_version_id = :rv ORDER BY lower(t.display_name), t.ability_id",
            ruleset_version_id,
        ),
        "classes": _options(
            connection,
            f"SELECT t.class_id AS id, t.display_name, t.code, t.hit_die FROM rules.classes t {_CANON} "
            "WHERE t.ruleset_version_id = :rv ORDER BY lower(t.display_name), t.class_id",
            ruleset_version_id,
        ),
        "subclasses": _options(
            connection,
            f"SELECT t.subclass_id AS id, t.display_name, t.code, t.class_id FROM rules.subclasses t {_CANON} "
            "WHERE t.ruleset_version_id = :rv ORDER BY lower(t.display_name), t.subclass_id",
            ruleset_version_id,
        ),
        "skills": _options(
            connection,
            f"SELECT t.skill_id AS id, t.display_name, t.code FROM rules.skills t {_CANON} "
            "WHERE t.ruleset_version_id = :rv ORDER BY lower(t.display_name), t.skill_id",
            ruleset_version_id,
        ),
        "proficiency_types": _options(
            connection,
            f"SELECT t.proficiency_type_id AS id, t.display_name, t.code, t.target_kind "
            f"FROM rules.proficiency_types t {_CANON} "
            "WHERE t.ruleset_version_id = :rv ORDER BY lower(t.display_name), t.proficiency_type_id",
            ruleset_version_id,
        ),
        "spells": _options(
            connection,
            f"SELECT t.spell_id AS id, t.display_name, t.code, t.level FROM rules.spells t {_CANON} "
            "WHERE t.ruleset_version_id = :rv ORDER BY t.level, lower(t.display_name), t.spell_id",
            ruleset_version_id,
        ),
        "features": _options(
            connection,
            f"SELECT t.feature_id AS id, t.display_name, t.code, t.class_id, t.subclass_id, "
            f"t.granted_at_level FROM rules.features t {_CANON} "
            "WHERE t.ruleset_version_id = :rv ORDER BY lower(t.display_name), t.feature_id",
            ruleset_version_id,
        ),
    }


@dataclass(frozen=True)
class BuildSummary:
    character_build_id: uuid.UUID
    label: str | None
    ruleset_version_id: uuid.UUID
    created_at: str
    is_active: bool
    counts: dict[str, int]
    build_scope: str


@dataclass(frozen=True)
class CharacterBuildsView:
    character_id: uuid.UUID
    name: str
    entity_type_code: str
    state_initialized: bool
    current_hit_points: int | None
    maximum_hit_points: int | None
    active_build_id: uuid.UUID | None
    builds: list[BuildSummary]


def get_character_builds(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    gate: PcGate,
) -> CharacterBuildsView | None:
    """The character's builds usable through `campaign_id` and its starting state in that campaign; `None` when it is
    not a character entity of `world_id`, or a player character `gate` hides."""
    head = connection.execute(
        text(f"""
            SELECT e.canonical_name, et.code AS type_code
            FROM core.entities e JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            WHERE e.entity_id = :c AND e.world_id = :w AND et.code = ANY(CAST(:types AS text[]))
              AND NOT {pc_gate_sql(e="e", et="et")}
        """),
        {
            **pc_gate_params(gate),
            "c": character_id,
            "w": world_id,
            "types": sorted(BUILD_ELIGIBLE_TYPE_CODES),
        },
    ).one_or_none()
    if head is None:
        return None
    state = read_campaign_character_core(
        connection, campaign_id=campaign_id, character_id=character_id
    )
    active = resolve_campaign_active_build(
        connection, campaign_id=campaign_id, character_id=character_id
    ).character_build_id
    rows = connection.execute(
        text("""
            SELECT b.character_build_id, b.label, b.ruleset_version_id, b.created_at,
                   s.code AS build_scope,
                   (SELECT count(*) FROM character.character_ability_scores WHERE character_build_id = b.character_build_id) AS abilities,
                   (SELECT count(*) FROM character.character_class_levels WHERE character_build_id = b.character_build_id) AS classes,
                   (SELECT count(*) FROM character.character_proficiencies WHERE character_build_id = b.character_build_id) AS proficiencies,
                   (SELECT count(*) FROM character.character_features WHERE character_build_id = b.character_build_id) AS features,
                   (SELECT count(*) FROM character.character_spellcasting_profiles WHERE character_build_id = b.character_build_id) AS spellcasting
            FROM character.character_builds b
            JOIN character.build_scopes s ON s.build_scope_id = b.build_scope_id
            WHERE b.character_id = :c
              AND (s.code = :shared OR b.origin_campaign_id = :campaign)
            ORDER BY b.created_at, b.character_build_id
        """),
        {"c": character_id, "shared": BUILD_SCOPE_WORLD_SHARED, "campaign": campaign_id},
    ).all()
    return CharacterBuildsView(
        character_id=character_id,
        name=str(head.canonical_name),
        entity_type_code=str(head.type_code),
        state_initialized=state is not None,
        current_hit_points=None if state is None else int(state.current_hit_points),
        maximum_hit_points=None if state is None else int(state.maximum_hit_points),
        active_build_id=active,
        builds=[
            BuildSummary(
                character_build_id=row.character_build_id,
                label=row.label,
                ruleset_version_id=row.ruleset_version_id,
                created_at=row.created_at.isoformat(),
                is_active=row.character_build_id == active,
                counts={
                    "abilities": int(row.abilities),
                    "classes": int(row.classes),
                    "proficiencies": int(row.proficiencies),
                    "features": int(row.features),
                    "spellcasting": int(row.spellcasting),
                },
                build_scope=str(row.build_scope),
            )
            for row in rows
        ],
    )


def campaign_ruleset_version(connection: Connection, *, campaign_id: uuid.UUID) -> uuid.UUID:
    value = connection.execute(
        text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
        {"c": campaign_id},
    ).scalar()
    assert isinstance(value, uuid.UUID)
    return value
