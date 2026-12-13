"""Which narrative events belong to the history read from a timeline (P15-C22-S02-T26, F-C22-037).

A branch inherits its ancestors' events through its branch point (docs/ENTITY_LIFECYCLE.md §9 items 4, 5 and 7;
§9.1: by world-time position, exactly as `campaign.effective_events` computes it). The event readers therefore admit:

1. the route timeline's own events, under each reader's existing status rules (drafts, voided);
2. an ancestor's event that `campaign.effective_events(route timeline)` returns (recorded, at or before the cutoff of
   the timeline below it, nested branches included); and
3. an ancestor's ``corrected`` original whose correcting event clause 2 admits. `effective_events` returns recorded
   events only, while the own-timeline readers keep showing a corrected original; a correction places its correcting
   event at the original's world time on the original's timeline (§8.2), so the original is inherited exactly when
   its correction is.

A parent draft or voided event is never inherited, and an event after the branch point never is. Inclusion is read
from current status and world time, not recording time, so a parent correction made after branching changes what the
branch inherits. Authorization stays with the route campaign: these fragments say only which events are history from
here; every reader still applies its own origin-aware disclosure, deny, discovery and draft rules first.

An inherited event is read-only from the branch: correction, voiding, grant targets and clock causes keep their
own-timeline rules (`commands/event_corrections.py`, `commands/access_grants.py`, `queries/campaign_clock.py`).
"""


def timeline_history_sql(ev: str, es: str, timeline_param: str) -> str:
    """A SQL boolean: the event joined as `{ev}` (status row `{es}`) is history read from the timeline bound to
    `:{timeline_param}`. The ancestry subqueries are uncorrelated, so each is evaluated once per statement."""
    t = f":{timeline_param}"
    return f"""(
        {ev}.timeline_id = {t}
        OR {ev}.event_id IN (
            SELECT inherited.event_id
            FROM campaign.effective_events({t}) inherited
            WHERE inherited.timeline_id <> {t}
        )
        OR (
            {es}.code = 'corrected'
            AND {ev}.event_id IN (
                SELECT ec.corrected_event_id
                FROM narrative.event_corrections ec
                JOIN campaign.effective_events({t}) correcting
                  ON correcting.event_id = ec.correcting_event_id
                WHERE correcting.timeline_id <> {t}
            )
        )
    )"""


def inherited_sql(ev: str, timeline_param: str) -> str:
    """A SQL boolean, meaningful only for an event `timeline_history_sql` admits: TRUE when it was recorded on an
    ancestor timeline (inherited, so read-only here)."""
    return f"({ev}.timeline_id <> :{timeline_param})"
