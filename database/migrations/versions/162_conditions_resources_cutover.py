"""Refuse writes to the legacy timeline-keyed condition and resource tables.

Revision ID: 162_conditions_resources_cutover
Revises: 161_character_core_cutover
Create Date: 2026-12-08 09:00:00.000000

Purpose:
    P15-C18-S02-T01 (plan sections 2.1, 5 and 6.3; ADR 0021 sections 3.2, 3.5 and 4.9). G2 reads and writes
    campaign.campaign_character_conditions and campaign.campaign_character_resources after S01. This revision stops any
    new legacy INSERT or UPDATE on campaign.character_conditions and campaign.character_resources while allowing the
    one validated, non-deferrable ON DELETE SET NULL foreign-key action on each table (last_event_id) to clear a
    reference after its event is gone. DELETE stays available for the existing CASCADE and approved cleanup behavior.

Forward migration:
    1. Adds one shared function, campaign.refuse_legacy_condition_resource_write(), and a BEFORE INSERT OR UPDATE row
       trigger on each legacy table. Every INSERT is refused. An UPDATE is refused unless every column other than
       last_event_id and updated_at is unchanged AND last_event_id goes from non-NULL to NULL AND the event it named no
       longer exists. The rule tests the state outcome, not the caller identity, a session setting or trigger nesting,
       so a user trigger that fires before the foreign key's own cleanup cannot ride another change along with it.
    2. Rewrites the two legacy table comments and replaces the "staged" text on the two live G2 tables and their V1
       functions. No rows, columns, constraints, indexes or grants change.

Rollback:
    Drops both triggers and the function and restores the six previous comments exactly. No row changes.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "162_conditions_resources_cutover"
down_revision = "161_character_core_cutover"
branch_labels = None
depends_on = None

_FUNCTION = "campaign.refuse_legacy_condition_resource_write()"
_TRIGGERS = (
    ("campaign.character_conditions", "tr_character_conditions_legacy_write_block"),
    ("campaign.character_resources", "tr_character_resources_legacy_write_block"),
)

_STAGED = "Staged (P15-C15); not read or written by the application until the G1/G2/G3 cutover."
_LIVE = "Live G2 storage since the cutover (P15-C18)."

_LEGACY_COMMENTS = {
    "campaign.character_conditions": (
        "A condition currently active on a character in a timeline. source_description provides a free-text "
        "explanation; source_event_id identifies a causal event.",
        "Legacy timeline-keyed character conditions (read-only since the G2 cutover, P15-C18). Unread by the "
        "application; new writes refused.",
    ),
    "campaign.character_resources": (
        "Current and maximum amount of a depletable/rechargeable resource (spell slots, ki points, rage uses, ...) "
        "a character has in a timeline.",
        "Legacy timeline-keyed character resources (read-only since the G2 cutover, P15-C18). Unread by the "
        "application; new writes refused.",
    ),
}

_LIVE_TABLE_COMMENTS = {
    "campaign.campaign_character_conditions": (
        "A condition currently active on a character in one campaign (ADR 0021 OD-1). The row set for (campaign, "
        "character) is authoritative; no rows means no conditions. " + _STAGED,
        "A condition currently active on a character in one campaign (ADR 0021 OD-1). The row set for (campaign, "
        "character) is authoritative; no rows means no conditions. " + _LIVE,
    ),
    "campaign.campaign_character_resources": (
        "Current and maximum amount of a tracked resource for a character in one campaign (ADR 0021 OD-1). No row "
        "means not tracked. " + _STAGED,
        "Current and maximum amount of a tracked resource for a character in one campaign (ADR 0021 OD-1). No row "
        "means not tracked. " + _LIVE,
    ),
}


def _v1_comment(kind: str, tail: str) -> str:
    return (
        f"V1 (P15-C15): a campaign character {kind} must come from the campaign's pinned ruleset version "
        "(ADR 0021 section 3.2), not merely a version the world allows. The pin is not changed by any command; "
        f"rules.enforce_world_ruleset_still_in_use() covers a later administrative change. {tail}"
    )


_V1_FUNCTIONS = {
    "campaign.enforce_campaign_condition_pinned_version()": (
        _v1_comment("condition", _STAGED),
        _v1_comment("condition", _LIVE),
    ),
    "campaign.enforce_campaign_resource_pinned_version()": (
        _v1_comment("resource", _STAGED),
        _v1_comment("resource", _LIVE),
    ),
}


def _quote(value: str) -> str:
    return value.replace("'", "''")


def _set_comments(index: int) -> None:
    """index 0 restores the revision-161 text, index 1 installs this revision's."""
    for table, comments in {**_LEGACY_COMMENTS, **_LIVE_TABLE_COMMENTS}.items():
        op.execute(f"COMMENT ON TABLE {table} IS '{_quote(comments[index])}';")
    for function, comments in _V1_FUNCTIONS.items():
        op.execute(f"COMMENT ON FUNCTION {function} IS '{_quote(comments[index])}';")


def upgrade() -> None:
    """Install the legacy-write refusal and mark the G2 storage live."""
    op.execute(f"""
        CREATE FUNCTION {_FUNCTION}
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                RAISE EXCEPTION 'Writes to legacy timeline-keyed table %.% are disabled by P15-C18',
                    TG_TABLE_SCHEMA, TG_TABLE_NAME
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;

            -- Every column but the two named is protected. JSONB subtraction makes a column added later protected by
            -- default, so this allowlist cannot silently widen with the table schema. (The conditions table has no
            -- updated_at; subtracting a key that is absent is harmless.)
            IF (to_jsonb(NEW) - ARRAY['last_event_id', 'updated_at'])
               IS DISTINCT FROM
               (to_jsonb(OLD) - ARRAY['last_event_id', 'updated_at'])
               -- The one permitted change: the foreign key's own ON DELETE SET NULL, which runs after the event row
               -- is gone. A direct NULL while the event exists, a re-point and a no-op are all refused.
               OR OLD.last_event_id IS NOT DISTINCT FROM NEW.last_event_id
               OR OLD.last_event_id IS NULL
               OR NEW.last_event_id IS NOT NULL
               OR EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.last_event_id)
            THEN
                RAISE EXCEPTION 'Writes to legacy timeline-keyed table %.% are disabled by P15-C18',
                    TG_TABLE_SCHEMA, TG_TABLE_NAME
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;

            RETURN NEW;
        END
        $fn$;
    """)
    for table, trigger in _TRIGGERS:
        op.execute(f"""
            CREATE TRIGGER {trigger}
            BEFORE INSERT OR UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION {_FUNCTION}
        """)
    op.execute(f"""
        COMMENT ON FUNCTION {_FUNCTION} IS
        'Refuses every INSERT and every UPDATE of a legacy G2 row except the foreign key''s own clearing of a '
        'last_event_id whose event no longer exists (P15-C18-S02-T01). Tests the resulting state, not the caller.';
    """)
    _set_comments(1)


def downgrade() -> None:
    """Remove this revision's guard and restore the previous comments exactly."""
    for table, trigger in _TRIGGERS:
        op.execute(f"DROP TRIGGER {trigger} ON {table};")
    op.execute(f"DROP FUNCTION {_FUNCTION};")
    _set_comments(0)
