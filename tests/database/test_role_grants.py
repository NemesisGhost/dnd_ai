"""Tests for the ADR 0009 ownership chain and the grants that depend on it.

These exist because the failure they catch is silent. If `SET ROLE
migration_owner` stops holding, tables come out owned by whoever connected,
`ALTER DEFAULT PRIVILEGES FOR ROLE migration_owner` never fires for them, and
the application roles receive nothing — while migrations succeed, every test
using the admin connection passes, and CI goes green. Only the running
application notices, in a later phase that did not cause the problem.

Checked for every table rather than a sample (one check each for owners, required
grants and forbidden grants, each reporting every mismatch), so a table added
without the right ownership is caught by the suite rather than by production.

See docs/PLAN.md §23.1 (recurring obligations) and
docs/adr/0009-separate-owning-role-from-login-roles.md.
"""

import pytest
from sqlalchemy import Connection, Engine, text

pytestmark = pytest.mark.database

# Every table the project has created so far. Add to this when adding tables —
# the point is total coverage, not a representative sample.
MANAGED_TABLES = [
    ("core", "canon_statuses"),
    ("core", "lifecycle_statuses"),
    ("core", "source_types"),
    ("security", "users"),
    ("security", "roles"),
    ("core", "worlds"),
    ("core", "entity_types"),
    ("core", "sources"),
    ("core", "entities"),
    ("core", "name_types"),
    ("core", "entity_names"),
    ("core", "tags"),
    ("core", "entity_tags"),
    ("core", "world_time_precisions"),
    ("core", "calendars"),
    ("core", "calendar_months"),
    ("core", "world_times"),
    ("audit", "change_actions"),
    ("campaign", "timelines"),
    ("campaign", "parties"),
    ("campaign", "party_memberships"),
    ("campaign", "campaigns"),
    ("campaign", "campaign_parties"),
    ("campaign", "sessions"),
    ("rules", "rulesets"),
    ("rules", "ruleset_versions"),
    ("rules", "world_rulesets"),
    ("rules", "abilities"),
    ("rules", "species"),
    ("rules", "damage_types"),
    ("rules", "conditions"),
    ("rules", "creature_types"),
    ("rules", "languages"),
    ("rules", "proficiency_types"),
    ("rules", "resource_definitions"),
    ("rules", "skills"),
    ("rules", "classes"),
    ("rules", "subclasses"),
    ("rules", "features"),
    ("rules", "feats"),
    ("rules", "spells"),
    ("character", "characters"),
    ("character", "npc_portrayal_profiles"),
    ("character", "npcs"),
    ("character", "player_characters"),
    ("character", "character_descriptions"),
    ("character", "character_languages"),
    ("character", "character_senses"),
    ("character", "character_movements"),
    ("character", "character_builds"),
    ("character", "character_ability_scores"),
    ("character", "character_class_levels"),
    ("character", "character_proficiencies"),
    ("character", "character_features"),
    ("character", "character_spellcasting_profiles"),
    ("character", "character_known_spells"),
    ("character", "character_prepared_spells"),
    # P15-C15-S01-T01 (revision 157): campaign-keyed character state, staged empty, with the
    # campaign schema's default grants.
    ("campaign", "campaign_character_state"),
    ("campaign", "campaign_character_conditions"),
    ("campaign", "campaign_character_resources"),
    # P15-C20-S02-T02 (revision 166): designation history. Its narrower grants are asserted exactly in
    # TABLE_SPECIFIC_GRANTS below instead of the blanket full-DML expectation; every other check still applies.
    ("campaign", "campaign_self_manageable_conditions"),
    # Phase 5 — locations and dungeon structure
    ("world", "locations"),
    ("world", "settlements"),
    ("world", "buildings"),
    ("world", "dungeons"),
    ("world", "dungeon_areas"),
    ("world", "connection_types"),
    ("world", "area_connections"),
    ("world", "area_features"),
    ("world", "area_hazards"),
    ("world", "area_interactables"),
    ("campaign", "character_location_history"),
    ("campaign", "location_state"),
    ("campaign", "connection_statuses"),
    ("campaign", "area_connection_state"),
    ("campaign", "area_feature_state"),
    ("campaign", "hazard_statuses"),
    ("campaign", "hazard_state"),
    ("campaign", "interactable_statuses"),
    ("campaign", "interactable_state"),
    # Phase 5 — knowledge (pulled forward from Phase 7)
    ("knowledge", "knowledge_types"),
    ("knowledge", "truth_statuses"),
    ("knowledge", "knowledge_items"),
    ("knowledge", "entity_knowledge"),
    ("knowledge", "party_discoveries"),
    # Phase 6 — narrative events
    ("narrative", "event_statuses"),
    ("narrative", "event_types"),
    ("narrative", "event_participant_roles"),
    ("narrative", "events"),
    ("narrative", "event_participants"),
    ("narrative", "event_locations"),
    ("narrative", "event_causes"),
    ("narrative", "event_effects"),
    # Phase 15 checkpoint 15.2E-1 (revision 124): event corrections.
    ("narrative", "event_corrections"),
    # CP-9b (revision 140): clock advance details.
    ("narrative", "clock_advance_details"),
    ("narrative", "event_observations"),
    # Phase 6 — interactions
    ("interaction", "interaction_types"),
    ("interaction", "interactions"),
    ("interaction", "actions"),
    ("interaction", "targets"),
    ("interaction", "check_requests"),
    ("interaction", "check_results"),
    ("interaction", "consequences"),
    ("interaction", "external_messages"),
    # Phase 7 — quests and knowledge
    ("narrative", "story_arcs"),
    ("narrative", "quests"),
    ("narrative", "quest_stages"),
    ("narrative", "objective_types"),
    ("narrative", "quest_objectives"),
    ("narrative", "objective_dependencies"),
    ("narrative", "quest_participants"),
    ("narrative", "quest_outcomes"),
    ("narrative", "quest_rewards"),
    ("campaign", "quest_statuses"),
    ("campaign", "quest_state"),
    ("campaign", "objective_statuses"),
    ("campaign", "objective_state"),
    ("knowledge", "knowledge_versions"),
    ("knowledge", "expertise_domains"),
    ("knowledge", "character_expertise"),
    ("knowledge", "information_transfers"),
    ("knowledge", "public_knowledge"),
    ("campaign", "party_knowledge"),
    # Phase 8 — relationships and organizations
    ("world", "relationship_types"),
    ("world", "relationship_participant_roles"),
    ("world", "relationships"),
    ("world", "relationship_participants"),
    ("world", "relationship_perspectives"),
    ("world", "organization_types"),
    ("world", "organizations"),
    ("world", "businesses"),
    ("world", "governments"),
    ("world", "military_units"),
    ("world", "political_factions"),
    ("world", "religions"),
    ("world", "religious_organizations"),
    ("character", "character_religious_affiliations"),
    ("world", "organization_memberships"),
    ("world", "employment_relationships"),
    ("world", "ownership_relationships"),
    ("world", "family_relationships"),
    ("world", "political_relationships"),
    ("world", "route_relationships"),
    ("campaign", "organization_statuses"),
    ("campaign", "organization_state"),
    ("campaign", "relationship_statuses"),
    ("campaign", "relationship_state"),
    # Phase 15 checkpoint 15.2W-2 (revision 118): the campaign clock.
    ("campaign", "timeline_clocks"),
    # Phase 15 checkpoint 15.2D-2 (revision 123): session participants.
    ("campaign", "session_participants"),
    # Phase 15 checkpoint 15.3C-1 (revision 134): sources attached to an entity.
    ("core", "entity_source_links"),
    # Phase 9 — item domain
    ("rules", "item_categories"),
    ("rules", "item_definitions"),
    ("world", "item_instances"),
    ("world", "item_containers"),
    ("campaign", "item_ownership"),
    # P15-C15-S01-T02 (revision 158): campaign-keyed item state, staged empty, with the campaign
    # schema's default grants.
    ("campaign", "campaign_item_state"),
    ("campaign", "campaign_inventory_entries"),
    ("campaign", "campaign_item_attunements"),
    ("knowledge", "item_identification"),
    # Phase 9 — encounter domain
    ("narrative", "encounters"),
    ("narrative", "encounter_participants"),
    ("narrative", "encounter_rounds"),
    ("interaction", "combat_actions"),
    ("narrative", "encounter_turns"),
    # Phase 10, workstream 1 — security, identity, and access
    ("security", "membership_statuses"),
    ("security", "character_relationship_types"),
    ("security", "capabilities"),
    ("security", "external_identities"),
    ("security", "service_accounts"),
    ("security", "campaign_memberships"),
    ("security", "campaign_invitations"),
    ("security", "role_capabilities"),
    ("security", "membership_roles"),
    ("security", "membership_character_relationships"),
    ("security", "character_relationship_type_capabilities"),
    ("security", "access_groups"),
    ("security", "access_group_memberships"),
    ("security", "resource_grants"),
    # Phase 10, workstream 6 correction pass — durable command idempotency
    ("security", "idempotent_requests"),
    # Phase 10, workstream 32 — first-campaign entitlement
    ("security", "timeline_bootstrap_grants"),
    # Phase 10, workstream 33 — pre-campaign idempotency
    ("security", "campaign_creation_reservations"),
    # Phase 12 — rules/reference corpus: the registered source document
    # itself lives in core (alongside its §5.5 siblings, core.sources/.
    # source_types), while the corpus's extracted/indexed/retrieved halves
    # live in ai.* — out of this file's scope entirely, since 'ai' is not
    # a MANAGED_SCHEMAS entry (see that list's own comment).
    ("core", "source_documents"),
    # Phase 11R workstream A/B — local accounts and browser sessions
    # (migration 099)
    ("security", "local_credentials"),
    ("security", "user_activation_tokens"),
    ("security", "password_reset_tokens"),
    ("security", "browser_sessions"),
    # Phase 11R workstream D — Foundry hybrid pairing (migration 100)
    ("security", "foundry_connections"),
    ("security", "foundry_pairing_codes"),
    ("security", "foundry_devices"),
    ("security", "foundry_access_tokens"),
    # Phase 13E-B checkpoint 8a — single-link campaign-invitation onboarding
    # (migration 107)
    ("security", "invitation_onboarding_sessions"),
    # Phase 13 navigation and settings redesign — user portal preferences
    # (migration 109)
    ("security", "user_portal_preferences"),
    # Phase 14 — world authoring authority and actor-scoped idempotency
    # (migrations 110, 112)
    ("security", "world_roles"),
    ("security", "world_memberships"),
    # Scoped roles (ADR 0020): system roles (migration 137), world use grants (137)
    ("security", "system_roles"),
    ("security", "user_system_roles"),
    ("security", "world_use_grants"),
    # P03-A A1 reveal delegations (migration 141)
    ("security", "character_reveal_delegations"),
    # P15-C11-S02-T02 assign-control delegations (migration 151)
    ("security", "character_assign_control_delegations"),
    # P03-A A2a public-profile origins lookup (migration 142)
    ("campaign", "public_profile_field_origins"),
    # P03-A A3a revelation audience-kind lookup (migration 145)
    ("security", "revelation_audience_kinds"),
    ("security", "actor_idempotent_requests"),
]

