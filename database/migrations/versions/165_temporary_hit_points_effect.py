"""Add the temporary_hit_points_set event type and the temporary_hit_points effect component

Revision ID: 165_temporary_hit_points_effect
Revises: 164_retire_timeline_mech_state
Create Date: 2026-12-10 12:00:00.000000

Purpose:
    P15-C20-S01-T01 (docs/delivery/p15-c20-s01-hit-points-plan.md section 5; ADR 0021 sections 2.5a, 3.3 and 4.11).
    The canonical `set_temporary_hit_points` command records one causal event of this type and one effect whose
    component is `temporary_hit_points`, classed `campaign_mechanical`: it is campaign-local state, disclosed only to
    the campaign that recorded it. No table changes.

Forward migration:
    1. One `narrative.event_types` row (`ON CONFLICT (code) DO NOTHING`).
    2. One `campaign.effect_component_classes` row mapping `temporary_hit_points` to `campaign_mechanical`
       (`ON CONFLICT (target_component) DO NOTHING`). Adding a registry code is a migration INSERT (revision 159, A1).

Rollback:
    Refuses, by name, when an event of the type exists or an effect with the component exists. Otherwise deletes both
    rows. The registry is append-only for every role (revision 159's guard refuses DELETE), so the downgrade disables
    that one row trigger for its own transaction, deletes the one row, and enables it again; the migration owner is
    the only role that can. Nothing else changes.

Data implications:
    Two new lookup rows; nothing references them until the command runs. No seed file changes.

Locking considerations:
    Single-row inserts into, and deletes from, two small lookup tables; the downgrade briefly takes a
    SHARE ROW EXCLUSIVE lock on the registry to toggle its trigger.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "165_temporary_hit_points_effect"
down_revision = "164_retire_timeline_mech_state"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO narrative.event_types (code, display_name, sort_order)
        VALUES ('temporary_hit_points_set', 'Temporary Hit Points Set', 178)
        ON CONFLICT (code) DO NOTHING;
    """)
    op.execute("""
        INSERT INTO campaign.effect_component_classes (target_component, effect_class_id)
        SELECT 'temporary_hit_points', c.effect_class_id
        FROM campaign.effect_classes c
        WHERE c.code = 'campaign_mechanical'
        ON CONFLICT (target_component) DO NOTHING;
    """)


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM narrative.events e
                JOIN narrative.event_types t ON t.event_type_id = e.event_type_id
                WHERE t.code = 'temporary_hit_points_set'
            ) THEN
                RAISE EXCEPTION
                    'Cannot downgrade 165: events of type temporary_hit_points_set exist'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
            IF EXISTS (
                SELECT 1 FROM narrative.event_effects
                WHERE target_component = 'temporary_hit_points'
            ) THEN
                RAISE EXCEPTION
                    'Cannot downgrade 165: effects of component temporary_hit_points exist'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
        END
        $$;
    """)
    op.execute("DELETE FROM narrative.event_types WHERE code = 'temporary_hit_points_set';")
    # The registry refuses DELETE for every role (revision 159, A1): lift that one row trigger for this transaction.
    op.execute(
        "ALTER TABLE campaign.effect_component_classes "
        "DISABLE TRIGGER tr_effect_component_classes_append_only;"
    )
    op.execute(
        "DELETE FROM campaign.effect_component_classes WHERE target_component = 'temporary_hit_points';"
    )
    op.execute(
        "ALTER TABLE campaign.effect_component_classes "
        "ENABLE TRIGGER tr_effect_component_classes_append_only;"
    )
