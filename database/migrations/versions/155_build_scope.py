"""Add explicit build scope, origin campaign and creator to character builds

Revision ID: 155_build_scope
Revises: 154_fresh_character_authoring
Create Date: 2026-12-03 18:00:00.000000

Purpose:
    P15-C14-S01-T02 (docs/delivery/p15-c14-actor-consumers-plan.md sections 3.2 and 5.1; ADR 0021 section 5 as
    amended by A-1, section 4.9; OD-C14-1). A build is either `world_shared` (any campaign on the world with a matching
    ruleset version) or `campaign` (listed, read and activated only through its origin campaign). Under A-1 there is no
    `legacy_unscoped` value and no backfill: the new columns are NOT NULL from the first row, so the revision refuses a
    database that already holds a build.

Forward migration:
    1. Refuses to run if `character.character_builds` holds any row, naming the development-database reset
       procedure (docs/operations/reset-development-database.md). Nothing is converted or inferred.
    2. Creates the platform lookup `character.build_scopes` (DATABASE_CONVENTIONS sections 5.9 and 11), seeded by
       explicit idempotent INSERT: `world_shared`, `campaign`.
    3. Adds `build_scope_id` (NOT NULL, RESTRICT), `origin_campaign_id` (NULL, RESTRICT) and `created_by_user_id`
       (NOT NULL, RESTRICT) to `character.character_builds`, with an index on each.
    4. A trigger requires `origin_campaign_id` exactly when the scope is `campaign` (a CHECK cannot read the lookup's
       code). Revision 153's `character.enforce_authoring_campaign_world` keeps a set origin campaign on the
       character's world. A second immutability trigger (revision 033's `core.enforce_immutable_columns` pattern)
       protects the three new columns; the existing one keeps protecting `character_id` and `ruleset_version_id`.
    5. Grants: the lookup is read-only to `app_read_write`, as `character.authoring_operations` is;
       `integration_worker` and the reporting role hold nothing on it. The builds table's grants are unchanged.

Rollback:
    Refuses while any `campaign` build exists: dropping the scope would make it usable by every campaign on its
    timeline. Otherwise drops the triggers, the function, the columns and the lookup. Lossless for `world_shared`
    builds, which behave exactly as before the revision.

Data implications:
    Two lookup rows. No existing row is read for conversion, written or changed (the table is empty by step 1).

Locking considerations:
    ALTER TABLE on an empty table (ACCESS EXCLUSIVE, no rewrite of data); new foreign keys take a brief SHARE ROW
    EXCLUSIVE lock on campaign.campaigns and security.users.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "155_build_scope"
down_revision = "154_fresh_character_authoring"
branch_labels = None
depends_on = None

_LOOKUP = "character.build_scopes"
_BUILDS = "character.character_builds"
_RESET_GUIDE = "docs/operations/reset-development-database.md"

_SCOPES = (
    (
        "world_shared",
        "World shared",
        "Usable by any campaign on the character's world whose ruleset version matches.",
    ),
    (
        "campaign",
        "Campaign",
        "Listed, read and activated only through its origin campaign.",
    ),
)

_LOOKUP_COMMENT = (
    "Where a character build may be used (ADR 0021 section 5, P15-C14-S01-T02): world_shared (any campaign on the "
    "world with a matching ruleset version) or campaign (only its origin campaign)."
)
_LOOKUP_CODE_COMMENT = (
    "Stable machine-readable identifier. Application logic may reference "
    "codes, but foreign keys use IDs (conventions §11.1)."
)
_ORIGIN_COMMENT = (
    "The only campaign that may list, read and activate a campaign-scoped build; set exactly when the "
    "scope is campaign, on the character's world. Immutable."
)


def _quote(value: str) -> str:
    return value.replace("'", "''")


def upgrade() -> None:
    """Apply the migration."""
    op.execute(f"""
        DO $guard$
        BEGIN
            IF EXISTS (SELECT 1 FROM {_BUILDS}) THEN
                RAISE EXCEPTION 'Refusing to add build scope: {_BUILDS} holds rows. Pre-release data is disposable '
                    '(ADR 0021 A-1) and is not converted; reset the database first ({_RESET_GUIDE})'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
        END
        $guard$;
    """)

    # --- the lookup ---------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_LOOKUP} (
            build_scope_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code           TEXT NOT NULL,
            display_name   TEXT NOT NULL,
            description    TEXT,
            sort_order     core.nonnegative_integer NOT NULL DEFAULT 0,
            is_active      BOOLEAN NOT NULL DEFAULT true,
            created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ux_build_scopes_code UNIQUE (code),
            CONSTRAINT ck_build_scopes_code_length CHECK (char_length(code) <= 100),
            CONSTRAINT ck_build_scopes_code_format CHECK (code ~ '^[a-z][a-z0-9_]*$')
        );
    """)
    op.execute(f"COMMENT ON TABLE {_LOOKUP} IS '{_quote(_LOOKUP_COMMENT)}';")
    op.execute(f"COMMENT ON COLUMN {_LOOKUP}.code IS '{_quote(_LOOKUP_CODE_COMMENT)}';")
    op.execute(f"""
        CREATE TRIGGER tr_build_scopes_set_updated_at
        BEFORE UPDATE ON {_LOOKUP}
        FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();
    """)
    for index, (code, display_name, description) in enumerate(_SCOPES, start=1):
        op.execute(f"""
            INSERT INTO {_LOOKUP} (code, display_name, description, sort_order)
            VALUES ('{code}', '{_quote(display_name)}', '{_quote(description)}', {index * 10})
            ON CONFLICT (code) DO NOTHING;
        """)

    # --- the columns --------------------------------------------------------------------------------
    op.execute(f"""
        ALTER TABLE {_BUILDS}
            ADD COLUMN build_scope_id     UUID NOT NULL
                                          REFERENCES {_LOOKUP}(build_scope_id) ON DELETE RESTRICT,
            ADD COLUMN origin_campaign_id UUID
                                          REFERENCES campaign.campaigns(campaign_id) ON DELETE RESTRICT,
            ADD COLUMN created_by_user_id UUID NOT NULL
                                          REFERENCES security.users(user_id) ON DELETE RESTRICT;
    """)
    op.execute(f"COMMENT ON COLUMN {_BUILDS}.origin_campaign_id IS '{_quote(_ORIGIN_COMMENT)}';")
    op.execute(f"CREATE INDEX ix_character_builds_build_scope_id ON {_BUILDS} (build_scope_id);")
    op.execute(
        f"CREATE INDEX ix_character_builds_origin_campaign_id ON {_BUILDS} (origin_campaign_id);"
    )
    op.execute(
        f"CREATE INDEX ix_character_builds_created_by_user_id ON {_BUILDS} (created_by_user_id);"
    )

    # --- scope and origin agree; the origin is on the character's world; immutability --------------
    op.execute(f"""
        CREATE FUNCTION character.enforce_build_scope_origin()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        DECLARE
            v_code TEXT;
        BEGIN
            SELECT code INTO v_code FROM {_LOOKUP} WHERE build_scope_id = NEW.build_scope_id;
            IF (v_code = 'campaign') <> (NEW.origin_campaign_id IS NOT NULL) THEN
                RAISE EXCEPTION 'Character build %: origin_campaign_id is set exactly when the scope is campaign '
                    '(scope %)', NEW.character_build_id, v_code
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END
        $fn$;
    """)
    op.execute("""
        COMMENT ON FUNCTION character.enforce_build_scope_origin() IS
        'A character build names an origin campaign exactly when its scope is campaign (P15-C14-S01-T02).';
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_builds_scope_origin
        BEFORE INSERT OR UPDATE ON {_BUILDS}
        FOR EACH ROW EXECUTE FUNCTION character.enforce_build_scope_origin();
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_builds_origin_world
        BEFORE INSERT OR UPDATE ON {_BUILDS}
        FOR EACH ROW WHEN (NEW.origin_campaign_id IS NOT NULL)
        EXECUTE FUNCTION character.enforce_authoring_campaign_world('origin_campaign_id');
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_builds_scope_immutable
        BEFORE UPDATE ON {_BUILDS}
        FOR EACH ROW EXECUTE FUNCTION core.enforce_immutable_columns(
            'build_scope_id', 'origin_campaign_id', 'created_by_user_id'
        );
    """)

    # --- grants: the lookup is read-only, as character.authoring_operations ------------------------
    op.execute(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {_LOOKUP} FROM app_read_write;")
    op.execute(f"REVOKE ALL ON {_LOOKUP} FROM integration_worker;")
    op.execute(f"REVOKE ALL ON {_LOOKUP} FROM app_read_only;")


def downgrade() -> None:
    """Revert the migration; refused while a campaign build exists."""
    op.execute(f"""
        DO $guard$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM {_BUILDS} b JOIN {_LOOKUP} s ON s.build_scope_id = b.build_scope_id
                WHERE s.code = 'campaign'
            ) THEN
                RAISE EXCEPTION 'Refusing to drop build scope: a campaign build exists and would become usable by '
                    'every campaign on its timeline'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
        END
        $guard$;
    """)
    op.execute(f"DROP TRIGGER tr_character_builds_scope_immutable ON {_BUILDS};")
    op.execute(f"DROP TRIGGER tr_character_builds_origin_world ON {_BUILDS};")
    op.execute(f"DROP TRIGGER tr_character_builds_scope_origin ON {_BUILDS};")
    op.execute("DROP FUNCTION character.enforce_build_scope_origin();")
    op.execute(f"""
        ALTER TABLE {_BUILDS}
            DROP COLUMN created_by_user_id,
            DROP COLUMN origin_campaign_id,
            DROP COLUMN build_scope_id;
    """)
    op.execute(f"DROP TABLE {_LOOKUP};")
