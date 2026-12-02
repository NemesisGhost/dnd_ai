"""Let a live controller write the campaign player profile: the two capability rows, the refusal triggers, the grants

Revision ID: 152_controller_player_profiles
Revises: 151_assign_control_delegations
Create Date: 2026-12-02 12:00:00.000000

Purpose:
    P15-C12-S01-T02 (docs/delivery/p15-c12-s01-controller-profile-plan.md sections 2, 3 and 5; ADR 0021 sections 2.5
    and 2.8; decisions OD-C12-2(a) and OD-C12-3(a)). A live, in-effect control assignment confers
    `character.view_player_profile` and `character.edit_player_profile` through the code-only matrix
    (`CONTROL_ASSIGNMENT_CAPABILITIES`), and through nothing else. This revision ends decision D18's "no production
    writer" (P03-A A5): the controller edit command is the only writer of the profile head and its versions.

Forward migration:
    1. Inserts the two `security.capabilities` rows by explicit idempotent INSERT (the seed file is frozen, docs/
       DATABASE_CONVENTIONS.md section 25.4). They are vocabulary only, which gives the effective-access explanation
       its display names (C11 R-7): authority is resolved from the control assignment, never from
       `role_capabilities`, `character_relationship_type_capabilities` or `resource_grants`.
    2. Adds a trigger to those three tables that refuses any row naming either code, for both effects (OD-C12-2(a):
       there is no profile-specific deny; only the whole-character deny or a revocation removes a controller's
       access). A local integrity rule (docs/DATABASE_CONVENTIONS.md section 20.4), the pattern of revision 151.
    3. Grants `app_read_write` INSERT on the profile head and the versions and UPDATE on the head. DELETE and TRUNCATE
       stay revoked, a version still refuses UPDATE, DELETE and TRUNCATE through its trigger, and
       `integration_worker` and `app_read_only` gain nothing.

Rollback:
    Lossless for data. Revokes the grants, drops the triggers and the function, and deletes the two capability rows.
    Profile heads and versions are kept (the downgrade of revision 147 still refuses to drop them while they exist).
    After a downgrade the application cannot write the profile again.

Data implications:
    Two lookup rows; no backfill and no existing row changes.

Locking considerations:
    Row-level INSERTs into a small lookup table; creating the triggers takes a brief SHARE ROW EXCLUSIVE lock on the
    three tables they guard; GRANT takes a brief lock on the profile tables. No table rewrite.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "152_controller_player_profiles"
down_revision = "151_assign_control_delegations"
branch_labels = None
depends_on = None

_CODES = (
    ("character.view_player_profile", "View the character's player profile", 170),
    ("character.edit_player_profile", "Edit the character's player profile", 180),
)
_HEAD = "campaign.character_player_profiles"
_VERSIONS = "campaign.character_player_profile_versions"

# (table, trigger name stem): the relationship-type table's full name would push the trigger name past PostgreSQL's
# 63-byte identifier limit.
_GUARDED_TABLES = (
    ("role_capabilities", "role_capabilities"),
    ("character_relationship_type_capabilities", "relationship_type_capabilities"),
    ("resource_grants", "resource_grants"),
)


def upgrade() -> None:
    """Apply the migration."""
    for code, display_name, sort_order in _CODES:
        op.execute(f"""
            INSERT INTO security.capabilities (code, display_name, sort_order, is_active)
            VALUES ('{code}', '{display_name.replace("'", "''")}', {sort_order}, true)
            ON CONFLICT (code) DO NOTHING;
        """)

    op.execute("""
        CREATE FUNCTION security.reject_controller_profile_capability_row()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM security.capabilities
                WHERE capability_id = NEW.capability_id
                  AND code IN ('character.view_player_profile', 'character.edit_player_profile')
            ) THEN
                RAISE EXCEPTION
                    'the player-profile capabilities come only from a live control assignment, not from %',
                    TG_TABLE_NAME
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            RETURN NEW;
        END
        $fn$;
        COMMENT ON FUNCTION security.reject_controller_profile_capability_row() IS
        'Refuses a role capability, relationship-type capability or resource grant (either effect) naming '
        'character.view_player_profile or character.edit_player_profile: their only source is a live control '
        'assignment (P15-C12, OD-C12-2(a); the matrix is CONTROL_ASSIGNMENT_CAPABILITIES).';
    """)
    for table, stem in _GUARDED_TABLES:
        op.execute(f"""
            CREATE TRIGGER tr_{stem}_reject_controller_profile
            BEFORE INSERT OR UPDATE ON security.{table}
            FOR EACH ROW EXECUTE FUNCTION security.reject_controller_profile_capability_row();
        """)

    op.execute(f"GRANT INSERT, UPDATE ON {_HEAD} TO app_read_write;")
    op.execute(f"GRANT INSERT ON {_VERSIONS} TO app_read_write;")
    op.execute(f"""
        COMMENT ON TABLE {_HEAD} IS
        'The head of one character''s player profile in one campaign (P03-A A5): the player-authored '
        'narrative for the campaign''s GMs and the character''s controllers. Never world canon and '
        'never a GM-private store. One row per (campaign, character); campaign B has its own for the '
        'same character. It holds no text: content lives in character_player_profile_versions. It is '
        'the lock anchor of the edit protocol. Only the controller edit command writes it (P15-C12): '
        'app_read_write holds SELECT, INSERT and UPDATE, never DELETE or TRUNCATE.';
    """)
    op.execute(f"""
        COMMENT ON TABLE {_VERSIONS} IS
        'Immutable versions of a character''s campaign player profile (P03-A A5): one row per profile '
        'state, attributed to the editing campaign membership. Append-only: UPDATE, DELETE and '
        'TRUNCATE are refused. Player-authored, campaign-scoped, never canon. Only the controller edit '
        'command inserts it (P15-C12): app_read_write holds SELECT and INSERT.';
    """)


def downgrade() -> None:
    """Revert the migration (profile data is kept)."""
    op.execute(f"REVOKE INSERT ON {_VERSIONS} FROM app_read_write;")
    op.execute(f"REVOKE INSERT, UPDATE ON {_HEAD} FROM app_read_write;")
    for table, stem in _GUARDED_TABLES:
        op.execute(
            f"DROP TRIGGER IF EXISTS tr_{stem}_reject_controller_profile ON security.{table};"
        )
    op.execute("DROP FUNCTION IF EXISTS security.reject_controller_profile_capability_row();")
    codes = ", ".join(f"'{code}'" for code, _name, _sort in _CODES)
    op.execute(f"DELETE FROM security.capabilities WHERE code IN ({codes});")
    op.execute(f"""
        COMMENT ON TABLE {_HEAD} IS
        'The head of one character''s player profile in one campaign (P03-A A5): the player-authored '
        'narrative for the campaign''s GMs and the character''s controllers. Never world canon and '
        'never a GM-private store. One row per (campaign, character); campaign B has its own for the '
        'same character. It holds no text: content lives in character_player_profile_versions. It is '
        'the lock anchor of the edit protocol. The application cannot write it until P03-B.';
    """)
    op.execute(f"""
        COMMENT ON TABLE {_VERSIONS} IS
        'Immutable versions of a character''s campaign player profile (P03-A A5): one row per profile '
        'state, attributed to the editing campaign membership. Append-only: UPDATE, DELETE and '
        'TRUNCATE are refused. Player-authored, campaign-scoped, never canon. The application cannot '
        'write it until P03-B.';
    """)
