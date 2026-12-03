"""Key portrayal profiles by character instead of NPC

Revision ID: 156_portrayal_character_key
Revises: 155_build_scope
Create Date: 2026-12-03 21:00:00.000000

Purpose:
    P15-C14-S02-T01 (docs/delivery/p15-c14-actor-consumers-plan.md sections 3.3 and 5.2; ADR 0021 section 7, as
    amended by A-1, section 4.9). A portrayal profile belongs to one actor identity (`character.characters`), not to
    the NPC subtype, so a later task can give any character a GM portrayal. Behavior-neutral: the legacy NPC routes
    keep their contracts, and an NPC's id is its character id, so no value changes.

Forward migration:
    1. Renames `character.npc_portrayal_profiles.npc_id` to `character_id`, and the unique constraint
       `ux_npc_portrayal_profiles_version` to `ux_npc_portrayal_profiles_character_version`.
    2. Replaces the foreign key to `character.npcs` with one to `character.characters(character_id)
       ON DELETE CASCADE`.
    3. Replaces `character.enforce_npc_portrayal_append_only()`: UPDATE is refused, and a DELETE only as the cascade
       from deleting the character itself (`character.characters`, `OLD.character_id`).
    4. Updates the table, column and function comments.

Rollback:
    Refuses while any profile belongs to a character without a `character.npcs` marker (the NPC-keyed foreign key
    could not hold it). Otherwise reverses every step; lossless, since the values are the same ids.

Data implications:
    None. ADR 0021 A-1 withdrew the backfill, chain and count verification: the column is renamed in place, no row is
    converted, and the table name is kept (plan section 4.3).

Locking considerations:
    RENAME and DROP/ADD CONSTRAINT take ACCESS EXCLUSIVE on `character.npc_portrayal_profiles` briefly; the new
    foreign key is validated by a scan of that table and takes SHARE ROW EXCLUSIVE on `character.characters`.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "156_portrayal_character_key"
down_revision = "155_build_scope"
branch_labels = None
depends_on = None

_TABLE = "character.npc_portrayal_profiles"
_OLD_FK = "npc_portrayal_profiles_npc_id_fkey"
_NEW_FK = "npc_portrayal_profiles_character_id_fkey"
_OLD_UX = "ux_npc_portrayal_profiles_version"
_NEW_UX = "ux_npc_portrayal_profiles_character_version"

_TABLE_COMMENT = (
    "Versioned, GM-only performance guidance for a character (keyed by character since revision 156; the legacy "
    "routes serve NPCs). Each save appends a version; no version is ever changed or deleted (only removed with its "
    "character). Never part of a player read; the AI context builder does not read it until Phase 20."
)
_OLD_TABLE_COMMENT = (
    "Versioned, GM-only performance guidance for an NPC. Each save appends a version; no "
    "version is ever changed or deleted (only removed with its NPC). Never part of a "
    "player read; the AI context builder does not read it until Phase 20."
)
_COLUMN_COMMENT = "The character this version portrays (an NPC's id is its character id)."


def _quote(value: str) -> str:
    return value.replace("'", "''")


def upgrade() -> None:
    """Apply the migration."""
    op.execute(f"ALTER TABLE {_TABLE} RENAME COLUMN npc_id TO character_id;")
    op.execute(f"ALTER TABLE {_TABLE} RENAME CONSTRAINT {_OLD_UX} TO {_NEW_UX};")
    op.execute(f"ALTER TABLE {_TABLE} DROP CONSTRAINT {_OLD_FK};")
    op.execute(f"""
        ALTER TABLE {_TABLE}
        ADD CONSTRAINT {_NEW_FK}
        FOREIGN KEY (character_id) REFERENCES character.characters(character_id) ON DELETE CASCADE;
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION character.enforce_npc_portrayal_append_only()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                RAISE EXCEPTION 'npc_portrayal_profiles versions are append-only'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            -- A delete is allowed only as the cascade from deleting the character itself.
            IF EXISTS (SELECT 1 FROM character.characters WHERE character_id = OLD.character_id) THEN
                RAISE EXCEPTION 'npc_portrayal_profiles versions are append-only'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            RETURN OLD;
        END
        $fn$;
    """)
    op.execute("""
        COMMENT ON FUNCTION character.enforce_npc_portrayal_append_only() IS
        'Refuses UPDATE and any DELETE of a portrayal version except the cascade from deleting '
        'the character.';
    """)
    op.execute(f"COMMENT ON TABLE {_TABLE} IS '{_quote(_TABLE_COMMENT)}';")
    op.execute(f"COMMENT ON COLUMN {_TABLE}.character_id IS '{_quote(_COLUMN_COMMENT)}';")


def downgrade() -> None:
    """Revert the migration; refused while a profile belongs to a character that is not an NPC."""
    op.execute(f"""
        DO $guard$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM {_TABLE} p
                WHERE NOT EXISTS (SELECT 1 FROM character.npcs n WHERE n.npc_id = p.character_id)
            ) THEN
                RAISE EXCEPTION 'Refusing to key portrayal profiles by NPC again: a profile belongs to a '
                    'character without an NPC marker'
                    USING ERRCODE = 'object_not_in_prerequisite_state';
            END IF;
        END
        $guard$;
    """)
    op.execute(f"COMMENT ON COLUMN {_TABLE}.character_id IS NULL;")
    op.execute(f"COMMENT ON TABLE {_TABLE} IS '{_quote(_OLD_TABLE_COMMENT)}';")
    op.execute("""
        CREATE OR REPLACE FUNCTION character.enforce_npc_portrayal_append_only()
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                RAISE EXCEPTION 'npc_portrayal_profiles versions are append-only'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            -- A delete is allowed only as the cascade from deleting the NPC itself.
            IF EXISTS (SELECT 1 FROM character.npcs WHERE npc_id = OLD.npc_id) THEN
                RAISE EXCEPTION 'npc_portrayal_profiles versions are append-only'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            RETURN OLD;
        END
        $fn$;
    """)
    op.execute("""
        COMMENT ON FUNCTION character.enforce_npc_portrayal_append_only() IS
        'Refuses UPDATE and any DELETE of a portrayal version except the cascade from deleting '
        'the NPC.';
    """)
    op.execute(f"ALTER TABLE {_TABLE} DROP CONSTRAINT {_NEW_FK};")
    op.execute(f"ALTER TABLE {_TABLE} RENAME CONSTRAINT {_NEW_UX} TO {_OLD_UX};")
    op.execute(f"ALTER TABLE {_TABLE} RENAME COLUMN character_id TO npc_id;")
    op.execute(f"""
        ALTER TABLE {_TABLE}
        ADD CONSTRAINT {_OLD_FK}
        FOREIGN KEY (npc_id) REFERENCES character.npcs(npc_id) ON DELETE CASCADE;
    """)
