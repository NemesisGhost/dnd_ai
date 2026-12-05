"""Guard: operator scripts must create Phase 14-owned records (worlds,
timelines, campaigns, world memberships, a world's allowed rulesets) and
Phase 15.1-authored world content (locations, organizations, religions, NPCs,
quests, knowledge claims) through the production commands, not raw SQL.

A deliberate exception carries the marker `phase14-direct-insert: allowed` (or,
for authored content, `authored-content-direct-insert: allowed`) on the same
statement or the comment line directly above it, with a stated reason. Immutable
seeds and the Phase 15.2 domains (sessions, events, timeline state, knowledge
state) are out of scope.
"""

import re
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
_TABLES = (
    "core.worlds",
    "campaign.timelines",
    "campaign.campaigns",
    "security.world_memberships",
    "rules.world_rulesets",
    # Phase 15 world time (checkpoint 15.2W-1).
    "core.calendars",
    "core.calendar_months",
    "core.world_times",
    # Phase 15.1 authored content.
    "world.locations",
    "world.settlements",
    "world.buildings",
    "world.organizations",
    "world.governments",
    "world.businesses",
    "world.military_units",
    "world.political_factions",
    "world.religious_organizations",
    "world.religions",
    "character.npcs",
    # Phase 15.2B-1 player-character identity.
    "character.characters",
    "character.player_characters",
    "character.character_descriptions",
    # Phase 15.2B-2 builds and starting state.
    "character.character_builds",
    "character.character_ability_scores",
    "character.character_class_levels",
    "character.character_proficiencies",
    "character.character_features",
    "character.character_spellcasting_profiles",
    "character.character_known_spells",
    "character.character_prepared_spells",
    "campaign.character_state",
    # P15-C15-S01-T01 campaign-keyed character state (revision 157).
    "campaign.campaign_character_state",
    "campaign.campaign_character_conditions",
    "campaign.campaign_character_resources",
    # Phase 15.2C-1 party definitions.
    "campaign.parties",
    "campaign.campaign_parties",
    "campaign.party_memberships",
    # Phase 15.2D-1 session definitions.
    "campaign.sessions",
    # Phase 15.2E-1 events.
    "narrative.events",
    "narrative.event_participants",
    "narrative.event_effects",
    "campaign.session_participants",
    "narrative.quests",
    "narrative.quest_stages",
    "narrative.quest_objectives",
    # Phase 15.2E-2a quest completion.
    "narrative.quest_participants",
    "narrative.quest_outcomes",
    "narrative.quest_rewards",
    # Phase 15.2E-2b quest runtime state.
    "campaign.quest_state",
    "campaign.objective_state",
    # Phase 15.2E-3 knowledge runtime state.
    "knowledge.entity_knowledge",
    "knowledge.information_transfers",
    "knowledge.public_knowledge",
    "knowledge.party_discoveries",
    "campaign.party_knowledge",
    # Phase 15.3A-1 dungeon definitions and runtime state.
    "world.dungeons",
    "world.dungeon_areas",
    "world.area_connections",
    "world.area_features",
    "world.area_hazards",
    "world.area_interactables",
    "campaign.location_state",
    "campaign.area_connection_state",
    "campaign.area_feature_state",
    "campaign.hazard_state",
    "campaign.interactable_state",
    # Phase 15.3A-2a world relationships.
    "world.relationships",
    "world.relationship_participants",
    "world.relationship_perspectives",
    "world.family_relationships",
    "world.employment_relationships",
    "world.ownership_relationships",
    "world.political_relationships",
    # Phase 15.3A-2b memberships and organization status.
    "world.organization_memberships",
    "campaign.organization_state",
    # Phase 15.3A-2c routes and travel.
    "world.route_relationships",
    "campaign.character_location_history",
    # Phase 15.3A-3 NPC portrayal.
    "character.npc_portrayal_profiles",
    # Phase 15.3B-1a/1b item definitions, instances and custody.
    "rules.item_definitions",
    "world.item_instances",
    "world.item_containers",
    "campaign.item_state",
    "campaign.item_ownership",
    "campaign.inventory_entries",
    "campaign.item_attunements",
    # P15-C15-S01-T02 campaign-keyed item state (revision 158).
    "campaign.campaign_item_state",
    "campaign.campaign_inventory_entries",
    "campaign.campaign_item_attunements",
    "narrative.objective_dependencies",
    "knowledge.knowledge_items",
)
_INSERT = re.compile(r"INSERT\s+INTO\s+(" + "|".join(re.escape(t) for t in _TABLES) + r")\b", re.I)
_MARKERS = ("phase14-direct-insert: allowed", "authored-content-direct-insert: allowed")
_MARKER = _MARKERS[0]

