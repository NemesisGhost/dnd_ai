"""Remove the six retired timeline-keyed mechanical state tables and their temporary objects.

Revision ID: 164_retire_timeline_mech_state
Revises: 163_item_ownership_event_type
Create Date: 2026-12-09 09:00:00.000000

Purpose:
    P15-C19-S02-T01 (plan sections 3.10, 5.2 and 6.3; ADR 0021 sections 3.2, 3.5, 4.9 and 4.10; owner decision
    OD-C19-1 option (b); owner-authorized plan amendment 2026-12-09 for the dependent view). Character core, conditions and
    resources (G1, G2) and item state, possession and attunement (G3) are read and written only in the campaign-keyed
    tables. The legacy timeline-keyed tables campaign.character_state, character_conditions, character_resources, item_state,
    inventory_entries and item_attunements are unread and write-blocked or unreferenced. This revision removes them.

Forward migration (one transaction):
    1. Rewrites rules.enforce_world_ruleset_still_in_use() without its two legacy branches (campaign.character_conditions
       and campaign.character_resources), keeping every other branch, including the campaign-keyed condition and resource
       branches, and updates its comment.
    2. Drops the view campaign.character_inventory explicitly. It reads campaign.inventory_entries and campaign.item_state,
       no application path reads it, and it is derived, not authoritative.
    3. Drops the six tables explicitly, never with CASCADE, with whatever rows they hold. OD-C19-1 option (b): there is no
       emptiness precondition and no reset step. Their triggers, indexes, constraints and grants go with them.
    4. Drops the five functions only those tables' triggers used: campaign.refuse_legacy_character_state_write() (revision
       161), campaign.refuse_legacy_condition_resource_write() (162), campaign.enforce_condition_ruleset_allowed(),
       campaign.enforce_resource_ruleset_allowed() and campaign.enforce_item_attunement_world(). Every function that a
       remaining trigger uses is kept (campaign.enforce_character_state_world(), enforce_character_state_build_character(),
       enforce_character_state_transformation_world(), enforce_item_state_world(), enforce_inventory_entry_world(),
       enforce_state_event_timeline() and core.set_updated_at()).
    5. Updates the comments that named a dropped table, and replaces the "Staged (P15-C15)" text on the three live G3 tables
       and two shared functions with live text.

Rollback:
    Recreates the five functions, the six tables (empty), their constraints, indexes, triggers (the revision 161 and 162
    write blocks included), comments and grants, then the view with its comment and grants, restores the previous body and
    comment of rules.enforce_world_ruleset_still_in_use() and every changed comment exactly. The rows the upgrade dropped
    are not recovered: the tables come back empty.

Data implications:
    Destructive by design (OD-C19-1 option (b)): rows in the six tables are discarded. Events, effects, attributions, audit
    rows, receipts, the campaign-keyed tables and campaign.item_ownership are untouched; audit rows and event effects name
    these tables as strings, not references.

Locking considerations:
    ACCESS EXCLUSIVE on six unread tables and one view for the length of the transaction, which is brief. The function
    rewrite takes no table lock.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "164_retire_timeline_mech_state"
down_revision = "163_item_ownership_event_type"
branch_labels = None
depends_on = None

_RETIRED_TABLES = (
    "campaign.character_state",
    "campaign.character_conditions",
    "campaign.character_resources",
    "campaign.item_state",
    "campaign.inventory_entries",
    "campaign.item_attunements",
)
_LEGACY_FUNCTIONS = (
    "campaign.refuse_legacy_character_state_write()",
    "campaign.refuse_legacy_condition_resource_write()",
    "campaign.enforce_condition_ruleset_allowed()",
    "campaign.enforce_resource_ruleset_allowed()",
    "campaign.enforce_item_attunement_world()",
)

# The exact DDL at revision 163, captured from the catalog of a migrated database (pg_dump), used by the rollback.
_FUNCTIONS_163 = (
    (
        "CREATE FUNCTION campaign.enforce_condition_ruleset_allowed() RETURNS trigger"
        "\n"
        "    LANGUAGE plpgsql"
        "\n"
        "    AS $$"
        "\n"
        "        DECLARE"
        "\n"
        "            v_world             UUID;"
        "\n"
        "            v_condition_version UUID;"
        "\n"
        "        BEGIN"
        "\n"
        "            SELECT world_id INTO v_world"
        "\n"
        "            FROM campaign.timelines WHERE timeline_id = NEW.timeline_id;"
        "\n"
        ""
        "\n"
        "            SELECT ruleset_version_id INTO v_condition_version"
        "\n"
        "            FROM rules.conditions WHERE condition_id = NEW.condition_id;"
        "\n"
        ""
        "\n"
        "            IF NOT rules.ruleset_allowed_for_world(v_world, v_condition_version) THEN"
        "\n"
        "                RAISE EXCEPTION"
        "\n"
        "                    'Condition %''s ruleset is not allowed for world % (timeline %''s world)',"
        "\n"
        "                    NEW.condition_id, v_world, NEW.timeline_id"
        "\n"
        "                    USING ERRCODE = 'integrity_constraint_violation';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            RETURN NEW;"
        "\n"
        "        END;"
        "\n"
        "        $$;"
    ),
    (
        "CREATE FUNCTION campaign.enforce_item_attunement_world() RETURNS trigger"
        "\n"
        "    LANGUAGE plpgsql"
        "\n"
        "    AS $$"
        "\n"
        "        DECLARE"
        "\n"
        "            v_timeline_world       UUID;"
        "\n"
        "            v_item_world           UUID;"
        "\n"
        "            v_character_world      UUID;"
        "\n"
        "            v_attuned_world        UUID;"
        "\n"
        "            v_attuned_sort_key     BIGINT;"
        "\n"
        "            v_broken_world         UUID;"
        "\n"
        "            v_broken_sort_key      BIGINT;"
        "\n"
        "        BEGIN"
        "\n"
        "            SELECT world_id INTO v_timeline_world"
        "\n"
        "            FROM campaign.timelines WHERE timeline_id = NEW.timeline_id;"
        "\n"
        ""
        "\n"
        "            SELECT world_id INTO v_item_world"
        "\n"
        "            FROM core.entities WHERE entity_id = NEW.item_instance_id;"
        "\n"
        ""
        "\n"
        "            IF v_item_world IS DISTINCT FROM v_timeline_world THEN"
        "\n"
        "                RAISE EXCEPTION"
        "\n"
        "                    'Timeline % belongs to world %, but item instance % belongs to world %',"
        "\n"
        "                    NEW.timeline_id, v_timeline_world, NEW.item_instance_id, v_item_world"
        "\n"
        "                    USING ERRCODE = 'integrity_constraint_violation';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            SELECT world_id INTO v_character_world"
        "\n"
        "            FROM core.entities WHERE entity_id = NEW.character_id;"
        "\n"
        ""
        "\n"
        "            IF v_character_world IS DISTINCT FROM v_timeline_world THEN"
        "\n"
        "                RAISE EXCEPTION"
        "\n"
        "                    'Item attunement belongs to world %, but character % belongs to world %',"
        "\n"
        "                    v_timeline_world, NEW.character_id, v_character_world"
        "\n"
        "                    USING ERRCODE = 'integrity_constraint_violation';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            IF NEW.attuned_world_time_id IS NOT NULL THEN"
        "\n"
        "                SELECT world_id, sort_key INTO v_attuned_world, v_attuned_sort_key"
        "\n"
        "                FROM core.world_times WHERE world_time_id = NEW.attuned_world_time_id;"
        "\n"
        ""
        "\n"
        "                IF v_attuned_world IS DISTINCT FROM v_timeline_world THEN"
        "\n"
        "                    RAISE EXCEPTION"
        "\n"
        "                        'Item attunement belongs to world %, but attuned_world_time_id % '"
        "\n"
        "                        'belongs to world %',"
        "\n"
        "                        v_timeline_world, NEW.attuned_world_time_id, v_attuned_world"
        "\n"
        "                        USING ERRCODE = 'integrity_constraint_violation';"
        "\n"
        "                END IF;"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            IF NEW.broken_world_time_id IS NOT NULL THEN"
        "\n"
        "                SELECT world_id, sort_key INTO v_broken_world, v_broken_sort_key"
        "\n"
        "                FROM core.world_times WHERE world_time_id = NEW.broken_world_time_id;"
        "\n"
        ""
        "\n"
        "                IF v_broken_world IS DISTINCT FROM v_timeline_world THEN"
        "\n"
        "                    RAISE EXCEPTION"
        "\n"
        "                        'Item attunement belongs to world %, but broken_world_time_id % '"
        "\n"
        "                        'belongs to world %',"
        "\n"
        "                        v_timeline_world, NEW.broken_world_time_id, v_broken_world"
        "\n"
        "                        USING ERRCODE = 'integrity_constraint_violation';"
        "\n"
        "                END IF;"
        "\n"
        ""
        "\n"
        "                IF v_broken_sort_key <= v_attuned_sort_key THEN"
        "\n"
        "                    RAISE EXCEPTION"
        "\n"
        "                        'Item attunement % broken_world_time_id must be strictly after '"
        "\n"
        "                        'attuned_world_time_id', NEW.item_attunement_id"
        "\n"
        "                        USING ERRCODE = 'integrity_constraint_violation';"
        "\n"
        "                END IF;"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            RETURN NEW;"
        "\n"
        "        END;"
        "\n"
        "        $$;"
    ),
    (
        "CREATE FUNCTION campaign.enforce_resource_ruleset_allowed() RETURNS trigger"
        "\n"
        "    LANGUAGE plpgsql"
        "\n"
        "    AS $$"
        "\n"
        "        DECLARE"
        "\n"
        "            v_world            UUID;"
        "\n"
        "            v_resource_version UUID;"
        "\n"
        "        BEGIN"
        "\n"
        "            SELECT world_id INTO v_world"
        "\n"
        "            FROM campaign.timelines WHERE timeline_id = NEW.timeline_id;"
        "\n"
        ""
        "\n"
        "            SELECT ruleset_version_id INTO v_resource_version"
        "\n"
        "            FROM rules.resource_definitions"
        "\n"
        "            WHERE resource_definition_id = NEW.resource_definition_id;"
        "\n"
        ""
        "\n"
        "            IF NOT rules.ruleset_allowed_for_world(v_world, v_resource_version) THEN"
        "\n"
        "                RAISE EXCEPTION"
        "\n"
        "                    'Resource definition %''s ruleset is not allowed for world % '"
        "\n"
        "                    '(timeline %''s world)',"
        "\n"
        "                    NEW.resource_definition_id, v_world, NEW.timeline_id"
        "\n"
        "                    USING ERRCODE = 'integrity_constraint_violation';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            RETURN NEW;"
        "\n"
        "        END;"
        "\n"
        "        $$;"
    ),
    (
        "CREATE FUNCTION campaign.refuse_legacy_character_state_write() RETURNS trigger"
        "\n"
        "    LANGUAGE plpgsql"
        "\n"
        "    AS $$"
        "\n"
        "        DECLARE"
        "\n"
        "            v_referential_change boolean := false;"
        "\n"
        "        BEGIN"
        "\n"
        "            IF TG_OP = 'INSERT' THEN"
        "\n"
        "                RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '"
        "\n"
        "                    'P15-C17'"
        "\n"
        "                    USING ERRCODE = 'object_not_in_prerequisite_state';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            -- Keep every protected column unchanged. JSONB subtraction makes newly added legacy columns protected"
        "\n"
        "            -- by default, so this allowlist cannot silently widen with the table schema."
        "\n"
        "            IF (to_jsonb(NEW) - ARRAY['last_event_id', 'character_build_id', 'transformed_into_id', 'updated_at'])"
        "\n"
        "               IS DISTINCT FROM"
        "\n"
        "               (to_jsonb(OLD) - ARRAY['last_event_id', 'character_build_id', 'transformed_into_id', 'updated_at'])"
        "\n"
        "            THEN"
        "\n"
        "                RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '"
        "\n"
        "                    'P15-C17'"
        "\n"
        "                    USING ERRCODE = 'object_not_in_prerequisite_state';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            IF OLD.last_event_id IS DISTINCT FROM NEW.last_event_id THEN"
        "\n"
        "                IF OLD.last_event_id IS NULL OR NEW.last_event_id IS NOT NULL OR"
        "\n"
        "                   EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.last_event_id)"
        "\n"
        "                THEN"
        "\n"
        "                    RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '"
        "\n"
        "                        'P15-C17'"
        "\n"
        "                        USING ERRCODE = 'object_not_in_prerequisite_state';"
        "\n"
        "                END IF;"
        "\n"
        "                v_referential_change := true;"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            IF OLD.character_build_id IS DISTINCT FROM NEW.character_build_id THEN"
        "\n"
        "                IF OLD.character_build_id IS NULL OR NEW.character_build_id IS NOT NULL OR"
        "\n"
        "                   EXISTS (SELECT 1 FROM character.character_builds"
        "\n"
        "                           WHERE character_build_id = OLD.character_build_id)"
        "\n"
        "                THEN"
        "\n"
        "                    RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '"
        "\n"
        "                        'P15-C17'"
        "\n"
        "                        USING ERRCODE = 'object_not_in_prerequisite_state';"
        "\n"
        "                END IF;"
        "\n"
        "                v_referential_change := true;"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            IF OLD.transformed_into_id IS DISTINCT FROM NEW.transformed_into_id THEN"
        "\n"
        "                IF OLD.transformed_into_id IS NULL OR NEW.transformed_into_id IS NOT NULL OR"
        "\n"
        "                   EXISTS (SELECT 1 FROM character.characters"
        "\n"
        "                           WHERE character_id = OLD.transformed_into_id)"
        "\n"
        "                THEN"
        "\n"
        "                    RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '"
        "\n"
        "                        'P15-C17'"
        "\n"
        "                        USING ERRCODE = 'object_not_in_prerequisite_state';"
        "\n"
        "                END IF;"
        "\n"
        "                v_referential_change := true;"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            IF NOT v_referential_change THEN"
        "\n"
        "                RAISE EXCEPTION 'Writes to legacy timeline-keyed table campaign.character_state are disabled by '"
        "\n"
        "                    'P15-C17'"
        "\n"
        "                    USING ERRCODE = 'object_not_in_prerequisite_state';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            RETURN NEW;"
        "\n"
        "        END"
        "\n"
        "        $$;"
    ),
    (
        "CREATE FUNCTION campaign.refuse_legacy_condition_resource_write() RETURNS trigger"
        "\n"
        "    LANGUAGE plpgsql"
        "\n"
        "    AS $$"
        "\n"
        "        BEGIN"
        "\n"
        "            IF TG_OP = 'INSERT' THEN"
        "\n"
        "                RAISE EXCEPTION 'Writes to legacy timeline-keyed table %.% are disabled by P15-C18',"
        "\n"
        "                    TG_TABLE_SCHEMA, TG_TABLE_NAME"
        "\n"
        "                    USING ERRCODE = 'object_not_in_prerequisite_state';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            -- Every column but the two named is protected. JSONB subtraction makes a column added later protected by"
        "\n"
        "            -- default, so this allowlist cannot silently widen with the table schema. (The conditions table has no"
        "\n"
        "            -- updated_at; subtracting a key that is absent is harmless.)"
        "\n"
        "            IF (to_jsonb(NEW) - ARRAY['last_event_id', 'updated_at'])"
        "\n"
        "               IS DISTINCT FROM"
        "\n"
        "               (to_jsonb(OLD) - ARRAY['last_event_id', 'updated_at'])"
        "\n"
        "               -- The one permitted change: the foreign key's own ON DELETE SET NULL, which runs after the event row"
        "\n"
        "               -- is gone. A direct NULL while the event exists, a re-point and a no-op are all refused."
        "\n"
        "               OR OLD.last_event_id IS NOT DISTINCT FROM NEW.last_event_id"
        "\n"
        "               OR OLD.last_event_id IS NULL"
        "\n"
        "               OR NEW.last_event_id IS NOT NULL"
        "\n"
        "               OR EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.last_event_id)"
        "\n"
        "            THEN"
        "\n"
        "                RAISE EXCEPTION 'Writes to legacy timeline-keyed table %.% are disabled by P15-C18',"
        "\n"
        "                    TG_TABLE_SCHEMA, TG_TABLE_NAME"
        "\n"
        "                    USING ERRCODE = 'object_not_in_prerequisite_state';"
        "\n"
        "            END IF;"
        "\n"
        ""
        "\n"
        "            RETURN NEW;"
        "\n"
        "        END"
        "\n"
        "        $$;"
    ),
)
_FUNCTION_COMMENTS_163 = (
    (
        "COMMENT ON FUNCTION campaign.enforce_condition_ruleset_allowed() IS 'Keeps an applied condition drawn from a ruleset the timeline''s world allows.';"
    ),
    (
        "COMMENT ON FUNCTION campaign.enforce_item_attunement_world() IS 'Same-world guard for campaign.item_attunements plus broken-after-attuned ordering (conventions \u00a79.5, \u00a712.3) \u2014 the same combined shape world.enforce_organization_world() used for founded/dissolved.';"
    ),
    (
        "COMMENT ON FUNCTION campaign.enforce_resource_ruleset_allowed() IS 'Keeps a tracked resource drawn from a ruleset the timeline''s world allows.';"
    ),
    (
        "COMMENT ON FUNCTION campaign.refuse_legacy_condition_resource_write() IS 'Refuses every INSERT and every UPDATE of a legacy G2 row except the foreign key''s own clearing of a last_event_id whose event no longer exists (P15-C18-S02-T01). Tests the resulting state, not the caller.';"
    ),
)
_TABLES_163 = (
    (
        "CREATE TABLE campaign.character_conditions ("
        "\n"
        "    timeline_id uuid NOT NULL,"
        "\n"
        "    character_id uuid NOT NULL,"
        "\n"
        "    condition_id uuid NOT NULL,"
        "\n"
        "    source_description text,"
        "\n"
        "    applied_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    last_event_id uuid"
        "\n"
        ");"
    ),
    (
        "CREATE TABLE campaign.inventory_entries ("
        "\n"
        "    inventory_entry_id uuid DEFAULT gen_random_uuid() NOT NULL,"
        "\n"
        "    timeline_id uuid NOT NULL,"
        "\n"
        "    item_instance_id uuid NOT NULL,"
        "\n"
        "    holder_entity_id uuid,"
        "\n"
        "    container_id uuid,"
        "\n"
        "    location_id uuid,"
        "\n"
        "    last_event_id uuid,"
        "\n"
        "    created_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    updated_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    CONSTRAINT ck_inventory_entries_at_most_one_place CHECK ((num_nonnulls(holder_entity_id, container_id, location_id) <= 1)),"
        "\n"
        "    CONSTRAINT ck_inventory_entries_container_not_self CHECK (((container_id IS NULL) OR (container_id <> item_instance_id)))"
        "\n"
        ");"
    ),
    (
        "CREATE TABLE campaign.item_state ("
        "\n"
        "    item_state_id uuid DEFAULT gen_random_uuid() NOT NULL,"
        "\n"
        "    timeline_id uuid NOT NULL,"
        "\n"
        "    item_instance_id uuid NOT NULL,"
        "\n"
        "    quantity core.nonnegative_integer DEFAULT 1 NOT NULL,"
        "\n"
        "    condition_percentage core.percentage_0_100,"
        "\n"
        "    charges_current core.nonnegative_integer,"
        "\n"
        "    charges_maximum core.nonnegative_integer,"
        "\n"
        "    is_equipped boolean DEFAULT false NOT NULL,"
        "\n"
        "    is_destroyed boolean DEFAULT false NOT NULL,"
        "\n"
        "    last_event_id uuid,"
        "\n"
        "    created_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    updated_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    CONSTRAINT ck_item_state_charges_range CHECK (((charges_current IS NULL) OR (charges_maximum IS NULL) OR ((charges_current)::integer <= (charges_maximum)::integer)))"
        "\n"
        ");"
    ),
    (
        "CREATE TABLE campaign.character_resources ("
        "\n"
        "    timeline_id uuid NOT NULL,"
        "\n"
        "    character_id uuid NOT NULL,"
        "\n"
        "    resource_definition_id uuid NOT NULL,"
        "\n"
        "    current_amount core.nonnegative_integer NOT NULL,"
        "\n"
        "    maximum_amount core.nonnegative_integer NOT NULL,"
        "\n"
        "    updated_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    last_event_id uuid,"
        "\n"
        "    CONSTRAINT ck_character_resources_current_within_max CHECK (((current_amount)::integer <= (maximum_amount)::integer))"
        "\n"
        ");"
    ),
    (
        "CREATE TABLE campaign.character_state ("
        "\n"
        "    timeline_id uuid NOT NULL,"
        "\n"
        "    character_id uuid NOT NULL,"
        "\n"
        "    current_hit_points integer NOT NULL,"
        "\n"
        "    maximum_hit_points core.nonnegative_integer NOT NULL,"
        "\n"
        "    temporary_hit_points core.nonnegative_integer DEFAULT 0 NOT NULL,"
        "\n"
        "    exhaustion_level core.nonnegative_integer DEFAULT 0 NOT NULL,"
        "\n"
        "    death_save_successes core.nonnegative_integer DEFAULT 0 NOT NULL,"
        "\n"
        "    death_save_failures core.nonnegative_integer DEFAULT 0 NOT NULL,"
        "\n"
        "    initiative integer,"
        "\n"
        "    transformed_into_id uuid,"
        "\n"
        "    created_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    updated_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    character_build_id uuid,"
        "\n"
        "    last_event_id uuid,"
        "\n"
        "    CONSTRAINT ck_character_state_current_within_max CHECK ((current_hit_points <= (maximum_hit_points)::integer)),"
        "\n"
        "    CONSTRAINT ck_character_state_death_saves CHECK ((((death_save_successes)::integer <= 3) AND ((death_save_failures)::integer <= 3))),"
        "\n"
        "    CONSTRAINT ck_character_state_hp_nonnegative CHECK ((current_hit_points >= 0)),"
        "\n"
        "    CONSTRAINT ck_character_state_not_own_transformation CHECK ((transformed_into_id IS DISTINCT FROM character_id))"
        "\n"
        ");"
    ),
    (
        "CREATE TABLE campaign.item_attunements ("
        "\n"
        "    item_attunement_id uuid DEFAULT gen_random_uuid() NOT NULL,"
        "\n"
        "    timeline_id uuid NOT NULL,"
        "\n"
        "    item_instance_id uuid NOT NULL,"
        "\n"
        "    character_id uuid NOT NULL,"
        "\n"
        "    attuned_world_time_id uuid,"
        "\n"
        "    broken_world_time_id uuid,"
        "\n"
        "    last_event_id uuid,"
        "\n"
        "    created_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    updated_at timestamp with time zone DEFAULT now() NOT NULL,"
        "\n"
        "    CONSTRAINT ck_item_attunements_broken_requires_attuned CHECK (((broken_world_time_id IS NULL) OR (attuned_world_time_id IS NOT NULL)))"
        "\n"
        ");"
    ),
)
_CONSTRAINTS_163 = (
    (
        "ALTER TABLE ONLY campaign.character_conditions"
        "\n"
        "    ADD CONSTRAINT character_conditions_pkey PRIMARY KEY (timeline_id, character_id, condition_id);"
    ),
    (
        "ALTER TABLE ONLY campaign.character_resources"
        "\n"
        "    ADD CONSTRAINT character_resources_pkey PRIMARY KEY (timeline_id, character_id, resource_definition_id);"
    ),
    (
        "ALTER TABLE ONLY campaign.character_state"
        "\n"
        "    ADD CONSTRAINT character_state_pkey PRIMARY KEY (timeline_id, character_id);"
    ),
    (
        "ALTER TABLE ONLY campaign.inventory_entries"
        "\n"
        "    ADD CONSTRAINT inventory_entries_pkey PRIMARY KEY (inventory_entry_id);"
    ),
    (
        "ALTER TABLE ONLY campaign.item_attunements"
        "\n"
        "    ADD CONSTRAINT item_attunements_pkey PRIMARY KEY (item_attunement_id);"
    ),
    (
        "ALTER TABLE ONLY campaign.item_state"
        "\n"
        "    ADD CONSTRAINT item_state_pkey PRIMARY KEY (item_state_id);"
    ),
    (
        "ALTER TABLE ONLY campaign.inventory_entries"
        "\n"
        "    ADD CONSTRAINT ux_inventory_entries_timeline_item UNIQUE (timeline_id, item_instance_id);"
    ),
    (
        "ALTER TABLE ONLY campaign.item_state"
        "\n"
        "    ADD CONSTRAINT ux_item_state_timeline_item UNIQUE (timeline_id, item_instance_id);"
    ),
    (
        "ALTER TABLE ONLY campaign.character_conditions"
        "\n"
        '    ADD CONSTRAINT character_conditions_character_id_fkey FOREIGN KEY (character_id) REFERENCES "character".characters(character_id) ON DELETE CASCADE;'
    ),
    (
        "ALTER TABLE ONLY campaign.character_conditions"
        "\n"
        "    ADD CONSTRAINT character_conditions_condition_id_fkey FOREIGN KEY (condition_id) REFERENCES rules.conditions(condition_id) ON DELETE RESTRICT;"
    ),
    (
        "ALTER TABLE ONLY campaign.character_conditions"
        "\n"
        "    ADD CONSTRAINT character_conditions_last_event_id_fkey FOREIGN KEY (last_event_id) REFERENCES narrative.events(event_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.character_conditions"
        "\n"
        "    ADD CONSTRAINT character_conditions_timeline_id_fkey FOREIGN KEY (timeline_id) REFERENCES campaign.timelines(timeline_id) ON DELETE CASCADE;"
    ),
    (
        "ALTER TABLE ONLY campaign.character_resources"
        "\n"
        '    ADD CONSTRAINT character_resources_character_id_fkey FOREIGN KEY (character_id) REFERENCES "character".characters(character_id) ON DELETE CASCADE;'
    ),
    (
        "ALTER TABLE ONLY campaign.character_resources"
        "\n"
        "    ADD CONSTRAINT character_resources_last_event_id_fkey FOREIGN KEY (last_event_id) REFERENCES narrative.events(event_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.character_resources"
        "\n"
        "    ADD CONSTRAINT character_resources_resource_definition_id_fkey FOREIGN KEY (resource_definition_id) REFERENCES rules.resource_definitions(resource_definition_id) ON DELETE RESTRICT;"
    ),
    (
        "ALTER TABLE ONLY campaign.character_resources"
        "\n"
        "    ADD CONSTRAINT character_resources_timeline_id_fkey FOREIGN KEY (timeline_id) REFERENCES campaign.timelines(timeline_id) ON DELETE CASCADE;"
    ),
    (
        "ALTER TABLE ONLY campaign.character_state"
        "\n"
        '    ADD CONSTRAINT character_state_character_build_id_fkey FOREIGN KEY (character_build_id) REFERENCES "character".character_builds(character_build_id) ON DELETE SET NULL;'
    ),
    (
        "ALTER TABLE ONLY campaign.character_state"
        "\n"
        '    ADD CONSTRAINT character_state_character_id_fkey FOREIGN KEY (character_id) REFERENCES "character".characters(character_id) ON DELETE CASCADE;'
    ),
    (
        "ALTER TABLE ONLY campaign.character_state"
        "\n"
        "    ADD CONSTRAINT character_state_last_event_id_fkey FOREIGN KEY (last_event_id) REFERENCES narrative.events(event_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.character_state"
        "\n"
        "    ADD CONSTRAINT character_state_timeline_id_fkey FOREIGN KEY (timeline_id) REFERENCES campaign.timelines(timeline_id) ON DELETE CASCADE;"
    ),
    (
        "ALTER TABLE ONLY campaign.character_state"
        "\n"
        '    ADD CONSTRAINT character_state_transformed_into_id_fkey FOREIGN KEY (transformed_into_id) REFERENCES "character".characters(character_id) ON DELETE SET NULL;'
    ),
    (
        "ALTER TABLE ONLY campaign.inventory_entries"
        "\n"
        "    ADD CONSTRAINT inventory_entries_container_id_fkey FOREIGN KEY (container_id) REFERENCES world.item_containers(container_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.inventory_entries"
        "\n"
        "    ADD CONSTRAINT inventory_entries_holder_entity_id_fkey FOREIGN KEY (holder_entity_id) REFERENCES core.entities(entity_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.inventory_entries"
        "\n"
        "    ADD CONSTRAINT inventory_entries_item_instance_id_fkey FOREIGN KEY (item_instance_id) REFERENCES world.item_instances(item_instance_id) ON DELETE CASCADE;"
    ),
    (
        "ALTER TABLE ONLY campaign.inventory_entries"
        "\n"
        "    ADD CONSTRAINT inventory_entries_last_event_id_fkey FOREIGN KEY (last_event_id) REFERENCES narrative.events(event_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.inventory_entries"
        "\n"
        "    ADD CONSTRAINT inventory_entries_location_id_fkey FOREIGN KEY (location_id) REFERENCES world.locations(location_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.inventory_entries"
        "\n"
        "    ADD CONSTRAINT inventory_entries_timeline_id_fkey FOREIGN KEY (timeline_id) REFERENCES campaign.timelines(timeline_id) ON DELETE CASCADE;"
    ),
    (
        "ALTER TABLE ONLY campaign.item_attunements"
        "\n"
        "    ADD CONSTRAINT item_attunements_attuned_world_time_id_fkey FOREIGN KEY (attuned_world_time_id) REFERENCES core.world_times(world_time_id) ON DELETE RESTRICT;"
    ),
    (
        "ALTER TABLE ONLY campaign.item_attunements"
        "\n"
        "    ADD CONSTRAINT item_attunements_broken_world_time_id_fkey FOREIGN KEY (broken_world_time_id) REFERENCES core.world_times(world_time_id) ON DELETE RESTRICT;"
    ),
    (
        "ALTER TABLE ONLY campaign.item_attunements"
        "\n"
        '    ADD CONSTRAINT item_attunements_character_id_fkey FOREIGN KEY (character_id) REFERENCES "character".characters(character_id) ON DELETE CASCADE;'
    ),
    (
        "ALTER TABLE ONLY campaign.item_attunements"
        "\n"
        "    ADD CONSTRAINT item_attunements_item_instance_id_fkey FOREIGN KEY (item_instance_id) REFERENCES world.item_instances(item_instance_id) ON DELETE CASCADE;"
    ),
    (
        "ALTER TABLE ONLY campaign.item_attunements"
        "\n"
        "    ADD CONSTRAINT item_attunements_last_event_id_fkey FOREIGN KEY (last_event_id) REFERENCES narrative.events(event_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.item_attunements"
        "\n"
        "    ADD CONSTRAINT item_attunements_timeline_id_fkey FOREIGN KEY (timeline_id) REFERENCES campaign.timelines(timeline_id) ON DELETE CASCADE;"
    ),
    (
        "ALTER TABLE ONLY campaign.item_state"
        "\n"
        "    ADD CONSTRAINT item_state_item_instance_id_fkey FOREIGN KEY (item_instance_id) REFERENCES world.item_instances(item_instance_id) ON DELETE CASCADE;"
    ),
    (
        "ALTER TABLE ONLY campaign.item_state"
        "\n"
        "    ADD CONSTRAINT item_state_last_event_id_fkey FOREIGN KEY (last_event_id) REFERENCES narrative.events(event_id) ON DELETE SET NULL;"
    ),
    (
        "ALTER TABLE ONLY campaign.item_state"
        "\n"
        "    ADD CONSTRAINT item_state_timeline_id_fkey FOREIGN KEY (timeline_id) REFERENCES campaign.timelines(timeline_id) ON DELETE CASCADE;"
    ),
)
_INDEXES_163 = (
    (
        "CREATE INDEX ix_character_conditions_character_id ON campaign.character_conditions USING btree (character_id);"
    ),
    (
        "CREATE INDEX ix_character_conditions_condition_id ON campaign.character_conditions USING btree (condition_id);"
    ),
    (
        "CREATE INDEX ix_character_conditions_last_event_id ON campaign.character_conditions USING btree (last_event_id) WHERE (last_event_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_character_resources_character_id ON campaign.character_resources USING btree (character_id);"
    ),
    (
        "CREATE INDEX ix_character_resources_last_event_id ON campaign.character_resources USING btree (last_event_id) WHERE (last_event_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_character_resources_resource_definition_id ON campaign.character_resources USING btree (resource_definition_id);"
    ),
    (
        "CREATE INDEX ix_character_state_character_build_id ON campaign.character_state USING btree (character_build_id) WHERE (character_build_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_character_state_character_id ON campaign.character_state USING btree (character_id);"
    ),
    (
        "CREATE INDEX ix_character_state_last_event_id ON campaign.character_state USING btree (last_event_id) WHERE (last_event_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_character_state_transformed_into_id ON campaign.character_state USING btree (transformed_into_id) WHERE (transformed_into_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_inventory_entries_container_id ON campaign.inventory_entries USING btree (container_id) WHERE (container_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_inventory_entries_holder_entity_id ON campaign.inventory_entries USING btree (holder_entity_id) WHERE (holder_entity_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_inventory_entries_item_instance_id ON campaign.inventory_entries USING btree (item_instance_id);"
    ),
    (
        "CREATE INDEX ix_inventory_entries_last_event_id ON campaign.inventory_entries USING btree (last_event_id) WHERE (last_event_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_inventory_entries_location_id ON campaign.inventory_entries USING btree (location_id) WHERE (location_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_inventory_entries_timeline_id ON campaign.inventory_entries USING btree (timeline_id);"
    ),
    (
        "CREATE INDEX ix_item_attunements_attuned_world_time_id ON campaign.item_attunements USING btree (attuned_world_time_id) WHERE (attuned_world_time_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_item_attunements_broken_world_time_id ON campaign.item_attunements USING btree (broken_world_time_id) WHERE (broken_world_time_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_item_attunements_character_id ON campaign.item_attunements USING btree (character_id);"
    ),
    (
        "CREATE INDEX ix_item_attunements_item_instance_id ON campaign.item_attunements USING btree (item_instance_id);"
    ),
    (
        "CREATE INDEX ix_item_attunements_last_event_id ON campaign.item_attunements USING btree (last_event_id) WHERE (last_event_id IS NOT NULL);"
    ),
    (
        "CREATE INDEX ix_item_attunements_timeline_id ON campaign.item_attunements USING btree (timeline_id);"
    ),
    (
        "CREATE INDEX ix_item_state_item_instance_id ON campaign.item_state USING btree (item_instance_id);"
    ),
    (
        "CREATE INDEX ix_item_state_last_event_id ON campaign.item_state USING btree (last_event_id) WHERE (last_event_id IS NOT NULL);"
    ),
    ("CREATE INDEX ix_item_state_timeline_id ON campaign.item_state USING btree (timeline_id);"),
    (
        "CREATE UNIQUE INDEX ux_item_attunements_active_per_item ON campaign.item_attunements USING btree (timeline_id, item_instance_id) WHERE (broken_world_time_id IS NULL);"
    ),
)
_TRIGGERS_163 = (
    (
        "CREATE TRIGGER tr_character_conditions_enforce_event_timeline BEFORE INSERT OR UPDATE ON campaign.character_conditions FOR EACH ROW EXECUTE FUNCTION campaign.enforce_state_event_timeline();"
    ),
    (
        "CREATE TRIGGER tr_character_conditions_enforce_ruleset_allowed BEFORE INSERT OR UPDATE ON campaign.character_conditions FOR EACH ROW EXECUTE FUNCTION campaign.enforce_condition_ruleset_allowed();"
    ),
    (
        "CREATE TRIGGER tr_character_conditions_enforce_world BEFORE INSERT OR UPDATE ON campaign.character_conditions FOR EACH ROW EXECUTE FUNCTION campaign.enforce_character_state_world();"
    ),
    (
        "CREATE TRIGGER tr_character_conditions_legacy_write_block BEFORE INSERT OR UPDATE ON campaign.character_conditions FOR EACH ROW EXECUTE FUNCTION campaign.refuse_legacy_condition_resource_write();"
    ),
    (
        "CREATE TRIGGER tr_character_resources_enforce_event_timeline BEFORE INSERT OR UPDATE ON campaign.character_resources FOR EACH ROW EXECUTE FUNCTION campaign.enforce_state_event_timeline();"
    ),
    (
        "CREATE TRIGGER tr_character_resources_enforce_ruleset_allowed BEFORE INSERT OR UPDATE ON campaign.character_resources FOR EACH ROW EXECUTE FUNCTION campaign.enforce_resource_ruleset_allowed();"
    ),
    (
        "CREATE TRIGGER tr_character_resources_enforce_world BEFORE INSERT OR UPDATE ON campaign.character_resources FOR EACH ROW EXECUTE FUNCTION campaign.enforce_character_state_world();"
    ),
    (
        "CREATE TRIGGER tr_character_resources_legacy_write_block BEFORE INSERT OR UPDATE ON campaign.character_resources FOR EACH ROW EXECUTE FUNCTION campaign.refuse_legacy_condition_resource_write();"
    ),
    (
        "CREATE TRIGGER tr_character_resources_set_updated_at BEFORE UPDATE ON campaign.character_resources FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();"
    ),
    (
        "CREATE TRIGGER tr_character_state_enforce_build_character BEFORE INSERT OR UPDATE ON campaign.character_state FOR EACH ROW EXECUTE FUNCTION campaign.enforce_character_state_build_character();"
    ),
    (
        "CREATE TRIGGER tr_character_state_enforce_event_timeline BEFORE INSERT OR UPDATE ON campaign.character_state FOR EACH ROW EXECUTE FUNCTION campaign.enforce_state_event_timeline();"
    ),
    (
        "CREATE TRIGGER tr_character_state_enforce_transformation_world BEFORE INSERT OR UPDATE ON campaign.character_state FOR EACH ROW EXECUTE FUNCTION campaign.enforce_character_state_transformation_world();"
    ),
    (
        "CREATE TRIGGER tr_character_state_enforce_world BEFORE INSERT OR UPDATE ON campaign.character_state FOR EACH ROW EXECUTE FUNCTION campaign.enforce_character_state_world();"
    ),
    (
        "CREATE TRIGGER tr_character_state_legacy_write_block BEFORE INSERT OR UPDATE ON campaign.character_state FOR EACH ROW EXECUTE FUNCTION campaign.refuse_legacy_character_state_write();"
    ),
    (
        "CREATE TRIGGER tr_character_state_set_updated_at BEFORE UPDATE ON campaign.character_state FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();"
    ),
    (
        "CREATE TRIGGER tr_inventory_entries_enforce_event_timeline BEFORE INSERT OR UPDATE ON campaign.inventory_entries FOR EACH ROW EXECUTE FUNCTION campaign.enforce_state_event_timeline();"
    ),
    (
        "CREATE TRIGGER tr_inventory_entries_enforce_world BEFORE INSERT OR UPDATE ON campaign.inventory_entries FOR EACH ROW EXECUTE FUNCTION campaign.enforce_inventory_entry_world();"
    ),
    (
        "CREATE TRIGGER tr_inventory_entries_set_updated_at BEFORE UPDATE ON campaign.inventory_entries FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();"
    ),
    (
        "CREATE TRIGGER tr_item_attunements_enforce_event_timeline BEFORE INSERT OR UPDATE ON campaign.item_attunements FOR EACH ROW EXECUTE FUNCTION campaign.enforce_state_event_timeline();"
    ),
    (
        "CREATE TRIGGER tr_item_attunements_enforce_world BEFORE INSERT OR UPDATE ON campaign.item_attunements FOR EACH ROW EXECUTE FUNCTION campaign.enforce_item_attunement_world();"
    ),
    (
        "CREATE TRIGGER tr_item_attunements_set_updated_at BEFORE UPDATE ON campaign.item_attunements FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();"
    ),
    (
        "CREATE TRIGGER tr_item_state_enforce_event_timeline BEFORE INSERT OR UPDATE ON campaign.item_state FOR EACH ROW EXECUTE FUNCTION campaign.enforce_state_event_timeline();"
    ),
    (
        "CREATE TRIGGER tr_item_state_enforce_world BEFORE INSERT OR UPDATE ON campaign.item_state FOR EACH ROW EXECUTE FUNCTION campaign.enforce_item_state_world();"
    ),
    (
        "CREATE TRIGGER tr_item_state_set_updated_at BEFORE UPDATE ON campaign.item_state FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();"
    ),
)
_COMMENTS_163 = (
    (
        "COMMENT ON TABLE campaign.character_conditions IS 'Legacy timeline-keyed character conditions (read-only since the G2 cutover, P15-C18). Unread by the application; new writes refused.';"
    ),
    (
        "COMMENT ON COLUMN campaign.character_conditions.last_event_id IS 'The event that produced this row''s current values, when there was one (conventions \u00a713.4). NULL for rows predating this column and for administrative/import-driven changes with no causing event.';"
    ),
    (
        "COMMENT ON TABLE campaign.inventory_entries IS 'Tracks who or what currently possesses an item instance for a timeline \u2014 distinct from who legally owns it (campaign.item_ownership, above), per docs/DOMAIN_MODEL.md \u00a712.4. At most one of holder_entity_id (carried by a character/creature), container_id (stored inside another item), or location_id (lying at a place) is set; zero set means not yet placed. One current row per (timeline, item instance).';"
    ),
    (
        "COMMENT ON TABLE campaign.item_state IS 'Tracks an item instance''s current condition for a timeline (docs/architecture/DATABASE_MODEL.md \u00a717) \u2014 quantity (for stackable items), condition, charges, equipped and destroyed status. Can diverge after a branch and evolve from events, unlike the stable world.item_instances definition row. One current row per (timeline, item instance).';"
    ),
    (
        "COMMENT ON COLUMN campaign.item_state.last_event_id IS 'The event that produced this row''s current values, when there was one (conventions \u00a713.4). NULL for administrative/import-driven changes with no causing event.';"
    ),
    (
        "COMMENT ON TABLE campaign.character_resources IS 'Legacy timeline-keyed character resources (read-only since the G2 cutover, P15-C18). Unread by the application; new writes refused.';"
    ),
    (
        "COMMENT ON COLUMN campaign.character_resources.last_event_id IS 'The event that produced this row''s current values, when there was one (conventions \u00a713.4). NULL for rows predating this column and for administrative/import-driven changes with no causing event.';"
    ),
    (
        "COMMENT ON TABLE campaign.character_state IS 'Legacy timeline-keyed character state (read-only since the G1 cutover, P15-C17). Unread by the application; new writes refused.';"
    ),
    (
        "COMMENT ON COLUMN campaign.character_state.initiative IS 'Set only while the character is in an encounter. NULL otherwise.';"
    ),
    (
        "COMMENT ON COLUMN campaign.character_state.transformed_into_id IS 'The character sheet currently being used instead of this one''s own (a polymorph or similar transformation). NULL means no transformation is active.';"
    ),
    (
        "COMMENT ON COLUMN campaign.character_state.character_build_id IS 'The build this character sheet is currently assembled from on this timeline. NULL if no build has been selected yet. Must belong to this same character (enforced by trigger) \u2014 different timelines may select different builds for the same character after a branch.';"
    ),
    (
        "COMMENT ON COLUMN campaign.character_state.last_event_id IS 'The event that produced this row''s current values, when there was one (conventions \u00a713.4). NULL for rows predating this column and for administrative/import-driven changes with no causing event.';"
    ),
    (
        "COMMENT ON TABLE campaign.item_attunements IS 'A character''s attunement to an item instance on a timeline (docs/DOMAIN_MODEL.md \u00a712.3). broken_world_time_id NULL means the attunement is still active. ux_item_attunements_active_per_item (below) enforces the D&D rule that only one creature may be attuned to a given item at a time; the \"at most 3 items per character\" rule is a command-layer concern (see this revision''s docstring).';"
    ),
)
_GRANTS_163 = (
    ("GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE campaign.character_conditions TO app_read_write;"),
    ("GRANT ALL ON TABLE campaign.character_conditions TO admin_maintenance;"),
    ("GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE campaign.inventory_entries TO app_read_write;"),
    ("GRANT ALL ON TABLE campaign.inventory_entries TO admin_maintenance;"),
    ("GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE campaign.item_state TO app_read_write;"),
    ("GRANT ALL ON TABLE campaign.item_state TO admin_maintenance;"),
    ("GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE campaign.character_resources TO app_read_write;"),
    ("GRANT ALL ON TABLE campaign.character_resources TO admin_maintenance;"),
    ("GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE campaign.character_state TO app_read_write;"),
    ("GRANT ALL ON TABLE campaign.character_state TO admin_maintenance;"),
    ("GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE campaign.item_attunements TO app_read_write;"),
    ("GRANT ALL ON TABLE campaign.item_attunements TO admin_maintenance;"),
)
_VIEW_163 = (
    (
        "CREATE VIEW campaign.character_inventory AS"
        "\n"
        " SELECT ie.timeline_id,"
        "\n"
        "    ie.holder_entity_id AS character_id,"
        "\n"
        "    ii.item_instance_id,"
        "\n"
        "    ii.item_definition_id,"
        "\n"
        "    idf.code AS item_definition_code,"
        "\n"
        "    idf.display_name AS item_display_name,"
        "\n"
        "    ist.quantity,"
        "\n"
        "    ist.condition_percentage,"
        "\n"
        "    ist.is_equipped,"
        "\n"
        "    ist.is_destroyed,"
        "\n"
        "    io.owner_entity_id,"
        "\n"
        "    (NOT (io.owner_entity_id IS DISTINCT FROM ie.holder_entity_id)) AS is_owned_by_holder"
        "\n"
        "   FROM ((((campaign.inventory_entries ie"
        "\n"
        "     JOIN world.item_instances ii ON ((ii.item_instance_id = ie.item_instance_id)))"
        "\n"
        "     JOIN rules.item_definitions idf ON ((idf.item_definition_id = ii.item_definition_id)))"
        "\n"
        "     LEFT JOIN campaign.item_state ist ON (((ist.timeline_id = ie.timeline_id) AND (ist.item_instance_id = ie.item_instance_id))))"
        "\n"
        "     LEFT JOIN campaign.item_ownership io ON (((io.timeline_id = ie.timeline_id) AND (io.item_instance_id = ie.item_instance_id))))"
        "\n"
        "  WHERE (ie.holder_entity_id IS NOT NULL);"
    ),
    (
        "COMMENT ON VIEW campaign.character_inventory IS 'Character-centric read model over campaign.inventory_entries/.item_ownership/.item_state (docs/PLAN.md \u00a712.2) \u2014 every item currently held by a character or creature on a timeline, with its definition, condition, and whether the holder is also the owner. Derived, not authoritative (conventions \u00a722) \u2014 write through inventory_entries/item_ownership/item_state instead.';"
    ),
    ("GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE campaign.character_inventory TO app_read_write;"),
    ("GRANT ALL ON TABLE campaign.character_inventory TO admin_maintenance;"),
)

_RULESET_GUARD_BEFORE = (
    "CREATE OR REPLACE FUNCTION rules.enforce_world_ruleset_still_in_use() RETURNS trigger"
    "\n"
    "    LANGUAGE plpgsql"
    "\n"
    "    AS $$"
    "\n"
    "        DECLARE"
    "\n"
    "            v_is_default             BOOLEAN;"
    "\n"
    "            v_campaign_uses          BOOLEAN;"
    "\n"
    "            v_species_uses           BOOLEAN;"
    "\n"
    "            v_build_uses              BOOLEAN;"
    "\n"
    "            v_condition_uses          BOOLEAN;"
    "\n"
    "            v_resource_uses           BOOLEAN;"
    "\n"
    "            v_language_uses           BOOLEAN;"
    "\n"
    "            v_check_request_uses      BOOLEAN;"
    "\n"
    "            v_area_connection_uses    BOOLEAN;"
    "\n"
    "            v_campaign_condition_uses BOOLEAN;"
    "\n"
    "            v_campaign_resource_uses  BOOLEAN;"
    "\n"
    "        BEGIN"
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1 FROM core.worlds"
    "\n"
    "                WHERE world_id = OLD.world_id AND default_ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_is_default;"
    "\n"
    ""
    "\n"
    "            IF v_is_default THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: it is '"
    "\n"
    "                    'that world''s default (change the world''s default_ruleset_id first)',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1 FROM campaign.campaigns c"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = c.timeline_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = c.ruleset_version_id"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_campaign_uses;"
    "\n"
    ""
    "\n"
    "            IF v_campaign_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one campaign in that world is still pinned to a version of it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM character.characters ch"
    "\n"
    "                JOIN core.entities e ON e.entity_id = ch.character_id"
    "\n"
    "                JOIN rules.species sp ON sp.species_id = ch.species_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = sp.ruleset_version_id"
    "\n"
    "                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_species_uses;"
    "\n"
    ""
    "\n"
    "            IF v_species_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one character in that world has a species from it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM character.character_builds cb"
    "\n"
    "                JOIN core.entities e ON e.entity_id = cb.character_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = cb.ruleset_version_id"
    "\n"
    "                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_build_uses;"
    "\n"
    ""
    "\n"
    "            IF v_build_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one character build in that world is pinned to a version of it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM campaign.character_conditions cc"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = cc.timeline_id"
    "\n"
    "                JOIN rules.conditions co ON co.condition_id = cc.condition_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = co.ruleset_version_id"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_condition_uses;"
    "\n"
    ""
    "\n"
    "            IF v_condition_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one applied character condition in that world uses it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM campaign.character_resources cr"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = cr.timeline_id"
    "\n"
    "                JOIN rules.resource_definitions rd"
    "\n"
    "                    ON rd.resource_definition_id = cr.resource_definition_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = rd.ruleset_version_id"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_resource_uses;"
    "\n"
    ""
    "\n"
    "            IF v_resource_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one tracked character resource in that world uses it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM campaign.campaign_character_conditions ccc"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = ccc.timeline_id"
    "\n"
    "                JOIN rules.conditions co ON co.condition_id = ccc.condition_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = co.ruleset_version_id"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_campaign_condition_uses;"
    "\n"
    ""
    "\n"
    "            IF v_campaign_condition_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one campaign character condition in that world uses it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM campaign.campaign_character_resources ccr"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = ccr.timeline_id"
    "\n"
    "                JOIN rules.resource_definitions rd"
    "\n"
    "                    ON rd.resource_definition_id = ccr.resource_definition_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = rd.ruleset_version_id"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_campaign_resource_uses;"
    "\n"
    ""
    "\n"
    "            IF v_campaign_resource_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one campaign character resource in that world uses it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM character.character_languages cl"
    "\n"
    "                JOIN core.entities e ON e.entity_id = cl.character_id"
    "\n"
    "                JOIN rules.languages la ON la.language_id = cl.language_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = la.ruleset_version_id"
    "\n"
    "                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_language_uses;"
    "\n"
    ""
    "\n"
    "            IF v_language_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one character in that world has a language from it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM interaction.check_requests creq"
    "\n"
    "                JOIN interaction.actions a ON a.action_id = creq.action_id"
    "\n"
    "                JOIN interaction.interactions i ON i.interaction_id = a.interaction_id"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = i.timeline_id"
    "\n"
    "                LEFT JOIN rules.abilities ab ON ab.ability_id = creq.ability_id"
    "\n"
    "                LEFT JOIN rules.skills sk ON sk.skill_id = creq.skill_id"
    "\n"
    "                JOIN rules.ruleset_versions rv"
    "\n"
    "                    ON rv.ruleset_version_id = COALESCE(ab.ruleset_version_id, sk.ruleset_version_id)"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_check_request_uses;"
    "\n"
    ""
    "\n"
    "            IF v_check_request_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one interaction check request in that world requires an '"
    "\n"
    "                    'ability or skill from it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM world.area_connections ac"
    "\n"
    "                JOIN core.entities e ON e.entity_id = ac.from_dungeon_area_id"
    "\n"
    "                LEFT JOIN rules.abilities ab ON ab.ability_id = ac.required_ability_id"
    "\n"
    "                LEFT JOIN rules.skills sk ON sk.skill_id = ac.required_skill_id"
    "\n"
    "                JOIN rules.ruleset_versions rv"
    "\n"
    "                    ON rv.ruleset_version_id = COALESCE(ab.ruleset_version_id, sk.ruleset_version_id)"
    "\n"
    "                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_area_connection_uses;"
    "\n"
    ""
    "\n"
    "            IF v_area_connection_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one conditional route in that world requires an ability or '"
    "\n"
    "                    'skill from it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            IF TG_OP = 'DELETE' THEN"
    "\n"
    "                RETURN OLD;"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            RETURN NEW;"
    "\n"
    "        END;"
    "\n"
    "        $$;"
)
_RULESET_GUARD_AFTER = (
    "CREATE OR REPLACE FUNCTION rules.enforce_world_ruleset_still_in_use() RETURNS trigger"
    "\n"
    "    LANGUAGE plpgsql"
    "\n"
    "    AS $$"
    "\n"
    "        DECLARE"
    "\n"
    "            v_is_default             BOOLEAN;"
    "\n"
    "            v_campaign_uses          BOOLEAN;"
    "\n"
    "            v_species_uses           BOOLEAN;"
    "\n"
    "            v_build_uses              BOOLEAN;"
    "\n"
    "            v_language_uses           BOOLEAN;"
    "\n"
    "            v_check_request_uses      BOOLEAN;"
    "\n"
    "            v_area_connection_uses    BOOLEAN;"
    "\n"
    "            v_campaign_condition_uses BOOLEAN;"
    "\n"
    "            v_campaign_resource_uses  BOOLEAN;"
    "\n"
    "        BEGIN"
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1 FROM core.worlds"
    "\n"
    "                WHERE world_id = OLD.world_id AND default_ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_is_default;"
    "\n"
    ""
    "\n"
    "            IF v_is_default THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: it is '"
    "\n"
    "                    'that world''s default (change the world''s default_ruleset_id first)',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1 FROM campaign.campaigns c"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = c.timeline_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = c.ruleset_version_id"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_campaign_uses;"
    "\n"
    ""
    "\n"
    "            IF v_campaign_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one campaign in that world is still pinned to a version of it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM character.characters ch"
    "\n"
    "                JOIN core.entities e ON e.entity_id = ch.character_id"
    "\n"
    "                JOIN rules.species sp ON sp.species_id = ch.species_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = sp.ruleset_version_id"
    "\n"
    "                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_species_uses;"
    "\n"
    ""
    "\n"
    "            IF v_species_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one character in that world has a species from it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM character.character_builds cb"
    "\n"
    "                JOIN core.entities e ON e.entity_id = cb.character_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = cb.ruleset_version_id"
    "\n"
    "                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_build_uses;"
    "\n"
    ""
    "\n"
    "            IF v_build_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one character build in that world is pinned to a version of it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM campaign.campaign_character_conditions ccc"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = ccc.timeline_id"
    "\n"
    "                JOIN rules.conditions co ON co.condition_id = ccc.condition_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = co.ruleset_version_id"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_campaign_condition_uses;"
    "\n"
    ""
    "\n"
    "            IF v_campaign_condition_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one campaign character condition in that world uses it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM campaign.campaign_character_resources ccr"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = ccr.timeline_id"
    "\n"
    "                JOIN rules.resource_definitions rd"
    "\n"
    "                    ON rd.resource_definition_id = ccr.resource_definition_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = rd.ruleset_version_id"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_campaign_resource_uses;"
    "\n"
    ""
    "\n"
    "            IF v_campaign_resource_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one campaign character resource in that world uses it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM character.character_languages cl"
    "\n"
    "                JOIN core.entities e ON e.entity_id = cl.character_id"
    "\n"
    "                JOIN rules.languages la ON la.language_id = cl.language_id"
    "\n"
    "                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = la.ruleset_version_id"
    "\n"
    "                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_language_uses;"
    "\n"
    ""
    "\n"
    "            IF v_language_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one character in that world has a language from it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM interaction.check_requests creq"
    "\n"
    "                JOIN interaction.actions a ON a.action_id = creq.action_id"
    "\n"
    "                JOIN interaction.interactions i ON i.interaction_id = a.interaction_id"
    "\n"
    "                JOIN campaign.timelines t ON t.timeline_id = i.timeline_id"
    "\n"
    "                LEFT JOIN rules.abilities ab ON ab.ability_id = creq.ability_id"
    "\n"
    "                LEFT JOIN rules.skills sk ON sk.skill_id = creq.skill_id"
    "\n"
    "                JOIN rules.ruleset_versions rv"
    "\n"
    "                    ON rv.ruleset_version_id = COALESCE(ab.ruleset_version_id, sk.ruleset_version_id)"
    "\n"
    "                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_check_request_uses;"
    "\n"
    ""
    "\n"
    "            IF v_check_request_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one interaction check request in that world requires an '"
    "\n"
    "                    'ability or skill from it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            SELECT EXISTS ("
    "\n"
    "                SELECT 1"
    "\n"
    "                FROM world.area_connections ac"
    "\n"
    "                JOIN core.entities e ON e.entity_id = ac.from_dungeon_area_id"
    "\n"
    "                LEFT JOIN rules.abilities ab ON ab.ability_id = ac.required_ability_id"
    "\n"
    "                LEFT JOIN rules.skills sk ON sk.skill_id = ac.required_skill_id"
    "\n"
    "                JOIN rules.ruleset_versions rv"
    "\n"
    "                    ON rv.ruleset_version_id = COALESCE(ab.ruleset_version_id, sk.ruleset_version_id)"
    "\n"
    "                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id"
    "\n"
    "            ) INTO v_area_connection_uses;"
    "\n"
    ""
    "\n"
    "            IF v_area_connection_uses THEN"
    "\n"
    "                RAISE EXCEPTION"
    "\n"
    "                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '"
    "\n"
    "                    'least one conditional route in that world requires an ability or '"
    "\n"
    "                    'skill from it',"
    "\n"
    "                    OLD.ruleset_id, OLD.world_id"
    "\n"
    "                    USING ERRCODE = 'integrity_constraint_violation';"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            IF TG_OP = 'DELETE' THEN"
    "\n"
    "                RETURN OLD;"
    "\n"
    "            END IF;"
    "\n"
    ""
    "\n"
    "            RETURN NEW;"
    "\n"
    "        END;"
    "\n"
    "        $$;"
)

_RULESET_GUARD_COMMENT_BEFORE = "COMMENT ON FUNCTION rules.enforce_world_ruleset_still_in_use() IS 'Rejects removing (or repointing) a world_rulesets association while the world''s default_ruleset_id, a campaign, a character species, a character build, an applied condition, a tracked resource, a campaign character condition or resource (revision 157), a character language, an interaction check request, or a conditional route''s check requirement in that world still depends on it. Returns NEW on a permitted UPDATE and OLD on a permitted DELETE.';"
_RULESET_GUARD_COMMENT_AFTER = "COMMENT ON FUNCTION rules.enforce_world_ruleset_still_in_use() IS 'Rejects removing (or repointing) a world_rulesets association while the world''s default_ruleset_id, a campaign, a character species, a character build, a campaign character condition or resource (revision 157), a character language, an interaction check request, or a conditional route''s check requirement in that world still depends on it. Returns NEW on a permitted UPDATE and OLD on a permitted DELETE.';"

# (object kind, name, comment before, comment after) for every comment that named a dropped table or said "staged".
_COMMENTS = (
    (
        "TABLE",
        "world.item_instances",
        "A particular object in the world (docs/DOMAIN_MODEL.md \u00a712.2) \u2014 a named legendary sword, a specific healing potion in a chest. Entity-rooted: title, summary, canon status, and source are inherited from core.entities. item_definition_id is the reusable mechanical definition this is an example of. Current location, possessor, owner, condition, charges, and equipped state are timeline state (campaign.item_state/.item_ownership/.inventory_entries, below), not columns here \u2014 the same definition/state split world.organizations draws against campaign.organization_state.",
        "A particular object in the world (docs/DOMAIN_MODEL.md \u00a712.2) \u2014 a named legendary sword, a specific healing potion in a chest. Entity-rooted: title, summary, canon status, and source are inherited from core.entities. item_definition_id is the reusable mechanical definition this is an example of. Current location, possessor, owner, condition, charges, and equipped state are campaign state (campaign.campaign_item_state and campaign.campaign_inventory_entries, with the shared campaign.item_ownership), not columns here \u2014 the same definition/state split world.organizations draws against campaign.organization_state.",
    ),
    (
        "TABLE",
        "world.item_containers",
        "Marks an item instance as capable of holding other items (a backpack, a quiver, a chest) \u2014 a 1:1 extension of world.item_instances, not every item is a container, and not a second core.entity_types subtype (docs/DOMAIN_MODEL.md \u00a712). capacity_weight/capacity_items are optional mechanical limits. campaign.inventory_entries.container_id (below) references this table for items currently stored inside one.",
        "Marks an item instance as capable of holding other items (a backpack, a quiver, a chest) \u2014 a 1:1 extension of world.item_instances, not every item is a container, and not a second core.entity_types subtype (docs/DOMAIN_MODEL.md \u00a712). capacity_weight/capacity_items are optional mechanical limits. campaign.campaign_inventory_entries.container_id references this table for items currently stored inside one.",
    ),
    (
        "TABLE",
        "campaign.item_ownership",
        "Tracks an item instance's current legal owner for a timeline \u2014 distinct from who currently possesses it (campaign.inventory_entries, below), per docs/DOMAIN_MODEL.md \u00a712.4. owner_entity_id NULL means unowned/unclaimed (loose treasure). One current row per (timeline, item instance).",
        "Tracks an item instance's current legal owner for a timeline \u2014 distinct from who currently possesses it (campaign.campaign_inventory_entries), per docs/DOMAIN_MODEL.md \u00a712.4. owner_entity_id NULL means unowned/unclaimed (loose treasure). One current row per (timeline, item instance).",
    ),
    (
        "TABLE",
        "rules.conditions",
        "A status a character can be under (poisoned, prone, ...). Definitions only \u2014 campaign.character_conditions tracks who currently has one.",
        "A status a character can be under (poisoned, prone, ...). Definitions only \u2014 campaign.campaign_character_conditions tracks who currently has one.",
    ),
    (
        "TABLE",
        "rules.resource_definitions",
        "A depletable/rechargeable resource kind (spell slot, ki point, rage use, ...). Definitions only \u2014 campaign.character_resources tracks current and maximum amounts.",
        "A depletable/rechargeable resource kind (spell slot, ki point, rage use, ...). Definitions only \u2014 campaign.campaign_character_resources tracks current and maximum amounts.",
    ),
    (
        "TABLE",
        '"character".character_builds',
        "A versioned mechanical snapshot of a character, pinned to one ruleset version. Ability scores, class levels, proficiencies, features, and spellcasting all belong to a build, not directly to the character, so re-leveling or rebuilding does not erase the prior build's history. Which build is active on a given timeline is timeline state (campaign.character_state.character_build_id), not a property of the build itself \u2014 a character may use different builds on different timelines after a branch.",
        "A versioned mechanical snapshot of a character, pinned to one ruleset version. Ability scores, class levels, proficiencies, features, and spellcasting all belong to a build, not directly to the character, so re-leveling or rebuilding does not erase the prior build's history. Which build is active on a given timeline is timeline state (campaign.campaign_character_state.character_build_id), not a property of the build itself \u2014 a character may use different builds on different timelines after a branch.",
    ),
    (
        "TABLE",
        "campaign.campaign_item_state",
        "An item instance's mechanical state in one campaign (ADR 0021 OD-1): quantity, condition, charges, equipped and destroyed. One row per (campaign, item instance); no row means the definition's defaults in that campaign. Staged (P15-C15); not read or written by the application until the G1/G2/G3 cutover.",
        "An item instance's mechanical state in one campaign (ADR 0021 OD-1): quantity, condition, charges, equipped and destroyed. One row per (campaign, item instance); no row means the definition's defaults in that campaign. Live G3 storage since the cutover (P15-C19).",
    ),
    (
        "TABLE",
        "campaign.campaign_inventory_entries",
        "Who or what possesses an item instance in one campaign (ADR 0021 OD-1, OD-22). At most one of holder_entity_id, container_id and location_id is set. One row per (campaign, item instance); no row means unheld, with no recorded place in that campaign. Legal ownership stays shared timeline narrative (campaign.item_ownership, OD-20). Staged (P15-C15); not read or written by the application until the G1/G2/G3 cutover.",
        "Who or what possesses an item instance in one campaign (ADR 0021 OD-1, OD-22). At most one of holder_entity_id, container_id and location_id is set. One row per (campaign, item instance); no row means unheld, with no recorded place in that campaign. Legal ownership stays shared timeline narrative (campaign.item_ownership, OD-20). Live G3 storage since the cutover (P15-C19).",
    ),
    (
        "TABLE",
        "campaign.campaign_item_attunements",
        "A character's attunement to an item instance in one campaign (ADR 0021 OD-1). broken_world_time_id NULL means the attunement is open; at most one open attunement per (campaign, item instance). The per-(campaign, character) limit is a command rule. Staged (P15-C15); not read or written by the application until the G1/G2/G3 cutover.",
        "A character's attunement to an item instance in one campaign (ADR 0021 OD-1). broken_world_time_id NULL means the attunement is open; at most one open attunement per (campaign, item instance). The per-(campaign, character) limit is a command rule. Live G3 storage since the cutover (P15-C19).",
    ),
    (
        "COLUMN",
        "world.area_connections.condition_description",
        'Free-text description of what the condition is (e.g. "requires the brass key" or "only open while the beacon is lit"). Required when is_conditional is true, and must contain at least one non-whitespace character \u2014 space, tab, newline, and carriage-return-only values are all treated as blank and rejected (ck_area_connections_conditional_description_paired). Must be NULL when is_conditional is false. Not yet machine-evaluable \u2014 same placeholder shape as campaign.character_conditions.source_description.',
        'Free-text description of what the condition is (e.g. "requires the brass key" or "only open while the beacon is lit"). Required when is_conditional is true, and must contain at least one non-whitespace character \u2014 space, tab, newline, and carriage-return-only values are all treated as blank and rejected (ck_area_connections_conditional_description_paired). Must be NULL when is_conditional is false. Not yet machine-evaluable \u2014 same placeholder shape as campaign.campaign_character_conditions.source_description.',
    ),
    (
        "FUNCTION",
        "campaign.enforce_character_state_build_character()",
        "Keeps campaign.character_state.character_build_id pointed at a build belonging to the same character as the state row.",
        "Keeps campaign.campaign_character_state.character_build_id pointed at a build belonging to the same character as the state row.",
    ),
    (
        "FUNCTION",
        "campaign.enforce_item_state_world()",
        "Same-world guard for campaign.item_state (conventions \u00a79.5).",
        "Same-world guard for campaign.campaign_item_state (conventions \u00a79.5).",
    ),
    (
        "FUNCTION",
        "campaign.enforce_inventory_entry_world()",
        "Same-world guard for campaign.inventory_entries: item instance, and whichever of holder_entity_id/container_id/location_id is set, must all belong to the same world as the timeline (conventions \u00a79.5).",
        "Same-world guard for campaign.campaign_inventory_entries: item instance, and whichever of holder_entity_id/container_id/location_id is set, must all belong to the same world as the timeline (conventions \u00a79.5).",
    ),
    (
        "FUNCTION",
        "campaign.enforce_campaign_item_attunement_world()",
        "Same-world guard for campaign.campaign_item_attunements plus broken-after-attuned ordering (P15-C15; mirrors campaign.enforce_item_attunement_world(), which names the legacy primary key). Staged (P15-C15); not read or written by the application until the G1/G2/G3 cutover.",
        "Same-world guard for campaign.campaign_item_attunements plus broken-after-attuned ordering (P15-C15). Live G3 storage since the cutover (P15-C19).",
    ),
    (
        "FUNCTION",
        "campaign.enforce_campaign_state_event_campaign()",
        "E1 for the campaign-keyed state tables (P15-C15): a non-NULL last_event_id must name an event whose campaign_id and timeline_id equal the row's. A campaign-less event, or another campaign's event on the same timeline, is refused. Stricter than campaign.enforce_state_event_timeline(). Staged (P15-C15); not read or written by the application until the G1/G2/G3 cutover.",
        "E1 for the campaign-keyed state tables (P15-C15): a non-NULL last_event_id must name an event whose campaign_id and timeline_id equal the row's. A campaign-less event, or another campaign's event on the same timeline, is refused. Stricter than campaign.enforce_state_event_timeline(). Live since the G1, G2 and G3 cutovers (P15-C17, P15-C18, P15-C19).",
    ),
)


def _exec(statement: str) -> None:
    """Send one statement as written: no SQLAlchemy bind parsing, and a literal % doubled for the driver."""
    op.get_bind().exec_driver_sql(statement.replace("%", "%%"))


def _run(statements: tuple[str, ...]) -> None:
    for statement in statements:
        _exec(statement)


def _set_comments(index: int) -> None:
    for kind, name, *texts in _COMMENTS:
        literal = texts[index].replace("'", "''")
        _exec(f"COMMENT ON {kind} {name} IS '{literal}'")


def upgrade() -> None:
    _exec(_RULESET_GUARD_AFTER)
    _exec(_RULESET_GUARD_COMMENT_AFTER)
    # The view first, explicitly: it reads two of the tables, and CASCADE is never used (conventions 25.3).
    op.execute("DROP VIEW campaign.character_inventory;")
    for table in _RETIRED_TABLES:
        op.execute(f"DROP TABLE {table};")
    for function in _LEGACY_FUNCTIONS:
        op.execute(f"DROP FUNCTION {function};")
    _set_comments(1)


def downgrade() -> None:
    _run(_FUNCTIONS_163)
    _run(_FUNCTION_COMMENTS_163)
    _run(_TABLES_163)
    _run(_CONSTRAINTS_163)
    _run(_INDEXES_163)
    _run(_TRIGGERS_163)
    _run(_COMMENTS_163)
    _run(_GRANTS_163)
    _run(_VIEW_163)
    _exec(_RULESET_GUARD_BEFORE)
    _exec(_RULESET_GUARD_COMMENT_BEFORE)
    _set_comments(0)
