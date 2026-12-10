"""The closed event-effect classification registry (ADR 0021 §3.3, P15-C16-S01-T01).

`campaign.effect_component_classes` (revision 159) maps every `narrative.event_effects.target_component` code the
commands emit to exactly one class. This module mirrors that seed so the producer-coverage check
(`tests/unit/test_effect_registry_coverage.py`) can compare the commands' emitted codes with it without a database,
and so the database test can prove the seed and this mirror are equal.

A code absent from the registry is `unclassified` by definition. It is not a stored class: the registry foreign key
refuses writing one, and a retained row carrying one (the key is `NOT VALID`, so pre-existing rows are not
re-checked) is withheld from every application audience. Adding a code takes a migration that classifies it; no code
is ever narrative by default.

Since P15-C16-S02-T01 the writer helper (`commands/_effect_attribution.py`) reads `ATTRIBUTED_CLASSES` and
`AUTHORIZED_AT_WRITE`; readers switch to the registry in P15-C16-S02-T02.
"""

from types import MappingProxyType
from typing import Final

CAMPAIGN_MECHANICAL: Final = "campaign_mechanical"
SHARED_NARRATIVE: Final = "shared_narrative"
SHARED_KNOWLEDGE: Final = "shared_knowledge"
#: Not a registry row: the name readers use for a code the registry does not hold.
UNCLASSIFIED: Final = "unclassified"

EFFECT_CLASSES: Final = (CAMPAIGN_MECHANICAL, SHARED_NARRATIVE, SHARED_KNOWLEDGE)

#: The classes whose effects need an origin-campaign attribution and are visible only within that campaign: OD-C16-1
#: option (a) (owner-approved 2026-12-04, plan §4.4, Amendment K) adds knowledge to mechanical. Revision 159's
#: attribution trigger accepts exactly these; `shared_narrative` is released by classification and takes none.
ATTRIBUTED_CLASSES: Final = (CAMPAIGN_MECHANICAL, SHARED_KNOWLEDGE)

#: The only attribution basis under ADR 0021 A-1 (`migration_reviewed` is withdrawn).
AUTHORIZED_AT_WRITE: Final = "authorized_at_write"

_MECHANICAL = (
    "current_hit_points",
    "temporary_hit_points",
    "character_build_id",
    "condition_id",
    "current_amount",
    "item_state",
    "inventory_entries.location",
    "item_attuned",
    "item_attunement_ended",
)
_NARRATIVE = (
    "item_ownership",
    "current_location_id",
    "current_world_time_id",
    "party_membership",
    "quest_status_id",
    "objective_status_id",
    "organization_status_id",
    "relationship_status_id",
    "location_is_searched",
    "location_is_destroyed",
    "location_alarm_level",
    "location_condition_notes",
    "feature_is_destroyed",
    "feature_condition_notes",
    "connection_status_id",
    "hazard_status_id",
    "interactable_status_id",
)
_KNOWLEDGE = (
    "knowledge_learned",
    "knowledge_public",
    "belief_awareness_level",
    "belief_confidence",
    "belief_interpretation",
    "belief_willing_to_share",
    "awareness_level",
    "party_discovered",
    "discovered",
    "identification_level",
)

#: target_component -> class, exactly revision 159's seed.
EFFECT_COMPONENT_CLASSES: Final = MappingProxyType(
    {
        **dict.fromkeys(_MECHANICAL, CAMPAIGN_MECHANICAL),
        **dict.fromkeys(_NARRATIVE, SHARED_NARRATIVE),
        **dict.fromkeys(_KNOWLEDGE, SHARED_KNOWLEDGE),
    }
)
