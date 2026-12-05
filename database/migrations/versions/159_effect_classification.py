"""Stage the closed effect-code registry and mechanical-effect origin attributions

Revision ID: 159_effect_classification
Revises: 158_campaign_item_state
Create Date: 2026-12-04 18:00:00.000000

Purpose:
    P15-C16-S01-T01 (docs/delivery/p15-c16-origin-aware-event-visibility-plan.md sections 3.1, 3.2 and 5.1; ADR 0021
    section 3.3, amendment A-1 and section 4.9). Every event effect is classified through one closed registry, and a
    campaign-mechanical effect is disclosed only to the campaign recorded as its origin. This revision stages the
    registry and the attribution table. Nothing writes an attribution or reads either table until P15-C16-S02; the
    only behavior it changes is that a NEW effect row must carry a registered code.

Forward migration:
    1. Platform lookups (DATABASE_CONVENTIONS section 11), seeded by idempotent INSERT:
       `campaign.effect_classes` (campaign_mechanical, shared_narrative, shared_knowledge) and
       `campaign.effect_attribution_bases` (authorized_at_write only; ADR 0021 A-1 withdraws migration_reviewed).
       `unclassified` is not a row: a code absent from the registry is unclassified by definition.
    2. `campaign.effect_component_classes`, the registry: one row per emitted `target_component` code (35, the ADR
       section 3.3 seed), each mapped to exactly one class. A1: rows are append-only for every role (UPDATE, DELETE
       and TRUNCATE refused); adding a code is a migration INSERT.
    3. `narrative.event_effects`:
       - an index on `target_component` (the new foreign key's supporting index, section 19.1);
       - `ux_event_effects_effect_event` UNIQUE (event_effect_id, event_id), the target of the attribution key;
       - `fk_event_effects_target_component` -> the registry's `target_component`, ON UPDATE/DELETE RESTRICT,
         added NOT VALID: every new or re-keyed row must carry a registered code, and existing rows are not
         validated (ADR 0021 section 3.3, "for new rows"). A retained unregistered code stays as it is and is
         withheld by readers. The key is never validated (DATABASE_CONVENTIONS section 14.6).
       - the creating-transaction stamp (A3), two nullable columns: `created_transaction_id` (xid8) and
         `created_system_identifier` (bigint). A new trigger stamps every INSERT with pg_current_xact_id(), the
         top-level transaction's 64-bit ID (the same inside a savepoint), and pg_control_system()'s
         system_identifier, overriding any supplied value, and refuses any UPDATE that changes either column
         (including NULL to a value). Rows written before revision 159 keep NULL: no backfill.
    4. `campaign.event_effect_attributions`: at most one origin attribution per effect.
       - (event_effect_id, event_id) references narrative.event_effects ON DELETE RESTRICT, so an attributed
         effect, and its event, cannot be physically deleted (A6);
       - campaign, basis and authorizing user references (RESTRICT, RESTRICT, SET NULL);
       - A2/A3 (new function): the effect is of an attributed class, campaign_mechanical or shared_knowledge
         (OD-C16-1 option (a), owner-approved 2026-12-04; plan section 4.4, Amendment K), its event names a
         campaign equal to the attribution's, the basis is authorized_at_write, and the effect was created by this transaction: its
         stamp equals (pg_current_xact_id(), this cluster's system_identifier). Timestamps are not identity: a
         separate rule only requires recorded_at to be the transaction timestamp. No application path can
         attribute a historical effect (A-1).
       - A4: append-only for every role (UPDATE, DELETE and TRUNCATE refused).
    5. Grants: the lookups and the registry are read-only to app_read_write (as campaign.mechanical_state_origins);
       app_read_write holds SELECT and INSERT on the attributions, never UPDATE, DELETE or TRUNCATE. The other
       application roles hold nothing.

A3's boundaries:
    - Identity is the top-level transaction. An effect and its attribution written in one transaction, in or
      across savepoints, match; a rolled-back savepoint takes its effect row with it.
    - An xid8 never wraps (a 32-bit XID plus epoch), and freezing rewrites a row's xmin, not this stored value.
    - The XID counter is per cluster. A dump restored into a new cluster (a new initdb) can reach a stored ID
      again, so the stamp also records the cluster's system_identifier, which differs; such a row can no longer
      be attributed, which A-1 wants. Rewinding a cluster's XID counter (pg_resetwal) is outside this guarantee.
    - Triggers disabled by a superuser (session_replication_role = replica) write no stamp, so the row stays
      unattributable.

Rollback:
    Refuses while any attribution exists (history). Otherwise drops the attribution table, the foreign key, the
    unique constraint, the index, the stamp trigger and columns on narrative.event_effects, the registry, the
    lookups and the new functions.

Data implications:
    Seeds 3 + 1 lookup rows and 35 registry rows. Adds two nullable columns without a default, so no existing row
    is rewritten, read, validated, converted, stamped, attributed or changed. Upgrades any database at 158,
    including one holding effects with unregistered codes.

Locking considerations:
    The index and unique constraint on narrative.event_effects are built under SHARE lock (writes to event effects
    wait for the build). ADD COLUMN without a default and ADD CONSTRAINT ... NOT VALID take ACCESS EXCLUSIVE and
    SHARE ROW EXCLUSIVE briefly and scan nothing.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "159_effect_classification"
down_revision = "158_campaign_item_state"
branch_labels = None
depends_on = None

_CLASSES = "campaign.effect_classes"
_BASES = "campaign.effect_attribution_bases"
_REGISTRY = "campaign.effect_component_classes"
_ATTRIBUTIONS = "campaign.event_effect_attributions"
_EFFECTS = "narrative.event_effects"

_STAGED = "Staged (P15-C16-S01); not read or written by the application until P15-C16-S02."

_CLASS_ROWS = (
    (
        "campaign_mechanical",
        "Campaign mechanical",
        "Per-campaign mechanical state (ADR 0021 OD-1). Disclosed only to the recorded origin campaign.",
    ),
    (
        "shared_narrative",
        "Shared narrative",
        "Timeline narrative state shared by every campaign on the timeline. Released by classification.",
    ),
    (
        "shared_knowledge",
        "Shared knowledge",
        "Knowledge-domain state; disclosed under the knowledge-domain audience rules.",
    ),
)
_BASIS_ROWS = (
    (
        "authorized_at_write",
        "Authorized at write",
        "Recorded by the command that wrote the effect, in the same transaction, for the route campaign whose "
        "authorization it had just checked.",
    ),
)

# The ADR 0021 section 3.3 seed, verified against the commands at the P15-C16 planning baseline.
_MECHANICAL = (
    "current_hit_points",
    "character_build_id",
    "condition_id",
    "current_amount",
    "item_state",
    "inventory_entries.location",
    "item_attuned",
    "item_attunement_ended",
)
_NARRATIVE = (
    "item_ownership",
    "current_location_id",
    "current_world_time_id",
    "party_membership",
    "quest_status_id",
    "objective_status_id",
    "organization_status_id",
    "relationship_status_id",
    "location_is_searched",
    "location_is_destroyed",
    "location_alarm_level",
    "location_condition_notes",
    "feature_is_destroyed",
    "feature_condition_notes",
    "connection_status_id",
    "hazard_status_id",
    "interactable_status_id",
)
_KNOWLEDGE = (
    "knowledge_learned",
    "knowledge_public",
    "belief_awareness_level",
    "belief_confidence",
    "belief_interpretation",
    "belief_willing_to_share",
    "awareness_level",
    "party_discovered",
    "discovered",
    "identification_level",
)
_SEED = (
    ("campaign_mechanical", _MECHANICAL),
    ("shared_narrative", _NARRATIVE),
    ("shared_knowledge", _KNOWLEDGE),
)

_LOOKUP_CODE_COMMENT = (
    "Stable machine-readable identifier. Application logic may reference "
    "codes, but foreign keys use IDs (conventions §11.1)."
)
_CLASSES_COMMENT = (
    "The classes of event effect (ADR 0021 section 3.3, P15-C16). A code absent from "
    "campaign.effect_component_classes is unclassified and withheld; unclassified is not a row."
)
_BASES_COMMENT = (
    "How an origin attribution was recorded (ADR 0021 section 3.3 item 1). Seeded with authorized_at_write only; "
    "migration_reviewed is withdrawn under amendment A-1."
)
_REGISTRY_COMMENT = (
    "The closed, fail-closed effect-code registry (ADR 0021 section 3.3, R19-14): each "
    "narrative.event_effects.target_component code mapped to exactly one class. New effect rows must carry a "
    "registered code (fk_event_effects_target_component, NOT VALID). Append-only; a code is added by migration. "
    + _STAGED
)
_REGISTRY_CODE_COMMENT = (
    "The narrative.event_effects.target_component code. The registry is keyed by this code, not an ID, because "
    "event_effects stores the code (DATABASE_CONVENTIONS section 14.6)."
)
_ATTRIBUTIONS_COMMENT = (
    "The recorded origin campaign of a campaign-mechanical event effect (ADR 0021 section 3.3 item 1): written by "
    "the command that wrote the effect, in the same transaction, for its route campaign. An effect without one is "
    "withheld from every application audience. Append-only. " + _STAGED
)
_ATTR_EVENT_COMMENT = (
    "The effect's own event, carried so the composite key (event_effect_id, event_id) proves the pair. "
    "Its campaign_id must equal this row's campaign_id."
)
_ATTR_CAMPAIGN_COMMENT = (
    "The origin campaign: the route campaign whose authorization the writing command checked."
)
_ATTR_USER_COMMENT = "The user whose request wrote the effect. NULL after that user is deleted."
_ATTR_RECORDED_COMMENT = (
    "The transaction timestamp of the write that recorded the effect and this attribution."
)

_NEW_FUNCTIONS = (
    "campaign.enforce_effect_history_append_only()",
    "campaign.enforce_event_effect_attribution()",
    "narrative.stamp_event_effect_transaction()",
)

_STAMP_XACT_COMMENT = (
    "The top-level transaction that created this effect: pg_current_xact_id(), stamped by "
    "tr_event_effects_stamp_transaction on INSERT whatever the writer supplies, and never changed. NULL for effects "
    "written before revision 159. With created_system_identifier it proves an origin attribution was recorded by the "
    "effect's own transaction (A3); it is not a timestamp and carries no other meaning."
)
_STAMP_SYSTEM_COMMENT = (
    "pg_control_system().system_identifier of the cluster that created this effect, stamped with "
    "created_transaction_id. Transaction IDs restart in a newly initialized cluster, so an ID restored from another "
    "cluster can recur; the cluster identity keeps such a row from matching a later transaction. NULL for effects "
    "written before revision 159."
)


def _quote(value: str) -> str:
    return value.replace("'", "''")


def _comment(kind: str, target: str, value: str) -> None:
    op.execute(f"COMMENT ON {kind} {target} IS '{_quote(value)}';")


def _lookup(
    table: str, name: str, pk: str, comment: str, rows: tuple[tuple[str, str, str], ...]
) -> None:
    op.execute(f"""
        CREATE TABLE {table} (
            {pk}         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code         TEXT NOT NULL,
            display_name TEXT NOT NULL,
            description  TEXT,
            sort_order   core.nonnegative_integer NOT NULL DEFAULT 0,
            is_active    BOOLEAN NOT NULL DEFAULT true,
            created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ux_{name}_code UNIQUE (code),
            CONSTRAINT ck_{name}_code_length CHECK (char_length(code) <= 100),
            CONSTRAINT ck_{name}_code_format CHECK (code ~ '^[a-z][a-z0-9_]*$')
        );
    """)
    _comment("TABLE", table, comment)
    _comment("COLUMN", f"{table}.code", _LOOKUP_CODE_COMMENT)
    op.execute(f"""
        CREATE TRIGGER tr_{name}_set_updated_at
        BEFORE UPDATE ON {table}
        FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();
    """)
    for index, (code, display_name, description) in enumerate(rows, start=1):
        op.execute(f"""
            INSERT INTO {table} (code, display_name, description, sort_order)
            VALUES ('{code}', '{_quote(display_name)}', '{_quote(description)}', {index * 10})
            ON CONFLICT (code) DO NOTHING;
        """)


def _read_only(table: str) -> None:
    op.execute(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {table} FROM app_read_write;")
    op.execute(f"REVOKE ALL ON {table} FROM integration_worker;")
    op.execute(f"REVOKE ALL ON {table} FROM app_read_only;")


def _append_only(table: str, name: str) -> None:
    op.execute(f"""
        CREATE TRIGGER tr_{name}_append_only
        BEFORE UPDATE OR DELETE ON {table}
        FOR EACH ROW EXECUTE FUNCTION campaign.enforce_effect_history_append_only();
    """)
    op.execute(f"""
        CREATE TRIGGER tr_{name}_no_truncate
        BEFORE TRUNCATE ON {table}
        FOR EACH STATEMENT EXECUTE FUNCTION campaign.enforce_effect_history_append_only();
    """)


def upgrade() -> None:
    """Apply the migration."""
    # --- the lookups --------------------------------------------------------------------------------
    _lookup(_CLASSES, "effect_classes", "effect_class_id", _CLASSES_COMMENT, _CLASS_ROWS)
    _lookup(
        _BASES,
        "effect_attribution_bases",
        "effect_attribution_basis_id",
        _BASES_COMMENT,
        _BASIS_ROWS,
    )

    # --- A1/A4: one append-only guard -----------------------------------------------------------------
    op.execute("""
        CREATE FUNCTION campaign.enforce_effect_history_append_only()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            -- The one permitted change: ON DELETE SET NULL of the authorizing user, nothing else.
            IF TG_OP = 'UPDATE'
               AND to_jsonb(OLD) ? 'authorized_by_user_id'
               AND (to_jsonb(OLD) ->> 'authorized_by_user_id') IS NOT NULL
               AND (to_jsonb(NEW) ->> 'authorized_by_user_id') IS NULL
               AND (to_jsonb(NEW) - 'authorized_by_user_id') = (to_jsonb(OLD) - 'authorized_by_user_id') THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION '%.% is append-only (ADR 0021 section 3.3): % is refused',
                TG_TABLE_SCHEMA, TG_TABLE_NAME, TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END
        $fn$;
    """)
    op.execute(f"""
        COMMENT ON FUNCTION campaign.enforce_effect_history_append_only() IS
        'A1 and A4 (P15-C16): refuses every UPDATE, DELETE and TRUNCATE of the effect-code registry and the '
        'origin attributions, for every role. A registry code is added by a migration INSERT; an attribution is '
        'permanent history that no correction, void, edit or replay changes. The only permitted UPDATE is the '
        'authorizing user''s ON DELETE SET NULL. {_quote(_STAGED)}';
    """)

    # --- the registry ---------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_REGISTRY} (
            effect_component_class_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            target_component          TEXT NOT NULL,
            effect_class_id           UUID NOT NULL
                                      REFERENCES {_CLASSES}(effect_class_id) ON DELETE RESTRICT,
            created_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ux_effect_component_classes_target_component UNIQUE (target_component),
            CONSTRAINT ck_effect_component_classes_target_component_length
                CHECK (char_length(target_component) BETWEEN 1 AND 100),
            CONSTRAINT ck_effect_component_classes_target_component_format
                CHECK (target_component ~ '^[a-z][a-z0-9_]*([.][a-z][a-z0-9_]*)*$')
        );
    """)
    _comment("TABLE", _REGISTRY, _REGISTRY_COMMENT)
    _comment("COLUMN", f"{_REGISTRY}.target_component", _REGISTRY_CODE_COMMENT)
    op.execute(
        f"CREATE INDEX ix_effect_component_classes_effect_class_id ON {_REGISTRY} (effect_class_id);"
    )
    for class_code, codes in _SEED:
        values = ", ".join(f"('{code}')" for code in codes)
        op.execute(f"""
            INSERT INTO {_REGISTRY} (target_component, effect_class_id)
            SELECT v.code, c.effect_class_id
            FROM (VALUES {values}) AS v(code)
            CROSS JOIN {_CLASSES} c
            WHERE c.code = '{class_code}'
            ON CONFLICT (target_component) DO NOTHING;
        """)
    _append_only(_REGISTRY, "effect_component_classes")

    # --- narrative.event_effects: the registry key, NOT VALID ------------------------------------------
    op.execute(f"CREATE INDEX ix_event_effects_target_component ON {_EFFECTS} (target_component);")
    op.execute(f"""
        ALTER TABLE {_EFFECTS}
            ADD CONSTRAINT ux_event_effects_effect_event UNIQUE (event_effect_id, event_id);
    """)
    op.execute(f"""
        ALTER TABLE {_EFFECTS}
            ADD CONSTRAINT fk_event_effects_target_component
            FOREIGN KEY (target_component) REFERENCES {_REGISTRY} (target_component)
            ON UPDATE RESTRICT ON DELETE RESTRICT
            NOT VALID;
    """)
    _comment(
        "CONSTRAINT",
        f"fk_event_effects_target_component ON {_EFFECTS}",
        "A new or re-keyed effect must carry a code in campaign.effect_component_classes (ADR 0021 section 3.3). "
        "NOT VALID by design: rows written before revision 159 are never validated, and a retained unregistered "
        "code is unclassified and withheld (DATABASE_CONVENTIONS section 14.6).",
    )

    # --- narrative.event_effects: the creating-transaction stamp (A3) ----------------------------------
    # Nullable and without a default: existing rows are neither rewritten nor stamped (no backfill).
    op.execute(f"""
        ALTER TABLE {_EFFECTS}
            ADD COLUMN created_transaction_id xid8,
            ADD COLUMN created_system_identifier BIGINT;
    """)
    _comment("COLUMN", f"{_EFFECTS}.created_transaction_id", _STAMP_XACT_COMMENT)
    _comment("COLUMN", f"{_EFFECTS}.created_system_identifier", _STAMP_SYSTEM_COMMENT)
    op.execute("""
        CREATE FUNCTION narrative.stamp_event_effect_transaction()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                -- Whatever the writer supplied: the identity is the database's, never the caller's.
                NEW.created_transaction_id := pg_current_xact_id();
                NEW.created_system_identifier := (SELECT system_identifier FROM pg_control_system());
                RETURN NEW;
            END IF;
            -- Unlike core.enforce_immutable_columns(), NULL to a value is refused too: stamping a historical
            -- effect later would make it attributable.
            IF NEW.created_transaction_id IS DISTINCT FROM OLD.created_transaction_id
               OR NEW.created_system_identifier IS DISTINCT FROM OLD.created_system_identifier THEN
                RAISE EXCEPTION
                    'narrative.event_effects.created_transaction_id and created_system_identifier are set only by '
                    'the INSERT that creates effect % and never change', OLD.event_effect_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            RETURN NEW;
        END
        $fn$;
    """)
    op.execute(f"""
        COMMENT ON FUNCTION narrative.stamp_event_effect_transaction() IS
        'A3 (P15-C16): stamps every new event effect with its top-level transaction ID (pg_current_xact_id(), the '
        'same inside a savepoint) and its cluster''s system_identifier, overriding any supplied value, and refuses '
        'any UPDATE that changes either, including NULL to a value. {_quote(_STAGED)}';
    """)
    op.execute(f"""
        CREATE TRIGGER tr_event_effects_stamp_transaction
        BEFORE INSERT OR UPDATE ON {_EFFECTS}
        FOR EACH ROW EXECUTE FUNCTION narrative.stamp_event_effect_transaction();
    """)

    # --- the attributions -----------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_ATTRIBUTIONS} (
            event_effect_attribution_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            event_effect_id             UUID NOT NULL,
            event_id                    UUID NOT NULL,
            campaign_id                 UUID NOT NULL
                                        REFERENCES campaign.campaigns(campaign_id) ON DELETE RESTRICT,
            effect_attribution_basis_id UUID NOT NULL
                                        REFERENCES {_BASES}(effect_attribution_basis_id) ON DELETE RESTRICT,
            authorized_by_user_id       UUID
                                        REFERENCES security.users(user_id) ON DELETE SET NULL,
            recorded_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ux_event_effect_attributions_event_effect UNIQUE (event_effect_id),
            CONSTRAINT fk_event_effect_attributions_effect
                FOREIGN KEY (event_effect_id, event_id)
                REFERENCES {_EFFECTS} (event_effect_id, event_id) ON DELETE RESTRICT
        );
    """)
    _comment("TABLE", _ATTRIBUTIONS, _ATTRIBUTIONS_COMMENT)
    _comment("COLUMN", f"{_ATTRIBUTIONS}.event_id", _ATTR_EVENT_COMMENT)
    _comment("COLUMN", f"{_ATTRIBUTIONS}.campaign_id", _ATTR_CAMPAIGN_COMMENT)
    _comment("COLUMN", f"{_ATTRIBUTIONS}.authorized_by_user_id", _ATTR_USER_COMMENT)
    _comment("COLUMN", f"{_ATTRIBUTIONS}.recorded_at", _ATTR_RECORDED_COMMENT)
    op.execute(f"CREATE INDEX ix_event_effect_attributions_event_id ON {_ATTRIBUTIONS} (event_id);")
    op.execute(
        f"CREATE INDEX ix_event_effect_attributions_campaign_id ON {_ATTRIBUTIONS} (campaign_id);"
    )
    op.execute(f"""
        CREATE INDEX ix_event_effect_attributions_effect_attribution_basis_id
        ON {_ATTRIBUTIONS} (effect_attribution_basis_id);
    """)
    op.execute(f"""
        CREATE INDEX ix_event_effect_attributions_authorized_by_user_id
        ON {_ATTRIBUTIONS} (authorized_by_user_id) WHERE authorized_by_user_id IS NOT NULL;
    """)

    op.execute("""
        CREATE FUNCTION campaign.enforce_event_effect_attribution()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        DECLARE
            v_component      TEXT;
            v_effect_xact    xid8;
            v_effect_system  BIGINT;
            v_event_campaign UUID;
            v_class          TEXT;
            v_basis          TEXT;
        BEGIN
            SELECT ee.target_component, ee.created_transaction_id, ee.created_system_identifier, ev.campaign_id
            INTO v_component, v_effect_xact, v_effect_system, v_event_campaign
            FROM narrative.event_effects ee
            JOIN narrative.events ev ON ev.event_id = ee.event_id
            WHERE ee.event_effect_id = NEW.event_effect_id AND ee.event_id = NEW.event_id;

            IF NOT FOUND THEN
                -- The composite foreign key reports the missing pair.
                RETURN NEW;
            END IF;

            SELECT c.code INTO v_class
            FROM campaign.effect_component_classes r
            JOIN campaign.effect_classes c ON c.effect_class_id = r.effect_class_id
            WHERE r.target_component = v_component;

            -- The attributed classes (OD-C16-1 option (a)): mechanical and knowledge effects need an origin
            -- campaign; shared_narrative effects are released by classification and take none.
            IF v_class IS NULL OR v_class NOT IN ('campaign_mechanical', 'shared_knowledge') THEN
                RAISE EXCEPTION
                    'event effect % (component %, class %) takes no origin attribution: only campaign_mechanical '
                    'and shared_knowledge effects do', NEW.event_effect_id, v_component,
                    COALESCE(v_class, 'unclassified')
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF v_event_campaign IS NULL THEN
                RAISE EXCEPTION
                    'event effect % belongs to a campaign-less event: a % effect is attributed only to its '
                    'event''s campaign', NEW.event_effect_id, v_class
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF NEW.campaign_id IS DISTINCT FROM v_event_campaign THEN
                RAISE EXCEPTION
                    'event effect % belongs to an event of campaign %, not campaign %',
                    NEW.event_effect_id, v_event_campaign, NEW.campaign_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT code INTO v_basis
            FROM campaign.effect_attribution_bases
            WHERE effect_attribution_basis_id = NEW.effect_attribution_basis_id;

            IF v_basis IS DISTINCT FROM 'authorized_at_write' THEN
                RAISE EXCEPTION 'attribution basis % is not authorized_at_write', COALESCE(v_basis, 'unknown')
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            -- A3: transaction identity, not timestamps. A NULL stamp (an effect older than revision 159, or one
            -- written with triggers disabled) never matches.
            IF v_effect_xact IS NULL
               OR v_effect_xact <> pg_current_xact_id()
               OR v_effect_system IS DISTINCT FROM (SELECT system_identifier FROM pg_control_system()) THEN
                RAISE EXCEPTION
                    'event effect % was not written in this transaction: an origin attribution is recorded only '
                    'by the transaction that writes the effect (ADR 0021 A-1)', NEW.event_effect_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            -- A timestamp rule, not identity: recorded_at is the transaction timestamp it defaults to.
            IF NEW.recorded_at IS DISTINCT FROM now() THEN
                RAISE EXCEPTION 'recorded_at of the attribution of event effect % must be the transaction timestamp',
                    NEW.event_effect_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            RETURN NEW;
        END
        $fn$;
    """)
    op.execute(f"""
        COMMENT ON FUNCTION campaign.enforce_event_effect_attribution() IS
        'A2 and A3 (P15-C16): an origin attribution names a campaign_mechanical or shared_knowledge effect '
        '(OD-C16-1 option (a)) of an event whose '
        'campaign_id equals the attribution''s, with basis authorized_at_write, and is inserted by the top-level '
        'transaction that created the effect (narrative.event_effects.created_transaction_id equals '
        'pg_current_xact_id() and created_system_identifier this cluster''s). recorded_at must be the transaction '
        'timestamp; timestamps are not identity. A historical effect can never be attributed by an application '
        'path (ADR 0021 A-1). {_quote(_STAGED)}';
    """)
    op.execute(f"""
        CREATE TRIGGER tr_event_effect_attributions_enforce_attribution
        BEFORE INSERT ON {_ATTRIBUTIONS}
        FOR EACH ROW EXECUTE FUNCTION campaign.enforce_event_effect_attribution();
    """)
    _append_only(_ATTRIBUTIONS, "event_effect_attributions")

    # --- grants ---------------------------------------------------------------------------------------
    for table in (_CLASSES, _BASES, _REGISTRY):
        _read_only(table)
    op.execute(f"REVOKE UPDATE, DELETE, TRUNCATE ON {_ATTRIBUTIONS} FROM app_read_write;")
    op.execute(f"REVOKE ALL ON {_ATTRIBUTIONS} FROM integration_worker;")
    op.execute(f"REVOKE ALL ON {_ATTRIBUTIONS} FROM app_read_only;")


def downgrade() -> None:
    """Revert the migration; refused while any origin attribution exists."""
    op.execute(f"""
        DO $guard$
        BEGIN
            IF EXISTS (SELECT 1 FROM {_ATTRIBUTIONS}) THEN
                RAISE EXCEPTION 'Refusing to drop {_ATTRIBUTIONS}: it holds rows'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
        END
        $guard$;
    """)
    op.execute(f"DROP TABLE {_ATTRIBUTIONS};")
    op.execute(f"DROP TRIGGER tr_event_effects_stamp_transaction ON {_EFFECTS};")
    op.execute(
        f"ALTER TABLE {_EFFECTS} DROP COLUMN created_transaction_id, DROP COLUMN created_system_identifier;"
    )
    op.execute(f"ALTER TABLE {_EFFECTS} DROP CONSTRAINT fk_event_effects_target_component;")
    op.execute(f"ALTER TABLE {_EFFECTS} DROP CONSTRAINT ux_event_effects_effect_event;")
    op.execute("DROP INDEX narrative.ix_event_effects_target_component;")
    op.execute(f"DROP TABLE {_REGISTRY};")
    for function in _NEW_FUNCTIONS:
        op.execute(f"DROP FUNCTION {function};")
    op.execute(f"DROP TABLE {_BASES};")
    op.execute(f"DROP TABLE {_CLASSES};")