# audit.change_log is deliberately excluded from MANAGED_TABLES: it is
# append-only to application roles (conventions §24.2), so the blanket
# "app_read_write holds full DML" expectation below does not apply to it.
# Its grants are asserted in test_audit_change_log.py instead.
#
# Every other table above holds the standard full-DML grant even where a
# *trigger* also makes it conditionally append-only (narrative.event_
# participants/_locations/_causes/_observations once their event leaves
# draft, revision 065; interaction.actions/targets/check_requests/
# check_results/external_messages once their interaction leaves initiated,
# revision 067). Those triggers enforce a state-dependent invariant business
# logic owns; unlike change_log, there is no state in which app_read_write
# should structurally lack UPDATE/DELETE on these tables — narrowing the
# GRANT itself would also block the legitimate pre-lock case (a still-draft
# event, a still-initiated interaction) the triggers are designed to allow.
EXCLUDED_TABLES: dict[tuple[str, str], str] = {
    ("audit", "change_log"): (
        "append-only to application roles at the grant level (conventions §24.2) — "
        "narrower grants than the standard set, asserted in test_audit_change_log.py"
    ),
    ("core", "entity_revisions"): (
        "append-only revision history (Phase 15, revision 117): app roles hold SELECT/INSERT "
        "only, and the reporting role holds nothing — asserted in test_entity_revisions.py"
    ),
    ("campaign", "character_public_profiles"): (
        "the public-profile draft (P03-A A2a, revision 142): app roles hold SELECT/INSERT/UPDATE "
        "but never DELETE or TRUNCATE, and the reporting role holds nothing — asserted in "
        "test_character_public_profile_schema.py"
    ),
    ("campaign", "character_public_profile_releases"): (
        "append-only releases (P03-A A2a, revision 142): app roles hold SELECT/INSERT only, and "
        "the reporting role holds nothing — asserted in test_character_public_profile_schema.py"
    ),
    ("campaign", "player_profile_fields"): (
        "the player-profile field catalog (P03-A A5a, revision 147): app_read_write holds SELECT only; "
        "asserted in test_character_player_profiles_schema.py"
    ),
    ("campaign", "character_player_profiles"): (
        "the player-profile head (P03-A A5a, revision 147; grants widened by revision 152, P15-C12): "
        "app_read_write holds SELECT/INSERT/UPDATE but never DELETE or TRUNCATE and the other roles "
        "hold nothing - asserted in test_character_player_profiles_schema.py"
    ),
    ("campaign", "character_player_profile_versions"): (
        "append-only player-profile versions (P03-A A5a, revision 147; grants widened by revision "
        "152, P15-C12): app_read_write holds SELECT/INSERT only and the other roles hold nothing - "
        "asserted in test_character_player_profiles_schema.py"
    ),
    ("security", "character_revelations"): (
        "closed-once revelations (P03-A A3a, revision 145): app roles hold SELECT/INSERT and "
        "UPDATE of the closure columns only, never DELETE or TRUNCATE, and the reporting role "
        "holds nothing — asserted in test_character_revelations_schema.py"
    ),
    ("security", "character_revelation_members"): (
        "the campaign_current snapshot (P03-A A3a, revision 145): app roles hold SELECT/INSERT "
        "and UPDATE of the removal columns only, never DELETE or TRUNCATE, and the reporting "
        "role holds nothing — asserted in test_character_revelations_schema.py"
    ),
    ("character", "authoring_operations"): (
        "P15-C13-S01-T01 authoring responsibility (revision 153), stored and not consulted: "
        "app_read_write holds SELECT only and the other roles hold nothing until the S02 "
        "writers - asserted in test_character_authoring_responsibility_schema.py"
    ),
    ("character", "build_scopes"): (
        "P15-C14-S01-T02 build-scope lookup (revision 155), granted as character.authoring_operations: "
        "app_read_write holds SELECT only and the other roles hold nothing - asserted in "
        "test_build_scope_migration.py"
    ),
    ("campaign", "mechanical_state_origins"): (
        "P15-C15-S01-T01 mechanical-state origin lookup (revision 157), granted as character.build_scopes: "
        "app_read_write holds SELECT only and the other roles hold nothing - asserted in "
        "test_campaign_character_state_migration.py"
    ),
    ("campaign", "effect_classes"): (
        "P15-C16-S01-T01 effect-class lookup (revision 159), granted as campaign.mechanical_state_origins: "
        "app_read_write holds SELECT only and the other roles hold nothing - asserted in "
        "test_effect_classification_migration.py"
    ),
    ("campaign", "effect_attribution_bases"): (
        "P15-C16-S01-T01 attribution-basis lookup (revision 159), granted as campaign.effect_classes - "
        "asserted in test_effect_classification_migration.py"
    ),
    ("campaign", "effect_component_classes"): (
        "P15-C16-S01-T01 effect-code registry (revision 159), closed and append-only: app_read_write holds "
        "SELECT only and the other roles hold nothing - asserted in test_effect_classification_migration.py"
    ),
    ("campaign", "event_effect_attributions"): (
        "P15-C16-S01-T01 origin attributions (revision 159), append-only: app_read_write holds SELECT and "
        "INSERT only, never UPDATE, DELETE or TRUNCATE, and the other roles hold nothing - asserted in "
        "test_effect_classification_migration.py"
    ),
    ("character", "character_authoring_delegations"): (
        "P15-C13 authoring responsibility (revisions 153-154), stored and not consulted: "
        "app_read_write holds SELECT, INSERT and UPDATE of the revocation pair only, never DELETE "
        "or TRUNCATE, and the other roles hold nothing - asserted in "
        "test_character_authoring_responsibility_schema.py"
    ),
    ("character", "character_authoring_origins"): (
        "P15-C13 authoring responsibility (revisions 153-154), stored and not consulted: "
        "app_read_write holds SELECT and INSERT only (an origin is immutable) and the other roles "
        "hold nothing - asserted in test_character_authoring_responsibility_schema.py"
    ),
    ("core", "alembic_version"): (
        "Alembic's own migration-bookkeeping table, not project data — owned and used "
        "by migration_runner/migration_owner only, never by an application role"
    ),
}

