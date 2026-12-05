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

**How a reader uses it.** Each function returns a parenthesized boolean (or, for the shape, scalar) SQL expression
over a row alias the caller's own statement already has, with the campaign bound as `:effect_disclosure_campaign_id`
(`disclosure_params`). A reader ANDs the expression into its own WHERE clause, so the rule filters inside the
statement, before `LIMIT`, keyset paging and `count(*)`, and no withheld row is loaded into the process. The
expressions only narrow: they never replace or relax the reader's own timeline, world, status, deny, knower,
audience, player-character, tier or build checks.

**Event visibility is not effect permission.** `event_visible_sql` decides only whether the *event* may be returned
(its id and its event-level fields, which are the narrative part, RC7). It is true when *any* effect is visible, so
a visible event can still have hidden effects: a mixed event of campaign A is visible to campaign B through its
narrative effect while its mechanical and knowledge effects stay withheld from B. A reader that returns, counts,
summarizes or derives anything from effect rows (values, codes, targets, families, labels, links) must filter
**every** effect row with `effect_visible_sql` independently. "Any effect visible" is never permission to return a
hidden sibling effect. Only `event_fully_visible_sql` says that every effect is visible.

**Aliases.** The caller's alias must be a plain lower-case identifier of at most 40 characters (`ValueError`
otherwise). Every alias a fragment introduces internally is derived from the alias it correlates with, as
`<alias>__<role>`: always strictly longer than that alias, so an internal alias can never equal and shadow it, at any
nesting depth, whatever valid alias the caller chooses (review finding C16-T02-F1). The length cap keeps every derived
name below PostgreSQL's 63-character identifier limit, so truncation cannot make two names equal.

**Readers (P15-C16-S02-T02).** Every event reader embeds these fragments for its route campaign: the summary and
session lists, World Explorer search, counts, event detail and discoverability (and so relationship participants and
knowledge `source_event_id` redaction), the explanations, the GM event view, the clock-cause picker and eligibility,
grant event targets and branch-effective build resolution, and (since S02-T03) the correction routes gate on
`event_fully_visible_sql` before any diagnostic; branch points use `event_world_visible_sql` alone. Knowledge
*content* (`knowledge.*`, `campaign.party_knowledge`) is outside this rule and stays shared. The one remaining
reference to an event not visible to the campaign is the belief concurrency token (IF-C16-8): the `canon.edit`
knowledge audience read returns `knowers[].last_event_id`, an opaque id with no event content, which that event's own
reads answer as a missing event.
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

#: The longest caller alias. The deepest derived alias adds 18 characters (`__scoped__class__k`), so at most 58.
MAX_ALIAS_LENGTH: Final = 40

_ALIAS = re.compile(r"^[a-z_][a-z0-9_]*$")
_ATTRIBUTED_SQL = ", ".join(f"'{code}'" for code in ATTRIBUTED_CLASSES)


def _alias(alias: str) -> str:
    """The alias is interpolated into SQL, so it must be a plain lower-case identifier, short enough that every
    alias derived from it stays below PostgreSQL's identifier limit."""
    if not _ALIAS.fullmatch(alias):
        raise ValueError(f"not a SQL alias: {alias!r}")
    if len(alias) > MAX_ALIAS_LENGTH:
        raise ValueError(f"alias longer than {MAX_ALIAS_LENGTH} characters: {alias!r}")
    return alias


def _inner(alias: str, role: str) -> str:
    """An internal alias derived from the alias it correlates with; strictly longer, so it never equals it."""
    return f"{alias}__{role}"


def disclosure_params(campaign_id: uuid.UUID) -> dict[str, uuid.UUID]:
    """The bind parameters for the campaign-scoped fragments."""
    return {CAMPAIGN_PARAM: campaign_id}


def _class_of(effect: str) -> str:
    """The registered class code of the effect row `effect`, or NULL when its code is unregistered."""
    r = _inner(effect, "class__r")
    k = _inner(effect, "class__k")
    return f"""(
        SELECT {k}.code
        FROM campaign.effect_component_classes {r}
        JOIN campaign.effect_classes {k} ON {k}.effect_class_id = {r}.effect_class_id
        WHERE {r}.target_component = {effect}.target_component
    )"""


