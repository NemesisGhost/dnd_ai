"""Stage the empty campaign-keyed character-state tables

Revision ID: 157_campaign_character_state
Revises: 156_portrayal_character_key
Create Date: 2026-12-03 21:00:00.000000

Purpose:
    P15-C15-S01-T01 (docs/delivery/p15-c15-campaign-state-staging-plan.md sections 3 and 5.1; ADR 0021 sections
    3.2, 3.4 and 3.9, amendment A-1 and section 4.9). Mechanical character state is kept per campaign (OD-1): two
    campaigns on one timeline hold their own hit points, conditions and resources for one character. This revision
    stages the three campaign-keyed tables EMPTY. Nothing reads or writes them until the G1 (P15-C17) and G2
    (P15-C18) cutovers; every runtime path keeps using the legacy timeline tables. Under A-1 no legacy row is
    converted, copied or inferred.

Forward migration:
    1. Adds `ux_campaigns_campaign_timeline` UNIQUE (campaign_id, timeline_id) on campaign.campaigns, the target of
       the K1 composite foreign keys. `campaigns.timeline_id` is already immutable (revision 030), so a row's
       denormalized timeline can never drift from its campaign's.
    2. Creates the platform lookup `campaign.mechanical_state_origins` (DATABASE_CONVENTIONS section 11), seeded by
       idempotent INSERT with `initialized` only. The OD-21 origins arrive with transfer enablement.
    3. Creates `campaign.campaign_character_state`, `campaign.campaign_character_conditions` and
       `campaign.campaign_character_resources`, mirroring the legacy columns, domains and checks, keyed by campaign:
       - K1: (campaign_id, timeline_id) references campaign.campaigns (campaign_id, timeline_id) ON DELETE RESTRICT.
       - K2: campaign_id, timeline_id and the subject key are immutable (core.enforce_immutable_columns, revision
         033's generic guard).
       - W1: the character and the transformation target belong to the campaign's world. Reuses
         campaign.enforce_character_state_world() and campaign.enforce_character_state_transformation_world(),
         whose bodies read only NEW.timeline_id, NEW.character_id and NEW.transformed_into_id.
       - B1: the build belongs to the same character. Reuses campaign.enforce_character_state_build_character(),
         whose body reads only NEW.character_build_id and NEW.character_id.
       - V1 (new functions): a condition or resource definition belongs to the campaign's pinned ruleset version.
       - E1 (new function): a non-NULL last_event_id names an event of this campaign and timeline.
       - F1: every reference is ON DELETE RESTRICT except last_event_id (SET NULL, as legacy); every foreign key is
         indexed.
    4. Replaces rules.enforce_world_ruleset_still_in_use() (V2): revision 068's body plus EXISTS checks over the
       campaign condition and resource tables, so a world cannot drop a ruleset family that campaign rows still use.
    5. Grants: the three tables take the campaign schema's default privileges (app_read_write SELECT, INSERT,
       UPDATE, DELETE). The lookup is read-only to app_read_write, as character.build_scopes.

Rollback:
    Refuses, naming the table, while any of the three tables holds a row. Otherwise restores revision 068's guard
    body and comment exactly, then drops the tables, the new functions, the lookup and the unique constraint.

Data implications:
    One lookup row. No existing row is read, converted, written or changed. The revision upgrades any database at
    156, including one holding legacy state.

Locking considerations:
    Adding the unique constraint builds an index on campaign.campaigns under SHARE lock (a short block on campaign
    writes; the table is small). The new foreign keys take SHARE ROW EXCLUSIVE briefly on their referenced tables.
    Replacing the guard function takes no table lock.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "157_campaign_character_state"
down_revision = "156_portrayal_character_key"
branch_labels = None
depends_on = None

_LOOKUP = "campaign.mechanical_state_origins"
_STATE = "campaign.campaign_character_state"
_CONDITIONS = "campaign.campaign_character_conditions"
_RESOURCES = "campaign.campaign_character_resources"
_TABLES = (_STATE, _CONDITIONS, _RESOURCES)

_STAGED = "Staged (P15-C15); not read or written by the application until the G1/G2/G3 cutover."

_ORIGINS = (
    (
        "initialized",
        "Initialized",
        "Created by initialize_character_state in the route campaign.",
    ),
)

_LOOKUP_COMMENT = (
    "How a campaign-keyed mechanical state row came to exist (ADR 0021 section 3.2, P15-C15). Seeded with "
    "initialized only; the OD-21 lineage and copy origins arrive with transfer enablement."
)
_LOOKUP_CODE_COMMENT = (
    "Stable machine-readable identifier. Application logic may reference "
    "codes, but foreign keys use IDs (conventions §11.1)."
)
_LAST_EVENT_COMMENT = (
    "The event of this campaign that produced this row's current values, when there was one "
    "(conventions §13.4 and §13.6). NULL for administrative changes with no causing event."
)
_TIMELINE_COMMENT = (
    "Denormalized from the campaign: always equal to campaign.campaigns.timeline_id (the composite "
    "foreign key on (campaign_id, timeline_id))."
)
_STATE_COMMENT = (
    "Current combat/vitals state for a character in one campaign (ADR 0021 OD-1): HP, exhaustion, "
    "death saves, initiative, the transformed form and the active build. One row per (campaign, "
    "character); no row means uninitialized in that campaign. " + _STAGED
)
_CONDITIONS_COMMENT = (
    "A condition currently active on a character in one campaign (ADR 0021 OD-1). The row set for "
    "(campaign, character) is authoritative; no rows means no conditions. " + _STAGED
)
_RESOURCES_COMMENT = (
    "Current and maximum amount of a tracked resource for a character in one campaign (ADR 0021 "
    "OD-1). No row means not tracked. " + _STAGED
)
_BUILD_COMMENT = (
    "The build the character sheet is assembled from in this campaign. NULL means explicitly no "
    "active build. Must belong to this same character (enforced by trigger)."
)
_TRANSFORMED_COMMENT = (
    "The character sheet currently used instead of this one's own (a polymorph or similar "
    "transformation) in this campaign. NULL means no transformation is active."
)
_INITIATIVE_COMMENT = "Set only while the character is in an encounter. NULL otherwise."
_ORIGIN_COMMENT = "How this row came to exist (campaign.mechanical_state_origins)."

# Revision 068's body of rules.enforce_world_ruleset_still_in_use(), restored verbatim by the downgrade. The V2
# upgrade body is derived from it by inserting the two campaign checks; the asserts below fail loudly at import if
# an anchor no longer matches exactly once.
_GUARD_068 = """
        CREATE OR REPLACE FUNCTION rules.enforce_world_ruleset_still_in_use()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
            v_is_default             BOOLEAN;
            v_campaign_uses          BOOLEAN;
            v_species_uses           BOOLEAN;
            v_build_uses              BOOLEAN;
            v_condition_uses          BOOLEAN;
            v_resource_uses           BOOLEAN;
            v_language_uses           BOOLEAN;
            v_check_request_uses      BOOLEAN;
            v_area_connection_uses    BOOLEAN;
        BEGIN
            SELECT EXISTS (
                SELECT 1 FROM core.worlds
                WHERE world_id = OLD.world_id AND default_ruleset_id = OLD.ruleset_id
            ) INTO v_is_default;

            IF v_is_default THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: it is '
                    'that world''s default (change the world''s default_ruleset_id first)',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1 FROM campaign.campaigns c
                JOIN campaign.timelines t ON t.timeline_id = c.timeline_id
                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = c.ruleset_version_id
                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_campaign_uses;

            IF v_campaign_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one campaign in that world is still pinned to a version of it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM character.characters ch
                JOIN core.entities e ON e.entity_id = ch.character_id
                JOIN rules.species sp ON sp.species_id = ch.species_id
                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = sp.ruleset_version_id
                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_species_uses;

            IF v_species_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one character in that world has a species from it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM character.character_builds cb
                JOIN core.entities e ON e.entity_id = cb.character_id
                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = cb.ruleset_version_id
                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_build_uses;

            IF v_build_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one character build in that world is pinned to a version of it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM campaign.character_conditions cc
                JOIN campaign.timelines t ON t.timeline_id = cc.timeline_id
                JOIN rules.conditions co ON co.condition_id = cc.condition_id
                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = co.ruleset_version_id
                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_condition_uses;

            IF v_condition_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one applied character condition in that world uses it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM campaign.character_resources cr
                JOIN campaign.timelines t ON t.timeline_id = cr.timeline_id
                JOIN rules.resource_definitions rd
                    ON rd.resource_definition_id = cr.resource_definition_id
                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = rd.ruleset_version_id
                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_resource_uses;

            IF v_resource_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one tracked character resource in that world uses it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM character.character_languages cl
                JOIN core.entities e ON e.entity_id = cl.character_id
                JOIN rules.languages la ON la.language_id = cl.language_id
                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = la.ruleset_version_id
                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_language_uses;

            IF v_language_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one character in that world has a language from it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM interaction.check_requests creq
                JOIN interaction.actions a ON a.action_id = creq.action_id
                JOIN interaction.interactions i ON i.interaction_id = a.interaction_id
                JOIN campaign.timelines t ON t.timeline_id = i.timeline_id
                LEFT JOIN rules.abilities ab ON ab.ability_id = creq.ability_id
                LEFT JOIN rules.skills sk ON sk.skill_id = creq.skill_id
                JOIN rules.ruleset_versions rv
                    ON rv.ruleset_version_id = COALESCE(ab.ruleset_version_id, sk.ruleset_version_id)
                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_check_request_uses;

            IF v_check_request_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one interaction check request in that world requires an '
                    'ability or skill from it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM world.area_connections ac
                JOIN core.entities e ON e.entity_id = ac.from_dungeon_area_id
                LEFT JOIN rules.abilities ab ON ab.ability_id = ac.required_ability_id
                LEFT JOIN rules.skills sk ON sk.skill_id = ac.required_skill_id
                JOIN rules.ruleset_versions rv
                    ON rv.ruleset_version_id = COALESCE(ab.ruleset_version_id, sk.ruleset_version_id)
                WHERE e.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_area_connection_uses;

            IF v_area_connection_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one conditional route in that world requires an ability or '
                    'skill from it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;

            RETURN NEW;
        END;
        $$;
    """

_GUARD_068_COMMENT = """
        COMMENT ON FUNCTION rules.enforce_world_ruleset_still_in_use() IS
        'Rejects removing (or repointing) a world_rulesets association while the world''s '
        'default_ruleset_id, a campaign, a character species, a character build, an '
        'applied condition, a tracked resource, a character language, an interaction '
        'check request, or a conditional route''s check requirement in that world still '
        'depends on it. Returns NEW on a permitted UPDATE and OLD on a permitted DELETE.';
    """

_DECLARE_ANCHOR = "            v_area_connection_uses    BOOLEAN;\n"
_DECLARE_ADDED = (
    "            v_campaign_condition_uses BOOLEAN;\n"
    "            v_campaign_resource_uses  BOOLEAN;\n"
)
_CHECK_ANCHOR = "            SELECT EXISTS (\n                SELECT 1\n                FROM character.character_languages cl\n"
_CHECK_ADDED = """            SELECT EXISTS (
                SELECT 1
                FROM campaign.campaign_character_conditions ccc
                JOIN campaign.timelines t ON t.timeline_id = ccc.timeline_id
                JOIN rules.conditions co ON co.condition_id = ccc.condition_id
                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = co.ruleset_version_id
                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_campaign_condition_uses;

            IF v_campaign_condition_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one campaign character condition in that world uses it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM campaign.campaign_character_resources ccr
                JOIN campaign.timelines t ON t.timeline_id = ccr.timeline_id
                JOIN rules.resource_definitions rd
                    ON rd.resource_definition_id = ccr.resource_definition_id
                JOIN rules.ruleset_versions rv ON rv.ruleset_version_id = rd.ruleset_version_id
                WHERE t.world_id = OLD.world_id AND rv.ruleset_id = OLD.ruleset_id
            ) INTO v_campaign_resource_uses;

            IF v_campaign_resource_uses THEN
                RAISE EXCEPTION
                    'Ruleset % cannot be removed from world %''s allowed rulesets: at '
                    'least one campaign character resource in that world uses it',
                    OLD.ruleset_id, OLD.world_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

