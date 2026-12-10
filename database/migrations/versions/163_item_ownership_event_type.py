"""Add the narrative event type item_ownership_changed

Revision ID: 163_item_ownership_event_type
Revises: 162_conditions_resources_cutover
Create Date: 2026-12-08 12:00:00.000000

Purpose:
    P15-C19-S01-T01 (plan section 5.1; ADR 0021 section 3.1.1, R19-12). Shared fictional
    ownership is decoupled from mechanical item operations: `change_item_ownership` changes
    `campaign.item_ownership` alone and records one causal event of this type. No table changes.

Forward migration:
    One `narrative.event_types` row (`ON CONFLICT (code) DO NOTHING`).

Rollback:
    Refuses, by name, when an event of this type exists; otherwise deletes the row. Nothing else
    changes.

Data implications:
    One new lookup row; nothing references it until the command runs. No seed file changes.

Locking considerations:
    A single-row insert into, or delete from, a small lookup table.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "163_item_ownership_event_type"
down_revision = "162_conditions_resources_cutover"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO narrative.event_types (code, display_name, sort_order)
        VALUES ('item_ownership_changed', 'Item Ownership Changed', 177)
        ON CONFLICT (code) DO NOTHING;
    """)


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM narrative.events e
                JOIN narrative.event_types t ON t.event_type_id = e.event_type_id
                WHERE t.code = 'item_ownership_changed'
            ) THEN
                RAISE EXCEPTION
                    'Cannot downgrade 163: events of type item_ownership_changed exist'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
        END
        $$;
    """)
    op.execute("DELETE FROM narrative.event_types WHERE code = 'item_ownership_changed';")