# Schemas MANAGED_TABLES claims full coverage of. Used only by the
# completeness tripwire below — a schema not listed here is out of scope for
# this file (e.g. a future 'ai' or 'quests' schema would get its own grants
# test file when it lands, the same way test_audit_change_log.py already
# does for one append-only table).
MANAGED_SCHEMAS = [
    "core",
    "security",
    "audit",
    "campaign",
    "rules",
    "character",
    "world",
    "knowledge",
    "narrative",
    "interaction",
]

# Privileges each application role must hold on every managed table.
# `app_read_only` is deliberately absent: since migration 115 it is deny-by-
# default (SELECT only on an explicit allowlist of lookup/reference tables), so
# its positive and negative grants are asserted in
# test_reporting_role_boundary.py rather than as a blanket expectation here.
EXPECTED_GRANTS = {
    "app_read_write": {"SELECT", "INSERT", "UPDATE", "DELETE"},
}


#: Managed tables whose deliberately narrower grants replace the blanket `EXPECTED_GRANTS` expectation, and only
#: that one: they stay in MANAGED_TABLES, so the owner, read-only-write and completeness checks still cover them.
#: Each entry is the exact set of table privileges every listed role holds, taken from the migrations and the role
#: policy (DATABASE_CONVENTIONS §27.1), not read back from a database:
#: - campaign.campaign_self_manageable_conditions (revision 166). app_read_write: the campaign schema's default
#:   SELECT/INSERT/UPDATE/DELETE (revision 001) minus the DELETE and TRUNCATE revision 166 revokes; its history
#:   trigger then admits only the one ending UPDATE. integration_worker: nothing (its default table privileges are
#:   in the `integration` schema only, revision 001, with USAGE on that schema only, revision 083; 166's revoke is
#:   defensive). app_read_only: nothing (deny-by-default since revision 115, and 166 revokes all).
TABLE_SPECIFIC_GRANTS: dict[tuple[str, str], dict[str, frozenset[str]]] = {
    ("campaign", "campaign_self_manageable_conditions"): {
        "app_read_write": frozenset({"SELECT", "INSERT", "UPDATE"}),
        "integration_worker": frozenset(),
        "app_read_only": frozenset(),
    },
}
#: Every table privilege PostgreSQL 18 knows, so an exact comparison also catches an excess grant.
TABLE_PRIVILEGES = (
    "SELECT",
    "INSERT",
    "UPDATE",
    "DELETE",
    "TRUNCATE",
    "REFERENCES",
    "TRIGGER",
    "MAINTAIN",
)

