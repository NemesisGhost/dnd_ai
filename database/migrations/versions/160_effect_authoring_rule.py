"""Enforce the effect authoring rule: protected effects commit only with their origin attribution

Revision ID: 160_effect_authoring_rule
Revises: 159_effect_classification
Create Date: 2026-12-04 21:00:00.000000

Purpose:
    P15-C16-S02-T01 (docs/delivery/p15-c16-origin-aware-event-visibility-plan.md sections 3.2 A5, 3.5 and 5.2, as
    amended by Amendment K; ADR 0021 section 3.3, amendment A-1). The plan names this revision
    `160_mechanical_effect_attribution`; that is 33 characters and core.alembic_version.version_num holds 32, so the
    revision is named for the rule it adds.

    It lands with the writers (commands/_effect_attribution.py): every command that creates an event records an
    authorized_at_write attribution for each of its mechanical and knowledge effects, to the route campaign it
    authorized, in the same transaction. From this revision on, the database refuses to commit any new such effect
    without one.

Forward migration:
    1. `narrative.enforce_effect_origin_attribution()`, run at commit for every effect inserted in the transaction:
       when the effect (as it stands at commit) has an attributed class (campaign_mechanical or shared_knowledge, the
       classes revision 159's attribution trigger accepts), its event must name a campaign and the effect must have
       an attribution to that campaign. Otherwise the commit fails with integrity_constraint_violation and nothing
       from the transaction remains. Narrative effects pass; unregistered codes never get here (the registry
       foreign key refuses them at once). An effect deleted later in its own transaction is not checked.
    2. `tr_event_effects_require_origin_attribution`: an AFTER INSERT constraint trigger on narrative.event_effects,
       DEFERRABLE INITIALLY DEFERRED, so a command can insert its effects first and their attributions after, in
       any order, within one transaction.

Rollback:
    Drops the trigger and the function. No data is touched.

Data implications:
    None. Existing effects are never checked, attributed or changed (A-1): the trigger fires for new inserts only.
    Historical mechanical and knowledge effects keep no attribution and stay withheld from every audience.

Locking considerations:
    CREATE TRIGGER takes SHARE ROW EXCLUSIVE on narrative.event_effects briefly; nothing is scanned.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "160_effect_authoring_rule"
down_revision = "159_effect_classification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Apply the migration."""
    op.execute("""
        CREATE FUNCTION narrative.enforce_effect_origin_attribution()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        DECLARE
            v_component      TEXT;
            v_event_id       UUID;
            v_class          TEXT;
            v_event_campaign UUID;
        BEGIN
            -- The row as it stands at commit, not as it was inserted.
            SELECT ee.target_component, ee.event_id INTO v_component, v_event_id
            FROM narrative.event_effects ee
            WHERE ee.event_effect_id = NEW.event_effect_id;
            IF NOT FOUND THEN
                RETURN NULL;  -- deleted later in its own transaction
            END IF;

            SELECT c.code INTO v_class
            FROM campaign.effect_component_classes r
            JOIN campaign.effect_classes c ON c.effect_class_id = r.effect_class_id
            WHERE r.target_component = v_component;

            IF v_class IS NULL OR v_class NOT IN ('campaign_mechanical', 'shared_knowledge') THEN
                RETURN NULL;  -- shared_narrative is released by classification
            END IF;

            SELECT ev.campaign_id INTO v_event_campaign
            FROM narrative.events ev
            WHERE ev.event_id = v_event_id;

            IF v_event_campaign IS NULL THEN
                RAISE EXCEPTION
                    'event effect % (component %, class %) belongs to a campaign-less event: a % effect is written '
                    'only by a command acting for a campaign (ADR 0021 section 3.3)',
                    NEW.event_effect_id, v_component, v_class, v_class
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM campaign.event_effect_attributions a
                WHERE a.event_effect_id = NEW.event_effect_id
                  AND a.event_id = v_event_id
                  AND a.campaign_id = v_event_campaign
            ) THEN
                RAISE EXCEPTION
                    'event effect % (component %, class %) has no origin attribution to campaign %: the writing '
                    'command records it in the same transaction (ADR 0021 section 3.3 item 1)',
                    NEW.event_effect_id, v_component, v_class, v_event_campaign
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            RETURN NULL;
        END
        $fn$;
    """)
    op.execute("""
        COMMENT ON FUNCTION narrative.enforce_effect_origin_attribution() IS
        'A5 (P15-C16): at commit, a new campaign_mechanical or shared_knowledge event effect must belong to an event '
        'with a campaign and carry an origin attribution to that campaign (campaign.event_effect_attributions), '
        'recorded by the writing command in the same transaction. Narrative effects pass. Existing effects are '
        'never checked (ADR 0021 A-1).';
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER tr_event_effects_require_origin_attribution
        AFTER INSERT ON narrative.event_effects
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION narrative.enforce_effect_origin_attribution();
    """)
    op.execute("""
        COMMENT ON TRIGGER tr_event_effects_require_origin_attribution ON narrative.event_effects IS
        'A5 (P15-C16): deferred to commit, so a command inserts its effects and then their attributions in one '
        'transaction. See narrative.enforce_effect_origin_attribution().';
    """)


def downgrade() -> None:
    """Revert the migration."""
    op.execute(
        "DROP TRIGGER tr_event_effects_require_origin_attribution ON narrative.event_effects;"
    )
    op.execute("DROP FUNCTION narrative.enforce_effect_origin_attribution();")
