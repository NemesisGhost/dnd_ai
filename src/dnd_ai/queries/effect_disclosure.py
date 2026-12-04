"""The origin-aware event-effect disclosure rule, as SQL fragments (P15-C16-S01-T02; ADR 0021 §3.3).

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §3.3 as amended by Amendment K (§4.4,
OD-C16-1 option (a)). For a requesting (route) campaign C:

- an effect is **visible to C** when its code is in the registry (`campaign.effect_component_classes`) and either
  its class is `shared_narrative`, or its class is an attributed class (`campaign_mechanical`, `shared_knowledge`)
  and it has an origin attribution whose campaign is C;
- an effect is **withheld** (from every audience, a GM included) when its code is unregistered, or it is of an
  attributed class without an attribution; every such effect written before the writers switch stays withheld
  (ADR 0021 A-1);
- an event is **visible to C** when it has no effects (a narrative event, RC6) or at least one effect visible to C;
- an event is **fully visible to C** when every one of its effects is visible to C (the correction gate);
- an event is **world-visible** (no campaign; branch points only) when it has no effects or at least one registered
  `shared_narrative` effect; attributed classes never count at world level;
- an event's **shape**, over the effects visible to C: `campaign_scoped` (mechanical and/or knowledge only),
  `narrative` (narrative only, or no effects), or `mixed`.

Each function returns a parenthesized boolean (or, for the shape, scalar) SQL expression over a row alias the
caller's own statement already has, with the campaign bound as `:effect_disclosure_campaign_id`
(`disclosure_params`). A reader ANDs the expression into its own WHERE clause, so the rule filters inside the
statement, before `LIMIT`, keyset paging and `count(*)`, and no withheld row is loaded into the process. The
expressions only narrow: they never replace or relax the reader's own timeline, world, status, deny, knower,
audience, player-character, tier or build checks.

Not yet used by any reader: the staging guard (`tests/unit/test_effect_disclosure_staged_only.py`) allows only this
module to name it until P15-C16-S02-T02 switches the readers. Knowledge *content* (`knowledge.*`,
`campaign.party_knowledge`) is outside this rule; the belief-token exposure (IF-C16-8) is left to that reader review.
"""

import re
import uuid
from typing import Final

from dnd_ai.domain.effect_classes import ATTRIBUTED_CLASSES, SHARED_NARRATIVE

#: The bind parameter every campaign-scoped fragment uses.
CAMPAIGN_PARAM: Final = "effect_disclosure_campaign_id"

SHAPE_CAMPAIGN_SCOPED: Final = "campaign_scoped"
SHAPE_NARRATIVE: Final = "narrative"
SHAPE_MIXED: Final = "mixed"

_ALIAS = re.compile(r"^[a-z_][a-z0-9_]*$")
_ATTRIBUTED_SQL = ", ".join(f"'{code}'" for code in ATTRIBUTED_CLASSES)


def _alias(alias: str) -> str:
    """The alias is interpolated into SQL, so it must be a plain lower-case identifier."""
    if not _ALIAS.fullmatch(alias):
        raise ValueError(f"not a SQL alias: {alias!r}")
    return alias


def disclosure_params(campaign_id: uuid.UUID) -> dict[str, uuid.UUID]:
    """The bind parameters for the campaign-scoped fragments."""
    return {CAMPAIGN_PARAM: campaign_id}


def _class_of(effect: str) -> str:
    """The registered class code of an effect row, or NULL when its code is unregistered."""
    return f"""(
        SELECT k.code
        FROM campaign.effect_component_classes r
        JOIN campaign.effect_classes k ON k.effect_class_id = r.effect_class_id
        WHERE r.target_component = {effect}.target_component
    )"""


def effect_visible_sql(effect_alias: str) -> str:
    """True when the `narrative.event_effects` row `effect_alias` is visible to the bound campaign."""
    e = _alias(effect_alias)
    return f"""(
        COALESCE({_class_of(e)} = '{SHARED_NARRATIVE}', false)
        OR (
            COALESCE({_class_of(e)} IN ({_ATTRIBUTED_SQL}), false)
            AND EXISTS (
                SELECT 1 FROM campaign.event_effect_attributions attr
                WHERE attr.event_effect_id = {e}.event_effect_id
                  AND attr.event_id = {e}.event_id
                  AND attr.campaign_id = :{CAMPAIGN_PARAM}
            )
        )
    )"""


def _effects_of(event: str, alias: str) -> str:
    return (
        f"SELECT 1 FROM narrative.event_effects {alias} WHERE {alias}.event_id = {event}.event_id"
    )


def event_visible_sql(event_alias: str) -> str:
    """True when the `narrative.events` row `event_alias` has no effects or one effect visible to the campaign."""
    ev = _alias(event_alias)
    return f"""(
        NOT EXISTS ({_effects_of(ev, "dvx_e")})
        OR EXISTS ({_effects_of(ev, "dvx_v")} AND {effect_visible_sql("dvx_v")})
    )"""


def event_fully_visible_sql(event_alias: str) -> str:
    """True when every effect of the event is visible to the campaign (vacuously true with no effects)."""
    ev = _alias(event_alias)
    return f"""(
        NOT EXISTS ({_effects_of(ev, "dfx_w")} AND NOT {effect_visible_sql("dfx_w")})
    )"""


def event_world_visible_sql(event_alias: str) -> str:
    """World-level visibility, with no campaign: no effects, or one registered `shared_narrative` effect."""
    ev = _alias(event_alias)
    return f"""(
        NOT EXISTS ({_effects_of(ev, "dwx_e")})
        OR EXISTS ({_effects_of(ev, "dwx_n")} AND COALESCE({_class_of("dwx_n")} = '{SHARED_NARRATIVE}', false))
    )"""


def event_shape_sql(event_alias: str) -> str:
    """The event's shape over the effects visible to the campaign: `campaign_scoped`, `narrative` or `mixed`.

    Meaningful only for an event that is visible to the campaign (`event_visible_sql`); an event with no visible
    effects reads `narrative`."""
    ev = _alias(event_alias)
    scoped = (
        f"EXISTS ({_effects_of(ev, 'dsx_s')} AND {effect_visible_sql('dsx_s')} "
        f"AND COALESCE({_class_of('dsx_s')} IN ({_ATTRIBUTED_SQL}), false))"
    )
    narrative = f"EXISTS ({_effects_of(ev, 'dsx_n')} AND COALESCE({_class_of('dsx_n')} = '{SHARED_NARRATIVE}', false))"
    return f"""(
        CASE
            WHEN {scoped} AND {narrative} THEN '{SHAPE_MIXED}'
            WHEN {scoped} THEN '{SHAPE_CAMPAIGN_SCOPED}'
            ELSE '{SHAPE_NARRATIVE}'
        END
    )"""