#: The role the owner check expects to own every managed table (ADR 0009).
EXPECTED_OWNER = "migration_owner"
#: The role whose write privileges are forbidden (the negative half of §32.1) and the privileges that count.
READ_ONLY_ROLE = "app_read_only"
WRITE_PRIVILEGES = frozenset({"INSERT", "UPDATE", "DELETE", "TRUNCATE"})

Privileges = dict[tuple[str, str, str], frozenset[str]]


def fetch_table_owners(connection: Connection) -> dict[tuple[str, str], str]:
    """(schema, table) -> `pg_tables.tableowner` for the tables of every managed schema, fetched once. A table
    absent from the result is absent from the database."""
    rows = connection.execute(
        text(
            "SELECT schemaname, tablename, tableowner FROM pg_tables WHERE schemaname = ANY(:schemas)"
        ),
        {"schemas": sorted({schema for schema, _table in MANAGED_TABLES})},
    )
    return {(r[0], r[1]): r[2] for r in rows}


def fetch_application_privileges(connection: Connection) -> Privileges:
    """(schema, table, grantee) -> the privileges `information_schema.role_table_grants` lists, for the roles the
    grant checks name, fetched once. A key that is absent means the view lists no privilege at all."""
    grantees = sorted({*EXPECTED_GRANTS, READ_ONLY_ROLE})
    rows = connection.execute(
        text(
            "SELECT table_schema, table_name, grantee, privilege_type "
            "FROM information_schema.role_table_grants "
            "WHERE table_schema = ANY(:schemas) AND grantee = ANY(:grantees)"
        ),
        {"schemas": sorted({schema for schema, _table in MANAGED_TABLES}), "grantees": grantees},
    )
    found: dict[tuple[str, str, str], set[str]] = {}
    for schema, table, grantee, privilege in rows:
        found.setdefault((schema, table, grantee), set()).add(privilege)
    return {key: frozenset(privileges) for key, privileges in found.items()}


