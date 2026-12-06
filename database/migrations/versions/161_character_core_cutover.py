"""Refuse writes to the legacy timeline-keyed character-core table.

Revision ID: 161_character_core_cutover
Revises: 160_effect_authoring_rule
Create Date: 2026-12-05 21:00:00.000000

Purpose:
    P15-C17-S02-T01 (plan sections 3.7, 3.10 and 5; ADR 0021 sections 3.3, 3.7 and 3.8). G1 reads and writes
    campaign.campaign_character_state after S01. This revision prevents any new legacy INSERT or UPDATE while allowing
    only the three validated, non-deferrable ON DELETE SET NULL foreign-key actions to clear references after their
    target row is absent. DELETE remains available for the existing CASCADE and approved cleanup behavior.

Forward migration:
    1. Adds a BEFORE INSERT OR UPDATE trigger to campaign.character_state. Inserts are refused. Updates are refused
       unless the only changed state is a non-NULL-to-NULL transition of last_event_id, character_build_id or
       transformed_into_id whose referenced row no longer exists; updated_at may also change. This tests the state
       outcome, not the caller identity or trigger nesting.
    2. Updates the legacy and live G1 table comments. No rows, constraints, columns, or grants change.

Rollback:
    Drops the trigger and function and restores all three prior table comments exactly. No row changes.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "161_character_core_cutover"
down_revision = "160_effect_authoring_rule"
branch_labels = None
depends_on = None

_FUNCTION = "campaign.refuse_legacy_character_state_write()"
_TRIGGER = "tr_character_state_legacy_write_block"

_LEGACY_COMMENT_BEFORE = (
    "Current combat/vitals state for a character on a timeline: HP, exhaustion, death saves, initiative when in an "
    "encounter, and current transformed form. One row per (timeline, character) — see the module docstring on why "
    "there is no event-linked history yet."
)
_LEGACY_COMMENT_AFTER = (
    "Legacy timeline-keyed character state (read-only since the G1 cutover, P15-C17). Unread by the application; "
    "new writes refused."
)
_STATE_COMMENT_BEFORE = (
    "Current combat/vitals state for a character in one campaign (ADR 0021 OD-1): HP, exhaustion, death saves, "
    "initiative, the transformed form and the active build. One row per (campaign, character); no row means "
    "uninitialized in that campaign. Staged (P15-C15); not read or written by the application until the G1/G2/G3 "
    "cutover."
)
_STATE_COMMENT_AFTER = (
    "Current combat/vitals state for a character in one campaign (ADR 0021 OD-1): HP, exhaustion, death saves, "
    "initiative, the transformed form and the active build. One row per (campaign, character); no row means "
    "uninitialized in that campaign."
)


def upgrade() -> None:
    """Install the legacy-write refusal and mark the G1 storage live."""
    op.execute(f"""
        CREATE FUNCTION {_FUNCTION}
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        DECLARE
            v_referential_change boolean := false;
        BEGIN
            IF TG_OP = 'INSERT' THEN
                RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '
                    'P15-C17'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;

            -- Keep every protected column unchanged. JSONB subtraction makes newly added legacy columns protected
            -- by default, so this allowlist cannot silently widen with the table schema.
            IF (to_jsonb(NEW) - ARRAY['last_event_id', 'character_build_id', 'transformed_into_id', 'updated_at'])
               IS DISTINCT FROM
               (to_jsonb(OLD) - ARRAY['last_event_id', 'character_build_id', 'transformed_into_id', 'updated_at'])
            THEN
                RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '
                    'P15-C17'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;

            IF OLD.last_event_id IS DISTINCT FROM NEW.last_event_id THEN
                IF OLD.last_event_id IS NULL OR NEW.last_event_id IS NOT NULL OR
                   EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.last_event_id)
                THEN
                    RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '
                        'P15-C17'
                        USING ERRCODE = 'object_not_in_prerequisite_state';
                END IF;
                v_referential_change := true;
            END IF;

            IF OLD.character_build_id IS DISTINCT FROM NEW.character_build_id THEN
                IF OLD.character_build_id IS NULL OR NEW.character_build_id IS NOT NULL OR
                   EXISTS (SELECT 1 FROM character.character_builds
                           WHERE character_build_id = OLD.character_build_id)
                THEN
                    RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '
                        'P15-C17'
                        USING ERRCODE = 'object_not_in_prerequisite_state';
                END IF;
                v_referential_change := true;
            END IF;

            IF OLD.transformed_into_id IS DISTINCT FROM NEW.transformed_into_id THEN
                IF OLD.transformed_into_id IS NULL OR NEW.transformed_into_id IS NOT NULL OR
                   EXISTS (SELECT 1 FROM character.characters
                           WHERE character_id = OLD.transformed_into_id)
                THEN
                    RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '
                        'P15-C17'
                        USING ERRCODE = 'object_not_in_prerequisite_state';
                END IF;
                v_referential_change := true;
            END IF;

            IF NOT v_referential_change THEN
                RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '
                    'P15-C17'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;

            RETURN NEW;
        END
        $fn$;
    """)
    op.execute(f"""
        CREATE TRIGGER {_TRIGGER}
        BEFORE INSERT OR UPDATE ON campaign.character_state
        FOR EACH ROW EXECUTE FUNCTION {_FUNCTION}
    """)
    op.execute(f"COMMENT ON TABLE campaign.character_state IS '{_LEGACY_COMMENT_AFTER}';")
    op.execute(f"COMMENT ON TABLE campaign.campaign_character_state IS '{_STATE_COMMENT_AFTER}';")


def downgrade() -> None:
    """Remove this revision's guard and restore the previous comments exactly."""
    op.execute(f"DROP TRIGGER {_TRIGGER} ON campaign.character_state;")
    op.execute(f"DROP FUNCTION {_FUNCTION};")
    op.execute(f"COMMENT ON TABLE campaign.character_state IS '{_LEGACY_COMMENT_BEFORE}';")
    op.execute(f"COMMENT ON TABLE campaign.campaign_character_state IS '{_STATE_COMMENT_BEFORE}';")