"""
assert _GUARD_068.count(_DECLARE_ANCHOR) == 1
assert _GUARD_068.count(_CHECK_ANCHOR) == 1
_GUARD_157 = _GUARD_068.replace(_DECLARE_ANCHOR, _DECLARE_ANCHOR + _DECLARE_ADDED).replace(
    _CHECK_ANCHOR, _CHECK_ADDED + _CHECK_ANCHOR
)

_GUARD_157_COMMENT = """
        COMMENT ON FUNCTION rules.enforce_world_ruleset_still_in_use() IS
        'Rejects removing (or repointing) a world_rulesets association while the world''s '
        'default_ruleset_id, a campaign, a character species, a character build, an '
        'applied condition, a tracked resource, a campaign character condition or resource '
        '(revision 157), a character language, an interaction check request, or a conditional '
        'route''s check requirement in that world still depends on it. Returns NEW on a '
        'permitted UPDATE and OLD on a permitted DELETE.';
    """

_NEW_FUNCTIONS = (
    "campaign.enforce_campaign_state_event_campaign()",
    "campaign.enforce_campaign_condition_pinned_version()",
    "campaign.enforce_campaign_resource_pinned_version()",
)


def _quote(value: str) -> str:
    return value.replace("'", "''")


def _comment(kind: str, target: str, value: str) -> None:
    op.execute(f"COMMENT ON {kind} {target} IS '{_quote(value)}';")


def upgrade() -> None:
    """Apply the migration."""
    # --- K1's target --------------------------------------------------------------------------------
    op.execute("""
        ALTER TABLE campaign.campaigns
            ADD CONSTRAINT ux_campaigns_campaign_timeline UNIQUE (campaign_id, timeline_id);
    """)

    # --- the lookup ---------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_LOOKUP} (
            mechanical_state_origin_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code         TEXT NOT NULL,
            display_name TEXT NOT NULL,
            description  TEXT,
            sort_order   core.nonnegative_integer NOT NULL DEFAULT 0,
            is_active    BOOLEAN NOT NULL DEFAULT true,
            created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ux_mechanical_state_origins_code UNIQUE (code),
            CONSTRAINT ck_mechanical_state_origins_code_length CHECK (char_length(code) <= 100),
            CONSTRAINT ck_mechanical_state_origins_code_format CHECK (code ~ '^[a-z][a-z0-9_]*$')
        );
    """)
    _comment("TABLE", _LOOKUP, _LOOKUP_COMMENT)
    _comment("COLUMN", f"{_LOOKUP}.code", _LOOKUP_CODE_COMMENT)
    op.execute(f"""
        CREATE TRIGGER tr_mechanical_state_origins_set_updated_at
        BEFORE UPDATE ON {_LOOKUP}
        FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();
    """)
    for index, (code, display_name, description) in enumerate(_ORIGINS, start=1):
        op.execute(f"""
            INSERT INTO {_LOOKUP} (code, display_name, description, sort_order)
            VALUES ('{code}', '{_quote(display_name)}', '{_quote(description)}', {index * 10})
            ON CONFLICT (code) DO NOTHING;
        """)

    # --- character core -----------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_STATE} (
            campaign_id            UUID NOT NULL,
            timeline_id            UUID NOT NULL,
            character_id           UUID NOT NULL
                                   REFERENCES character.characters(character_id) ON DELETE RESTRICT,
            current_hit_points     INTEGER NOT NULL,
            maximum_hit_points     core.nonnegative_integer NOT NULL,
            temporary_hit_points   core.nonnegative_integer NOT NULL DEFAULT 0,
            exhaustion_level       core.nonnegative_integer NOT NULL DEFAULT 0,
            death_save_successes   core.nonnegative_integer NOT NULL DEFAULT 0,
            death_save_failures    core.nonnegative_integer NOT NULL DEFAULT 0,
            initiative             INTEGER,
            transformed_into_id    UUID
                                   REFERENCES character.characters(character_id) ON DELETE RESTRICT,
            character_build_id     UUID
                                   REFERENCES character.character_builds(character_build_id) ON DELETE RESTRICT,
            origin_id              UUID NOT NULL
                                   REFERENCES {_LOOKUP}(mechanical_state_origin_id) ON DELETE RESTRICT,
            created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_event_id          UUID
                                   REFERENCES narrative.events(event_id) ON DELETE SET NULL,
            CONSTRAINT pk_campaign_character_state PRIMARY KEY (campaign_id, character_id),
            CONSTRAINT fk_campaign_character_state_campaign_timeline
                FOREIGN KEY (campaign_id, timeline_id)
                REFERENCES campaign.campaigns (campaign_id, timeline_id) ON DELETE RESTRICT,
            CONSTRAINT ck_campaign_character_state_current_within_max
                CHECK (current_hit_points <= maximum_hit_points),
            CONSTRAINT ck_campaign_character_state_hp_nonnegative CHECK (current_hit_points >= 0),
            CONSTRAINT ck_campaign_character_state_death_saves
                CHECK (death_save_successes <= 3 AND death_save_failures <= 3),
            CONSTRAINT ck_campaign_character_state_not_own_transformation
                CHECK (transformed_into_id IS DISTINCT FROM character_id)
        );
    """)
    _comment("TABLE", _STATE, _STATE_COMMENT)
    _comment("COLUMN", f"{_STATE}.timeline_id", _TIMELINE_COMMENT)
    _comment("COLUMN", f"{_STATE}.initiative", _INITIATIVE_COMMENT)
    _comment("COLUMN", f"{_STATE}.transformed_into_id", _TRANSFORMED_COMMENT)
    _comment("COLUMN", f"{_STATE}.character_build_id", _BUILD_COMMENT)
    _comment("COLUMN", f"{_STATE}.origin_id", _ORIGIN_COMMENT)
    _comment("COLUMN", f"{_STATE}.last_event_id", _LAST_EVENT_COMMENT)
    op.execute(f"CREATE INDEX ix_campaign_character_state_character_id ON {_STATE} (character_id);")
    op.execute(f"""
        CREATE INDEX ix_campaign_character_state_transformed_into_id ON {_STATE} (transformed_into_id)
        WHERE transformed_into_id IS NOT NULL;
    """)
    op.execute(f"""
        CREATE INDEX ix_campaign_character_state_character_build_id ON {_STATE} (character_build_id)
        WHERE character_build_id IS NOT NULL;
    """)
    op.execute(f"CREATE INDEX ix_campaign_character_state_origin_id ON {_STATE} (origin_id);")
    op.execute(f"""
        CREATE INDEX ix_campaign_character_state_last_event_id ON {_STATE} (last_event_id)
        WHERE last_event_id IS NOT NULL;
    """)

    # --- conditions ---------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_CONDITIONS} (
            campaign_id        UUID NOT NULL,
            timeline_id        UUID NOT NULL,
            character_id       UUID NOT NULL
                               REFERENCES character.characters(character_id) ON DELETE RESTRICT,
            condition_id       UUID NOT NULL
                               REFERENCES rules.conditions(condition_id) ON DELETE RESTRICT,
            source_description TEXT,
            applied_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_event_id      UUID
                               REFERENCES narrative.events(event_id) ON DELETE SET NULL,
            CONSTRAINT pk_campaign_character_conditions PRIMARY KEY (campaign_id, character_id, condition_id),
            CONSTRAINT fk_campaign_character_conditions_campaign_timeline
                FOREIGN KEY (campaign_id, timeline_id)
                REFERENCES campaign.campaigns (campaign_id, timeline_id) ON DELETE RESTRICT
        );
    """)
    _comment("TABLE", _CONDITIONS, _CONDITIONS_COMMENT)
    _comment("COLUMN", f"{_CONDITIONS}.timeline_id", _TIMELINE_COMMENT)
    _comment("COLUMN", f"{_CONDITIONS}.last_event_id", _LAST_EVENT_COMMENT)
    op.execute(
        f"CREATE INDEX ix_campaign_character_conditions_character_id ON {_CONDITIONS} (character_id);"
    )
    op.execute(
        f"CREATE INDEX ix_campaign_character_conditions_condition_id ON {_CONDITIONS} (condition_id);"
    )
    op.execute(f"""
        CREATE INDEX ix_campaign_character_conditions_last_event_id ON {_CONDITIONS} (last_event_id)
        WHERE last_event_id IS NOT NULL;
    """)

    # --- resources ----------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_RESOURCES} (
            campaign_id            UUID NOT NULL,
            timeline_id            UUID NOT NULL,
            character_id           UUID NOT NULL
                                   REFERENCES character.characters(character_id) ON DELETE RESTRICT,
            resource_definition_id UUID NOT NULL
                                   REFERENCES rules.resource_definitions(resource_definition_id) ON DELETE RESTRICT,
            current_amount         core.nonnegative_integer NOT NULL,
            maximum_amount         core.nonnegative_integer NOT NULL,
            updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_event_id          UUID
                                   REFERENCES narrative.events(event_id) ON DELETE SET NULL,
            CONSTRAINT pk_campaign_character_resources
                PRIMARY KEY (campaign_id, character_id, resource_definition_id),
            CONSTRAINT fk_campaign_character_resources_campaign_timeline
                FOREIGN KEY (campaign_id, timeline_id)
                REFERENCES campaign.campaigns (campaign_id, timeline_id) ON DELETE RESTRICT,
            CONSTRAINT ck_campaign_character_resources_current_within_max
                CHECK (current_amount <= maximum_amount)
        );
    """)
    _comment("TABLE", _RESOURCES, _RESOURCES_COMMENT)
    _comment("COLUMN", f"{_RESOURCES}.timeline_id", _TIMELINE_COMMENT)
    _comment("COLUMN", f"{_RESOURCES}.last_event_id", _LAST_EVENT_COMMENT)
    op.execute(
        f"CREATE INDEX ix_campaign_character_resources_character_id ON {_RESOURCES} (character_id);"
    )
    op.execute(f"""
        CREATE INDEX ix_campaign_character_resources_resource_definition_id
        ON {_RESOURCES} (resource_definition_id);
    """)
    op.execute(f"""
        CREATE INDEX ix_campaign_character_resources_last_event_id ON {_RESOURCES} (last_event_id)
        WHERE last_event_id IS NOT NULL;
    """)

    # --- new trigger functions (E1, V1) -------------------------------------------------------------
    op.execute("""
        CREATE FUNCTION campaign.enforce_campaign_state_event_campaign()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        DECLARE
            v_event_campaign UUID;
            v_event_timeline UUID;
        BEGIN
            IF NEW.last_event_id IS NULL THEN
                RETURN NEW;
            END IF;

            SELECT campaign_id, timeline_id INTO v_event_campaign, v_event_timeline
            FROM narrative.events WHERE event_id = NEW.last_event_id;

            IF v_event_campaign IS DISTINCT FROM NEW.campaign_id
               OR v_event_timeline IS DISTINCT FROM NEW.timeline_id THEN
                RAISE EXCEPTION
                    '%.% last_event_id % belongs to campaign % on timeline %, but this row belongs to campaign % '
                    'on timeline %: campaign state provenance must cite an event of the same campaign',
                    TG_TABLE_SCHEMA, TG_TABLE_NAME, NEW.last_event_id, v_event_campaign, v_event_timeline,
                    NEW.campaign_id, NEW.timeline_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            RETURN NEW;
        END
        $fn$;
    """)
    op.execute(f"""
        COMMENT ON FUNCTION campaign.enforce_campaign_state_event_campaign() IS
        'E1 for the campaign-keyed state tables (P15-C15): a non-NULL last_event_id must name an event whose '
        'campaign_id and timeline_id equal the row''s. A campaign-less event, or another campaign''s event on the '
        'same timeline, is refused. Stricter than campaign.enforce_state_event_timeline(). {_quote(_STAGED)}';
    """)
    for kind, column, definitions in (
        ("condition", "condition_id", "rules.conditions"),
        ("resource", "resource_definition_id", "rules.resource_definitions"),
    ):
        op.execute(f"""
            CREATE FUNCTION campaign.enforce_campaign_{kind}_pinned_version()
            RETURNS trigger LANGUAGE plpgsql AS $fn$
            DECLARE
                v_pinned  UUID;
                v_version UUID;
            BEGIN
                SELECT ruleset_version_id INTO v_pinned
                FROM campaign.campaigns WHERE campaign_id = NEW.campaign_id;

                SELECT ruleset_version_id INTO v_version
                FROM {definitions} WHERE {column} = NEW.{column};

                IF v_version IS DISTINCT FROM v_pinned THEN
                    RAISE EXCEPTION
                        'The {kind} % belongs to ruleset version %, but campaign % is pinned to ruleset version %',
                        NEW.{column}, v_version, NEW.campaign_id, v_pinned
                        USING ERRCODE = 'integrity_constraint_violation';
                END IF;

                RETURN NEW;
            END
            $fn$;
        """)
        op.execute(f"""
            COMMENT ON FUNCTION campaign.enforce_campaign_{kind}_pinned_version() IS
            'V1 (P15-C15): a campaign character {kind} must come from the campaign''s pinned ruleset version '
            '(ADR 0021 section 3.2), not merely a version the world allows. The pin is not changed by any command; '
            'rules.enforce_world_ruleset_still_in_use() covers a later administrative change. {_quote(_STAGED)}';
        """)

    # --- triggers -----------------------------------------------------------------------------------
    triggers = {
        _STATE: (
            "state",
            ("character_id",),
            (
                ("enforce_world", "campaign.enforce_character_state_world()"),
                (
                    "enforce_transformation_world",
                    "campaign.enforce_character_state_transformation_world()",
                ),
                ("enforce_build_character", "campaign.enforce_character_state_build_character()"),
                ("enforce_event_campaign", "campaign.enforce_campaign_state_event_campaign()"),
            ),
            True,
        ),
        _CONDITIONS: (
            "conditions",
            ("character_id", "condition_id"),
            (
                ("enforce_world", "campaign.enforce_character_state_world()"),
                ("enforce_pinned_version", "campaign.enforce_campaign_condition_pinned_version()"),
                ("enforce_event_campaign", "campaign.enforce_campaign_state_event_campaign()"),
            ),
            False,
        ),
        _RESOURCES: (
            "resources",
            ("character_id", "resource_definition_id"),
            (
                ("enforce_world", "campaign.enforce_character_state_world()"),
                ("enforce_pinned_version", "campaign.enforce_campaign_resource_pinned_version()"),
                ("enforce_event_campaign", "campaign.enforce_campaign_state_event_campaign()"),
            ),
            True,
        ),
    }
    for table, (suffix, subject, checks, has_updated_at) in triggers.items():
        prefix = f"tr_campaign_character_{suffix}"
        immutable = ", ".join(f"'{c}'" for c in ("campaign_id", "timeline_id", *subject))
        op.execute(f"""
            CREATE TRIGGER {prefix}_enforce_immutable
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION core.enforce_immutable_columns({immutable});
        """)
        for name, function in checks:
            op.execute(f"""
                CREATE TRIGGER {prefix}_{name}
                BEFORE INSERT OR UPDATE ON {table}
                FOR EACH ROW EXECUTE FUNCTION {function};
            """)
        if has_updated_at:
            op.execute(f"""
                CREATE TRIGGER {prefix}_set_updated_at
                BEFORE UPDATE ON {table}
                FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();
            """)

    # --- V2: the world-ruleset dependency guard -----------------------------------------------------
    op.execute(_GUARD_157)
    op.execute(_GUARD_157_COMMENT)

    # --- grants: the lookup is read-only, as character.build_scopes ---------------------------------
    op.execute(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {_LOOKUP} FROM app_read_write;")
    op.execute(f"REVOKE ALL ON {_LOOKUP} FROM integration_worker;")
    op.execute(f"REVOKE ALL ON {_LOOKUP} FROM app_read_only;")


def downgrade() -> None:
    """Revert the migration; refused while any campaign character-state row exists."""
    for table in _TABLES:
        op.execute(f"""
            DO $guard$
            BEGIN
                IF EXISTS (SELECT 1 FROM {table}) THEN
                    RAISE EXCEPTION 'Refusing to drop {table}: it holds rows'
                        USING ERRCODE = 'object_not_in_prerequisite_state';
                END IF;
            END
            $guard$;
        """)
    op.execute(_GUARD_068)
    op.execute(_GUARD_068_COMMENT)
    for table in reversed(_TABLES):
        op.execute(f"DROP TABLE {table};")
    for function in _NEW_FUNCTIONS:
        op.execute(f"DROP FUNCTION {function};")
    op.execute(f"DROP TABLE {_LOOKUP};")
    op.execute("ALTER TABLE campaign.campaigns DROP CONSTRAINT ux_campaigns_campaign_timeline;")