def _effect_visible(e: str) -> str:
    attribution = _inner(e, "attr")
    return f"""(
        COALESCE({_class_of(e)} = '{SHARED_NARRATIVE}', false)
        OR (
            COALESCE({_class_of(e)} IN ({_ATTRIBUTED_SQL}), false)
            AND EXISTS (
                SELECT 1 FROM campaign.event_effect_attributions {attribution}
                WHERE {attribution}.event_effect_id = {e}.event_effect_id
                  AND {attribution}.event_id = {e}.event_id
                  AND {attribution}.campaign_id = :{CAMPAIGN_PARAM}
            )
        )
    )"""


def effect_visible_sql(effect_alias: str) -> str:
    """True when the `narrative.event_effects` row `effect_alias` is visible to the bound campaign.

    The per-effect rule: every effect row a reader returns or derives anything from must pass it."""
    return _effect_visible(_alias(effect_alias))


def _effects_of(event: str, role: str) -> tuple[str, str]:
    """(an alias for the event's effects derived from `event`, the subquery selecting them)."""
    alias = _inner(event, role)
    return (
        alias,
        f"SELECT 1 FROM narrative.event_effects {alias} WHERE {alias}.event_id = {event}.event_id",
    )


def event_visible_sql(event_alias: str) -> str:
    """True when the `narrative.events` row `event_alias` has no effects or at least one effect visible to the
    campaign.

    Permission to return the event only, never its effects: a visible event may have hidden effects, and each
    effect row must pass `effect_visible_sql` on its own."""
    ev = _alias(event_alias)
    _any, any_effect = _effects_of(ev, "any")
    visible, visible_effect = _effects_of(ev, "vis")
    return f"""(
        NOT EXISTS ({any_effect})
        OR EXISTS ({visible_effect} AND {_effect_visible(visible)})
    )"""


def event_fully_visible_sql(event_alias: str) -> str:
    """True when every effect of the event is visible to the campaign (vacuously true with no effects)."""
    ev = _alias(event_alias)
    hidden, hidden_effect = _effects_of(ev, "hidden")
    return f"""(
        NOT EXISTS ({hidden_effect} AND NOT {_effect_visible(hidden)})
    )"""


def event_world_visible_sql(event_alias: str) -> str:
    """World-level visibility, with no campaign: no effects, or one registered `shared_narrative` effect."""
    ev = _alias(event_alias)
    _any, any_effect = _effects_of(ev, "any")
    narrative, narrative_effect = _effects_of(ev, "narr")
    return f"""(
        NOT EXISTS ({any_effect})
        OR EXISTS (
            {narrative_effect} AND COALESCE({_class_of(narrative)} = '{SHARED_NARRATIVE}', false)
        )
    )"""


def event_shape_sql(event_alias: str) -> str:
    """The event's shape over the effects visible to the campaign: `campaign_scoped`, `narrative` or `mixed`.

    Meaningful only for an event that is visible to the campaign (`event_visible_sql`); an event with no visible
    effects reads `narrative`. It describes the visible effects only and permits returning none of them."""
    ev = _alias(event_alias)
    scoped, scoped_effect = _effects_of(ev, "scoped")
    narrative, narrative_effect = _effects_of(ev, "narr")
    has_scoped = (
        f"EXISTS ({scoped_effect} AND {_effect_visible(scoped)} "
        f"AND COALESCE({_class_of(scoped)} IN ({_ATTRIBUTED_SQL}), false))"
    )
    has_narrative = f"EXISTS ({narrative_effect} AND COALESCE({_class_of(narrative)} = '{SHARED_NARRATIVE}', false))"
    return f"""(
        CASE
            WHEN {has_scoped} AND {has_narrative} THEN '{SHAPE_MIXED}'
            WHEN {has_scoped} THEN '{SHAPE_CAMPAIGN_SCOPED}'
            ELSE '{SHAPE_NARRATIVE}'
        END
    )"""