@pytest.fixture(scope="module")
def application_privileges(postgres_engine: Engine) -> Privileges:
    """The privileges both grant checks compare, read once for the module."""
    with postgres_engine.connect() as connection:
        return fetch_application_privileges(connection)


def owner_mismatches(owners: dict[tuple[str, str], str]) -> list[str]:
    found = []
    for schema, table in sorted(MANAGED_TABLES):
        if (schema, table) not in owners:
            found.append(
                f"{schema}.{table}: the table is missing (expected owner {EXPECTED_OWNER})"
            )
        elif owners[(schema, table)] != EXPECTED_OWNER:
            found.append(
                f"{schema}.{table} is owned by {owners[(schema, table)]!r}, not {EXPECTED_OWNER}"
            )
    return found


def missing_grant_mismatches(privileges: Privileges) -> list[str]:
    """For each role in `EXPECTED_GRANTS`, every managed table whose granted privileges do not include all of the
    expected ones (extra privileges are not this check's concern)."""
    found = []
    for role in sorted(EXPECTED_GRANTS):
        expected = EXPECTED_GRANTS[role]
        for schema, table in sorted(MANAGED_TABLES):
            if (schema, table) in TABLE_SPECIFIC_GRANTS:
                continue  # asserted exactly by table_specific_grant_mismatches
            key = (schema, table, role)
            granted = privileges.get(key, frozenset())
            if not expected <= granted:
                found.append(
                    f"{schema}.{table}: {role} is missing {sorted(expected - granted)}"
                    + ("" if key in privileges else f" (no privilege is listed for {role} at all)")
                )
    return found


