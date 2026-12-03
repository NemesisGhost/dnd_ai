"""Stage per-character authoring responsibility: delegations, legacy exceptions and origins (stored, not consulted)

Revision ID: 153_authoring_responsibility
Revises: 152_controller_player_profiles
Create Date: 2026-12-03 12:00:00.000000

Purpose:
    P15-C13-S01-T01 (docs/delivery/p15-c13-s01-authoring-responsibility-plan.md section 4; ADR 0021 sections 4.2,
    4.4 and 4.5). Represents the explicit responsibility scope of ADR 0021 section 4.2: campaign delegations of a
    closed set of authoring operations, the per-character legacy compatibility exception that preserves ADR 0020
    decision 6 for existing player characters, and the immutable origin of a new campaign-created player character.
    Stewardship is computed and never stored. **Nothing reads these tables yet**: ADR 0020 decision 6 governs
    authoring unchanged until the P15-C13-S02 cutover, and no command, query or API names them.

Forward migration:
    1. Creates two platform lookups (docs/DATABASE_CONVENTIONS.md sections 5.9 and 11) and seeds them by explicit
       idempotent INSERT: `character.authoring_operations` (`identity_edit`, `lifecycle_submit`,
       `lifecycle_publish`, `lifecycle_archive_restore`, `build_create_campaign_scoped`) and
       `character.authoring_exception_dispositions` (`pending`, `kept`, `replaced`).
    2. Creates `character.character_authoring_delegations`, one row per (character, campaign, operation) grant
       (plan RC-4), with one live row per triple (partial unique index). Every column except the revocation pair is
       immutable; the pair is set at most once, together, never before the grant.
    3. Creates `character.character_authoring_legacy_exceptions` (one row per player character; basis
       `adr0020_d6_player_character`). An insert needs a `character.player_characters` marker; `character_id`,
       `basis` and `recorded_at` are immutable; `disposed_*` are NULL exactly while the disposition is `pending`;
       a disposed row never returns to `pending`.
    4. Creates `character.character_authoring_origins`, immutable (no UPDATE).
    5. A scope trigger keeps the campaign of a delegation and of an origin on the character's world (the campaign's
       world is reached through its timeline).
    6. Grants (plan RC-6, adjusted by deviation D-3 of plan section 10.1): `app_read_write` holds SELECT only on the
       five tables; `integration_worker` holds nothing; `app_read_only` stays deny-by-default (revision 115). No write
       grant exists until the P15-C13-S02 writers.

Rollback:
    Drops the five tables, the trigger functions and the seed rows with them. Lossless in P15-C13-S01, because
    nothing writes the three responsibility tables. Once P15-C13-S02 writes rows (pending exceptions at the cutover,
    origins and delegations), this downgrade becomes lossy: every delegation, exception disposition and origin would
    be dropped, so it must then be guarded or replaced.

Data implications:
    Eight lookup rows. No backfill and no existing row changes: no exception, origin or delegation is written or
    inferred (plan RC-2). Effective authoring access is unchanged by construction.

Locking considerations:
    DDL on new tables only, plus row-level INSERTs into the new lookups. Foreign keys to existing tables take a brief
    SHARE ROW EXCLUSIVE lock on the referenced tables while the constraints are created. No table rewrite.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "153_authoring_responsibility"
down_revision = "152_controller_player_profiles"
branch_labels = None
depends_on = None

_OPERATIONS_LOOKUP = "character.authoring_operations"
_DISPOSITIONS_LOOKUP = "character.authoring_exception_dispositions"
_DELEGATIONS = "character.character_authoring_delegations"
_EXCEPTIONS = "character.character_authoring_legacy_exceptions"
_ORIGINS = "character.character_authoring_origins"

_BASIS = "adr0020_d6_player_character"

# (code, display name, description); sort order follows the tuple, in steps of 10.
_OPERATIONS = (
    (
        "identity_edit",
        "Edit identity",
        "Edit the character's identity fields and read its private draft and revisions.",
    ),
    (
        "lifecycle_submit",
        "Submit for review",
        "Submit the character for world review and return it to draft.",
    ),
    (
        "lifecycle_publish",
        "Publish",
        "Approve, reject and publish the character into world canon.",
    ),
    (
        "lifecycle_archive_restore",
        "Archive and restore",
        "Archive and restore the character.",
    ),
    (
        "build_create_campaign_scoped",
        "Create a campaign-scoped build",
        "Create a campaign-scoped build of the character (P15-C14).",
    ),
)
_DISPOSITIONS = (
    ("pending", "Pending", "Not yet reviewed: the character keeps the ADR 0020 decision 6 rule."),
    ("kept", "Kept", "Reviewed and kept: the character keeps the ADR 0020 decision 6 rule."),
    (
        "replaced",
        "Replaced",
        "Reviewed and replaced by stewardship and explicit delegations to named campaigns.",
    ),
)

_LOOKUP_CODE_COMMENT = (
    "Stable machine-readable identifier. Application logic may reference "
    "codes, but foreign keys use IDs (conventions §11.1)."
)


def _quote(value: str) -> str:
    return value.replace("'", "''")


def _create_lookup(
    table: str, pk: str, name: str, comment: str, rows: tuple[tuple[str, str, str], ...]
) -> None:
    op.execute(f"""
        CREATE TABLE {table} (
            {pk} UUID PRIMARY KEY DEFAULT gen_random_uuid(),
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
    op.execute(f"COMMENT ON TABLE {table} IS '{_quote(comment)}';")
    op.execute(f"COMMENT ON COLUMN {table}.code IS '{_quote(_LOOKUP_CODE_COMMENT)}';")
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


def upgrade() -> None:
    """Apply the migration."""
    # --- lookups ------------------------------------------------------------------------------------
    _create_lookup(
        _OPERATIONS_LOOKUP,
        "authoring_operation_id",
        "authoring_operations",
        "The closed set of character authoring operations a campaign delegation may carry (ADR 0021 section 4.2). "
        "Vocabulary only: nothing consults it before the P15-C13-S02 cutover.",
        _OPERATIONS,
    )
    _create_lookup(
        _DISPOSITIONS_LOOKUP,
        "authoring_exception_disposition_id",
        "authoring_exception_dispositions",
        "The reviewed disposition of a player character's legacy authoring exception (ADR 0021 sections 4.2 and "
        "4.5): pending, kept or replaced.",
        _DISPOSITIONS,
    )

    # --- delegations --------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_DELEGATIONS} (
            character_authoring_delegation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            character_id           UUID NOT NULL
                                   REFERENCES character.characters(character_id) ON DELETE CASCADE,
            campaign_id            UUID NOT NULL
                                   REFERENCES campaign.campaigns(campaign_id) ON DELETE RESTRICT,
            authoring_operation_id UUID NOT NULL
                                   REFERENCES {_OPERATIONS_LOOKUP}(authoring_operation_id) ON DELETE RESTRICT,
            granted_by_user_id     UUID NOT NULL
                                   REFERENCES security.users(user_id) ON DELETE RESTRICT,
            granted_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            revoked_by_user_id     UUID
                                   REFERENCES security.users(user_id) ON DELETE RESTRICT,
            revoked_at             TIMESTAMPTZ,
            reason                 TEXT NOT NULL,
            CONSTRAINT ck_character_authoring_delegations_reason_length
                CHECK (char_length(reason) BETWEEN 1 AND 1000),
            CONSTRAINT ck_character_authoring_delegations_revocation_pair
                CHECK ((revoked_at IS NULL) = (revoked_by_user_id IS NULL)),
            CONSTRAINT ck_character_authoring_delegations_revoked_after_granted
                CHECK (revoked_at IS NULL OR revoked_at >= granted_at)
        );
    """)
    op.execute(f"""
        COMMENT ON TABLE {_DELEGATIONS} IS
        'A campaign delegation of one authoring operation on one character (ADR 0021 section 4.2, OD-5): the '
        'campaign''s canon.edit holders may perform that operation without the world capability. One row per '
        '(character, campaign, operation) grant; one live row per triple. History-preserving: only the revocation '
        'pair changes, once. Stored, not consulted until the P15-C13-S02 cutover.';
    """)
    op.execute(f"""
        COMMENT ON COLUMN {_DELEGATIONS}.revoked_at IS
        'When the delegation was revoked; NULL while live. Set at most once, together with revoked_by_user_id, '
        'never before granted_at.';
    """)
    op.execute(
        f"CREATE INDEX ix_character_authoring_delegations_character_id ON {_DELEGATIONS} (character_id);"
    )
    op.execute(
        f"CREATE INDEX ix_character_authoring_delegations_campaign_id ON {_DELEGATIONS} (campaign_id);"
    )
    op.execute(
        "CREATE INDEX ix_character_authoring_delegations_operation_id "
        f"ON {_DELEGATIONS} (authoring_operation_id);"
    )
    op.execute(
        "CREATE INDEX ix_character_authoring_delegations_granted_by "
        f"ON {_DELEGATIONS} (granted_by_user_id);"
    )
    op.execute(
        "CREATE INDEX ix_character_authoring_delegations_revoked_by "
        f"ON {_DELEGATIONS} (revoked_by_user_id) WHERE revoked_by_user_id IS NOT NULL;"
    )
    op.execute(f"""
        CREATE UNIQUE INDEX ux_character_authoring_delegations_live
        ON {_DELEGATIONS} (character_id, campaign_id, authoring_operation_id)
        WHERE revoked_at IS NULL;
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_authoring_delegations_enforce_immutable
        BEFORE UPDATE ON {_DELEGATIONS}
        FOR EACH ROW EXECUTE FUNCTION core.enforce_immutable_columns(
            'character_authoring_delegation_id', 'character_id', 'campaign_id', 'authoring_operation_id',
            'granted_by_user_id', 'granted_at', 'reason'
        );
    """)
    op.execute("""
        CREATE FUNCTION character.enforce_authoring_delegation_revocation_once()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF OLD.revoked_at IS NOT NULL
               AND (NEW.revoked_at IS DISTINCT FROM OLD.revoked_at
                    OR NEW.revoked_by_user_id IS DISTINCT FROM OLD.revoked_by_user_id) THEN
                RAISE EXCEPTION 'Authoring delegation % is already revoked',
                    OLD.character_authoring_delegation_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            RETURN NEW;
        END
        $fn$;
    """)
    op.execute("""
        COMMENT ON FUNCTION character.enforce_authoring_delegation_revocation_once() IS
        'A character authoring delegation is revoked at most once: once revoked_at is set, neither it nor '
        'revoked_by_user_id may change.';
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_authoring_delegations_revocation_once
        BEFORE UPDATE ON {_DELEGATIONS}
        FOR EACH ROW EXECUTE FUNCTION character.enforce_authoring_delegation_revocation_once();
    """)

    # --- legacy exceptions --------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_EXCEPTIONS} (
            character_id                       UUID PRIMARY KEY
                                               REFERENCES character.characters(character_id) ON DELETE CASCADE,
            basis                              TEXT NOT NULL,
            recorded_at                        TIMESTAMPTZ NOT NULL DEFAULT now(),
            authoring_exception_disposition_id UUID NOT NULL
                                               REFERENCES {_DISPOSITIONS_LOOKUP}(authoring_exception_disposition_id)
                                               ON DELETE RESTRICT,
            disposed_by_user_id                UUID
                                               REFERENCES security.users(user_id) ON DELETE RESTRICT,
            disposed_at                        TIMESTAMPTZ,
            CONSTRAINT ck_character_authoring_legacy_exceptions_basis
                CHECK (basis = '{_BASIS}')
        );
    """)
    op.execute(f"""
        COMMENT ON TABLE {_EXCEPTIONS} IS
        'The legacy compatibility exception of a player character that existed at the P03-C cutover (ADR 0021 '
        'sections 4.2 and 4.5): while pending or kept, the character keeps ADR 0020 decision 6 (any campaign '
        'canon.edit holder on its world may author it). Never written for a new campaign-created character. Stored, '
        'not consulted until the P15-C13-S02 cutover.';
    """)
    op.execute(f"""
        COMMENT ON COLUMN {_EXCEPTIONS}.basis IS
        'The legacy rule the exception preserves. Only adr0020_d6_player_character.';
    """)
    op.execute(f"""
        COMMENT ON COLUMN {_EXCEPTIONS}.disposed_at IS
        'When the exception was reviewed; NULL exactly while the disposition is pending, together with '
        'disposed_by_user_id. A disposed exception never returns to pending.';
    """)
    op.execute(
        "CREATE INDEX ix_character_authoring_legacy_exceptions_disposition "
        f"ON {_EXCEPTIONS} (authoring_exception_disposition_id);"
    )
    op.execute(
        "CREATE INDEX ix_character_authoring_legacy_exceptions_disposed_by "
        f"ON {_EXCEPTIONS} (disposed_by_user_id) WHERE disposed_by_user_id IS NOT NULL;"
    )
    op.execute(f"""
        CREATE TRIGGER tr_character_authoring_legacy_exceptions_enforce_immutable
        BEFORE UPDATE ON {_EXCEPTIONS}
        FOR EACH ROW EXECUTE FUNCTION core.enforce_immutable_columns('character_id', 'basis', 'recorded_at');
    """)
    op.execute("""
        CREATE FUNCTION character.enforce_authoring_legacy_exception_rules()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        DECLARE
            v_code     TEXT;
            v_old_code TEXT;
        BEGIN
            IF TG_OP = 'INSERT' AND NOT EXISTS (
                SELECT 1 FROM character.player_characters WHERE player_character_id = NEW.character_id
            ) THEN
                RAISE EXCEPTION 'Character % has no player-character marker; a legacy authoring exception '
                    'preserves the player-character rule only', NEW.character_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT code INTO v_code FROM character.authoring_exception_dispositions
            WHERE authoring_exception_disposition_id = NEW.authoring_exception_disposition_id;
            IF (v_code = 'pending') <> (NEW.disposed_at IS NULL AND NEW.disposed_by_user_id IS NULL)
               OR (NEW.disposed_at IS NULL) <> (NEW.disposed_by_user_id IS NULL) THEN
                RAISE EXCEPTION 'Legacy authoring exception %: disposed_at and disposed_by_user_id are NULL '
                    'exactly while the disposition is pending', NEW.character_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF TG_OP = 'UPDATE' THEN
                SELECT code INTO v_old_code FROM character.authoring_exception_dispositions
                WHERE authoring_exception_disposition_id = OLD.authoring_exception_disposition_id;
                IF v_old_code <> 'pending' AND v_code = 'pending' THEN
                    RAISE EXCEPTION 'Legacy authoring exception % was disposed (%) and cannot return to pending',
                        NEW.character_id, v_old_code
                        USING ERRCODE = 'integrity_constraint_violation';
                END IF;
            END IF;
            RETURN NEW;
        END
        $fn$;
    """)
    op.execute("""
        COMMENT ON FUNCTION character.enforce_authoring_legacy_exception_rules() IS
        'A legacy authoring exception needs a player-character marker on insert; its disposed_* pair is NULL '
        'exactly while the disposition is pending; a disposed exception never returns to pending.';
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_authoring_legacy_exceptions_rules
        BEFORE INSERT OR UPDATE ON {_EXCEPTIONS}
        FOR EACH ROW EXECUTE FUNCTION character.enforce_authoring_legacy_exception_rules();
    """)

    # --- origins ------------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_ORIGINS} (
            character_id       UUID PRIMARY KEY
                               REFERENCES character.characters(character_id) ON DELETE CASCADE,
            origin_campaign_id UUID NOT NULL
                               REFERENCES campaign.campaigns(campaign_id) ON DELETE RESTRICT,
            created_by_user_id UUID NOT NULL
                               REFERENCES security.users(user_id) ON DELETE RESTRICT,
            created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
        );
    """)
    op.execute(f"""
        COMMENT ON TABLE {_ORIGINS} IS
        'The immutable origin campaign of a player character created through a campaign route by a caller without '
        'the world capability (ADR 0021 section 4.4). Never inferred for an existing character. Stored, not '
        'consulted until the P15-C13-S02 cutover.';
    """)
    op.execute(
        f"CREATE INDEX ix_character_authoring_origins_origin_campaign_id ON {_ORIGINS} (origin_campaign_id);"
    )
    op.execute(
        f"CREATE INDEX ix_character_authoring_origins_created_by_user_id ON {_ORIGINS} (created_by_user_id);"
    )
    op.execute("""
        CREATE FUNCTION character.reject_authoring_origin_update()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            RAISE EXCEPTION 'The authoring origin of character % is immutable', OLD.character_id
                USING ERRCODE = 'integrity_constraint_violation';
        END
        $fn$;
    """)
    op.execute("""
        COMMENT ON FUNCTION character.reject_authoring_origin_update() IS
        'A character authoring origin is never updated.';
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_authoring_origins_no_update
        BEFORE UPDATE ON {_ORIGINS}
        FOR EACH ROW EXECUTE FUNCTION character.reject_authoring_origin_update();
    """)

    # --- campaign-world scope (delegations and origins) --------------------------------------------
    op.execute("""
        CREATE FUNCTION character.enforce_authoring_campaign_world()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        DECLARE
            v_campaign        UUID := (to_jsonb(NEW) ->> TG_ARGV[0])::uuid;
            v_campaign_world  UUID;
            v_character_world UUID;
        BEGIN
            SELECT t.world_id INTO v_campaign_world
            FROM campaign.campaigns c
            JOIN campaign.timelines t ON t.timeline_id = c.timeline_id
            WHERE c.campaign_id = v_campaign;

            SELECT world_id INTO v_character_world
            FROM core.entities WHERE entity_id = NEW.character_id;

            IF v_campaign_world IS DISTINCT FROM v_character_world THEN
                RAISE EXCEPTION 'Campaign % belongs to world %, but character % belongs to world %',
                    v_campaign, v_campaign_world, NEW.character_id, v_character_world
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            RETURN NEW;
        END
        $fn$;
    """)
    op.execute("""
        COMMENT ON FUNCTION character.enforce_authoring_campaign_world() IS
        'The campaign named by a character authoring delegation or origin (the column passed as the trigger '
        'argument) is hosted on the character''s world, reached through the campaign''s timeline.';
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_authoring_delegations_enforce_world
        BEFORE INSERT OR UPDATE ON {_DELEGATIONS}
        FOR EACH ROW EXECUTE FUNCTION character.enforce_authoring_campaign_world('campaign_id');
    """)
    op.execute(f"""
        CREATE TRIGGER tr_character_authoring_origins_enforce_world
        BEFORE INSERT ON {_ORIGINS}
        FOR EACH ROW EXECUTE FUNCTION character.enforce_authoring_campaign_world('origin_campaign_id');
    """)

    # --- grants (RC-6, deviation D-3): the application may read; nothing writes before S02 ---------
    for table in (_OPERATIONS_LOOKUP, _DISPOSITIONS_LOOKUP, _DELEGATIONS, _EXCEPTIONS, _ORIGINS):
        op.execute(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {table} FROM app_read_write;")
        op.execute(f"REVOKE ALL ON {table} FROM integration_worker;")
        op.execute(f"REVOKE ALL ON {table} FROM app_read_only;")


def downgrade() -> None:
    """Revert the migration (lossless in P15-C13-S01: nothing writes the three responsibility tables)."""
    op.execute(f"DROP TABLE IF EXISTS {_ORIGINS};")
    op.execute(f"DROP TABLE IF EXISTS {_EXCEPTIONS};")
    op.execute(f"DROP TABLE IF EXISTS {_DELEGATIONS};")
    op.execute(f"DROP TABLE IF EXISTS {_DISPOSITIONS_LOOKUP};")
    op.execute(f"DROP TABLE IF EXISTS {_OPERATIONS_LOOKUP};")
    op.execute("DROP FUNCTION IF EXISTS character.enforce_authoring_campaign_world();")
    op.execute("DROP FUNCTION IF EXISTS character.reject_authoring_origin_update();")
    op.execute("DROP FUNCTION IF EXISTS character.enforce_authoring_legacy_exception_rules();")
    op.execute("DROP FUNCTION IF EXISTS character.enforce_authoring_delegation_revocation_once();")
