"""Stage the empty campaign-keyed item-state tables

Revision ID: 158_campaign_item_state
Revises: 157_campaign_character_state
Create Date: 2026-12-03 23:00:00.000000

Purpose:
    P15-C15-S01-T02 (docs/delivery/p15-c15-campaign-state-staging-plan.md sections 3 and 5.2; ADR 0021 OD-1, OD-20,
    OD-22, section 3.2, amendment A-1). An item's mechanical state, possession and attunement are kept per campaign:
    two campaigns on one timeline may hold the same item in different condition, with different holders and different
    attuned characters. This revision stages the three campaign-keyed tables EMPTY. Nothing reads or writes them until
    the G3 cutover (P15-C19); every runtime path keeps the legacy timeline tables. Ownership
    (campaign.item_ownership) and location history (campaign.character_location_history) stay shared timeline
    narrative (OD-20) and are not touched. Under A-1 no legacy row is converted, copied or inferred.

Forward migration:
    Creates `campaign.campaign_item_state`, `campaign.campaign_inventory_entries` and
    `campaign.campaign_item_attunements`, mirroring the legacy columns, domains and checks, keyed by campaign:
    - Keys: a surrogate primary key as legacy; UNIQUE (campaign_id, item_instance_id) on item state and on
      possession (one possession per campaign and item); a partial UNIQUE (campaign_id, item_instance_id) WHERE
      broken_world_time_id IS NULL on attunements (one open attunement per campaign and item).
    - K1: (campaign_id, timeline_id) references campaign.campaigns (campaign_id, timeline_id) ON DELETE RESTRICT
      (`ux_campaigns_campaign_timeline`, revision 157).
    - K2: campaign_id, timeline_id and item_instance_id are immutable, and so is an attunement's character_id
      (core.enforce_immutable_columns).
    - W1: the item, holder, container, location, attuned character and world times belong to the campaign's world.
      Reuses campaign.enforce_item_state_world() and campaign.enforce_inventory_entry_world(), whose bodies read only
      NEW.timeline_id, NEW.item_instance_id, NEW.holder_entity_id, NEW.container_id and NEW.location_id. The legacy
      campaign.enforce_item_attunement_world() is NOT reused: its ordering error names NEW.item_attunement_id, a
      column the new table does not have, so a new function mirrors it (including the broken-after-attuned
      ordering).
    - E1: reuses revision 157's campaign.enforce_campaign_state_event_campaign() (reads NEW.last_event_id,
      NEW.campaign_id and NEW.timeline_id).
    - F1: every reference is ON DELETE RESTRICT except last_event_id (SET NULL, as legacy); every foreign key is
      indexed.
    - The mirrored checks: item charges in range; at most one of holder, container and location; a container is not
      the item itself; a broken attunement was attuned.
    - The per-(campaign, character) attunement limit stays a command rule (plan section 3.2 U1).
    No ruleset-bound column is added, so rules.enforce_world_ruleset_still_in_use() (V2) is not touched. Grants are
    the campaign schema's defaults (app_read_write SELECT, INSERT, UPDATE, DELETE).

Rollback:
    Refuses, naming the table, while any of the three tables holds a row. Otherwise drops the tables and the new
    function. Revision 157's objects are untouched.

Data implications:
    None. No existing row is read, converted, written or changed.

Locking considerations:
    The new foreign keys take SHARE ROW EXCLUSIVE briefly on their referenced tables (campaigns, item instances,
    entities, containers, locations, characters, world times, events). No existing table is rewritten.
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "158_campaign_item_state"
down_revision = "157_campaign_character_state"
branch_labels = None
depends_on = None

_STATE = "campaign.campaign_item_state"
_ENTRIES = "campaign.campaign_inventory_entries"
_ATTUNEMENTS = "campaign.campaign_item_attunements"
_TABLES = (_STATE, _ENTRIES, _ATTUNEMENTS)
_NEW_FUNCTION = "campaign.enforce_campaign_item_attunement_world()"

_STAGED = "Staged (P15-C15); not read or written by the application until the G1/G2/G3 cutover."
_TIMELINE_COMMENT = (
    "Denormalized from the campaign: always equal to campaign.campaigns.timeline_id (the composite "
    "foreign key on (campaign_id, timeline_id))."
)
_LAST_EVENT_COMMENT = (
    "The event of this campaign that produced this row's current values, when there was one "
    "(conventions §13.4 and §13.6). NULL for administrative changes with no causing event."
)
_STATE_COMMENT = (
    "An item instance's mechanical state in one campaign (ADR 0021 OD-1): quantity, condition, "
    "charges, equipped and destroyed. One row per (campaign, item instance); no row means the "
    "definition's defaults in that campaign. " + _STAGED
)
_ENTRIES_COMMENT = (
    "Who or what possesses an item instance in one campaign (ADR 0021 OD-1, OD-22). At most one of "
    "holder_entity_id, container_id and location_id is set. One row per (campaign, item instance); "
    "no row means unheld, with no recorded place in that campaign. Legal ownership stays shared "
    "timeline narrative (campaign.item_ownership, OD-20). " + _STAGED
)
_ATTUNEMENTS_COMMENT = (
    "A character's attunement to an item instance in one campaign (ADR 0021 OD-1). "
    "broken_world_time_id NULL means the attunement is open; at most one open attunement per "
    "(campaign, item instance). The per-(campaign, character) limit is a command rule. " + _STAGED
)


def _quote(value: str) -> str:
    return value.replace("'", "''")


def _comment(kind: str, target: str, value: str) -> None:
    op.execute(f"COMMENT ON {kind} {target} IS '{_quote(value)}';")


def _scope_key(table: str) -> str:
    return f"""
            CONSTRAINT fk_{table}_campaign_timeline
                FOREIGN KEY (campaign_id, timeline_id)
                REFERENCES campaign.campaigns (campaign_id, timeline_id) ON DELETE RESTRICT"""


def upgrade() -> None:
    """Apply the migration."""
    # --- item state ---------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_STATE} (
            campaign_item_state_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            campaign_id            UUID NOT NULL,
            timeline_id            UUID NOT NULL,
            item_instance_id       UUID NOT NULL
                                   REFERENCES world.item_instances(item_instance_id) ON DELETE RESTRICT,
            quantity               core.nonnegative_integer NOT NULL DEFAULT 1,
            condition_percentage   core.percentage_0_100,
            charges_current        core.nonnegative_integer,
            charges_maximum        core.nonnegative_integer,
            is_equipped            BOOLEAN NOT NULL DEFAULT false,
            is_destroyed           BOOLEAN NOT NULL DEFAULT false,
            last_event_id          UUID
                                   REFERENCES narrative.events(event_id) ON DELETE SET NULL,
            created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ux_campaign_item_state_campaign_item UNIQUE (campaign_id, item_instance_id),
            CONSTRAINT ck_campaign_item_state_charges_range CHECK (
                charges_current IS NULL OR charges_maximum IS NULL OR charges_current <= charges_maximum
            ),{_scope_key("campaign_item_state")}
        );
    """)
    _comment("TABLE", _STATE, _STATE_COMMENT)
    _comment("COLUMN", f"{_STATE}.timeline_id", _TIMELINE_COMMENT)
    _comment("COLUMN", f"{_STATE}.last_event_id", _LAST_EVENT_COMMENT)
    op.execute(
        f"CREATE INDEX ix_campaign_item_state_item_instance_id ON {_STATE} (item_instance_id);"
    )
    op.execute(f"""
        CREATE INDEX ix_campaign_item_state_last_event_id ON {_STATE} (last_event_id)
        WHERE last_event_id IS NOT NULL;
    """)

    # --- possession ---------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_ENTRIES} (
            campaign_inventory_entry_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            campaign_id      UUID NOT NULL,
            timeline_id      UUID NOT NULL,
            item_instance_id UUID NOT NULL
                             REFERENCES world.item_instances(item_instance_id) ON DELETE RESTRICT,
            holder_entity_id UUID
                             REFERENCES core.entities(entity_id) ON DELETE RESTRICT,
            container_id     UUID
                             REFERENCES world.item_containers(container_id) ON DELETE RESTRICT,
            location_id      UUID
                             REFERENCES world.locations(location_id) ON DELETE RESTRICT,
            last_event_id    UUID
                             REFERENCES narrative.events(event_id) ON DELETE SET NULL,
            created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ux_campaign_inventory_entries_campaign_item UNIQUE (campaign_id, item_instance_id),
            CONSTRAINT ck_campaign_inventory_entries_at_most_one_place CHECK (
                num_nonnulls(holder_entity_id, container_id, location_id) <= 1
            ),
            CONSTRAINT ck_campaign_inventory_entries_container_not_self CHECK (
                container_id IS NULL OR container_id <> item_instance_id
            ),{_scope_key("campaign_inventory_entries")}
        );
    """)
    _comment("TABLE", _ENTRIES, _ENTRIES_COMMENT)
    _comment("COLUMN", f"{_ENTRIES}.timeline_id", _TIMELINE_COMMENT)
    _comment("COLUMN", f"{_ENTRIES}.last_event_id", _LAST_EVENT_COMMENT)
    op.execute(
        f"CREATE INDEX ix_campaign_inventory_entries_item_instance_id ON {_ENTRIES} (item_instance_id);"
    )
    for column in ("holder_entity_id", "container_id", "location_id", "last_event_id"):
        op.execute(f"""
            CREATE INDEX ix_campaign_inventory_entries_{column} ON {_ENTRIES} ({column})
            WHERE {column} IS NOT NULL;
        """)

    # --- attunement ---------------------------------------------------------------------------------
    op.execute(f"""
        CREATE TABLE {_ATTUNEMENTS} (
            campaign_item_attunement_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            campaign_id           UUID NOT NULL,
            timeline_id           UUID NOT NULL,
            item_instance_id      UUID NOT NULL
                                  REFERENCES world.item_instances(item_instance_id) ON DELETE RESTRICT,
            character_id          UUID NOT NULL
                                  REFERENCES character.characters(character_id) ON DELETE RESTRICT,
            attuned_world_time_id UUID
                                  REFERENCES core.world_times(world_time_id) ON DELETE RESTRICT,
            broken_world_time_id  UUID
                                  REFERENCES core.world_times(world_time_id) ON DELETE RESTRICT,
            last_event_id         UUID
                                  REFERENCES narrative.events(event_id) ON DELETE SET NULL,
            created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_campaign_item_attunements_broken_requires_attuned CHECK (
                broken_world_time_id IS NULL OR attuned_world_time_id IS NOT NULL
            ),{_scope_key("campaign_item_attunements")}
        );
    """)
    _comment("TABLE", _ATTUNEMENTS, _ATTUNEMENTS_COMMENT)
    _comment("COLUMN", f"{_ATTUNEMENTS}.timeline_id", _TIMELINE_COMMENT)
    _comment("COLUMN", f"{_ATTUNEMENTS}.last_event_id", _LAST_EVENT_COMMENT)
    op.execute(f"""
        CREATE UNIQUE INDEX ux_campaign_item_attunements_open_per_item
        ON {_ATTUNEMENTS} (campaign_id, item_instance_id)
        WHERE broken_world_time_id IS NULL;
    """)
    op.execute(f"""
        CREATE INDEX ix_campaign_item_attunements_campaign_character
        ON {_ATTUNEMENTS} (campaign_id, character_id);
    """)
    op.execute(
        f"CREATE INDEX ix_campaign_item_attunements_item_instance_id ON {_ATTUNEMENTS} (item_instance_id);"
    )
    op.execute(
        f"CREATE INDEX ix_campaign_item_attunements_character_id ON {_ATTUNEMENTS} (character_id);"
    )
    for column in ("attuned_world_time_id", "broken_world_time_id", "last_event_id"):
        op.execute(f"""
            CREATE INDEX ix_campaign_item_attunements_{column} ON {_ATTUNEMENTS} ({column})
            WHERE {column} IS NOT NULL;
        """)

    # --- the new attunement world function (W1 plus ordering) ---------------------------------------
    op.execute(f"""
        CREATE FUNCTION {_NEW_FUNCTION}
        RETURNS trigger LANGUAGE plpgsql AS $fn$
        DECLARE
            v_timeline_world   UUID;
            v_item_world       UUID;
            v_character_world  UUID;
            v_attuned_world    UUID;
            v_attuned_sort_key BIGINT;
            v_broken_world     UUID;
            v_broken_sort_key  BIGINT;
        BEGIN
            SELECT world_id INTO v_timeline_world
            FROM campaign.timelines WHERE timeline_id = NEW.timeline_id;

            SELECT world_id INTO v_item_world
            FROM core.entities WHERE entity_id = NEW.item_instance_id;
            IF v_item_world IS DISTINCT FROM v_timeline_world THEN
                RAISE EXCEPTION
                    'Timeline % belongs to world %, but item instance % belongs to world %',
                    NEW.timeline_id, v_timeline_world, NEW.item_instance_id, v_item_world
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            SELECT world_id INTO v_character_world
            FROM core.entities WHERE entity_id = NEW.character_id;
            IF v_character_world IS DISTINCT FROM v_timeline_world THEN
                RAISE EXCEPTION
                    'Item attunement belongs to world %, but character % belongs to world %',
                    v_timeline_world, NEW.character_id, v_character_world
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF NEW.attuned_world_time_id IS NOT NULL THEN
                SELECT world_id, sort_key INTO v_attuned_world, v_attuned_sort_key
                FROM core.world_times WHERE world_time_id = NEW.attuned_world_time_id;
                IF v_attuned_world IS DISTINCT FROM v_timeline_world THEN
                    RAISE EXCEPTION
                        'Item attunement belongs to world %, but attuned_world_time_id % belongs to world %',
                        v_timeline_world, NEW.attuned_world_time_id, v_attuned_world
                        USING ERRCODE = 'integrity_constraint_violation';
                END IF;
            END IF;

            IF NEW.broken_world_time_id IS NOT NULL THEN
                SELECT world_id, sort_key INTO v_broken_world, v_broken_sort_key
                FROM core.world_times WHERE world_time_id = NEW.broken_world_time_id;
                IF v_broken_world IS DISTINCT FROM v_timeline_world THEN
                    RAISE EXCEPTION
                        'Item attunement belongs to world %, but broken_world_time_id % belongs to world %',
                        v_timeline_world, NEW.broken_world_time_id, v_broken_world
                        USING ERRCODE = 'integrity_constraint_violation';
                END IF;
                IF v_broken_sort_key <= v_attuned_sort_key THEN
                    RAISE EXCEPTION
                        'Campaign item attunement % broken_world_time_id must be strictly after '
                        'attuned_world_time_id', NEW.campaign_item_attunement_id
                        USING ERRCODE = 'integrity_constraint_violation';
                END IF;
            END IF;

            RETURN NEW;
        END
        $fn$;
    """)
    op.execute(f"""
        COMMENT ON FUNCTION {_NEW_FUNCTION} IS
        'Same-world guard for campaign.campaign_item_attunements plus broken-after-attuned ordering (P15-C15; mirrors '
        'campaign.enforce_item_attunement_world(), which names the legacy primary key). {_quote(_STAGED)}';
    """)

    # --- triggers -----------------------------------------------------------------------------------
    for table, prefix, immutable, world in (
        (
            _STATE,
            "tr_campaign_item_state",
            ("item_instance_id",),
            "campaign.enforce_item_state_world()",
        ),
        (
            _ENTRIES,
            "tr_campaign_inventory_entries",
            ("item_instance_id",),
            "campaign.enforce_inventory_entry_world()",
        ),
        (
            _ATTUNEMENTS,
            "tr_campaign_item_attunements",
            ("item_instance_id", "character_id"),
            _NEW_FUNCTION,
        ),
    ):
        columns = ", ".join(f"'{c}'" for c in ("campaign_id", "timeline_id", *immutable))
        op.execute(f"""
            CREATE TRIGGER {prefix}_enforce_immutable
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION core.enforce_immutable_columns({columns});
        """)
        for name, function in (
            ("enforce_world", world),
            ("enforce_event_campaign", "campaign.enforce_campaign_state_event_campaign()"),
        ):
            op.execute(f"""
                CREATE TRIGGER {prefix}_{name}
                BEFORE INSERT OR UPDATE ON {table}
                FOR EACH ROW EXECUTE FUNCTION {function};
            """)
        op.execute(f"""
            CREATE TRIGGER {prefix}_set_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION core.set_updated_at();
        """)


def downgrade() -> None:
    """Revert the migration; refused while any campaign item-state row exists."""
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
    for table in reversed(_TABLES):
        op.execute(f"DROP TABLE {table};")
    op.execute(f"DROP FUNCTION {_NEW_FUNCTION};")