def table_specific_grant_mismatches(connection: Connection) -> list[str]:
    """Every table-specific entry is a managed table, and each listed role's effective privileges on it
    (`has_table_privilege`, so a grant through PUBLIC or a role membership counts) are exactly the expected set: a
    missing privilege and an excess one are both reported."""
    found = [
        f"{schema}.{table}: has table-specific grants but is not in MANAGED_TABLES"
        for schema, table in sorted(TABLE_SPECIFIC_GRANTS)
        if (schema, table) not in MANAGED_TABLES
    ]
    for (schema, table), roles in sorted(TABLE_SPECIFIC_GRANTS.items()):
        for role, expected in sorted(roles.items()):
            held = frozenset(
                privilege
                for privilege in TABLE_PRIVILEGES
                if connection.execute(
                    text("SELECT has_table_privilege(:role, :table, :privilege)"),
                    {"role": role, "table": f"{schema}.{table}", "privilege": privilege},
                ).scalar()
            )
            if held != expected:
                found.append(
                    f"{schema}.{table}: {role} holds {sorted(held)}, expected exactly {sorted(expected)}"
                )
    return found


def write_grant_mismatches(privileges: Privileges) -> list[str]:
    found = []
    for schema, table in sorted(MANAGED_TABLES):
        writes = privileges.get((schema, table, READ_ONLY_ROLE), frozenset()) & WRITE_PRIVILEGES
        if writes:
            found.append(
                f"{schema}.{table}: {READ_ONLY_ROLE} has write privileges {sorted(writes)}"
            )
    return found


