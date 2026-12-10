"""Add the campaign's self-manageable condition designations

Revision ID: 166_self_manageable_conditions
Revises: 165_temporary_hit_points_effect
Create Date: 2026-12-10 18:00:00.000000

Purpose:
    P15-C20-S02-T02 (docs/delivery/p15-c20-controller-mechanics-plan.md section 4.1.3, C20-R11 and C20-R12; ADR 0021
    section 2.5a, OD-10). A campaign's GM (campaign `canon.edit`) designates which conditions a player who controls a
    character may apply to and remove from that character. With no designation no condition is self-manageable. A
    designation is a campaign rule, not world state: it records no event, only an audit row per change, and it is
    history: ending it sets `ended_at` and `ended_by_user_id`, a new designation after an end is a new row, and no row
    is ever deleted or otherwise edited.

Forward migration:
    1. Creates `campaign.campaign_self_manageable_conditions` with a partial unique index admitting one current
       (`ended_at IS NULL`) designation per `(campaign_id, condition_id)`, foreign-key indexes, and checks that
       `ended_at` and `ended_by_user_id` are both null or both set and that `ended_at >= designated_at`.
    2. V1: reuses revision 157's `campaign.enforce_campaign_condition_pinned_version()` (it reads only NEW.campaign_id
       and NEW.condition_id), so a condition of another ruleset version than the campaign's pin is refused.
    3. History: `campaign.enforce_self_manageable_condition_history()` refuses an update that changes any column but
       `ended_at` and `ended_by_user_id`, refuses setting them on a row that is already ended or setting one without
       the other, and a `DELETE` or `TRUNCATE` of the table.
    4. Grants: runtime roles keep SELECT, INSERT and UPDATE; DELETE and TRUNCATE are revoked. The reporting role reads
       nothing (deny-by-default since revision 115).

Rollback:
    Refuses, by name, while any row exists. Otherwise drops the table and the history function. Revision 157's V1
    function is left in place (it belongs to that revision).

Data implications:
    A new empty table. No existing row is read, converted or changed.

Locking considerations:
    A new table: no lock on existing rows beyond the brief SHARE ROW EXCLUSIVE its foreign keys take on the referenced
    tables.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "166_self_manageable_conditions"
down_revision = "165_temporary_hit_points_effect"
branch_labels = None
depends_on = None

_TABLE = "campaign.campaign_self_manageable_conditions"
_FUNCTION = "campaign.enforce_self_manageable_condition_history()"
_APP_ROLES = ("app_read_write", "integration_worker")

_TABLE_COMMENT = (
    "A condition the campaign's GM designated self-manageable (ADR 0021 section 2.5a, OD-10): a player who "
    "controls a character may apply it to and remove it from that character in this campaign. Absent a current "
    "row, no condition is self-manageable. A campaign rule, not world state: no event, an audit row per change. "
    "History: ending a designation sets ended_at and ended_by_user_id; a new designation after an end is a new row; "
    "no row is deleted or otherwise edited."
)
_ENDED_AT_COMMENT = (
    "NULL while the designation is current. Set once, with ended_by_user_id, when the GM stops it; never changed "
    "afterwards. At most one current row per (campaign, condition)."
)
_CONDITION_COMMENT = "The rules condition. It must belong to the campaign's pinned ruleset version (enforced by trigger)."


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE {_TABLE} (
            campaign_self_manageable_condition_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            campaign_id           UUID NOT NULL
                                  REFERENCES campaign.campaigns(campaign_id) ON DELETE RESTRICT,
            condition_id          UUID NOT NULL
                                  REFERENCES rules.conditions(condition_id) ON DELETE RESTRICT,
            designated_by_user_id UUID NOT NULL
                                  REFERENCES security.users(user_id) ON DELETE RESTRICT,
            designated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
            ended_by_user_id      UUID
                                  REFERENCES security.users(user_id) ON DELETE RESTRICT,
            ended_at              TIMESTAMPTZ,
            CONSTRAINT ck_campaign_self_manageable_conditions_ended_together CHECK (
                (ended_at IS NULL) = (ended_by_user_id IS NULL)
            ),
            CONSTRAINT ck_campaign_self_manageable_conditions_ended_after_designated CHECK (
                ended_at IS NULL OR ended_at >= designated_at
            )
        );
    """)
    for target, comment in (
        (f"TABLE {_TABLE}", _TABLE_COMMENT),
        (f"COLUMN {_TABLE}.condition_id", _CONDITION_COMMENT),
        (f"COLUMN {_TABLE}.ended_at", _ENDED_AT_COMMENT),
    ):
        op.execute(f"COMMENT ON {target} IS '{comment.replace(chr(39), chr(39) * 2)}';")
    op.execute(f"""
        CREATE UNIQUE INDEX ux_campaign_self_manageable_conditions_current
        ON {_TABLE} (campaign_id, condition_id)
        WHERE ended_at IS NULL;
    """)
    op.execute(
        f"CREATE INDEX ix_campaign_self_manageable_conditions_condition_id ON {_TABLE} (condition_id);"
    )
    op.execute(
        f"CREATE INDEX ix_campaign_self_manageable_conditions_designated_by_user_id "
        f"ON {_TABLE} (designated_by_user_id);"
    )
    op.execute(f"""
        CREATE INDEX ix_campaign_self_manageable_conditions_ended_by_user_id
        ON {_TABLE} (ended_by_user_id) WHERE ended_by_user_id IS NOT NULL;
    """)

    op.execute(f"""
        CREATE FUNCTION {_FUNCTION}
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF TG_OP IN ('DELETE', 'TRUNCATE') THEN
                RAISE EXCEPTION
                    'campaign.campaign_self_manageable_conditions is history: a designation is ended, never deleted'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
            IF NEW.campaign_self_manageable_condition_id IS DISTINCT FROM OLD.campaign_self_manageable_condition_id
               OR NEW.campaign_id IS DISTINCT FROM OLD.campaign_id
               OR NEW.condition_id IS DISTINCT FROM OLD.condition_id
               OR NEW.designated_by_user_id IS DISTINCT FROM OLD.designated_by_user_id
               OR NEW.designated_at IS DISTINCT FROM OLD.designated_at THEN
                RAISE EXCEPTION
                    'campaign.campaign_self_manageable_conditions: only ended_at and ended_by_user_id may change'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
            IF OLD.ended_at IS NOT NULL
               AND (NEW.ended_at IS DISTINCT FROM OLD.ended_at
                    OR NEW.ended_by_user_id IS DISTINCT FROM OLD.ended_by_user_id) THEN
                RAISE EXCEPTION
                    'campaign.campaign_self_manageable_conditions: an ended designation is never changed'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
            RETURN NEW;
        END
        $fn$;
    """)
    op.execute(f"""
        COMMENT ON FUNCTION {_FUNCTION} IS
        'History guard for campaign.campaign_self_manageable_conditions (P15-C20-S02-T02): an update may only set '
        'ended_at and ended_by_user_id once; delete and truncate are refused.';
    """)
    op.execute(f"""
        CREATE TRIGGER tr_campaign_self_manageable_conditions_history
        BEFORE UPDATE OR DELETE ON {_TABLE}
        FOR EACH ROW EXECUTE FUNCTION {_FUNCTION};
    """)
    op.execute(f"""
        CREATE TRIGGER tr_campaign_self_manageable_conditions_no_truncate
        BEFORE TRUNCATE ON {_TABLE}
        FOR EACH STATEMENT EXECUTE FUNCTION {_FUNCTION};
    """)
    op.execute(f"""
        CREATE TRIGGER tr_campaign_self_manageable_conditions_enforce_pinned_version
        BEFORE INSERT ON {_TABLE}
        FOR EACH ROW EXECUTE FUNCTION campaign.enforce_campaign_condition_pinned_version();
    """)

    for role in _APP_ROLES:
        op.execute(f"REVOKE DELETE, TRUNCATE ON {_TABLE} FROM {role};")
    op.execute(f"REVOKE ALL ON {_TABLE} FROM app_read_only;")


def downgrade() -> None:
    op.execute(f"""
        DO $guard$
        BEGIN
            IF EXISTS (SELECT 1 FROM {_TABLE}) THEN
                RAISE EXCEPTION 'Refusing to drop {_TABLE}: it holds rows'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
        END
        $guard$;
    """)
    op.execute(f"DROP TABLE {_TABLE};")
    op.execute(f"DROP FUNCTION {_FUNCTION};")