# Product security reference data (Phase 15 checkpoint 15.2A-1). These tables are
# seeded by migrations only; no marker can excuse a script inserting into them.
_NEVER_FROM_SCRIPTS = ("security.character_relationship_type_capabilities",)
_FORBIDDEN_INSERT = re.compile(
    r"INSERT\s+INTO\s+(" + "|".join(re.escape(t) for t in _NEVER_FROM_SCRIPTS) + r")\b", re.I
)


def _violations(source: str) -> list[tuple[int, str]]:
    lines = source.splitlines()
    found: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = _INSERT.search(line)
        if match is None:
            continue
        # The marker may sit on this line or on either of the two lines above
        # (a SQL comment inside the statement, or a Python comment before it).
        window = lines[max(0, index - 2) : index + 1]
        if not any(marker in candidate for candidate in window for marker in _MARKERS):
            found.append((index + 1, match.group(1)))
    return found


def test_no_script_inserts_guarded_records_directly_without_a_marker() -> None:
    problems = {
        path.name: _violations(path.read_text(encoding="utf-8"))
        for path in sorted(_SCRIPTS.glob("*.py"))
    }
    problems = {name: found for name, found in problems.items() if found}
    assert not problems, (
        "Create worlds/timelines/campaigns/memberships through dnd_ai.commands "
        f"(or mark a justified exception with '{_MARKER}'): {problems}"
    )


def test_the_guard_detects_an_unmarked_insert_and_accepts_a_marked_one() -> None:
    assert _violations('text("INSERT INTO core.worlds (name) VALUES (:n)")') == [(1, "core.worlds")]
    assert (
        _violations(
            f'# {_MARKER} (disposable)\ntext("INSERT INTO campaign.timelines (x) VALUES (1)")'
        )
        == []
    )
    assert _violations('text("INSERT INTO core.entities (x) VALUES (1)")') == []
    assert _violations('text("INSERT INTO world.locations (x) VALUES (1)")') == [
        (1, "world.locations")
    ]
    assert (
        _violations(
            "# authored-content-direct-insert: allowed (disposable)\n"
            'text("INSERT INTO knowledge.knowledge_items (x) VALUES (1)")'
        )
        == []
    )


def test_no_script_ever_inserts_security_reference_data() -> None:
    problems: dict[str, list[tuple[int, str]]] = {}
    for path in sorted(_SCRIPTS.glob("*.py")):
        hits = [
            (index + 1, match.group(1))
            for index, line in enumerate(path.read_text(encoding="utf-8").splitlines())
            if (match := _FORBIDDEN_INSERT.search(line))
        ]
        if hits:
            problems[path.name] = hits
    assert not problems, (
        "Relationship-capability defaults are production reference data seeded by "
        f"migration 114_relationship_defaults; scripts may not insert them: {problems}"
    )


def test_the_security_reference_guard_accepts_no_marker_exception() -> None:
    marked = (
        "# phase14-direct-insert: allowed\n"
        "INSERT INTO security.character_relationship_type_capabilities (a) VALUES (1)"
    )
    assert _FORBIDDEN_INSERT.search(marked) is not None


# P15-C17-S01-T02 (plan §3.10, R10): scripts create and change character-core campaign state only through the
# commands (`initialize_character_state`, `activate_character_build`). No marker excuses a direct write.
_G1_DIRECT_WRITE = re.compile(
    r"(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+campaign\.campaign_character_state\b", re.I
)


def test_no_script_writes_character_core_campaign_state_directly() -> None:
    problems: dict[str, list[int]] = {}
    for path in sorted(_SCRIPTS.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        hits = [source.count("\n", 0, m.start()) + 1 for m in _G1_DIRECT_WRITE.finditer(source)]
        if hits:
            problems[path.name] = hits
    assert not problems, (
        "Character-core campaign state is written only through the commands (P15-C17 plan R10): "
        f"{problems}"
    )


def test_the_g1_write_guard_detects_each_statement_kind() -> None:
    for statement in (
        "INSERT INTO campaign.campaign_character_state (a) VALUES (1)",
        "UPDATE campaign.campaign_character_state\n SET a = 1",
        "DELETE FROM campaign.campaign_character_state WHERE a = 1",
    ):
        assert _G1_DIRECT_WRITE.search(statement), statement
    assert not _G1_DIRECT_WRITE.search("SELECT 1 FROM campaign.campaign_character_state")
