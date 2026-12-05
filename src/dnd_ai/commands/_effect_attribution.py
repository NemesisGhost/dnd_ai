"""Origin attribution of event effects at write (P15-C16-S02-T01; ADR 0021 §3.3 item 1, amendment A-1).

Plan: docs/delivery/p15-c16-origin-aware-event-visibility-plan.md §3.5, as amended by Amendment K (§4.4). Every
command that creates an event with effects calls `record_effect_attributions` once for that event, after its effects
and in the same transaction, with the **route campaign whose authorization it has just checked**: never the event's
`campaign_id` read back. The helper inserts one `authorized_at_write` attribution for each effect of the event whose
registered class is an attributed class (`campaign_mechanical`, `shared_knowledge`) and that has none yet, in one
`INSERT ... SELECT`. Narrative effects take none.

What the database enforces around it:
- revision 159's attribution trigger (A2/A3): the effect is of an attributed class, its event's `campaign_id` equals
  the attribution's, the basis is `authorized_at_write`, and the effect was created by this very transaction, so no
  historical effect can ever be attributed (A-1);
- revision 160's deferred constraint trigger (A5): a new effect of an attributed class commits only with an event
  campaign and its attribution to that campaign. A command that forgets this call, or has no route campaign (an
  unscoped administrative or test call), fails at commit and nothing from its transaction remains.

The helper takes no lock and reads only rows this transaction wrote plus the migration-owned registry, so it changes
no command's lock order. Idempotent replays return the stored receipt without re-running the command, so they write
no effect and no attribution.
"""

import uuid

from sqlalchemy import Connection, text

from dnd_ai.domain.effect_classes import ATTRIBUTED_CLASSES, AUTHORIZED_AT_WRITE

_ATTRIBUTED_SQL = ", ".join(f"'{code}'" for code in ATTRIBUTED_CLASSES)

_RECORD = text(f"""
    INSERT INTO campaign.event_effect_attributions
        (event_effect_id, event_id, campaign_id, effect_attribution_basis_id, authorized_by_user_id)
    SELECT ee.event_effect_id, ee.event_id, :campaign, basis.effect_attribution_basis_id, :user
    FROM narrative.event_effects ee
    JOIN campaign.effect_component_classes registry ON registry.target_component = ee.target_component
    JOIN campaign.effect_classes effect_class ON effect_class.effect_class_id = registry.effect_class_id
    CROSS JOIN campaign.effect_attribution_bases basis
    WHERE ee.event_id = :event
      AND effect_class.code IN ({_ATTRIBUTED_SQL})
      AND basis.code = '{AUTHORIZED_AT_WRITE}'
      AND NOT EXISTS (
          SELECT 1 FROM campaign.event_effect_attributions existing
          WHERE existing.event_effect_id = ee.event_effect_id
      )
""")


def record_effect_attributions(
    connection: Connection,
    *,
    event_id: uuid.UUID,
    campaign_id: uuid.UUID | None,
    actor_user_id: uuid.UUID | None,
) -> int:
    """Attribute every not-yet-attributed mechanical and knowledge effect of `event_id` to `campaign_id`, the route
    campaign the caller authorized, recording `actor_user_id` as the authorizing user. Returns the number written.

    `campaign_id=None` (an unscoped administrative or test call with no route campaign) writes nothing: such an
    event's protected effects are then refused at commit by the authoring rule, never attributed from the event."""
    if campaign_id is None:
        return 0
    result = connection.execute(
        _RECORD, {"event": event_id, "campaign": campaign_id, "user": actor_user_id}
    )
    return result.rowcount
