"""Drop the legacy authoring exceptions, make delegations restrict a character delete, stage the writer grants

Revision ID: 154_fresh_character_authoring
Revises: 153_authoring_responsibility
Create Date: 2026-12-03 15:00:00.000000

Purpose:
    P15-C13-S02-T01 (docs/delivery/p15-c13-s02-fresh-authoring-plan.md section 3; ADR 0021 section 4.9, amendment
    A-1). All pre-release data is disposable, so no player character keeps ADR 0020 decision 6 through a per-character
    exception: the legacy-exception objects revision 153 staged are unnecessary and are dropped. The delegation and
    origin tables stay and gain the writer grants the P15-C13-S02 commands need. Nothing reads any of them yet; this
    revision changes no authorization.

Forward migration:
    1. Refuses to run if `character.character_authoring_legacy_exceptions` holds a row. None can: no writer was ever
       shipped, and nothing is converted or inferred.
    2. Drops the exception table (with its immutability and rules triggers), the function
       `character.enforce_authoring_legacy_exception_rules()` and the `character.authoring_exception_dispositions`
       lookup. The shared functions (`core.enforce_immutable_columns`, `core.set_updated_at`) are not touched.
    3. Replaces the delegations' `character_id` foreign key with `ON DELETE RESTRICT` (OD-C13-6): a character that ever
       had a delegation, live or revoked, can no longer be physically deleted; it is archived instead. Origins keep
       their `ON DELETE CASCADE`.
    4. Grants `app_read_write` INSERT on `character_authoring_origins`, and INSERT plus column-level
       UPDATE (revoked_by_user_id, revoked_at) on `character_authoring_delegations`. `integration_worker` and
       `app_read_only` gain nothing.

Rollback:
    Lossless. Revokes the grants, restores the CASCADE foreign key, and recreates the dropped objects exactly as
    revision 153 defined them (the lookup with its three seeds, the empty exception table, its function and triggers).
    The dropped objects were empty, and delegations and origins are untouched.

Data implications:
    No row of any existing table is read for conversion, written or changed. Three lookup rows go with the dropped
    lookup, and the downgrade re-seeds them.

Locking considerations:
    DROP TABLE and ALTER TABLE ... DROP/ADD CONSTRAINT take ACCESS EXCLUSIVE locks on tables that are empty or hold
    only delegation rows; the new foreign key is validated by a scan of that table. GRANT takes a brief lock.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "154_fresh_character_authoring"
down_revision = "153_authoring_responsibility"
branch_labels = None
depends_on = None

_DISPOSITIONS_LOOKUP = "character.authoring_exception_dispositions"
_DELEGATIONS = "character.character_authoring_delegations"
_EXCEPTIONS = "character.character_authoring_legacy_exceptions"
_ORIGINS = "character.character_authoring_origins"
_CHARACTER_FK = "character_authoring_delegations_character_id_fkey"

_BASIS = "adr0020_d6_player_character"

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


def upgrade() -> None:
    """Apply the migration."""
    op.execute(f"""
        DO $guard$
        BEGIN
            IF EXISTS (SELECT 1 FROM {_EXCEPTIONS}) THEN
                RAISE EXCEPTION 'Refusing to drop {_EXCEPTIONS}: it holds rows, and no writer was ever shipped'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
        END
        $guard$;
    """)

    op.execute(f"DROP TABLE {_EXCEPTIONS};")
    op.execute("DROP FUNCTION character.enforce_authoring_legacy_exception_rules();")
    op.execute(f"DROP TABLE {_DISPOSITIONS_LOOKUP};")

    op.execute(f"ALTER TABLE {_DELEGATIONS} DROP CONSTRAINT {_CHARACTER_FK};")
    op.execute(f"""
        ALTER TABLE {_DELEGATIONS}
        ADD CONSTRAINT {_CHARACTER_FK}
        FOREIGN KEY (character_id) REFERENCES character.characters(character_id) ON DELETE RESTRICT;
    """)

    op.execute(f"GRANT INSERT ON {_ORIGINS} TO app_read_write;")
    op.execute(f"GRANT INSERT ON {_DELEGATIONS} TO app_read_write;")
    op.execute(
        f"GRANT UPDATE (revoked_by_user_id, revoked_at) ON {_DELEGATIONS} TO app_read_write;"
    )


def downgrade() -> None:
    """Revert the migration (lossless: the dropped objects were empty)."""
    op.execute(f"REVOKE INSERT ON {_ORIGINS} FROM app_read_write;")
    op.execute(f"REVOKE INSERT, UPDATE ON {_DELEGATIONS} FROM app_read_write;")

    op.execute(f"ALTER TABLE {_DELEGATIONS} DROP CONSTRAINT {_CHARACTER_FK};")
    op.execute(f"""
        ALTER TABLE {_DELEGATIONS}
        ADD CONSTRAINT {_CHARACTER_FK}
        FOREIGN KEY (character_id) REFERENCES character.characters(character_id) ON DELETE CASCADE;
    """)

    # --- the exception lookup, as revision 153 created it --------------------------------------------
    table = _DISPOSITIONS_LOOKUP
    name = "authoring_exception_dispositions"
    op.execute(f"""
        CREATE TABLE {table} (
            authoring_exception_disposition_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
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
    op.execute(
        f"COMMENT ON TABLE {table} IS 'The reviewed disposition of a player character''s legacy authoring "
        "exception (ADR 0021 sections 4.2 and 4.5): pending, kept or replaced.';"
    )
    op.execute(f"COMMENT ON COLUMN {table}.code IS '{_quote(_LOOKUP_CODE_COMMENT)}';")
    op.execute(f"""
        CREATE TRIGGER tr_{name}_set_updated_at
        BEFORE UPDATE ON {table}
        FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();
    """)
    for index, (code, display_name, description) in enumerate(_DISPOSITIONS, start=1):
        op.execute(f"""
            INSERT INTO {table} (code, display_name, description, sort_order)
            VALUES ('{code}', '{_quote(display_name)}', '{_quote(description)}', {index * 10})
            ON CONFLICT (code) DO NOTHING;
        """)

    # --- the empty exception table, its function and triggers, as revision 153 created them -----------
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

    # --- revision 153's grant state for the two recreated tables ---------------------------------------
    for recreated in (_DISPOSITIONS_LOOKUP, _EXCEPTIONS):
        op.execute(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {recreated} FROM app_read_write;")
        op.execute(f"REVOKE ALL ON {recreated} FROM integration_worker;")
        op.execute(f"REVOKE ALL ON {recreated} FROM app_read_only;")