def test_every_managed_table_is_owned_by_migration_owner(db_connection: Connection) -> None:
    mismatches = owner_mismatches(fetch_table_owners(db_connection))
    assert not mismatches, (
        f"{len(mismatches)} of {len(MANAGED_TABLES)} managed tables are not owned by {EXPECTED_OWNER}. "
        "SET ROLE is not holding — the application roles will silently have no access to these "
        "tables. See ADR 0009.\n" + "\n".join(f"  - {m}" for m in mismatches)
    )


def test_application_roles_hold_the_expected_grants_on_every_managed_table(
    application_privileges: Privileges,
) -> None:
    mismatches = missing_grant_mismatches(application_privileges)
    assert not mismatches, (
        f"{len(mismatches)} managed table/role pairs lack an expected grant. ALTER DEFAULT PRIVILEGES "
        "did not fire — most likely the table was not created by migration_owner.\n"
        + "\n".join(f"  - {m}" for m in mismatches)
    )


def test_tables_with_narrower_grants_hold_exactly_their_table_specific_privileges(
    db_connection: Connection,
) -> None:
    mismatches = table_specific_grant_mismatches(db_connection)
    assert not mismatches, f"{len(mismatches)} table-specific grant mismatch(es):\n" + "\n".join(
        f"  - {m}" for m in mismatches
    )


def test_read_only_role_holds_no_write_privilege_on_any_managed_table(
    application_privileges: Privileges,
) -> None:
    """app_read_only must hold no write privilege — the negative half of §32.1."""
    mismatches = write_grant_mismatches(application_privileges)
    assert not mismatches, (
        f"{READ_ONLY_ROLE} holds a write privilege on {len(mismatches)} managed tables:\n"
        + "\n".join(f"  - {m}" for m in mismatches)
    )


def test_migration_owner_cannot_log_in(db_connection: Connection) -> None:
    """The property the whole ADR 0009 split rests on."""
    can_login = db_connection.execute(
        text("SELECT rolcanlogin FROM pg_roles WHERE rolname = 'migration_owner'")
    ).scalar()
    assert can_login is False, (
        "migration_owner can log in. Granting it rds_iam would then force IAM "
        "auth on every role inheriting it, including the RDS master user."
    )


# ---------------------------------------------------------------------------
# app_read_write's privilege boundaries — the constrained identity the
# containerized `api` service connects as (compose.yaml's own comment on
# that service). Static, catalog-level checks only; a real authenticated
# connection as app_read_write, proving these boundaries are enforced in
# practice rather than merely declared, lives in
# tests/database/test_app_read_write_role.py.
# ---------------------------------------------------------------------------


