# P15-C15 plan: stage empty campaign-keyed mechanical state

**Current status:** **Merged** as PR #85 at `a8e3911ef461c23a879be57affa293f3ea96aadc` (2026-12-04T14:33:21Z), after exact-head CI run `47350085214` ([§10.9](#109-exact-head-ci-and-merge-bookkeeping-opus-2026-12-04)). Merged is not accepted. C15 staged empty tables only; no reader or writer switched and campaign-build activation stays refused. The cutover recovery checks (g1/g2/g3-live), Phase 17 restore drills, deployment and acceptance are still pending. The original status line below is kept as history.

**Status:** Opus plan, 2026-12-03. Planning only. No code, schema or data change, database reset, cutover, PR, deployment or acceptance.

**Baseline:** `phase15/completion` at `b4388739bdc19bbaf24d52afb36de06a4c1e8d26`: the C14 merge `d64602445b504cc08248496e0e945776c6b88586`, the test-only portal commit `d88ab548a3e741b3172c1ecd0836594c6e26e043` (not in PR #84, review pending; [C14 plan §10.18](p15-c14-actor-consumers-plan.md#1018-exact-head-ci-and-merge-bookkeeping-opus-2026-12-03)) and the C14 merge bookkeeping, equal to `origin`. Migration head: `156_portrayal_character_key`.

**Register rows:** [P15-C15](work-register.md#p15-c15), [S01](work-register.md#p15-c15-s01), [S01-T01](work-register.md#p15-c15-s01-t01), [S01-T02](work-register.md#p15-c15-s01-t02); [S02](work-register.md#p15-c15-s02) stays withdrawn. Downstream: [P15-C16](work-register.md#p15-c16) to [P15-C19](work-register.md#p15-c19), [P15-C20](work-register.md#p15-c20), [g1-live](work-register.md#g1-live) to [g4-live](work-register.md#g4-live), [actor-s](work-register.md#actor-s), [transfer](work-register.md#transfer).

**Governing sources:** [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) §3 (OD-1, OD-20, OD-21, R19-10 to R19-16), §3.2 (campaign-keyed storage), §3.4 (resolution), §3.9 (affected tables, commands and APIs), amendment A-1 and its Phase 15-wide application (§4.9); [rules foundations](rules-foundations.md) §5.1 and the P03-S obligations; [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification); [test grading](test-grading.md); [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md) §9, §11, §13, §19–§21, §25, §27, §31, §37.

## 1. Entry, policy and boundaries

### 1.1 Entry

- The register's entry criteria hold: [adr21](work-register.md#adr21) is an approved contract and [r01](work-register.md#r01) is owner accepted.
- C14 merged (PR #84). Its build-scope schema (revision 155), the X4 version guard and the transitional activation guard are inputs here.
- [S02](work-register.md#p15-c15-s02) and its tasks stay withdrawn (A-1). C15 is S01 alone.
- `d88ab548` is in this plan's ancestry. It touches only portal tests, so it does not block S01-T01. It needs its own bounded test-only review before the C15 PR (§8.3).

### 1.2 Disposable-data policy (A-1) carried through C15

| Former P03-S provision | Under A-1 in C15 |
|---|---|
| Retained timeline rows converted into campaign rows | **None.** The six campaign tables are created empty. No row is copied, attributed, inferred or backfilled. |
| Legacy timeline dual-read and the GM-only `legacy_shared_state` fallback | **Withdrawn.** No reader ever falls back to a timeline row. |
| Family manifest, membership hashes, owner dispositions, drift, `pending_drift` | **Withdrawn** ([family-manifest](work-register.md#family-manifest)). |
| Backfill, quarantine of retained rows, reviewed-family apply tooling, `mechanical_state_migration_records` | **Withdrawn.** No operator tooling is built. |
| `campaign.campaign_mechanical_initializations` (markers distinguishing migrated from pending families) | **Not built** (§4.3 R1). With nothing migrated there is no pending family; initialization is the subject's own row (§3.3). |
| `compatibility_status` / `quarantined_incompatible_version` on campaign item tables | **Not built.** Only retained-row migration or the disabled OD-21 copy could create an incompatible row; fresh writes go through the ED-12 version rule (C19). |
| Stopped-writer windows and per-window backups | Not required for data preservation. The recovery obligations that remain are stated in §8.2. |
| API and client compatibility; authorization, isolation, refusal, atomicity, idempotency and concurrency checks; fresh-schema install and backup/restore | **Kept.** |

Superseded text in the register, rules foundations and the ADR stays visible and marked.

### 1.3 What C15 stages and what C16–C20 switch

**C15 stages schema only.** It adds the six empty campaign-keyed tables and one lookup, with their integrity, privileges, comments, classification and documentation. **No writer switch in C15, and no reader switch either:** every command, query, route, portal view and Foundry call keeps reading and writing the legacy timeline tables, byte-for-byte as today. A source guard (§3.5) proves that no runtime path consults the new tables.

| Checkpoint | Switches (readers and writers together, per A-1) | Cutover record |
|---|---|---|
| **C16** (G4) | The effect registry `campaign.effect_component_classes` with its foreign key and coverage tests; `campaign.event_effect_attributions` (`authorized_at_write` only); mechanical effects require a `campaign_id`; every §2.4 reader and correction applies the disclosure rule. Pre-existing effects stay withheld. | [g4-live](work-register.md#g4-live), live no later than the first G1–G3 switch |
| **C17** (G1) | Character core: `campaign_character_state` readers and writers, `resolve_campaign_active_build`, the per-campaign version guard, the encounter `last_event_id` repair, refusal of campaign-less encounter damage, **and the lifting of the transitional `campaign_build_activation_requires_isolation` guard**. Legacy `character_state` is write-blocked. | [g1-live](work-register.md#g1-live) |
| **C18** (G2) | Conditions and resources. Legacy tables write-blocked. | [g2-live](work-register.md#g2-live) |
| **C19** (G3) | Item state, possession and attunement, with the split tokens (R19-11), the required ownership intent (R19-12), `change_item_ownership`, the ED-12 version rule and the per-(campaign, character) attunement limit. Legacy tables write-blocked. | [g3-live](work-register.md#g3-live) |
| **C20** | Bounded controller mechanics, each intent after its family's cutover. | — |
| [transfer](work-register.md#transfer) | OD-21 lineage seeding and cross-campaign copy, with `campaign_mechanical_lineages` and `mechanical_transfer_requests`. Disabled; not built in C15; enablement only after [actor-s](work-register.md#actor-s). | — |

**Correction carried forward.** The C14 plan (§1.3) said "C15 G1 removes this guard". In the current register, the G1 writer cutover is C17. C15 cannot lift the activation guard, because activation still writes the timeline-keyed legacy row. Rules foundations §5.1 (a+C) and the ADR §5 note gain this pointer (§8.1). C14's records are not rewritten.

## 2. Reader and writer inventory (ADR 0021 §3.9)

Verified at the baseline by source search over `src/dnd_ai`, `portal/src` and `foundry-module/scripts` for the six legacy tables (all access is raw SQL text) and the routes that reach them. The function names are the C17–C19 switch lists. **C15 changes none of them.**

### 2.1 G1 character core (`campaign.character_state`; switches in P15-C17)

| Kind | Sites |
|---|---|
| Writers | `commands/character_builds.initialize_character_state`, `activate_character_build` (via `_lock_state`); `commands/character_state._adjust_hit_points_impl`; `commands/encounters._resolve_combat_turn_impl` (damage, also reached by the Foundry combat sync in `commands/integration.py`); `commands/event_corrections._compensate` (HP and build reversals) |
| Readers | `queries/character.get_character_view`; `queries/character_sheet.get_character_sheet_view`; `queries/character_builds.get_character_builds` (the `state.initialized` flag and the active build); `queries/character_build_resolution.resolve_effective_character_build_id` (branch ancestry; replaced by `resolve_campaign_active_build`); `queries/encounter_preparation.get_encounter_preparation`; `commands/encounters._character_hit_points`; `commands/event_corrections._assess_effect` |
| Routes | `POST …/authoring/characters/{id}/state/initialize`, `GET …/builds`, `POST …/builds/{build_id}/activate`; `POST /campaigns/{id}/characters/{id}/hit-points`; `GET /campaigns/{id}/characters/{id}` and `…/sheet`; encounter `turns` and `end`; `POST …/integration/foundry/combat-sync` |
| Portal | `api/characterBuilds.ts` and `pages/CharacterBuildPages.tsx` (`state.initialized`, initialize, activate, `character_state_missing`); `api/characterSheet.ts`; `components/NpcRuntimePanel.tsx` |
| Foundry | `scripts/api-client.mjs`: `GET` character, `POST hit-points`, `POST combat-sync`, `sync-state` |
| Errors kept | 409 `character_state_not_initialized` (HP), 409 `character_state_exists` / `character_state_missing` (builds), 400 `build_ruleset_mismatch`, 409 `campaign_build_activation_requires_isolation` |

### 2.2 G2 conditions and resources (`character_conditions`, `character_resources`; P15-C18)

| Kind | Sites |
|---|---|
| Writers | `commands/character_state._apply_character_condition_impl`, `_remove_character_condition_impl`, `_adjust_character_resource_impl`. There is no correction writer: `condition_id` and `current_amount` are not in `domain/event_corrections.REVERSIBLE_COMPONENTS`. |
| Readers | `queries/character.get_character_view`; effects through the G4 readers |
| Routes | `POST …/characters/{id}/conditions`, `…/conditions/{condition_id}/remove`, `…/resources` |
| Clients | Foundry `api-client.mjs` (conditions, remove, resources); portal `components/NpcRuntimePanel.tsx` (the same three writes) and the character view |
| Semantics kept | Conditions are a row set with no initialization requirement. Resources must already be tracked: an untracked resource is the non-disclosing 404, and no command creates tracking yet. |

### 2.3 G3 item state, possession and attunement (`item_state`, `inventory_entries`, `item_attunements`; P15-C19)

| Kind | Sites |
|---|---|
| Writers | `commands/item_operations._write_state`, `_write_place`, `attune_item`, `end_item_attunement` (and the award and runtime operations built on them); `commands/items.transfer_item_possession`; `commands/event_corrections._compensate_item` |
| Readers | `commands/item_operations._load`, `_check_destination`; `commands/items._lock_item_instance`; `queries/inventory.get_inventory_view`; `queries/item_authoring.get_item_authoring`, `list_item_instances`; `queries/world_explorer.get_item_view`, `item_instance_in_context`; `api/characters.py` (inventory and attunement); `commands/event_corrections._assess_effect` |
| Routes | `POST /campaigns/{id}/items/{item}/award`, the runtime operations under `_RUNTIME`, `…/attune`, `…/transfer`; `GET /campaigns/{id}/parties/{party}/inventory` (in `api/item_authoring.py`); `GET …/characters/{id}/inventory`; `GET …/world/items/{item}`; item authoring reads |
| Portal | `api/items.ts`, `components/AwardItemSection.tsx`, `components/items/ItemPlaySections.tsx`, `useItemDrafts.ts`, `pages/CharacterInventoryRoutePage.tsx`, `pages/CampaignWorldDetailPage.tsx` |
| Foundry | None |
| Shared, unchanged | `campaign.item_ownership` and `campaign.character_location_history` stay timeline narrative (OD-20). No campaign table is created for them. |
| Semantics kept | An absent item-state row means the definition defaults (`commands/item_operations._State`). An absent possession row means unheld with no recorded place in this campaign (OD-22). An absent attunement means not attuned. |

### 2.4 G4 event visibility and attribution (`narrative.events`, `narrative.event_effects`; P15-C16)

- **Writers of effects.** There are 25 `INSERT INTO narrative.event_effects` sites in 17 command modules: `campaign_clock`, `character_builds`, `character_state` (4), `dungeon_state`, `encounters`, `event_corrections`, `interactions` (4), `items`, `item_operations`, `knowledge` (2), `knowledge_runtime`, `movement`, `party_members`, `quests`, `quest_runtime`, `relationships` (2), `travel`. The generic `POST /campaigns/{id}/events` records no effects.
- **Readers.** `queries/event_explanations`, `queries/event_authoring`, `queries/session_travel`, `queries/character_build_resolution` (build effects), `commands/event_corrections`, `commands/integration`, `commands/knowledge_definitions`, `commands/quest_definitions`; `campaign.effective_events()` callers in `commands/timelines`, `queries/timelines`, `commands/event_corrections` and `queries/character_build_resolution`.
- **Routes and clients.** Event explanations and corrections, `POST …/events`, session activity, recent events (`/summary`), `GET …/world/events/{id}`. Portal: `EventPages`, `EventExplanation`, `RecentEventsSection`, `SessionActivity`, `SessionReview`, `WorldEventDetailPage`, `api/eventAuthoring.ts`.
- **Schema facts.** `narrative.events.campaign_id` is nullable (`ON DELETE SET NULL`), and so is `campaign.encounters.campaign_id`. No registry or attribution table exists yet.

### 2.5 Campaign creation, branching, archival and lineage

- **Creation.** `commands/campaigns.create_campaign` writes no mechanical state. A new campaign has no campaign rows, so every character in it reads as uninitialized once its family switches (§3.3). That is the ADR §3.4 outcome "without a lineage, the campaign starts empty" (T24). Nothing in C15 adds a creation-time write.
- **Branching.** `commands/timelines.create_timeline_branch` copies no state. Today a branch reads its parent's state through `resolve_effective_character_build_id`'s bounded ancestry. Campaign tables have no ancestry read: a branch campaign inherits only through OD-21 lineage seeding, which is disabled ([transfer](work-register.md#transfer)).
- **Archival.** `archive_campaign` keeps the campaign row. The new tables reference campaigns `ON DELETE RESTRICT`, so archived campaigns keep their state.
- **Immutability already in place.** `campaigns.timeline_id` is immutable (revision 030, `tr_campaigns_enforce_immutable`). `campaigns.ruleset_version_id` is not editable by any command (`update_campaign` changes only name and description; ruleset upgrades are Phase 19), but the schema does not freeze it (§3.2 V2).

### 2.6 Corrections, replay and other indirect paths

- **Corrections** (`assess_event`, `void_event`, `correct_event`) read and write each family's legacy rows. They switch with their family (C17 and C19; G2 has no reversible component), under C16's authorization-before-diagnostics rule.
- **Idempotent replay** stores receipts in `security.idempotent_requests` and `security.actor_idempotent_requests`. It neither reads nor writes state tables, so the replay contract is unaffected by C15.
- **OD-21 indirect paths** (build approval and activation, award and transfer, encounter damage, Foundry sync, quest rewards, imports, AI proposals) stay route-campaign-only. T57 belongs to the families' switches and to transfer enablement.
- **Entity lifecycle.** `commands/entity_lifecycle` classifies every legacy-table reference as `BLOCKING` (`character_id`, `transformed_into_id`, `item_instance_id`, `holder_entity_id`, `location_id`). The new tables need the same classification (§2.7).
- **Development data script.** `scripts/setup_phase13c_dev_data.py` writes legacy `character_state` directly; the scripts guard lists `campaign.character_state` and `campaign.item_state`. The script switches with G1 (C17). C15 adds the new tables to the guard.

### 2.7 Shared inventories every task checks

A new table is incomplete until these agree:
- `tests/database/test_role_grants.py` (`MANAGED_TABLES`: ownership, required grants and forbidden grants for every table);
- `tests/database/test_schema_documentation.py` (table and schema comments; every foreign key indexed);
- `tests/database/test_data_classification_schema.py` and `domain/data_classification.COLUMN_CLASSES`;
- `tests/database/test_entity_reference_classification.py` and the reference map in `commands/entity_lifecycle.py`;
- `tests/unit/test_scripts_no_authored_content_direct_inserts.py` (guarded tables);
- `tests/unit/test_persistence_tables_package.py` (the `persistence/tables` exports);
- `docs/reference/tables.md` (the documentation checker compares declared table names with the schema), [DATABASE_MODEL](../architecture/DATABASE_MODEL.md) and DATABASE_CONVENTIONS §13;
- `alembic check` (metadata and migrations agree).

**Untouched by C15:** the R01 route manifests and count pins, `test_world_gate_registry.py`, the scenario route manifest, and the generated API references. C15 adds no route or command. A change to any of them is a stop condition.

### 2.8 Findings

- **IF-C15-1. The activation-guard pointer.** C14's plan and the ADR §5 note say the guard lifts at "C15 G1". The G1 writer cutover is C17 (§1.3). Corrected by pointer in this planning commit.
- **IF-C15-2. Stale P03-S text outside the withdrawn rows.** Rules foundations still carried dual-read, manifest and quarantine wording in the (a+S) phase, the P03-S obligation list, T54, T55, T62, T69 and the Phase 17 notes. The g1/g2/g3-live gates still named the withdrawn family manifest. Reconciled in this planning commit (§8.1), with the originals kept visible.
- **IF-C15-3. Slice titles for C17–C19.** Their S01 titles ("Read … in compatibility mode") assume the withdrawn dual-read. Under A-1 readers and writers switch together. Their criteria already carry A-1 notes; retitling belongs to their planning, and is recorded as a handoff (§8.3), not changed here.
- **IF-C15-4. The conventions gap.** DATABASE_CONVENTIONS §13.1 says campaign ownership must not replace timeline scope "when effects are shared". Campaign-keyed mechanical state is the ADR 0021 OD-1 exception, where effects are deliberately not shared, but the conventions do not record it. S01-T01 adds §13.6 under the §37 process, citing ADR 0021 as the approval.

## 3. Contracts

### 3.1 Tables and keys

All six tables are in schema `campaign`, mirror their legacy table's columns (ADR §3.2) and are created empty.

| Table | Key | Columns beyond the legacy mirror | Revision |
|---|---|---|---|
| `campaign_character_state` | PK `(campaign_id, character_id)` | `campaign_id`; `timeline_id` (denormalized); `origin_id` (FK `campaign.mechanical_state_origins`, NOT NULL) | 157 |
| `campaign_character_conditions` | PK `(campaign_id, character_id, condition_id)` | `campaign_id`, `timeline_id` | 157 |
| `campaign_character_resources` | PK `(campaign_id, character_id, resource_definition_id)` | `campaign_id`, `timeline_id` | 157 |
| `campaign_item_state` | surrogate PK as legacy; UNIQUE `(campaign_id, item_instance_id)` | `campaign_id`, `timeline_id` | 158 |
| `campaign_inventory_entries` | surrogate PK as legacy; UNIQUE `(campaign_id, item_instance_id)` (one possession per campaign and item) | `campaign_id`, `timeline_id` | 158 |
| `campaign_item_attunements` | surrogate PK as legacy; partial UNIQUE `(campaign_id, item_instance_id) WHERE broken_world_time_id IS NULL` | `campaign_id`, `timeline_id` | 158 |

- **The lookup** `campaign.mechanical_state_origins` (`mechanical_state_origin_id`, `code`, `description`) is seeded with `initialized` only. The OD-21 values `lineage_seeded` and `cross_campaign_copy` arrive with transfer enablement. `migrated_from_timeline` is withdrawn (A-1).
- **Mirrored columns** keep the legacy names, types, defaults, domains and checks: `last_event_id`, the timestamps, the HP domains, the inventory at-most-one-place check, and the attunement world-time ordering.
- **No new column for ownership or location** (OD-20).

### 3.2 Integrity

- **K1. Campaign and timeline.** `timeline_id` is NOT NULL and must equal the campaign's timeline. This is enforced by a composite foreign key `(campaign_id, timeline_id)` → `campaign.campaigns (campaign_id, timeline_id)` `ON DELETE RESTRICT`, backed by a new unique constraint `ux_campaigns_campaign_timeline` on `campaign.campaigns`. `campaigns.timeline_id` is already immutable, so the equality cannot drift.
- **K2. Immutable keys.** `campaign_id`, `timeline_id` and the subject key (`character_id`, `item_instance_id`, plus `condition_id` or `resource_definition_id`) cannot change on update. Use the project's existing immutable-column trigger pattern (revision 030).
- **W1. World membership.** Every referenced character, item instance, holder, container, location, transformation target and world time must belong to the campaign's world. Mirror the legacy world triggers. An existing function may be reused only where its body reads nothing but `NEW` columns the new table has (for example `campaign.enforce_character_state_world()` and the item world functions read `NEW.timeline_id`). Otherwise add a new function.
- **B1. Build of the character.** `character_build_id` must belong to the same character (mirror `campaign.enforce_character_state_build_character()`). C15 does **not** check the build's scope or version in the schema: activation authority and the version guard are command rules (C14 X4; per campaign in C17).
- **V1. Pinned version.** A condition or resource definition must belong to the **campaign's pinned ruleset version** (ADR §3.2), not merely to a version the world allows. This is a new trigger on insert and update.
- **V2. The world-ruleset dependency guard.** `rules.enforce_world_ruleset_still_in_use()` (latest body in revision 037) is replaced by an identical body plus `EXISTS` checks over `campaign_character_conditions` and `campaign_character_resources` (ADR §3.2: "extended to the new tables"). V1 already ties every row to a campaign pin. V2 still matters because the schema does not freeze `campaigns.ruleset_version_id` (§2.5): a later pin change must not let a world drop a version that campaign rows still use. The downgrade restores revision 037's body exactly. Revision 158 adds no ruleset-bound column, so it does not touch V2.
- **E1. Event campaign.** A non-NULL `last_event_id` must name an event whose `campaign_id` equals the row's `campaign_id`. A campaign-less event, or an event of another campaign on the same timeline, is refused. This is stricter than the legacy `campaign.enforce_state_event_timeline()` and matches the G4 authoring rule (ADR §3.3: mechanical events carry their origin campaign). Administrative rows keep `last_event_id` NULL.
- **F1. Foreign-key actions.** References to campaigns, characters, builds, item instances, condition and resource definitions, holders, containers, locations and world times are `ON DELETE RESTRICT`. `last_event_id` is `ON DELETE SET NULL`, as in the legacy tables. Every reference is indexed (§19), and every entity reference is classified `BLOCKING` in `commands/entity_lifecycle` (§2.6).
- **U1. Attunement limit.** The three-attunements-per-(campaign, character) limit is **not** a schema rule. It stays a command rule under the per-(campaign, character) advisory lock (ADR §3.5; C19), as the legacy limit is.

### 3.3 Initialization and read semantics (handed to C17–C19)

This is the contract each family's switch implements. C15 builds no reader, and its tests prove only that the schema can represent each state.

| Family | Initialized | Uninitialized or absent | Never |
|---|---|---|---|
| Character core | A `campaign_character_state` row for (campaign, character). Its values are authoritative, including `character_build_id IS NULL` ("explicitly no active build"). Created only by `initialize_character_state` in the route campaign (`origin = initialized`). | No row: `uninitialized`. HP gives 409 `character_state_not_initialized`; activation gives 409 `character_state_missing`; the builds list gives `state.initialized = false`; the sheet has no state; calculation reports `missing_input` (ADR §3.4). The status and code are the same as today. | A legacy timeline row, another campaign's row (same timeline or not), an ancestor timeline's row, or an inferred default. |
| Conditions | The row set for (campaign, character) is authoritative. | No rows means **no conditions**. There is no separate initialized-empty state, and applying a condition needs no prior initialization (as today). | Another campaign's or a legacy row. |
| Resources | A row means tracked, and its amounts are authoritative. | No row means **not tracked** (the non-disclosing 404, as today). | Another campaign's or a legacy row. |
| Item state | A row holds the item's mechanical state in this campaign. | No row means the **definition defaults** (quantity 1, not equipped, not destroyed, charges unset), as `_State` does today. | Another campaign's or a legacy row. |
| Possession | A row is the item's single place in this campaign. | No row means unheld, with no recorded place in this campaign (OD-22). | Another campaign's place, or the shared narrative owner (ownership is never possession). |
| Attunement | An open row (`broken_world_time_id IS NULL`). | Not attuned. | Another campaign's attunement, or a count from another campaign. |

- **One answer for every caller.** Uninitialized is the same answer for every authorized caller: GM, player, controller and audience mode. There is no GM-only fallback and no `legacy_shared_state` label, because nothing is ever read from a legacy row (A-1).
- **Non-disclosure.** A caller who is not authorized for the route campaign's character gets today's non-disclosing answer, never an "uninitialized" signal. The route's authorization precedes the state read.
- **Initialization stays explicit and per campaign.** Nothing initializes a campaign's state implicitly: not campaign creation, activation, encounter damage, a Foundry sync or a read. A character active in campaign A starts uninitialized in campaign B, even on the same timeline (OD-1).
- **T54 under A-1.** The restated case (§8.1): an initialized character core never consults legacy rows; an uninitialized one is `uninitialized` for every caller; a removed-to-empty condition set reads the same as never-applied ("none"); no answer includes another campaign's or a legacy value.

### 3.4 Privileges, classification and documentation

- **Ownership and grants.** The tables are owned by `migration_owner`, and the default privileges give the application roles their usual table privileges (ADR 0009; `test_role_grants.py`). The lookup is read-only to `app_read_write`, like `character.build_scopes` (revision 155).
- **Classification.** `campaign_character_conditions.source_description` is `GM-only` in `COLUMN_CLASSES`, like its legacy column. The lookup follows the reference-table rule. No other new TEXT or JSONB column exists.
- **Comments.** Every table, the lookup and every trigger function carry comments that state the campaign scope and the C15 status: "staged; not read or written by the application until the G1/G2/G3 cutover".
- **Documentation.**
  - `docs/reference/tables.md`: the seven new tables;
  - DATABASE_MODEL §17: the campaign state tables beside the legacy ones;
  - DATABASE_CONVENTIONS **§13.6 "Campaign-keyed mechanical state"**: the OD-1 exception, the K1 and E1 rules, and per-family initialization (§3.3), added under the §37 process with ADR 0021 as the approval;
  - ACCESS_CONTROL: no change, because no authorization changes.

### 3.5 No runtime path in C15

- **The staging guard.** A new unit test, `tests/unit/test_campaign_state_staged_only.py`, scans `src/dnd_ai` and `scripts/` for the new table names, both as schema-qualified SQL text and as SQLAlchemy identifiers.
  - **Allowed:** `persistence/tables/`, `domain/data_classification.py` and `commands/entity_lifecycle.py` (classification only).
  - **Anything else fails.** C17–C19 each remove their family from the guard when they switch.
- **Behavior is unchanged.** Every existing state, build, item and Foundry test passes unchanged. Campaign-build activation still returns 409 `campaign_build_activation_requires_isolation`.

## 4. Decisions

### 4.1 Already decided (reused, not reopened)

- **OD-1** (mechanical state per campaign), **OD-20** (ownership and location stay timeline narrative), **OD-21** (lineage and copy, disabled), **OD-22** (unheld whereabouts per campaign), **ED-11/ED-12**, **R19-10 to R19-16**: ADR 0021 §3.
- **A-1 and its Phase 15-wide application** (§4.9): no conversion, dual-read, manifest, backfill or quarantine of retained rows.
- **The transitional activation guard** (rules foundations §5.1 (a+C)), now pointed at C17.

### 4.2 Genuine owner decisions

**None blocks C15.** C15 changes no product behavior, route or authorization rule. The initialization semantics in §3.3 preserve today's per-family behavior and every client contract, so they are routine (§4.3 R1).

### 4.3 Routine choices (made here; the owner may override)

- **R1. No initialization-marker table.** Under the withdrawn §3.8, markers existed to tell migrated families from pending ones. Nothing is migrated, so the subject's own row is the initialization (§3.3). If the owner wants an explicit "initialized empty" state for conditions or items, which would make applying a condition require prior initialization, that is a C18/C19 behavior change. It would also change Foundry's condition calls, and it would need a decision before C18.
- **R2. Two tasks, split by family group.** Character families (G1 and G2 targets) come first, then item families (G3). Each is one revision and is reviewed separately.
- **R3. Lineage and transfer tables deferred.** `campaign_mechanical_lineages` and `mechanical_transfer_requests` are built with OD-21 enablement work, not staged empty here. Without lineage a campaign starts empty (T24), which needs no table.
- **R4. The denormalized `timeline_id` is kept** (ADR §3.2), enforced by the K1 composite key rather than a trigger. It lets the mirrored world and time checks reuse their timeline-based logic.
- **R5. The stricter event rule E1** is applied from the first revision, so no campaign row can ever hold a cross-campaign or campaign-less event token.
- **R6. Downgrade refuses non-empty tables.** Each revision's downgrade refuses (naming the table) when any of its tables holds a row, and otherwise drops them. This is the same refusal style as revision 155. In C15 the tables are always empty, because nothing writes them.

## 5. Revisions

### 5.1 `157_campaign_character_state` (S01-T01)

- **`down_revision`:** `156_portrayal_character_key`.
- **Upgrade, in order:**
  1. add the unique constraint `ux_campaigns_campaign_timeline`;
  2. create the lookup `mechanical_state_origins` and seed `initialized`;
  3. create `campaign_character_state`, `campaign_character_conditions` and `campaign_character_resources` with K1, K2, W1, B1, V1, E1 and F1, plus their indexes, comments and `set_updated_at` triggers (where the legacy table has them);
  4. replace `rules.enforce_world_ruleset_still_in_use()` (V2).
- **Downgrade:**
  1. refuse if any of the three tables holds a row;
  2. restore revision 037's body of the guard;
  3. drop the tables and the new functions, the lookup, and the unique constraint.
- **No data step.** It upgrades any database at 156, including one holding legacy state.

### 5.2 `158_campaign_item_state` (S01-T02)

- **`down_revision`:** `157_campaign_character_state`.
- **Upgrade:** create `campaign_item_state`, `campaign_inventory_entries` and `campaign_item_attunements` with K1, K2, W1, E1 and F1, the possession and attunement uniqueness (§3.1), the mirrored at-most-one-place and world-time ordering checks, and their indexes, comments and `set_updated_at` triggers.
- **Downgrade:** refuse if any of the three tables holds a row; otherwise drop the tables and the new functions.
- **No data step.**

## 6. Tasks

Each task is one implementation commit and one records commit, pushed to `origin/phase15/completion`.

### 6.1 S01-T01: character-family tables

- **Baseline:** the commit that adds this plan.
- **Files:**
  - `database/migrations/versions/157_campaign_character_state.py`;
  - `src/dnd_ai/persistence/tables/campaign.py` (three tables, the lookup, the new unique constraint) and the package exports;
  - `domain/data_classification.py`;
  - the reference map in `commands/entity_lifecycle.py`;
  - the §2.7 inventories;
  - `docs/reference/tables.md`, DATABASE_MODEL §17 and DATABASE_CONVENTIONS §13.6;
  - new tests:
    - `tests/database/test_campaign_character_state_schema.py`;
    - `tests/database/test_campaign_character_state_migration.py`;
    - `tests/unit/test_campaign_state_staged_only.py`.
- **Acceptance** (throwaway databases only):
  - **A1. Fresh install.** On a new database, `upgrade head` creates the three tables and the lookup, and the tables are empty. `downgrade 156` then `upgrade head` succeeds. The downgrade refuses, naming the table, while a row exists (inserted by the test as administrator). `alembic check` is clean.
  - **A2. Same-timeline isolation is representable.** Two campaigns on one timeline each hold a core row, a condition and a resource for one character, with different values. The legacy primary key cannot represent this (X3). A duplicate within one campaign is refused.
  - **A3. Campaign and timeline.** A row whose `timeline_id` differs from its campaign's timeline is refused (K1). An update of `campaign_id`, `timeline_id` or a subject key is refused (K2). A campaign with state cannot be deleted (RESTRICT).
  - **A4. World and build.** The following are each refused:
    - a character from another world, in every table;
    - a transformation target from another world;
    - a build of another character (B1).
  - **A5. Pinned version (V1).** Reuse the C14 two-version fixture (`tests/database/test_character_build_version_guard.py`). A condition and a resource of campaign B's version are refused in campaign A (pinned to the other version) on the same timeline, and accepted in B.
  - **A6. Event campaign (E1).** A `last_event_id` naming an event of another campaign on the same timeline is refused. So is a campaign-less event on the same timeline. The campaign's own event and NULL are accepted.
  - **A7. Dependency guard (V2).** With campaign A's pin moved to another allowed version by an administrator statement (simulating a later upgrade), removing A's former version from the world allow-list is refused while a campaign condition or resource still uses it. Removing it is accepted once those rows are gone.
  - **A8. Inventories.** All §2.7 inventories pass with additions only:
    - grants: the lookup is read-only;
    - comments, and indexed foreign keys;
    - `source_description` is `GM-only`;
    - the entity references are `BLOCKING`;
    - the scripts guard lists the new tables.
  - **A9. Staged only.** The staging guard passes. These existing files pass unchanged:
    - `test_character_timeline_state.py`;
    - `test_api_character_builds.py`;
    - `test_character_build_version_guard.py`;
    - `test_build_scope_migration.py`;
    - `test_world_ruleset_dependency_and_concurrency.py`;
    - `test_character_build_scope.py` (including the campaign-build activation refusal);
    - the `/characters/{id}`, `/sheet`, `/hit-points`, `/conditions` and `/resources` API files.
- **Permitted adaptations:** additions to the §2.7 inventories and their expected lists. No existing assertion is weakened or removed.
- **Probes** (each restored byte-identically, with its hash recorded):
  1. drop the V1 trigger from the revision → A5 fails;
  2. replace the K1 composite key with a plain `campaign_id` key → A3's timeline case fails;
  3. relax E1 to the legacy timeline check → A6's same-timeline case fails;
  4. add a query naming `campaign.campaign_character_state` to `queries/character.py` → the staging guard fails;
  5. omit the V2 `EXISTS` checks → A7 fails.

### 6.2 S01-T02: item-family tables

- **Baseline:** the commit recording Luna's S01-T01 review.
- **Files:**
  - `database/migrations/versions/158_campaign_item_state.py`;
  - `src/dnd_ai/persistence/tables/items.py` (three tables) and the package exports;
  - the reference map in `commands/entity_lifecycle.py`;
  - the §2.7 inventories;
  - the documentation sections from §6.1;
  - the staging guard extended to the item tables;
  - new tests:
    - `tests/database/test_campaign_item_state_schema.py`;
    - `tests/database/test_campaign_item_state_migration.py`.
- **Acceptance:**
  - **B1. Fresh install.** Install, `downgrade 157`, then `upgrade head`. The downgrade refuses while a row exists. `alembic check` is clean.
  - **B2. Same-timeline isolation is representable.** Two campaigns on one timeline each hold item state, a possession and an open attunement for one item, with different values and holders (T34 and T36 representability). A second item-state or possession row for the same (campaign, item) is refused.
  - **B3. Possession.** At most one of holder, container and location. A holder, container or location from another world is refused.
  - **B4. Attunement.** A second open attunement of one item in one campaign is refused, while an open attunement of the same item in another campaign is accepted. A closed attunement plus a new open one is accepted. A character or world time from another world is refused, and so is a `broken_world_time_id` not after `attuned_world_time_id`.
  - **B5. Event campaign (E1),** as A6, for all three tables.
  - **B6. Campaign and timeline,** as A3 (K1, K2, RESTRICT).
  - **B7. Ownership and location stay shared.** `campaign.item_ownership` and `campaign.character_location_history` are unchanged: the test compares their columns and constraints to the baseline catalog.
  - **B8. Inventories and staging guard,** as A8 and A9. These existing files pass unchanged:
    - the item operation files;
    - the inventory files;
    - the world-explorer item files;
    - the party-inventory files;
    - the event-correction item files.
- **Permitted adaptations:** as §6.1.
- **Probes:**
  1. drop the partial unique attunement index → B4's second-open case fails;
  2. relax E1 → B5 fails;
  3. drop the possession uniqueness → B2's duplicate case fails;
  4. reference `campaign.campaign_item_state` from `queries/inventory.py` → the staging guard fails.

## 7. Testing policy (DEVELOPMENT §11.3)

- **Per task:**
  - the new files and the §2.7 inventories;
  - the existing files named in A9 or B8;
  - `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`;
  - `alembic check` on a throwaway database (`-c database/alembic.ini`);
  - `git diff --check` and the documentation checker;
  - only the listed probes, each restored byte-identically with its hash recorded.
- **Not in a task:** no local full suite, no broad duplicate runs, no harness or timing work, no retained-data proof. Record any failure and its single permitted rerun separately.
- **Checkpoint.** One C15 PR after S01-T02's review and the bounded review of `d88ab548`. It needs complete passing CI on the exact final head, plus the checks CI omits (the documentation checker, the PR-range `git diff --check`, `uv lock --check`), recorded. Changed-module coverage is recorded for the owner, as in C14 §10.15; no threshold binds.
- **Separate events, not PR gates:** cutovers (C16–C19 and g*-live), actor-s acceptance, the development-database reset, deployment.

## 8. Register, prerequisites and stop conditions

### 8.1 Register and rules-foundations reconciliation (this planning commit)

- **Register:**
  - C15 is retitled "Stage empty campaign-keyed mechanical state" (was ~~"Stage campaign state migration"~~) and marked Planned. Its separator "?" is corrected to "·".
  - S01 is retitled "Introduce empty campaign-keyed state families" (was ~~"Introduce additive families and safe dual-read"~~) and decomposed into the new rows S01-T01 and S01-T02, with criteria rows. The criteria keep their struck history.
  - g1/g2/g3-live: the gate "[family-manifest] independently reviewed" is struck (withdrawn, A-1).
  - C17-S02's criteria gain the activation-guard handoff.
- **Rules foundations:**
  - §5.1 (a+C) points to C17 for the G1 cutover;
  - (a+S) is marked withdrawn (it assumed dual-read);
  - the P03-S obligation list marks dual-read, the reviewed manifest, the migration protocol and quarantine of retained rows as withdrawn;
  - T54 is restated (§3.3), and T55, T62 and T69 are scoped to A-1;
  - the Phase 17 notes drop manifest review, family and quarantine preservation;
  - the originals stay visible.
- **ADR 0021 §5 implementation note:** the guard pointer gains "(the G1 writer cutover is P15-C17; C15 stages the empty tables)".

### 8.2 Fresh install, recovery and reset prerequisites

- **Fresh install** is the tested path: A1 and B1 install from an empty database, downgrade and reinstall, on throwaway databases. CI's migration job repeats it.
- **Upgrade of an existing database.** Revisions 157 and 158 are additive and empty, and need no reset: they upgrade any database at 156. **No C15 reset prerequisite exists.** The owner's development database is still subject to revision 155's prerequisite: if it holds builds, the [owner-approved reset](../operations/reset-development-database.md) must come before any upgrade past 154. That timing is unchanged by C15, and nothing here inspects, migrates or resets it.
- **Later switches (C17–C19)** need no reset either. Legacy rows go unread and write-blocked, so existing campaigns read as uninitialized, which is acceptable under A-1. The owner may still choose a reset for clarity before the G1 switch; that is a separate event.
- **Backup and restore.** `scripts/operations/database_recovery.py` dumps and restores whole schemas, with no table list, so the new tables are covered without change. C15 confirms this by inspection, and the implementation records it.
  - A restore drill of switched state belongs to each family's cutover record (g1/g2/g3-live: "a recovery check") and to Phase 17 (T62, T69 as restated). *(ADR 0021 [A-2](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#410-amendment-a-2-pre-release-until-phase-17-owner-decision-2026-12-08), 2026-12-08: the g2/g3-live drills are withdrawn, not passed; g1-live and g4-live evidence stands; the Phase 17 check is the one consolidated verification.)*
  - C15 runs no restore drill, because its tables are empty and unwritten. The C15 checkpoint in §7 requires the task reviews, complete CI on the final PR head, and the listed checks CI omits; it does not require a pre-PR restore drill. The restore drills are assigned to the later switched-family cutover records and Phase 17.

### 8.3 Handoffs

- **C16** owns the registry, attributions, the campaign-required trigger and every §2.4 reader. E1 already assumes its authoring rule.
- **C17** owns:
  - the §2.1 switch, using §3.3, and `resolve_campaign_active_build`;
  - the per-campaign X4 guard and **removing `campaign_build_activation_requires_isolation`**;
  - the encounter `last_event_id` repair and refusing campaign-less encounter damage;
  - the dev-data script, and the G1 entries in the staging guard;
  - retitling its S01 (IF-C15-3).
- **C18 and C19** own the §2.2 and §2.3 switches, likewise, including C19's attunement limit (U1), split tokens, ownership intent and ED-12.
- **C20** builds on the switched families. **transfer** owns lineage and copy tables (R3).
- **`d88ab548`:** a bounded test-only review is needed before the C15 PR. If the owner prefers to route it separately, that decision goes in the C15 register row.

### 8.4 Stop conditions (every task)

Stop and report, changing nothing further, if:
- HEAD is not the task baseline, or it differs from `origin/phase15/completion`;
- the work would read or write a new table from any runtime path (command, query, route, portal, Foundry, script), or change any existing state read or write;
- the work would need data conversion, a backfill, a dual-read or fallback, inference, a manifest, quarantine or a restored copy;
- a route, payload, status, R01 manifest, scenario manifest or API reference would change;
- a merged migration would change, or another revision 157 or 158 appears on the branch (renumber only with owner consent);
- `item_ownership` or `character_location_history` would change;
- the activation guard would be removed or relaxed;
- harness work would be needed;
- the work would touch the development database, the owner's servers or any non-test database.

## 9. Prompts

### 9.1 Sonnet implementation prompt (run once per task)

> You are implementing **P15-C15-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md` and `docs/delivery/p15-c15-campaign-state-staging-plan.md` (§1–§5, your §6 subsection, §7 and §8). Also read ADR 0021 §3.2, §3.4, §3.9 and §4.9 (A-1), and DATABASE_CONVENTIONS §9, §11, §13, §19–§21, §25, §27, §31 and §37.
>
> **Gate.**
> - **Baseline:** for S01-T01, ⟨the commit that adds the plan⟩. For S01-T02, the commit recording Luna's S01-T01 review.
> - The worktree must be clean, and HEAD must equal the baseline and `origin/phase15/completion`, or stop.
> - Preserve untracked files. Never run `uv run --python X` in the main checkout. Check `git log` before committing, since another session may share the checkout.
>
> **Implement your §6 task exactly as planned.** This is schema staging only.
> - **Runtime.** No command, query, route, portal, Foundry or script reads or writes the new tables (§3.5). No writer or reader switch, and no change to the activation guard.
> - **Data.** All pre-release data is disposable (ADR 0021 A-1): no conversion, dual-read, fallback, backfill, manifest, quarantine or restored copy. Do not modify merged migrations. Tests run only on per-session or throwaway databases. Never touch the development database, the owner's servers or any other database.
> - **Schema.** Mirror the legacy tables as §3.1 and §3.2 specify. Reuse an existing trigger function only where its body reads nothing but columns the new table has, and say which you reused. Update every §2.7 inventory, and the documentation §3.4 names.
> - **Tests.** Implement the acceptance cases and probes, restoring each probed file byte-identically and recording its hash. Make only the permitted adaptations (additions to inventories), listing each one. Run §7's checks. No local full suite, broad reruns or harness work.
> - **Commits.** Make an implementation commit and a records commit, and push each to `origin/phase15/completion`. Never open a PR or merge. In the records commit:
>   - add a dated subsection to plan §10 with: the baseline and implementation SHAs; every command with pass/fail counts; each probe and its hash; every failure and rerun, kept separate; adaptations; deviations; the backup-tool inspection (§8.2); open items;
>   - set the register row to "⟨task⟩ ready for Luna".
>
> Stop on any §8.4 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items.

### 9.2 Luna review prompt (run once per task)

> Review **P15-C15-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the records HEAD Sonnet reported. Read the plan `docs/delivery/p15-c15-campaign-state-staging-plan.md` (§1–§8 and its §10 record), ADR 0021 §3.2, §3.4 and §4.9, and DEVELOPMENT §11.3.
>
> 1. **Ancestry.** Verify baseline → implementation → records, the clean worktree, and that HEAD equals origin.
> 2. **Staging only.** Confirm that no runtime path references the new tables (inspect, and run the staging guard), that the activation guard is intact, and that no route, payload, manifest or API reference changed.
> 3. **Schema.** On a throwaway database, run up, down and up, and the downgrade refusal. Check K1, K2, W1, B1, V1, V2, E1 and F1 (and the T02 uniqueness), the reused functions' bodies, comments, grants, classification, entity-reference classification and the downgrade's restoration of the guard body.
> 4. **A-1.** No conversion, fallback, marker, quarantine or manifest machinery.
> 5. **Tests.** Run the task's acceptance and inventory files and the existing files it names. Judge each adaptation, and rerun at least one probe yourself.
> 6. **Policy.** Check the fit with DEVELOPMENT §11.3. Broaden runs only for a named concern.
>
> Record a verdict (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED, with scored findings as in earlier slices) as a dated §10 subsection. Update the register row, and commit and push the record. Do not fix code, open a PR, merge, reset or touch any non-test database.

## 10. Records

### 10.1 S01-T01 implementation (Sonnet, 2026-12-03)

**Status: Ready for Luna's T01 review. Not passed.**

**Commits**
- Baseline: `a11d7d9eb9b3554f66302df0e7a32e0ec1af87d8` (the planning commit). HEAD and origin were equal and the worktree was clean at start.
- Implementation: `e7daf13403eabcf89607d711492220cc84a5d389`, pushed.
- This record follows in its own commit.
- `d88ab548a3e741b3172c1ecd0836594c6e26e043` is unchanged in the ancestry; no portal file differs from it. Its bounded test-only review is still a C15 PR prerequisite. Neither planning nor the existing green CI counts as that review.

**What was built (§6.1 only)**
- Revision `157_campaign_character_state` (down revision `156_portrayal_character_key`):
  - `ux_campaigns_campaign_timeline`;
  - the lookup `campaign.mechanical_state_origins`, seeded with `initialized`;
  - the three tables `campaign.campaign_character_state`, `campaign_character_conditions` and `campaign_character_resources`, created empty;
  - the V2 replacement of `rules.enforce_world_ruleset_still_in_use()`.
- Metadata in `persistence/tables/campaign.py`, with the package exports.
- The §2.7 inventories and the §3.4 documentation:
  - `docs/reference/tables.md`;
  - DATABASE_MODEL §17;
  - DATABASE_CONVENTIONS §13.6 (§37 process; ADR 0021 cited as the approval), plus a one-sentence pointer in §13.1.
- Three new test files, as planned.

**Runtime and data boundaries**
- No runtime reader or writer, no switch and no activation-guard change.
- No conversion, backfill, dual-read, fallback or manifest.
- No route, payload, R01 manifest, scenario manifest or API reference changed.

**Trigger-function reuse (checked against each function's body in the head catalog of a throwaway database)**

| Function | Reads | Reused on |
|---|---|---|
| `campaign.enforce_character_state_world()` | `NEW.timeline_id`, `NEW.character_id` | all three tables (W1) |
| `campaign.enforce_character_state_transformation_world()` | `NEW.character_id`, `NEW.transformed_into_id` | `campaign_character_state` (W1) |
| `campaign.enforce_character_state_build_character()` | `NEW.character_build_id`, `NEW.character_id` | `campaign_character_state` (B1) |
| `core.enforce_immutable_columns(...)` | the named columns | all three tables (K2): `campaign_id`, `timeline_id` and the subject key |
| `core.set_updated_at()` | `updated_at` | `campaign_character_state`, `campaign_character_resources`, the lookup (as legacy) |

**Not reused**
- **New E1 function** `campaign.enforce_campaign_state_event_campaign()`: the event's `campaign_id` and `timeline_id` must equal the row's. The legacy `enforce_state_event_timeline()` checks the timeline only.
- **New V1 functions** `campaign.enforce_campaign_condition_pinned_version()` and `..._resource_pinned_version()`: the definition's version must equal `campaigns.ruleset_version_id`. They take no lock, because no command changes a pin (§2.5) and V2 covers an administrative change.
- **Legacy allowed-for-world functions:** not attached. V1 is strictly stronger, since a campaign's pin is always world-allowed.

**Deviations and clarifications**
1. **V2 base body.** §3.2 and §5.1 say "revision 037's body". The current body of `rules.enforce_world_ruleset_still_in_use()` was last replaced by revision **068**, which added the check-request and conditional-route checks. Restoring 037 would have dropped them. Revision 157 therefore derives its body from 068's verbatim text, and the downgrade restores 068's body and comment. A1 compares both with the database's own catalog at 156, and they are equal.
2. **Lookup columns.** §3.1 lists `mechanical_state_origin_id`, `code` and `description`. The lookup uses the §11 standard shape (`_lookup_table`, as `character.build_scopes`), which adds `display_name`, `sort_order`, `is_active` and the timestamps. The column `origin_id` keeps the plan's name.
3. **Fixture reuse.** A5 and A7 reuse the C14 two-version fixture (`w` and `TwoVersions` from `test_character_build_version_guard.py`) unchanged. It pins campaign A to v1 and B to v2 on one timeline. A7 therefore moves **B's** pin (the plan says A's), because B's former family is the one that is not the world default.
4. **Stale inventory text corrected.** `tables.md` said "232 tables" at head `154_…`, but metadata already held 233 tables at 156. It now says 237 at `157_campaign_character_state`.
5. **Entity-lifecycle classification.** The four new `BLOCKING` entries mean `delete_draft_entity` also runs an existence check against the new tables. The plan permits this (§3.5 allows `commands/entity_lifecycle.py`); the tables are always empty, so the result is unchanged.

**Permitted adaptations (additions only; no assertion weakened or removed)**
- `test_role_grants.py`: three tables added to `MANAGED_TABLES`, and the lookup added to `EXCLUDED_TABLES` with its read-only reason.
- `test_persistence_tables_package.py`: four names added.
- `test_scripts_no_authored_content_direct_inserts.py`: the three tables added to the guard.
- `data_classification.COLUMN_CLASSES`: `campaign_character_conditions.source_description` as `GM-only`, and the lookup's `code`, `display_name` and `description` as structural (the `build_scopes` precedent).
- `entity_lifecycle.ENTITY_REFERENCE_CLASSIFICATION`: `character_id` in all three tables and `transformed_into_id`, all `BLOCKING`.

**Commands and results**

All runs used throwaway or per-session databases on the local PostgreSQL 18 server.

| Command | Result |
|---|---|
| `pytest tests/unit/test_campaign_state_staged_only.py tests/unit/test_persistence_tables_package.py tests/unit/test_scripts_no_authored_content_direct_inserts.py` | 25 passed |
| `pytest` on the new schema and migration files (first run) | 7 passed, 1 failed (see Failures and reruns) |
| `pytest tests/database/test_campaign_character_state_schema.py` (after the fix) | 6 passed |
| A8: `test_role_grants`, `test_schema_documentation`, `test_data_classification_schema`, `test_entity_reference_classification`, `test_reporting_role_boundary` and the three unit files | 79 passed |
| A9: `test_character_timeline_state`, `test_api_character_builds`, `test_character_build_version_guard`, `test_build_scope_migration`, `test_world_ruleset_dependency_and_concurrency`, `test_character_build_scope` (including the campaign-build activation refusal), `test_api_characters`, `test_api_character_sheet`, `test_api_character_state` (`/hit-points`, `/conditions`, `/resources`) | 150 passed, all unchanged |
| The new schema, migration and staging-guard files, after `ruff format` reformatted them | 10 passed |
| `ruff format --check .` | 1074 files already formatted (after formatting the five new or changed files) |
| `ruff check .` | clean (after one C402 fix in the new migration test) |
| `mypy src` | no issues in 318 files |
| `uv lock --check` | resolved, unchanged |
| `alembic check` on a throwaway database at head | clean (inside A1) |
| `scripts/check_documentation.py` | links, operation coverage and declared table names agree |
| `git diff --check` | clean |

A1's run covered the following on one throwaway database:
- the fresh install to 156 with a legacy `character_state` row, which stays unchanged while the new tables stay empty;
- the upgrade to 157, then downgrade to 156 and re-upgrade;
- the downgrade refusal for each table, naming it;
- the upgrade to head and `alembic check`.

No local full suite, broad rerun or harness change was made.

**Failures and reruns (kept separate)**
- **First run of the new database files: 1 failed.** In A3, the character-delete check asserted "violates foreign key constraint", but PostgreSQL reports a RESTRICT violation as "violates RESTRICT setting". This was the test's own expected text, not a product defect. The assertion now names the referencing table (`is referenced from table "campaign_character_`), and the file passed on its single rerun (6 passed).
- **Probe script, first pass.** Probes 1–3 completed. Probe 4's test failed as intended, but the script then crashed printing a non-cp1252 character, after the file was already restored: `git hash-object` matched HEAD, `a38c2a2f…`. Probes 4 and 5 were rerun once with `PYTHONIOENCODING=utf-8`. Results are below.

**Probes** (each edits one file, runs only the case that must catch it, then restores the file byte-identically; SHA-256 compared)

| # | Mutation | Caught by | Result | Restored file, SHA-256 |
|---|---|---|---|---|
| 1 | V1 triggers removed from the revision (both tables) | A5 | 1 failed (`DID NOT RAISE`) | revision 157, `9555ec335d2cad0b3d51bef7937c55c70909ea8fd2d3aa6a3d1ace229fd52104`, equal |
| 2 | K1 composite keys replaced by plain `campaign_id` keys | A3 (timeline case) | 1 failed (`DID NOT RAISE`) | revision 157, same hash, equal |
| 3 | E1 relaxed to the legacy timeline check | A6 (same-timeline other-campaign event) | 1 failed (`DID NOT RAISE`) | revision 157, same hash, equal |
| 4 | `queries/character.py` gains a query naming `campaign.campaign_character_state` | staging guard | 1 failed, 1 passed (the non-vacuity check) | `src/dnd_ai/queries/character.py`, `e87eab742573f84769b768dd63cbfd4905243b01ad79562768e9c96af66ebe75`, equal |
| 5 | V2 `EXISTS` checks omitted | A7 | 1 failed (`DID NOT RAISE`) | revision 157, same hash, equal |

**Backup-tool inspection (§8.2)**
- `scripts/operations/database_recovery.py` runs `pg_dump -U … -d … -Fc` and `pg_restore -U … -d …` with no `-n` or `-t` selection. Whole-database dump and restore therefore cover the new tables with no change.
- No owner-data backup, restore or drill was performed.

**Open items and limits**
- Luna's T01 review.
- T02 (revision 158) starts from the commit recording that review.
- The bounded review of `d88ab548` is still required before the C15 PR.
- No CI runs for this task until the checkpoint PR.
- The development database was not accessed or reset.
- No PR, cutover, deployment or acceptance.

### 10.2 S01-T01 independent review (Codex, 2026-12-03)

**Verdict: PASS WITH VERIFICATION LIMITS.** No concrete revision-157 contract defect was found. This is the T01 slice review only; it is not S01 completion, checkpoint readiness or owner acceptance.

**Checkout and scope.** Baseline `a11d7d9eb9b3554f66302df0e7a32e0ec1af87d8` and implementation `e7daf13403eabcf89607d711492220cc84a5d389` are ancestors of records HEAD `8878beff03a97c9abc60d4134a573602090b5fe5`. HEAD equals `origin/phase15/completion`; the worktree was clean before review. The implementation diff is limited to revision 157, persistence metadata, schema/classification/lifecycle inventories, documentation and targeted tests. No reader/writer, route, runtime authorization or campaign-build activation switch changed. Review records are the only intended uncommitted changes.

**Contract findings and five deviations.**

1. **V2 guard base: accepted reconciliation.** Plan §3.2/§5.1 names revision 037, but revision 068 is the actual current guard at 156 and contains the intervening check-request and conditional-route protections. Revision 157 retains those checks and adds the campaign condition/resource dependencies; its comment names them. A1 compares downgrade output with the captured 156 function body and comment, and verifies exact restoration after downgrade. The test also verifies the upgraded body/comment differ and contain both new dependencies. The implementation satisfies the contract; the written plan's “037” reference is reconciled here, with its original text and implementation deviation history preserved.
2. **Lookup standard columns: accepted.** The lookup follows the repository's `_lookup_table` convention, adding `display_name`, `sort_order`, `is_active` and timestamps to the planned ID/code/description shape. Metadata, schema, classification and grants agree; the additional columns are structural lookup metadata, not campaign content. The only lookup seed is `initialized`.
3. **Fixture choice: accepted.** The reused two-version fixture pins A to the world-default version and B to the other allowed version on a shared timeline. Moving B's pin in A7 exercises the former-version dependency without attempting to remove the default version. The test still checks refusal while condition/resource rows exist and success after they are removed; changing the plan's fixture letter does not weaken the intended rule.
4. **Table count: accepted factual correction.** Metadata at 156 already had 233 tables although the inventory prose still said 232 at 154. Revision 157 declares 237 (the lookup and three state tables); the inventory now reports 237 at the correct revision head. The documentation/schema checks passed.
5. **Lifecycle references: accepted for staged-empty tables.** Four `BLOCKING` references cause draft deletion to check these tables. They are empty and have no runtime writer in this slice, so current deletion behavior is unchanged. The classification is consistent with the explicit lifecycle inventory allowance and prevents deletion of a referenced character if a later cutover populates these tables. This review does not validate a future writer/cutover's lifecycle behavior.

**Targeted verification.** Independent runs used disposable/per-session local PostgreSQL databases: migration/schema/staging guard, 10 passed; grants/schema documentation/classification/entity-reference/reporting-boundary and persistence/staging guards, 79 passed; affected timeline/build/API/activation compatibility selection, 150 passed. Existing Starlette/httpx deprecation warnings were non-failing. The runs did not include a full suite. The implementation's initial wrong PostgreSQL error-message assertion and its one corrected rerun remain separately recorded in §10.1; likewise, the first probe-script encoding crash occurred after restoration and remains distinct from the valid UTF-8 probe reruns. The five recorded mutations each failed at their intended assertion, and the restored migration and `src/dnd_ai/queries/character.py` SHA-256 values match the recorded values. No implementation file was changed by this review.

**Limits and follow-up.** The backup utility inspection confirms its custom-format whole-database `pg_dump`/`pg_restore` path has no schema/table selection that would omit these tables. No backup, restore, owner-data access or recovery drill was performed, so recovery remains unverified. The separate bounded review of `d88ab548a3e741b3172c1ecd0836594c6e26e043` remains required before the C15 PR. T02 may start only from the commit preserving this review. No CI, full suite, development-database access/reset, cutover, deployment or acceptance is established here.

### 10.3 S01-T02 implementation (Sonnet, 2026-12-03)

**Status: T02 and combined S01 Ready for Luna's review. Not passed.**

**Commits**
- `ef13ffb77b6cf9d1f3c76f9ee0835b131c2a5eea` commits Luna's T01 review (§10.2 and the T01 register row) **unchanged**. It is T02's actual baseline. Before committing it, I ran the documentation checker and `git diff --check`; both passed. Observation, left unchanged as instructed: the T01 register row in that commit lacks its trailing ` |`. The table still renders and the checker passes.
- Implementation: `8cc935944c8366e1b97b22db6358735e5f3a0cb6`, pushed.
- This record follows in its own commit.
- `d88ab548a3e741b3172c1ecd0836594c6e26e043` is unchanged in the ancestry. Its bounded test-only review is still outstanding before the C15 PR.

**What was built (§6.2 only)**
- Revision `158_campaign_item_state` (down revision `157_campaign_character_state`) creates three tables empty:
  - `campaign.campaign_item_state`;
  - `campaign.campaign_inventory_entries`;
  - `campaign.campaign_item_attunements`.
- Metadata in `persistence/tables/items.py`, which imports revision 157's scope helpers from `campaign.py`, plus the package exports.
- The §2.7 inventories.
- The staging guard gains family G3.
- Documentation: `docs/reference/tables.md` (240 tables, head 158), DATABASE_MODEL §17 and the DATABASE_CONVENTIONS §13.6 validation line.
- Two new test files: `tests/database/test_campaign_item_state_schema.py` (B2–B6) and `tests/database/test_campaign_item_state_migration.py` (B1, B7).

**Runtime and data boundaries**
- No runtime reader or writer, no switch, and no change to the activation guard or to any route, payload, manifest or API reference.
- No conversion, fallback, backfill or manifest.
- `item_ownership` and `character_location_history` are unchanged: B7 compares their columns, constraints, indexes and triggers at 157, at 158 and after the downgrade.
- V2 is untouched, because no ruleset-bound column was added.
- Revision 157's objects are intact at 158 and after its downgrade (asserted in B1).

**Keys and integrity**

| Rule | Item state | Possession | Attunement |
|---|---|---|---|
| Surrogate PK | `campaign_item_state_id` | `campaign_inventory_entry_id` | `campaign_item_attunement_id` |
| Uniqueness | `ux_campaign_item_state_campaign_item` (campaign, item) | `ux_campaign_inventory_entries_campaign_item` (campaign, item) | `ux_campaign_item_attunements_open_per_item` (campaign, item) WHERE `broken_world_time_id IS NULL` |
| K1 | `fk_campaign_item_state_campaign_timeline` | `fk_campaign_inventory_entries_campaign_timeline` | `fk_campaign_item_attunements_campaign_timeline` |
| K2 immutable | campaign, timeline, item | campaign, timeline, item | campaign, timeline, item, **character** |
| Mirrored checks | charges range | at most one place; container is not the item itself | broken requires attuned; strictly after (trigger) |

Every reference is `ON DELETE RESTRICT` except `last_event_id` (`SET NULL`), and every foreign key is indexed. The attunements also have `ix_campaign_item_attunements_campaign_character` (campaign, character), for the future per-(campaign, character) limit query (U1 stays a command rule).

**Trigger-function reuse** (checked against each body in the head catalog of a throwaway database)

| Function | Reads | Decision |
|---|---|---|
| `campaign.enforce_item_state_world()` | `NEW.timeline_id`, `NEW.item_instance_id` | reused on `campaign_item_state` |
| `campaign.enforce_inventory_entry_world()` | `NEW.timeline_id`, `NEW.item_instance_id`, `NEW.holder_entity_id`, `NEW.container_id`, `NEW.location_id` | reused on `campaign_inventory_entries` |
| `campaign.enforce_item_attunement_world()` | the above, plus `NEW.character_id`, both world times **and `NEW.item_attunement_id`** in its ordering error | **not reused**. The new table's key is `campaign_item_attunement_id`, so the ordering branch would fail with "record new has no field". New function `campaign.enforce_campaign_item_attunement_world()` is the same body with the new key name. |
| `campaign.enforce_campaign_state_event_campaign()` (revision 157) | `NEW.last_event_id`, `NEW.campaign_id`, `NEW.timeline_id` | reused on all three (E1) |
| `core.enforce_immutable_columns(...)`, `core.set_updated_at()` | named columns / `updated_at` | reused on all three |

**Deviations and clarifications**
1. **Attunement world function.** A new function replaces reuse, for the reason in the table above. Its body and error texts otherwise match the legacy function.
2. **Attunement `character_id` is immutable.** §3.2 K2 names "the subject key (`character_id`, `item_instance_id` …)". For an attunement, the character is part of what the row is, so a changed character must be a new row.
3. **Surrogate key names** follow the conventions' `<table>_id` rule rather than reusing the legacy column names.
4. **Probe 1's mutation.** I turned `CREATE UNIQUE INDEX` into a plain `CREATE INDEX` rather than deleting the statement. The FK-index inventory then still holds, and only the uniqueness is removed.
5. **Probe 2's mutation.** "Relax E1" attaches the legacy `campaign.enforce_state_event_timeline()` in place of revision 157's E1 function, because revision 158 defines no E1 function of its own.

**Permitted adaptations (additions only; no assertion weakened or removed)**
- `test_role_grants.py`: three tables added to `MANAGED_TABLES`.
- `test_persistence_tables_package.py`: three names added to the `items` module list.
- `test_scripts_no_authored_content_direct_inserts.py`: three tables added.
- `entity_lifecycle.ENTITY_REFERENCE_CLASSIFICATION`, all `BLOCKING` as legacy: `item_instance_id` in all three tables, `holder_entity_id` and `location_id` in possession, and `character_id` in attunements.
  - `container_id` references `world.item_containers` and is unclassified, as legacy; the classification test agrees.
  - As in T01, draft deletion now also checks these always-empty tables.
- `test_campaign_state_staged_only.py`: the G3 family, and the docstring updated for revision 158.
- `data_classification.py` needed nothing, because the new tables have no TEXT or JSONB column.

**Commands and results**

All runs used throwaway or per-session local PostgreSQL 18 databases.

| Command | Result |
|---|---|
| Unit staging guard, package and scripts guard | 25 passed |
| New T02 files, plus the T01 schema and migration files (head moved to 158) | 15 passed on first run, no failure |
| Inventories: `test_role_grants`, `test_schema_documentation`, `test_data_classification_schema`, `test_entity_reference_classification`, `test_reporting_role_boundary` and the three unit files | 79 passed |
| B8 compatibility: `test_api_items`, `test_api_item_runtime` (including party inventory), `test_item_domain`, `test_api_characters_inventory`, `test_api_characters_inventory_only`, `test_api_world_explorer`, `test_api_item_corrections`, `test_api_event_corrections` | 173 passed, all unchanged |
| New T02 files and staging guard, after `ruff format` | 9 passed |
| `ruff format --check .` | 1077 files already formatted (after formatting the new files) |
| `ruff check .` | clean |
| `mypy src` | no issues in 318 files |
| `uv lock --check` | resolved, unchanged |
| `alembic check` at head 158 | clean (inside B1) |
| `scripts/check_documentation.py` | links, operation coverage and declared table names agree |
| `git diff --check` | clean |

B1's run, on one throwaway database:
- upgrade to 157 with a legacy `item_state` row;
- upgrade to 158: the legacy row is unchanged and the new tables are empty;
- downgrade to 157 and re-upgrade;
- a downgrade refusal for each table, naming it;
- upgrade to head and `alembic check`.

**Failures and reruns.** None. No test failed and nothing was rerun because of a failure. The post-format confirmation runs are separate evidence, not reruns.

**Probes** (each edits one file, runs only the case that must catch it, then restores the file byte-identically; SHA-256 compared)

| # | Mutation | Caught by | Result | Restored file, SHA-256 |
|---|---|---|---|---|
| 1 | open-attunement index made non-unique | B4 | 1 failed (`DID NOT RAISE`) | revision 158, `f6ee919b1207ccb73e1e316cb0d6629a53563c3535b4527b9ed2d0c8fd08ece3`, equal |
| 2 | E1 relaxed to the legacy timeline function | B5 | 1 failed (`DID NOT RAISE`) | revision 158, same hash, equal |
| 3 | possession uniqueness dropped | B2 duplicate case | 1 failed (`DID NOT RAISE`) | revision 158, same hash, equal |
| 4 | `queries/inventory.py` names `campaign.campaign_item_state` | staging guard | 1 failed, 1 passed (non-vacuity) | `src/dnd_ai/queries/inventory.py`, `1d4cc95094394bfcc02a4b23924114f1b69faaf80cffee49bd9e37adf2de7ac9`, equal |

**Combined S01 (T01 and T02)**
- Revisions 157 and 158 stage all six planned tables and the lookup empty.
- The staging guard covers G1, G2 and G3.
- The T01 migration and schema tests still pass with head at 158.
- `tables.md` reports 240 tables at head 158.
- No S01 task switches a reader or writer.

**Backup-tool inspection (§8.2):** unchanged from §10.1. The whole-database `pg_dump -Fc` and `pg_restore` have no schema or table selection, so the item tables are covered. No backup, restore or drill was performed.

**Limits and open items**
- Luna's T02 and combined-S01 review.
- The bounded review of `d88ab548` before the C15 PR.
- The two item race-harness files (`test_item_runtime_concurrency.py`, `test_event_correction_concurrency.py`) were not run. No runtime path changed, and checkpoint CI covers them.
- No full suite, CI, recovery drill, development-database access or reset, PR, cutover, deployment or acceptance.


### 10.4 S01-T02 and combined S01 independent review (Codex, 2026-12-04)

**Verdicts: S01-T02 PASS WITH VERIFICATION LIMITS. Combined S01 PASS WITH VERIFICATION LIMITS.** T01's §10.2 verdict carries forward unchanged; this review found no concrete regression in revision 157 or its recorded evidence.

**Starting state and ancestry.** Reviewed on `phase15/completion` at expected records HEAD `700ff12dcf9198b8b28e6fe74ac36c31b95d9ef2`; `origin/phase15/completion` agreed and the starting worktree was clean. Baseline `ef13ffb77b6cf9d1f3c76f9ee0835b131c2a5eea` and implementation `8cc935944c8366e1b97b22db6358735e5f3a0cb6` are ancestors of that HEAD. Baseline commits T01's review and does not alter its verdict or evidence.

**Findings.** No implementation defect found in the reviewed contract. Revision 158 creates the three campaign-keyed item tables empty; campaign-local state/possession uniqueness and partial open-attunement uniqueness are enforced. K1/K2, world and campaign-event attribution, immutable attunement character, delete actions, FK indexes, grants, comments, classifications, entity-reference and table inventories agree with the plan and ADR 0021. No runtime reader/writer or activation change was introduced. Revision 157 remains intact across 157→158→157. `item_ownership` and `character_location_history` retain their prior catalog and behavior. The new attunement world trigger preserves the legacy same-world and ordering checks while referring to `NEW.campaign_item_attunement_id`; the legacy `NEW.item_attunement_id` field is absent from the new table, so function replacement is required.

**Five deviations adjudicated.** (1) New campaign attunement world function: accepted; the legacy function's ordering error references a nonexistent field on the new row, and the replacement retains the world/time checks and changes the key in the error branch. The independent partial-index probe below passed. (2) Attunement `character_id` immutable: accepted under K2's subject-key rule. (3) Surrogate key names: accepted under the repository's `<table>_id` convention; legacy-named columns remain where contractually needed. (4) Probe 1 uses a plain index instead of deleting the index: accepted; FK/index inventory remains present while uniqueness alone is removed. (5) Probe 2 substitutes the legacy timeline-only event guard: accepted; B5's same-timeline other-campaign and campaign-less events specifically distinguish E1.

**Four probe substitutions adjudicated.** Each mutation targets its named invariant without triggering an unrelated schema requirement: non-unique partial attunement index tests open-attunement uniqueness; legacy event guard tests campaign attribution; removal of possession uniqueness tests duplicate (campaign,item); and adding a runtime table reference tests the staging guard. The staging mutation's non-vacuity pass is useful companion evidence. Independently replayed probe 1 by changing only `CREATE UNIQUE INDEX` to `CREATE INDEX`: B4 failed at the expected `DID NOT RAISE` assertion. The migration was restored byte-identically; SHA-256 `f6ee919b1207ccb73e1e316cb0d6629a53563c3535b4527b9ed2d0c8fd08ece3`.

**Verification run in this review.** `uv run pytest tests/database/test_campaign_item_state_schema.py tests/database/test_campaign_item_state_migration.py tests/unit/test_campaign_state_staged_only.py tests/database/test_role_grants.py tests/database/test_schema_documentation.py tests/database/test_data_classification_schema.py tests/database/test_entity_reference_classification.py tests/database/test_reporting_role_boundary.py tests/unit/test_persistence_tables_package.py tests/unit/test_scripts_no_authored_content_direct_inserts.py -q`: 86 passed, one existing Starlette/httpx deprecation warning. Combined `uv run pytest tests/database/test_campaign_character_state_schema.py tests/database/test_campaign_character_state_migration.py tests/database/test_campaign_item_state_schema.py tests/database/test_campaign_item_state_migration.py tests/unit/test_campaign_state_staged_only.py -q`: 17 passed, same warning. The combined migration check compares revision-157 objects and shared ownership/location catalogs at 157, 158 and after downgrade, exercises downgrade refusal, and checks schema drift. No full suite or broad rerun was run. No new lint/type/documentation-wide run was needed for these review-record edits; the implementation's recorded checks remain at their original revision.

**Limits and open items.** No CI or final PR-head evidence, backup/restore, recovery drill, development-database access/reset, cutover, deployment or acceptance is established. No item race suites were run; runtime paths are unchanged and their execution is not required solely because staged tables exist. The separate bounded review of `d88ab548a3e741b3172c1ecd0836594c6e26e043` remains outstanding before the C15 PR. The backup-tool inspection recorded in §10.3 is not a completed recovery drill. Review documentation edits are uncommitted.


### 10.5 Bounded review of `d88ab548` (Codex, 2026-12-04)

**Verdict: PASS WITH VERIFICATION LIMITS.** Commit `d88ab548a3e741b3172c1ecd0836594c6e26e043` (parent `d64602445b504cc08248496e0e945776c6b88586`) is an ancestor of expected HEAD `700ff12dcf9198b8b28e6fe74ac36c31b95d9ef2`, which matched `origin/phase15/completion`. The existing uncommitted §10.4 S01 review and the T01 register delimiter correction were preserved.

**Bounded findings.** The commit changes only three portal test/setup files and no production code. In `App.characterShell`, the exact breadcrumb assertion is retained and now waits for the record-name label registered after render; the subsequent breadcrumb link assertion, Inventory navigation, and destination assertion remain. In both organization-status scenarios, the test waits for the exact labeled `When` combobox inside the form. Production `WorldTimePicker` displays a loading status until both world-times and calendar reads finish, so this waits for the actual control after those reads rather than bypassing the prerequisite. The tests still submit the selected time and retain the status write/readback or failure-warning/recovery assertions, along with section navigation and preserved Sources input.

The `vi.waitFor` wrapper addresses the cited focus test because Testing Library's `configure` does not set Vitest's helper timeout. It preserves the polling interval and explicit numeric or object timeouts; no retry, skip, worker, or harness behavior was changed. Its default ceiling does rise from 1s to 8s for all unqualified `vi.waitFor` calls in the portal suite. That can tolerate a delay under 8s, but it matches the existing 8s Testing Library wait ceiling and gives a missing condition a finite failure bound. The callback assertions remain meaningful: focus is still asserted on the intended heading, field or Release button, not merely that the callback ran. The refused-release focus test remains in place.

**Verification.** On the expected checkout, from `portal/`: `npm exec vitest -- run src/App.characterShell.test.tsx src/components/world/WorldRecordWorkspace.runtime.test.tsx src/pages/CharacterPublicProfilePage.test.tsx` : 3 files, 111 tests passed; `npm exec eslint -- src/App.characterShell.test.tsx src/components/world/WorldRecordWorkspace.runtime.test.tsx src/test/setup.ts src/pages/CharacterPublicProfilePage.test.tsx` : passed; `npm exec tsc -- -b --pretty false` : passed. These establish current targeted behavior and static checks, not the hosted failure's cause.

**Attribution and limits.** The commit message reports Main CI run `47257741216` and PR #84 run `47250734869` failed different portal tests on byte-identical trees, and says widened timing gaps reproduced the three races. This bounded review did not inspect those hosted logs or independently reproduce the widened-gap experiments. The synchronization is a sound correction for the stated prerequisites, but the original hosted failures' cause is not independently established here. No full portal or backend suite, or broader flake investigation, was run.

**Recovery checkpoint clarification.** The backup utility was inspected; no backup, restore or drill occurred. Under §8.2, a restore drill of switched state belongs to each family's later cutover record (`g1/g2/g3-live`) and Phase 17. The §7 C15 checkpoint does not require a restore drill before the PR; its explicit requirements are the reviews, complete CI on the exact final head, and the documentation checker, PR-range `git diff --check`, and `uv lock --check` omitted by CI. No additional pre-PR gate is created. No development-database access/reset, recovery drill, PR, cutover, deployment or acceptance occurred. Review edits remain uncommitted.


### 10.6 C15 checkpoint readiness and the checks CI omits (Sonnet, 2026-12-04)

**Ancestry.** Start: HEAD = origin = `700ff12dcf9198b8b28e6fe74ac36c31b95d9ef2`, with Luna's §10.4 and §10.5 review records and the register edits pending. They were confirmed to be review records only: the two §10 subsections, the §8.2 recovery-checkpoint clarification, and the C15, S01, T01 and T02 register rows (including T01's restored trailing delimiter). They were checked with the documentation checker and `git diff --check`, and committed unchanged as `bff26ba2134b216f09b2c51970102c105f5f6b65`. The PR base is `main` at `d64602445b504cc08248496e0e945776c6b88586` (the C14 merge), which is also the merge base.

**Readiness.** No current requirement blocks opening the C15 checkpoint PR.
- **S01-T01: PASS WITH VERIFICATION LIMITS** ([§10.2](#102-s01-t01-independent-review-codex-2026-12-03)). Five deviations accepted. The implementation's failed first A3 attempt (the RESTRICT message wording), its single rerun, and the cp1252 probe-output crash with its rerun of probes 4 and 5 stay as recorded in §10.1.
- **S01-T02: PASS WITH VERIFICATION LIMITS** ([§10.4](#104-s01-t02-and-combined-s01-independent-review-codex-2026-12-04)). Five deviations accepted, including the new attunement world function; four probe substitutions adjudicated, probe 1 independently replayed.
- **Combined S01: PASS WITH VERIFICATION LIMITS** (§10.4). Revision 157 is intact across 157→158→157.
- **`d88ab548` (portal tests): PASS WITH VERIFICATION LIMITS** ([§10.5](#105-bounded-review-of-d88ab548-codex-2026-12-04)). The shared `vi.waitFor` default ceiling rises from 1s to 8s for every unqualified call in the portal suite. The original hosted failures' cause is not independently established: the review did not inspect those logs or reproduce the widened-gap experiments, so the attribution in the commit message stays the author's.
- **Owner decisions:** none open (§4.2).

**What C15 does and does not do.** It stages six empty campaign-keyed tables and one lookup (revisions 157 and 158). No runtime reader or writer switched, campaign-build activation stays refused, and no retained data was converted, backfilled or manifested (A-1). Under §8.2 no pre-PR restore drill is required. The later recovery obligations remain: a restore drill of switched state in each family's cutover record (`g1/g2/g3-live`) and in Phase 17. The backup tool was inspected only; no backup or restore occurred.

**Checks CI omits** ([DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification); §7), at `bff26ba2`, whose code is identical to the reviewed `700ff12d`:
- **Documentation checker:** clean.
- **`uv lock --check`:** clean (54 packages).
- **`git diff --check` over the PR range** (`d64602445b504cc08248496e0e945776c6b88586..HEAD`, 9 commits, 26 files): clean.
- **Coverage of changed modules**, measured over targeted evidence only (no unit-suite or full-suite run). It used a transient `uv run --with coverage` overlay with no lockfile or environment change, and kept the coverage data outside the repository.
  - **The run:** branch coverage of `src/dnd_ai` over 12 files, the union of the reviewed targeted sets: both revisions' schema and migration tests, the staging guard, and the grant, schema-documentation, data-classification, entity-reference, reporting-role, package and scripts inventories. Result: **94 passed**, none failed, one existing Starlette/httpx deprecation warning.
  - **The five changed `src` modules: 82.0% of statements combined** (427 of 521). Per module (statements and branches): `persistence/tables/campaign` 100%, `persistence/tables/items` 100%, `persistence/tables/__init__` 100%, `domain/data_classification` 77%, `commands/entity_lifecycle` 52%. The two lower figures come from functions C15 did not change and the targeted set does not call (the classification readers and the lifecycle commands).
  - **Changed-statement coverage: 39 of 39.** Every C15 change in `src` is module-level metadata. In `entity_lifecycle`, `data_classification` and the package `__init__`, the added lines are continuation lines of one existing dictionary or import statement, which coverage counts as that statement, so they add no separately counted lines; those statements executed.
  - **Not measured:** the migrations (157, 158) run in `alembic` subprocesses outside the coverage process; their evidence is the reviewed migration tests. The portal has no coverage provider, so `d88ab548`'s test-only changes rely on the §10.5 Vitest, lint and `tsc` evidence.
  - No numeric threshold binds this merge (DEVELOPMENT §11.1 sets none). The values are recorded for the owner, not claimed as a pass.
- Reviewed implementation evidence is reused unchanged. No local full suite, broad duplicate run or additional review round was done.

**Not done:** no development-database access or reset, no cutover, no deployment, no owner acceptance. The PR is opened as a draft. Merging needs complete passing CI on its exact head and the owner's merge. The final CI result is reported with the PR, not recorded by a further commit.


### 10.7 PR #85 CI failure and test-only correction (Sonnet, 2026-12-04): pending bounded review

*Status update (bookkeeping, 2026-12-04): the bounded review is recorded in [§10.8](#108-bounded-review-of-pr-85-migration-test-correction-codex-2026-12-04) (PASS WITH VERIFICATION LIMITS) and C15 merged ([§10.9](#109-exact-head-ci-and-merge-bookkeeping-opus-2026-12-04)). The heading's "pending bounded review" is kept as written so existing links resolve; this record is otherwise unchanged.*

**The failed run.** Draft PR [#85](https://github.com/NemesisGhost/dnd_ai/pull/85) (head `203a30aaad6ccd955baa63b217953cd5d021c71a`, base `main` at `d64602445b504cc08248496e0e945776c6b88586`). CI run `47344372373` (`pull_request`, attempt 1, synthetic merge `0ed67b83ff5d9ccc55e9ee5a382d97eb49380c95`) **failed**: 3 of 14 jobs failed, the other 11 passed. It was not rerun, because both failures are deterministic and reproduced locally.

| Job | Outcome | Failing test |
|---|---|---|
| Migrations (PostgreSQL 18), step "Seed idempotency" | failure (1 failed, 47 passed) | `test_seed_idempotency.py::test_rerunning_the_seed_migration_does_not_duplicate_rows` |
| Tests, shard 5/8 | failure (1 failed, 1317 passed) | the same test |
| Tests, shard 7/8 | failure (1 failed, 1070 passed) | `test_portrayal_character_key_migration.py::test_r1_r2_r3_profiles_survive_the_round_trip_stay_append_only_and_the_downgrade_guards` |
| Shards 1–4, 6, 8; lint and type check; portal; Foundry; image and compose smoke; named volume | success | — |

**Causes.** Both are test-setup defects that revisions 157 and 158 exposed. Neither is a migration defect.
1. **Seed idempotency.** To re-apply revision 022 at head, the test ran 029's and then 024's `downgrade()` in-process, out of order. 029's downgrade drops `campaign.enforce_character_state_transformation_world()` without `CASCADE`, and revision 157's `tr_campaign_character_state_enforce_transformation_world` trigger now depends on it (PostgreSQL: `DependentObjectsStillExist`). A real `alembic downgrade` removes revision 157 before 029, so it is unaffected.
2. **Portrayal migration.** The test upgraded only to revision 156 and then ran `alembic check`, which needs the database at head. Head is now 158 ("Target database is not up to date").

The T01 and T02 targeted sets did not include either file.

**Correction** (`e8a59a8157c71c5b4f07f365ab14ddc02ecaf089`, from baseline `203a30aa`; test-only, no production or schema change):
1. **`tests/database/test_seed_idempotency.py`.**
   - The re-run test now provisions a throwaway database and migrates it to `022_seed_ruleset`, the shape 022 was written against. The existing helpers `_provision_database`, `_alembic_upgrade`, `_drop_database` and `_connect_args` come from `test_phase8_populated_upgrade`.
   - It then re-applies 022's own `upgrade()` twice through `Operations.context`, committing each application.
   - No old `downgrade()` runs. The 024 and 029 module loads are removed.
   - **Preserved:** the fourteen seeded-table counts and their equality assertion, the two repeated applications, the real migration invocation, and the frozen-seed, lookup and structured-content tests (unchanged, still at head).
   - **Added:** an assertion that the database is at `022_seed_ruleset`, and a non-vacuity assertion that every counted table holds rows.
   - It uses no `CASCADE`, error suppression, trigger removal or function duplication.
2. **`tests/database/test_portrayal_character_key_migration.py`.**
   - It calls `_alembic_upgrade(test_url, "head")` immediately before the final `alembic check`.
   - The revision-156 upgrade, refusal, downgrade and re-upgrade assertions and their data are unchanged. No seeded data is deleted.

No new test infrastructure was needed.

**Verification** (throwaway and per-session databases only)

| Run | Result |
|---|---|
| Each original failure alone at baseline `203a30aa`, before the edit | seed test failed with `DependentObjectsStillExist` naming that function; portrayal test failed at line 187 with "Target database is not up to date" |
| Both complete affected files | 50 passed (48 seed-idempotency, 2 portrayal) |
| 157/158 compatibility: both revisions' schema and migration files, plus the staging guard | 17 passed, one existing Starlette/httpx deprecation warning |
| Probe 1: revision 022's ruleset code given a fresh suffix on every application, so its `ON CONFLICT` target always misses | seed test failed on the count assertion (for example `creature_types` 42 ≠ 14); 022 restored, SHA-256 `1dcdd53c172089c8007892570cd7049eaa12bc9cd16f63a8011accef92f2aaff` equal before and after |
| Probe 2: revision 158's `ix_campaign_item_attunements_campaign_character` removed from the metadata | portrayal test failed in `alembic check` with `remove_index`, so the check compares at head; `items.py` restored, SHA-256 `9679efb33cf0558d46a35d79c321959e19e1fcf8a60e4a64a627b22056c15552` equal |
| `ruff format --check`, `ruff check` (both files) | clean |
| `mypy src` (318 files) | clean |
| `git diff --check`, documentation checker | clean |

The CI "Seed idempotency" step's `DATABASE_URL` is the disposable superuser URL, so the test can create its throwaway database. Without `DATABASE_URL` it skips, like the other migration tests.

**Limits.**
- No full suite, and no rerun of the failed run (the pushed correction triggers CI on the new head).
- No development-database access or reset, merge, cutover, deployment or acceptance.
- Complete passing CI on the new exact head and Luna's bounded review of this correction remain before merge.


### 10.8 Bounded review of PR #85 migration-test correction (Codex, 2026-12-04)

**Verdict: PASS WITH VERIFICATION LIMITS.** Reviewed baseline `203a30aaad6ccd955baa63b217953cd5d021c71a`, correction `e8a59a8157c71c5b4f07f365ab14ddc02ecaf089` (direct parent is the baseline), and records HEAD `eb593bf2d29161db02440c554bdda7a982701319`. Baseline and correction are ancestors of records HEAD; `HEAD` matched `origin/phase15/completion`. The starting worktree was clean. The correction changes only the two database test files named in §10.7; there is no production-code, migration or schema change.

**Findings.** The seed-idempotency test now creates a uniquely named disposable database, applies Alembic through `022_seed_ruleset`, and checks that revision before exercising the revision's actual `upgrade()` twice via `Operations.context`, each call inside its own committed `engine.begin()` transaction. All fourteen original table counts and their equality assertion remain; a nonempty-count guard prevents equality of empty results from passing. The seed `ON CONFLICT` and frozen-content protections elsewhere in the file remain. Cleanup disposes the engine and drops only the generated database in nested `finally` blocks; the test uses no out-of-order downgrade, `CASCADE`, suppressed errors, trigger deletion or production-function copy.

The portrayal test's revision-156 setup, append-only/refusal checks, downgrade guard, and retained profile data assertions are unchanged. The added upgrade to head occurs after re-upgrade and immediately before `alembic check`, so metadata drift is checked against the current schema without deleting data or constraints to bypass refusal.

**Probe and restoration review.** Probe 1 changes the seed ruleset code so repeat applications miss the conflict target; the fourteen-table counts detect the resulting duplicate rows, and the new nonempty guard excludes vacuity. Probe 2 removes the revision-158 campaign-character metadata index; the final head `alembic check` reports `remove_index`, directly exercising schema drift. The probe records report byte-identical restoration. Independently checked current SHA-256 values match those receipts: `database/migrations/versions/022_seed_initial_ruleset.py` = `1dcdd53c172089c8007892570cd7049eaa12bc9cd16f63a8011accef92f2aaff`; `src/dnd_ai/persistence/tables/items.py` = `9679efb33cf0558d46a35d79c321959e19e1fcf8a60e4a64a627b22056c15552`. The probes were reviewed, not replayed in this bounded review.

**Verification in this review.** `uv run pytest tests/database/test_seed_idempotency.py tests/database/test_portrayal_character_key_migration.py -q`: 50 passed. The narrowly needed 157/158 compatibility selection, `uv run pytest tests/database/test_campaign_character_state_schema.py tests/database/test_campaign_character_state_migration.py tests/database/test_campaign_item_state_schema.py tests/database/test_campaign_item_state_migration.py tests/unit/test_campaign_state_staged_only.py -q`: 17 passed, with one existing Starlette/httpx deprecation warning. No broader suite or harness work was run.

**Preserved failures and limits.** The baseline reproductions in §10.7 and PR #85 CI run `47344372373` remain recorded as failed; this review did not rerun CI or relabel that result. Passing corrected tests do not erase those historical failures. The correction resolves the test setup defects: it does not indicate a production/schema defect. No development-database access/reset, PR merge, cutover, deployment or acceptance occurred. The prior C15 implementation and review evidence is reused unchanged. Review edits are uncommitted.

*Bookkeeping correction (2026-12-04): the two `§10.7` references in this subsection were committed as `?10.7` (a character-encoding slip). Only those two characters were corrected; the review text is otherwise unchanged.*


### 10.9 Exact-head CI and merge (bookkeeping, Opus, 2026-12-04)

**Exact-head CI run `47350085214`** (`pull_request`, attempt 1) tested the reviewed final head `54c32607c50ea98f5094aba5bd23256c52962f0a` (the §10.8 review record) through synthetic merge `ff4775801afe9cb733ad52e3dec994e65a8bb7ff`. **All 14 jobs passed on attempt 1**; there was no rerun. The earlier run `47344372373` on `203a30aa` (§10.7) stays failed and was not rerun; its test-only correction and the bounded review of it (§10.8) stand unchanged.

**Merge.** The owner merged [PR #85](https://github.com/NemesisGhost/dnd_ai/pull/85) as `a8e3911ef461c23a879be57affa293f3ea96aadc` at 2026-12-04T14:33:21Z.
- **Parents:** `d64602445b504cc08248496e0e945776c6b88586` (the C14 merge on `main`) and the reviewed head `54c32607`. The tested synthetic merge `ff477580` has the same two parents (checked through the GitHub API; it is not fetchable locally).
- **Trees:** the reviewed head, the tested merge and the actual merge all have tree `c05c6470cc051c77bf89c8568b953c02ecbcaad4`. `main` therefore contains exactly the bytes CI tested and the reviews covered, including the test-only portal commit `d88ab548` and its bounded review (§10.5).
- **Branch:** `phase15/completion` was fast-forwarded from `54c32607` to the merge. No history was rewritten.

**`main` push CI run `47355196671`** on `a8e3911e` concluded `success` on attempt 1, 14 of 14 jobs.

**History kept.** Unchanged: the failed run `47344372373` and its two deterministic test-setup causes, the correction `e8a59a81` and its probes (§10.7); every verdict with its verification limits, deviations, probe substitutions and the implementation-time failures and reruns (§10.1–§10.5, §10.8); the readiness record and the checks CI omits, including the 39/39 changed-statement coverage over targeted evidence (§10.6); and the `d88ab548` attribution limit (the hosted portal failures' cause is not independently established).

**What the merge does not do.**
- **Acceptance.** Merged is not accepted.
- **Runtime.** No reader or writer uses the staged tables; the staging guard enforces that until each family's switch (C17–C19). Campaign-build activation stays refused (409 `campaign_build_activation_requires_isolation`) until the G1 writer cutover in P15-C17.
- **Recovery.** No backup, restore or drill occurred. The backup tool was inspected only; that inspection does not satisfy any cutover recovery check.
- **Database reset and deployment.** Neither occurred. The development database was not accessed; C14's revision-155 reset prerequisite is unchanged.