def test_app_read_write_is_not_a_superuser(db_connection: Connection) -> None:
    is_superuser = db_connection.execute(
        text("SELECT rolsuper FROM pg_roles WHERE rolname = 'app_read_write'")
    ).scalar()
    assert is_superuser is False


def test_app_read_write_cannot_create_databases(db_connection: Connection) -> None:
    can_createdb = db_connection.execute(
        text("SELECT rolcreatedb FROM pg_roles WHERE rolname = 'app_read_write'")
    ).scalar()
    assert can_createdb is False


def test_app_read_write_cannot_create_roles(db_connection: Connection) -> None:
    can_createrole = db_connection.execute(
        text("SELECT rolcreaterole FROM pg_roles WHERE rolname = 'app_read_write'")
    ).scalar()
    assert can_createrole is False


def test_app_read_write_cannot_bypass_row_level_security(db_connection: Connection) -> None:
    can_bypass_rls = db_connection.execute(
        text("SELECT rolbypassrls FROM pg_roles WHERE rolname = 'app_read_write'")
    ).scalar()
    assert can_bypass_rls is False


def test_app_read_write_is_not_a_member_of_migration_owner(db_connection: Connection) -> None:
    is_member = db_connection.execute(
        text("""
            SELECT EXISTS (
                SELECT 1 FROM pg_auth_members m
                JOIN pg_roles r ON r.oid = m.roleid
                JOIN pg_roles mem ON mem.oid = m.member
                WHERE r.rolname = 'migration_owner' AND mem.rolname = 'app_read_write'
            )
        """)
    ).scalar()
    assert is_member is False, (
        "app_read_write is a member of migration_owner — it would inherit every "
        "privilege migration_owner has, including implicit ownership of everything "
        "migration_owner owns, defeating the entire ADR 0009 split for this role."
    )


def test_app_read_write_owns_no_schema(db_connection: Connection) -> None:
    owned_schemas = [
        row.schema_name
        for row in db_connection.execute(
            text(
                "SELECT nspname AS schema_name FROM pg_namespace n "
                "JOIN pg_roles r ON r.oid = n.nspowner WHERE r.rolname = 'app_read_write'"
            )
        )
    ]
    assert not owned_schemas, (
        f"app_read_write owns schema(s) {owned_schemas} — schema objects must be owned by "
        "migration_owner only (ADR 0009), never a login role."
    )


def test_managed_tables_covers_every_table_in_every_managed_schema(
    db_connection: Connection,
) -> None:
    """The recurring gap this file itself once had (docs/PLAN.md §23.1): a
    table added to a managed schema without a matching MANAGED_TABLES/
    EXCLUDED_TABLES entry silently gets no coverage above, and nothing failed
    to say so. MANAGED_TABLES stays a static, `parametrize`-compatible list
    (pytest collects parametrize arguments before any fixture, including a
    database connection, exists), but this one schema-driven test closes the
    completeness gap: it fails, by name, the moment a table exists in a
    managed schema that neither list accounts for.
    """
    live_tables = {
        (row.schemaname, row.tablename)
        for row in db_connection.execute(
            text("SELECT schemaname, tablename FROM pg_tables WHERE schemaname = ANY(:schemas)"),
            {"schemas": MANAGED_SCHEMAS},
        )
    }
    covered = set(MANAGED_TABLES) | set(EXCLUDED_TABLES)
    missing = live_tables - covered
    assert not missing, (
        f"tables present in a managed schema but missing from MANAGED_TABLES/"
        f"EXCLUDED_TABLES in test_role_grants.py: {sorted(missing)}"
    )

    stale = covered - live_tables
    assert not stale, (
        f"MANAGED_TABLES/EXCLUDED_TABLES in test_role_grants.py names a table that no "
        f"longer exists: {sorted(stale)}"
    )
