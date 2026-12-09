# P15-C18 plan: cut over conditions and resources to campaign-keyed storage

> [Owner clarification on material timeline history](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#material-timeline-history). Resource tracking, spending and recovery remain campaign-scoped and differences must never feed material conflict detection. Existing condition checks and review evidence retain their original scope. P16 classifies persistent condition effects.

**Merged and reconciled (2026-12-08):** PR #88 merged as `091471fec3ceef418f18084f259a10fda4a65fa7` ([§10.15](#1015-c18-merge-verification-and-pre-release-policy-reconciliation-opus-2026-12-08)). Under ADR 0021 [A-2](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#410-amendment-a-2-pre-release-until-phase-17-owner-decision-2026-12-08) the g2-live drill (§8.4) and the activation criteria (§8.5) are **withdrawn, not passed**, and the legacy G2 tables with revision 162's write block are removed by P15-C19 revision 164. The status line below is the original planning status, kept as history.

**Status (2026-12-07):** Planned (Opus). No implementation has started. S01-T01 is the first unblocked task; its baseline is this planning commit. Owner decision OD-C18-1 (how a campaign begins tracking a resource) blocks S01-T02 only. By the owner's direction, there is no separate mandatory plan-review round. Each task follows Opus planning, then Sonnet implementation, then Luna review. Nothing in this plan authorizes a database reset, deployment, G1 or G2 activation, a PR or a merge. OD-C17-2 remains open.

**Baseline:** `phase15/completion` at `94cdca658f3a2d1b79287628fe4e40deaeda1ac2`, equal to `origin`. It contains:
- the C17 merge `96968be38e761616e885deb400f1432c801b6c72` (PR #87);
- the g1-live records ([C17 plan §10.18](p15-c17-character-core-cutover-plan.md#1018-post-merge-g1-live-recovery-verification-codex-2026-12-06): INCOMPLETE, preserved; [§10.19](p15-c17-character-core-cutover-plan.md#1019-supplemental-completion-of-post-merge-g1-live-verification-codex-2026-12-06): supplemental PASS, so combined g1-live is PASS with verification limits);
- the supplemental-drill cleanup record.

Migration head: `161_character_core_cutover`. Untracked and preserved: `.g4-live-ids.json`.

**Register rows:** [P15-C18](work-register.md#p15-c18), [S01](work-register.md#p15-c18-s01), [S01-T01](work-register.md#p15-c18-s01-t01), [S01-T02](work-register.md#p15-c18-s01-t02), [S02](work-register.md#p15-c18-s02), [S02-T01](work-register.md#p15-c18-s02-t01), [S02-T02](work-register.md#p15-c18-s02-t02). Records: [g2-live](work-register.md#g2-live). Upstream: [g1-live](work-register.md#g1-live), [g4-live](work-register.md#g4-live). Downstream: [P15-C20](work-register.md#p15-c20), [actor-s](work-register.md#actor-s).

**Governing sources:**
- [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md): §2.5a (the controller resource rule: never create or delete a resource, nor change its maximum), §3.1, §3.2 (the version rule), §3.3, §3.4, §3.5, §3.9, §3.10, A-1 (§4.9).
- [Rules foundations](rules-foundations.md): §5.1 (a+C), OD-1, OD-3, T22, T54 (as restated), T57, T80.
- The [C15 plan](p15-c15-campaign-state-staging-plan.md): §2.2, §3.1–§3.3 and §8.3.
- The [C16 plan](p15-c16-origin-aware-event-visibility-plan.md): §3.3–§3.6.
- The [C17 plan](p15-c17-character-core-cutover-plan.md): §3–§8 and the records §10.3, §10.9, §10.10, §10.13–§10.19, whose lessons are carried in §8.7.
- [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification) and [test grading](test-grading.md).
- [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md): §13.6, and the sections on triggers, comments, migrations and grants, with the §34 anti-patterns.

## 1. Entry, policy and boundaries

### 1.1 Entry

- **Checkpoint entry** (register): [P15-C15](work-register.md#p15-c15) merged (met, PR #85 `a8e3911e`); [P15-C16-S01](work-register.md#p15-c16-s01) independently reviewed (met).
- **Merged C17 code** is on the baseline: PR #87 merged as `96968be3`, with the G1 switch, revision 161 and its fixture helper. C18 builds on that code and on its review lessons.
- **g4-live** is met (C16 §10.23). g2-live requires it.
- **Slice gates:**
  - S01-T01 starts from this planning commit.
  - S01-T02 also needs OD-C18-1 recorded (§4.2).
  - S02 is gated on S01's independent review, and S02-T02 on S02-T01's review.

### 1.2 What depends on G1 operational activation, and what does not

| Item | Depends on merged C17 code | Depends on G1 operational activation |
|---|---|---|
| S01-T01 to S02-T02 implementation and review | Yes: the view's G1 fields, revision 161, the fixture helper pattern and the attribution helper | **No.** Every task runs on per-session or throwaway databases at the branch head. |
| C18 checkpoint PR and merge | Yes | **No** |
| g2-live recovery drill (§8.4) | Yes (fresh install at the C18 merge) | **No.** It runs on disposable stacks. |
| G2 operational activation (§8.5) | Yes | **Yes, in the sense of ordering.** The C18 merge contains C17 and revision 161. The owner's environment therefore cannot run G2 without also running G1. G2 activation is either the same event as G1 activation or a later one, and it inherits OD-C17-2's disposition. |
| C20-S02 controller resource and condition intents | — | They need g2-live cut over (register). |

**No C18 implementation task depends on operational G1 activation.** Code that has merged differs from an environment that runs it. C18 depends on the former only.

### 1.3 Disposable-data policy (A-1) carried through C18

| Withdrawn under A-1 | What C18 does instead |
|---|---|
| Conversion, copy, backfill or inference of legacy `character_conditions` and `character_resources` rows | **None.** The campaign tables start empty. A campaign has a condition only after it is applied in that campaign, and a resource only after that campaign tracks it (§3.5). |
| Dual-read, a GM-only legacy fallback, `legacy_shared_state` labels | **None.** No reader consults a legacy row, for any caller. |
| Family manifest, markers, drift refusal, retained-data review | **None.** g2-live is a recovery check on synthetic data (§8.4). |
| Lineage seeding of branch campaigns | Stays disabled ([transfer](work-register.md#transfer)). A branch campaign starts with no conditions and no tracked resources. |

Kept: fresh-schema install and upgrade, authorization, campaign isolation, refusal, atomic writes, keyed replay, concurrency, backup and restore of the switched schema, and client compatibility. Legacy rows, events, effects, attributions, audit and receipts are never rewritten or deleted. Legacy rows stay in place, **unread and write-blocked** (§5).

### 1.4 Exact scope

**In C18 (G2):**
- Every reader and writer of `campaign.character_conditions` and `campaign.character_resources` (§2) moves to the route campaign's `campaign_character_conditions` and `campaign_character_resources` rows. This covers the three commands and their routes; the Foundry calls that reach them; the full-tier conditions and resources of the character view; and, through the view, AI context assembly.
- How a campaign begins tracking a resource (OD-C18-1).
- A command-level version check for applying a condition, replacing a database refusal that surfaces as 500 (IF-C18-3).
- Revision 162: the legacy write block for both tables and the G2 table comments (§5).
- The development-data script's G2 writes, and the G2 entries of the staging guard.

**Not in C18:**
- **G1 (C17):** character core, including `exhaustion_level`. Untouched.
- **G3 (C19):** item state, possession, attunement and inventory on the sheet route.
- **C20:** controller intents, including the OD-3 resource and self-manageable condition intents and the OD-10 designation. The ADR §2.8 controller lock scope.
- **transfer (OD-21):** lineage seeding and copy.
- **Rules-engine work (Phase 19):** deriving tracked resources from builds, condition durations or expiry, and automatic application of `resulting_condition_id` (IF-C18-4, IF-C18-5).
- **C16 disclosure rules:** unchanged.

### 1.5 Stages and what each supplies

| Stage | What it is | What it does not supply |
|---|---|---|
| Implementation | A task's implementation and records commits on `phase15/completion`, with its targeted checks and probes | Review, merge, recovery evidence, activation or acceptance |
| Review | Luna's bounded independent review, recorded as a dated §10 subsection | Merge or activation |
| Merge | The C18 checkpoint PR, merged by the owner after every task review and complete passing CI on its exact head | Recovery evidence, activation or acceptance |
| Recovery verification (g2-live) | A post-merge synthetic backup and restore drill with the full API matrix (§8.4) | Activation or acceptance |
| Activation | An owner-approved event that runs the merged code with revision 162 in the owner's environment (§8.5) | Acceptance |
| Owner acceptance | [actor-s](work-register.md#actor-s), after g1-, g2- and g3-live | — |

Intermediate task heads are never activation candidates.

## 2. Inventory

Verified at the baseline by source search over `src/dnd_ai`, `scripts/`, `portal/src`, `foundry-module/scripts`, `database/migrations` and `tests/` for both legacy tables, their commands and factories, and their callers. All access is raw SQL text.

### 2.1 The tables

| Legacy table (revision 021) | Key | Columns | Foreign-key actions | Triggers |
|---|---|---|---|---|
| `campaign.character_conditions` | PK `(timeline_id, character_id, condition_id)` | `source_description` (GM-only), `applied_at`, `last_event_id` (revision 066). No `updated_at`. | `timeline_id`, `character_id` `CASCADE`; `condition_id` `RESTRICT`; `last_event_id` `SET NULL` | world (021), ruleset allowed for the **world** (029), event timeline (066) |
| `campaign.character_resources` | PK `(timeline_id, character_id, resource_definition_id)` | `current_amount`, `maximum_amount` (`core.nonnegative_integer`, CHECK current ≤ max), `updated_at`, `last_event_id` | as above, `resource_definition_id` `RESTRICT` | world, ruleset allowed for the world, event timeline, `set_updated_at` |

Their staged replacements (revision 157) are keyed `(campaign_id, character_id, condition_id | resource_definition_id)`. They mirror the columns and add `campaign_id` and a denormalized `timeline_id`, with these rules ([C15 §3.2](p15-c15-campaign-state-staging-plan.md#32-integrity)):
- K1 campaign–timeline agreement;
- K2 immutable keys;
- W1 world;
- **V1:** the definition belongs to the **campaign's pinned version**;
- V2: the world-ruleset dependency guard counts them;
- E1: `last_event_id` names an event of the same campaign;
- F1: every reference is `RESTRICT`, except `last_event_id`, which is `SET NULL`.

**The only `SET NULL` reference on either legacy table is `last_event_id`.** S02-T01's spike confirms this from the catalog before revision 162 is written.

### 2.2 Writers

| Site | Writes | Lock and checks today |
|---|---|---|
| `commands/character_state._apply_character_condition_impl` (route `POST …/conditions`, Foundry `applyCondition`) | Inserts a row with `last_event_id`. Event `condition_applied`, effect `condition_id` (previous NULL), attribution. A condition already present is a no-op. | Session–campaign check, world check, then `SELECT … FOR UPDATE` on the (timeline, character, condition) row. `campaign_id` is **optional** (IF-C18-2). |
| `commands/character_state._remove_character_condition_impl` (route `POST …/conditions/{condition_id}/remove`, Foundry `removeCondition`) | Deletes the row. Event `condition_removed`, effect `condition_id` (new NULL), attribution. Removing an absent condition is a no-op. | As above |
| `commands/character_state._adjust_character_resource_impl` (route `POST …/resources`, Foundry `adjustResource`) | `current_amount`, `last_event_id`. Event `resource_adjusted`, effect `current_amount`, attribution. Net zero is a no-op. | As above. An untracked resource gives the non-disclosing 404 (`CharacterResourceNotTrackedError`). Bounds come from the CHECK and the domain, which give 400. |
| `scripts/setup_phase13c_dev_data.py` (`_ensure_character_condition`, `_ensure_character_resource`) | Direct legacy `INSERT` and `UPDATE` reconciling one `poisoned` condition and one `spell_slot` resource (2/3) | Development tooling |
| Referential actions | `CASCADE` from timeline and character deletes rows; `SET NULL` from event deletion updates `last_event_id` | PostgreSQL |

**No other writer exists.** No command creates resource tracking (IF-C18-1). Corrections never write G2 (§2.5). Encounter turns record `resulting_condition_id` on `interaction.combat_actions` only and never apply a condition (IF-C18-4). There is no condition expiry or duration writer (IF-C18-5).

### 2.3 Readers

| Site | Reads | Callers |
|---|---|---|
| `queries/character.get_character_view` | Conditions (`condition_code`, `source_description`) and resources (`resource_code`, `current_amount`, `maximum_amount`), **keyed by timeline**, full tier only | `GET /campaigns/{id}/characters/{id}` (portal `CharacterDetailPage`, `NpcRuntimePanel`, `CharacterContextDetails`, Foundry `GET` character); `domain/context_assembly` (AI NPC conversation and summaries) |
| The three commands | Their own row, `FOR UPDATE` | — |

No other runtime file names either table, apart from:
- the metadata (`persistence/tables/campaign.py`);
- `entity_lifecycle` and `data_classification`;
- `rules.enforce_world_ruleset_still_in_use()` (V2, in SQL).

`queries/npc_portrayal.get_runtime_options` lists the **campaign pin's** condition and resource definitions from `rules.*` only. It reads no state, and it already matches V1. The encounter detail joins `rules.conditions` for `resulting_condition_id` display only.

### 2.4 Routes (paths, methods and payloads unchanged by C18)

`POST /campaigns/{id}/characters/{id}/conditions`, `…/conditions/{condition_id}/remove` and `…/resources`, each with `canon.edit` and the Foundry `character_state_sync` scope, keyed replay from the campaign store, and audit; `GET /campaigns/{id}/characters/{id}`. No route is added or removed, under the recommended OD-C18-1 option.

### 2.5 Indirect callers

- **AI context assembly** reads conditions and resources through `get_character_view` with the route campaign. It switches with the view.
- **Corrections.** `condition_id` and `current_amount` are **not** in `domain/event_corrections.REVERSIBLE_COMPONENTS`. A preview reports `unsupported`, and void and correct refuse with nothing written. No correction code names a G2 table. C16's gate (fully visible to the route campaign) runs first. Unchanged (§3.6).
- **Event readers and explanations** read effects and attributions, never G2 tables. Both codes are `campaign_mechanical` in the registry (revision 159). Under C16 they are attributed at write and visible only in the origin campaign. Unchanged.
- **Keyed replay** (`security.idempotent_requests`, campaign store) returns stored receipts and reads no state. Fingerprints are unchanged.
- **The R01 route manifest** records each command's written tables. The three G2 entries name the legacy tables and change to the campaign tables; nothing else may change.
- **The audit change log:** the three routes record `schema_name="campaign"` with `character_conditions` or `character_resources`. After the switch they name the table actually written.
- **The V2 guard** keeps counting **legacy** G2 rows as well as campaign rows. An inert legacy row still prevents a world from dropping its version. This is intended (retained data is never invalidated) and unchanged.
- **Entity lifecycle:** both table families are already classified. Campaign rows reference characters `RESTRICT` (`BLOCKING`), so physically deleting a character with campaign G2 rows is refused, as for G1. Unchanged.
- **The Foundry sync engine** (`sync-engine.mjs`) builds stable idempotency keys from (character, world time, condition or resource). Replay is per campaign on the server. Unchanged.

### 2.6 Clients

- **Portal:**
  - `components/NpcRuntimePanel.tsx` applies and removes conditions and adjusts resources, with options from `npc-runtime-options` (already pinned to the campaign). It shows "None." and "None tracked." for empty lists.
  - `CharacterDetailPage`, `CharacterSheetPage` and `CharacterContextDetails` display the view's full-tier lists. `api/character.ts` validates them as nullable arrays.
- **Foundry:** `api-client.mjs` provides `applyCondition`, `removeCondition` and `adjustResource`, and `GET` character. `sync-engine.mjs` drives them.
- **No client change is planned.** S02-T02 runs the affected portal and Foundry tests unchanged.

### 2.7 Timeline and branch behavior

| Situation | Today | After C18 |
|---|---|---|
| Two campaigns on one timeline | Share one condition set and one resource row set per character | Each campaign has its own (OD-1) |
| A branch campaign | Sees only its own timeline's rows (no ancestry read for G2 today) | Sees only its own campaign's rows: none until applied or tracked there |
| Campaign creation, branching, archival | Write nothing | Unchanged. Archived campaigns keep their rows. |

### 2.8 Tests and shared inventories

- **Using the commands, routes or legacy factories** (`make_character_condition`, `make_character_resource`): `test_api_character_state.py` (3 factory calls), `test_api_characters.py` (2), `test_effect_attribution_writers.py`, `test_setup_phase13c_dev_data.py`.
- **Inserting legacy G2 rows directly:**
  - `test_character_timeline_state.py`: the legacy schema cases, about 12 inserts;
  - `test_world_ruleset_dependency_and_concurrency.py`: V2 legacy inserts, including in concurrent connections, plus cleanup deletes.
- **G2 schema and migration:** `test_campaign_character_state_schema.py`, `test_campaign_character_state_migration.py`, `test_campaign_item_state_migration.py` (table lists), `test_role_grants.py`.
- **Guards and manifests:**
  - unit: `test_campaign_state_staged_only.py` (its G2 entry), `test_scripts_no_authored_content_direct_inserts.py` (already forbids direct inserts into the campaign G2 tables), `test_persistence_tables_package.py`, `test_effect_attribution_producers.py`;
  - R01 and Foundry: `test_r01_route_manifest.py`, `test_r01_s4b_route_shape.py`, `test_foundry_scope_route_mapping.py`, `tests/r01_route_manifest.json`, `tests/r01_manifest.py`.
- **Inventories:** `test_schema_documentation.py`, `test_data_classification_schema.py`, `test_entity_reference_classification.py`, and `alembic check`. C18 adds no table or column.

### 2.9 Findings

- **IF-C18-1. No command creates resource tracking.** Today a tracked resource exists only through the development-data script's direct legacy insert, or in tests. The scripts guard already forbids that script from inserting campaign G2 rows directly. Moving resource state into campaign rows therefore needs a supported way to begin tracking, or the development data can no longer show a resource. This is owner decision **OD-C18-1**.
- **IF-C18-2. Campaign-optional G2 writes.** The three `_impl` functions and their wrappers accept `campaign_id=None`. Since C16, such a write fails only at commit, through the A5 attribution trigger, with a generic error. C18 makes `campaign_id` required (as C17 did for HP).
- **IF-C18-3. A version refusal surfaces as 500.**
  - Today a condition whose ruleset the **world** does not allow is refused by the legacy trigger with SQLSTATE `23000`, which the API maps to its internal-error contract.
  - After the switch, V1 also refuses a condition of another **allowed** version than the campaign's pin, with the same SQLSTATE.
  - C18 adds a command-level check: 400 `condition_ruleset_mismatch`, before any lock or write (R3).
- **IF-C18-4. `resulting_condition_id` is recorded, not applied.** An encounter turn's resulting condition is stored on the combat action and never written to a condition table. Automatic application is rules-engine work. C18 does not add it.
- **IF-C18-5. No expiry or duration.** Conditions have no duration column and no expiry writer. Removal is the only way a condition ends. Unchanged.
- **IF-C18-6. Condition and resource effects are not reversible.** Corrections refuse them as `unsupported`, as today. Making them reversible is not in scope. If it is ever added, it must follow the OD-C17-1 pattern: the campaign token plus the value.
- **IF-C18-7. A concurrent duplicate apply.** Two concurrent applies of one absent condition in one campaign both pass the `FOR UPDATE` probe, which locks no row. The second waits on the primary-key index, then fails with `23505`, which becomes the generic 409, and rolls back. This is today's behavior on the legacy key, and it stays (R1). S01-T01 proves it on the campaign key with an observed wait.
- **IF-C18-8. The character view mixes storage until both families switch.**
  - Before C18, G1 fields come from campaign rows and G2 from legacy rows (IF-C17-6).
  - After S01-T01, conditions come from the campaign and resources from legacy.
  - After S01-T02, all of the view's mechanical state is campaign-keyed. Each table has a single source at every head.
- **IF-C18-9. The register's S01 and S02 titles assume compatibility-mode reads and a separate writer switch.** Both are withdrawn by A-1 and by the coherence rule (readers and writers switch together). They are retitled in this commit, with history kept.
- **IF-C18-10. Several runtime docstrings name the legacy tables:** the `commands/character_state` module and error docstrings, and the API module. The new legacy-unused guard reads docstrings, so each switching task rewrites them.

## 3. Contracts

### 3.1 The switch

- **One source of truth per table.**
  - After S01-T01, a character's conditions are the route campaign's `campaign_character_conditions` rows.
  - After S01-T02, its resources are the route campaign's `campaign_character_resources` rows.
  - Every G2 read and write is keyed by `campaign_id` = the authorized route campaign.
- **Legacy rows.** After each family's switch, no runtime path reads or writes its legacy table. After S02-T01, revision 162 also refuses new writes at the database.
- **No coexistence.** No reader combines campaign rows with legacy rows, another campaign's rows or an ancestor timeline's rows, for any caller.

### 3.2 Read and missing-state semantics (C15 §3.3, unchanged)

| Situation | Conditions | Resources |
|---|---|---|
| Rows exist in the route campaign | The row set, ordered by code, with `source_description` (full tier only, GM-only class) | Each tracked resource with its amounts, ordered by code |
| No rows in the route campaign | `[]` ("none"). No initialization exists, and applying needs none. | `[]` ("none tracked"). Adjusting is the non-disclosing 404 `not_found`. |
| Removed to empty | Same as never applied | — |
| Rows only in another campaign, a legacy row, or an ancestor | Same as "no rows" | Same as "no rows" |

- **One answer for every authorized caller.** GM, player, controller, Foundry device and audience mode get the same answer. Today the tiers expose G2 only at full tier, and that is unchanged.
- **Non-disclosure first.** Each route's authorization runs before any state read. A caller without access gets today's 404 or 403, never a "none" signal. B's answers are identical whether or not A has rows.
- **Removing a condition absent in this campaign** is `changed: false`, even when another campaign has it. That campaign's row is untouched.
- **Nothing creates G2 state implicitly:** not campaign creation, branching, character initialization, encounter damage, a Foundry sync, a correction or a read. Resource tracking begins only through the OD-C18-1 path.

### 3.3 Authorization, ruleset and boundaries

| Boundary | Rule after C18 |
|---|---|
| Campaign | Read and write only the route campaign's rows (ADR §3.5). The session–campaign check is unchanged. |
| World | The character must belong to the campaign's world (command check, then W1). |
| Ruleset | **Apply:** the condition definition must belong to the route campaign's pinned version. Otherwise 400 `condition_ruleset_mismatch`, checked after the world check and before the row lock, writing nothing (R3). A nonexistent `condition_id` keeps today's 400 from the foreign key. **Remove** acts only on an existing campaign row, so no version check is needed. **Adjust** acts only on a tracked row, which V1 already tied to the pin. **Tracking (OD-C18-1):** the definition must match the pin (400 `resource_ruleset_mismatch`). V1 stays the database backstop. |
| Version at read | Rows are shown as stored. V1 ties them to the pin at write time. An administrative pin change (no command performs one) leaves earlier rows readable, and V2 prevents the world from dropping their version. No read-time filter (R4). |
| Capabilities | Unchanged: `canon.edit`, with the Foundry `character_state_sync` scope. C18 grants no player or controller a new write; controller intents are C20. |
| Visibility | The view's tier rules are unchanged: G2 at full tier only. |

### 3.4 Writes: lock order, final checks, attribution, keyed replay and atomicity

| Command | Lock order after C18 | Final checks |
|---|---|---|
| Apply | Route authorization → session–campaign check → world check → version check (R3) → `SELECT 1 FROM campaign.campaign_character_conditions WHERE campaign_id, character_id, condition_id FOR UPDATE` | Present: no-op. Absent: event (route campaign), insert `(campaign_id, timeline_id, character_id, condition_id, source_description, last_event_id)`, effect, attribution |
| Remove | Same, without the version check | Absent: no-op. Present: event, `DELETE` of the campaign row, effect, attribution |
| Adjust | Same, `FOR UPDATE` on the campaign resource row | Absent: 404. Otherwise event, `UPDATE … current_amount, last_event_id`, effect, attribution |

- **`campaign_id` is a required keyword** for all three `_impl` functions and their wrappers (IF-C18-2). `timeline_id` stays, for the event and the denormalized column. The route passes the campaign's own timeline, so K1 holds.
- **Lock order is preserved (R1).** The campaign row replaces the legacy row at the same position. The ADR §2.8 character anchor `FOR SHARE` arrives with the C20 controller scope, as in C17.
- **Attribution.** `record_effect_attributions(campaign_id = route campaign)`, unchanged. E1 guarantees the row's `last_event_id` is an event of the same campaign. The A5 trigger checks attributions at commit.
- **Route final checks are unchanged.** R01 `plan.finalize(connection)` stays the last statement.
- **Keyed replay is unchanged.** It reads no state, legacy or campaign. A receipt stored before C18 replays as stored.
- **Atomicity.** The state row, event, effect, attribution, audit row and idempotency completion commit together, or nothing does. No command writes both a legacy and a campaign row.
- **Concurrency:**
  - Writes in two campaigns lock different rows and never wait on each other (T22).
  - In one campaign: adjusts serialize on the row; a concurrent duplicate apply behaves as IF-C18-7; a concurrent duplicate remove leaves the second waiting, then finding no row, so it is a no-op.

### 3.5 Beginning resource tracking (OD-C18-1)

As recommended (option (a), §4.2): a new **internal** command `commands/character_state.track_character_resource(connection, *, campaign_id, character_id, resource_definition_id, maximum_amount, current_amount=None)`.
- **No route.**
- **Callers:** only the development-data script and tests. They are responsible for authorization, exactly as with any `_impl`.
- **Behavior:** it checks the world and the version, then runs `INSERT … ON CONFLICT (campaign_id, character_id, resource_definition_id) DO NOTHING`. It is administrative: no event, and `last_event_id` NULL, like `initialize_character_state`.
- **Errors:** a duplicate gives `CharacterResourceAlreadyTrackedError` (409 `character_resource_already_tracked`, for internal callers). `current_amount` defaults to `maximum_amount`. Bounds come from the CHECK and the domain.
- **Production API behavior is unchanged:** an untracked resource is 404, as today, and no supported user path begins tracking until a later owner-approved route or rules-engine derivation.

The other options are in §4.2. S01-T02 implements whichever option is recorded.

### 3.6 Corrections

- C16's gate runs first, unchanged.
- `condition_id` and `current_amount` effects stay non-reversible. Preview gives `unsupported`, and void and correct give `CorrectionNotReversibleError` with nothing written.
- C18 adds no compensation, and no correction path reads or writes a G2 table, legacy or campaign. S01-T01 and S01-T02 each assert this on a campaign-attributed G2 event: the preview's reason; void writes nothing; both tables are byte-identical.
- Reversibility, if ever added, must follow OD-C17-1's campaign token plus value (IF-C18-6).

### 3.7 Legacy `last_event_id`

- A legacy `last_event_id` is never read, copied, compared or returned by a switched path. No campaign row inherits it.
- No route returns `last_event_id` for G2. C18 adds none.
- Pre-switch G2 events are attributed or withheld exactly as C16 decides. They are not reversible in any case.

### 3.8 Compatibility

- **Unchanged:**
  - every route, method, path, request and response field, and type;
  - the existing status codes and error codes (`not_found` for untracked, `forbidden`, the 400 `validation_failed` for bounds and an unknown id);
  - replay;
  - the Foundry calls;
  - the portal pages.
- **Intended visible changes** (ADR-approved; documented by the task that makes them):
  1. Conditions and resources are per campaign. A condition applied in A is absent in B on the same timeline, and a resource tracked in A is the 404 in B (OD-1, T22).
  2. After the upgrade, every existing campaign reads no conditions and no tracked resources, because legacy rows are unread (A-1).
  3. Applying a condition of another ruleset version than the campaign's pin is 400 `condition_ruleset_mismatch`. Before, it was accepted when the world allowed that version, or a 500 when it did not. The portal's option list is already pinned. A Foundry client that sends another version's condition ID gets the 400.
  4. The audit change log names the campaign tables.
  5. Unscoped internal calls (`campaign_id=None`) fail as a `TypeError` at the call site instead of at commit (no route uses them).
  6. Under OD-C18-1 option (b) only: a new GM route.

### 3.9 Schema, grants, metadata, classification, lifecycle and registry

| Item | C18 change |
|---|---|
| Revision 162 (S02-T01) | The legacy write block and the G2 comments (§5). No table, column, index, foreign key or grant. No data step. |
| Grants, SQLAlchemy metadata, data classification, entity lifecycle, effect registry | None. The tables, grants, `GM-only` class on `source_description`, `BLOCKING` references and `campaign_mechanical` codes already exist. `alembic check` stays clean. |
| Staging guard | S01-T01 removes `campaign_character_conditions` from the G2 entry. S01-T02 removes `campaign_character_resources`, which empties G2. G3 stays. |
| Legacy-unused guard (new, S01-T01) | `tests/unit/test_conditions_resources_legacy_unused.py`, modeled on `test_character_core_legacy_unused.py`, with the same scanned roots and allowances (metadata package, `data_classification`, `entity_lifecycle`). S01-T01 guards `campaign.character_conditions`, and S01-T02 adds `campaign.character_resources`. |
| R01 route manifest | Regenerated per task. The only permitted differences are the G2 table names in `command_writes`. |
| Scripts guard | Unchanged. It already forbids direct campaign G2 inserts. The development-data script uses commands only (R7). |

### 3.10 Documentation, by task

- **S01-T01:**
  - [play and integrations](../api/play-and-integrations.md): conditions per route campaign, and `condition_ruleset_mismatch`;
  - DATABASE_MODEL §17 and DATABASE_CONVENTIONS §13.6: conditions live, the legacy table unread;
  - CHARACTER_SHEET where it describes the view's conditions;
  - ACCESS_CONTROL §3ac: G2 state is per route campaign.
- **S01-T02:** the same documents for resources, plus the tracking path the OD-C18-1 decision chose.
- **S02-T01:** DATABASE_MODEL §17 and conventions §13.6 (the G2 write block and its referential exception); rules foundations §5.1 (a+C) → (b) for G2.
- **Each describes implemented behavior only,** never ahead of the code.

## 4. Decisions

### 4.1 Already decided (reused, not reopened)

- **OD-1** (per-campaign mechanical state, including conditions and resources).
- **OD-3**, carried to C20.
- **OD-21** (seeding and copy disabled).
- **A-1** and its Phase 15-wide application.
- **The C15 initialization contract** (§3.2 above).
- **The C16 disclosure, attribution and correction rules.**
- **The C17 patterns** (keying, lock-order preservation, the write-block rule and its spike, the fixture helper) where they apply.
- **OD-C17-1** applies only to G1. It is the required pattern if G2 reversibility is ever added.

### 4.2 <a id="c18-owner-decisions"></a>Owner decisions

**OD-C18-1. How a campaign begins tracking a resource.** It blocks S01-T02 only.

| Option | Rule | Effect |
|---|---|---|
| **(a) Internal administrative command (recommended)** | `track_character_resource` (§3.5): no route; used by the development-data script and tests; administrative; version-checked | The production API is unchanged (untracked = 404, as today). Development data keeps its `spell_slot` resource through a command. Adds no route, capability, portal or Foundry work. A user-facing path is left to a later decision (for example Phase 19 build-derived resources). |
| (b) (a) plus a GM authoring route | `POST /campaigns/{id}/authoring/characters/{id}/resources/track` (`canon.edit`, human principal, C13 gate, keyed replay, audit) | GMs can track resources through the API. This adds a route, an R01 manifest entry and OpenAPI, and portal work if the portal is to use it. Larger scope and review surface. |
| (c) No creator | The development-data script stops seeding a resource; tests seed campaign rows with a test factory | Smallest change. Resources cannot be shown anywhere outside tests until a later feature. The development data loses its resource example. |

**Recommendation: (a).** It keeps today's production behavior exactly, gives the development data a supported write path, and matches the administrative pattern of `initialize_character_state`. S01-T01 and S02 do not depend on the decision. Under (b), S01-T02 grows by one route and its R01 and API tests. Under (c), S01-T02 drops the command and changes the development data's documented example.

**Decided 2026-12-07 (owner): OD-C18-1 option (a), the internal administrative command** ([§10.3](#103-owner-decision-od-c18-1-recorded-option-a-2026-12-07)). Options (b) and (c) are not chosen.

**No other decision is open.**
- **Development-database disposition** at G2 activation is OD-C17-2's (§8.5), because G2 cannot run without G1 (§1.2). Revision 162 changes no data, so no new reset question arises.
- **Whether to activate G1 before C18 merges, or G1 and G2 together,** is the owner's choice at activation time. It does not affect any task.

### 4.3 Routine choices (made here; the owner may override)

- **R1. Lock order is preserved.** The campaign row replaces the legacy row, and IF-C18-7's duplicate-apply 409 stays. The character anchor lock arrives with C20.
- **R2. `campaign_id` is required** on all three commands and wrappers.
- **R3. The version check on apply** gives 400 `condition_ruleset_mismatch` (a new `SafeMessageError`, mirroring C14's `build_ruleset_mismatch`), before locks and writes. A nonexistent condition keeps the foreign key's 400.
- **R4. No read-time version filter.** Rows are campaign state, as written under V1.
- **R5. No new response field.** No origin and no status.
- **R6. The audit change log names the table actually written.**
- **R7. The development-data script** applies its condition through `_apply_character_condition_impl`, in its campaign at the campaign's current world time, and tracks its resource through the OD-C18-1 path. If the script's campaign has no usable world time, stop and report; do not invent one. *(Clarified 2026-12-07 after S01-T01 stopped on this rule, §10.1: the condition is applied after `_ensure_world_and_knowledge_fixtures`, once the script's own campaign clock exists, at the clock's current world time read at that step. If the clock is still missing, the step refuses explicitly. It never creates a world time or moves the clock.)*
- **R8. The legacy write block** follows C17's reviewed rule, reduced to the one `SET NULL` reference (§5). `DELETE` stays permitted (cascades; no application path deletes legacy rows after the switch).
- **R9. Four tasks** (§6):
  - conditions switch;
  - resources switch;
  - write block;
  - isolation acceptance.

  Each family's readers and writers switch in one commit. Conditions and resources are separate tables with separate commands, so each head is coherent per table (IF-C18-8). Resources are split out so that OD-C18-1 blocks only them.

## 5. Revision 162 `162_conditions_resources_cutover` (S02-T01)

- **`down_revision`:** `161_character_core_cutover`. Renumber only with owner consent if another 162 appears.
- **Upgrade:**
  1. Create `campaign.refuse_legacy_condition_resource_write()`, shared by both tables. Create triggers `tr_character_conditions_legacy_write_block` and `tr_character_resources_legacy_write_block`, `BEFORE INSERT OR UPDATE … FOR EACH ROW`. They raise `object_not_in_prerequisite_state` (55000), naming `TG_TABLE_SCHEMA.TG_TABLE_NAME` and P15-C18.

     **The rule** (C17 §5, reduced to one reference):
     - Every `INSERT` is refused.
     - An `UPDATE` is permitted only if all of these hold:
       1. `to_jsonb(NEW) - 'last_event_id' - 'updated_at'` equals the same for `OLD`. This covers every other column, including `applied_at`, `source_description`, the amounts and any column added later. The conditions table has no `updated_at`, and subtracting a key it does not have is harmless.
       2. `last_event_id` changes;
       3. it goes from non-NULL in `OLD` to NULL in `NEW`;
       4. `NOT EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.last_event_id)`.
     - Everything else is refused: a direct `SET last_event_id = NULL` while the event exists, re-pointing it, a no-op update, and any other column.

     **Why it is sound.** It rests on what C17's review established for revision 161 (C17 §5, §10.9, §10.10, §10.14):
     - the foreign key is validated and not deferrable, so outside a referential action a non-NULL reference names an existing event;
     - `ON DELETE SET NULL` runs as an `UPDATE` fired after the event row is gone in the same statement, so condition 4 holds only then;
     - condition 1 refuses any change riding along, including from a user `AFTER DELETE` trigger that sorts before the foreign key's cleanup;
     - under `READ COMMITTED`, a racing direct write is re-evaluated against the nulled version and refused; under `REPEATABLE READ` it fails with a serialization error.

     **Not used:** actor identity, a GUC or session marker, `pg_trigger_depth()` or a NULL value alone.
  2. `COMMENT ON` both legacy tables: "Legacy timeline-keyed character conditions (resources) (read-only since the G2 cutover, P15-C18). Unread by the application; new writes refused."
  3. `COMMENT ON` `campaign_character_conditions` and `campaign_character_resources` (and on their V1 functions, whose comments carry the staged text): live G2 storage, replacing C15's "staged" text.
- **Downgrade:** drop both triggers and the function. Restore every changed comment exactly as it was at 161. No data change.
- **Data:** none. Upgrading any database at 161 needs no reset.

## 6. Tasks

Each task is one implementation commit and one records commit, pushed to `origin/phase15/completion`. Baselines are fixed by the preceding record.

### 6.1 <a id="c18-s01-t01"></a>S01-T01: switch conditions to the route campaign's rows

- **Baseline:** this planning commit.
- **Production changes:**
  - `_apply_character_condition_impl`, `_remove_character_condition_impl` and their wrappers: campaign keying, `campaign_id` required (R2), the version check and its new error class (R3), and docstrings (IF-C18-10).
  - `get_character_view`'s condition query: `WHERE cc.campaign_id = :campaign AND cc.character_id = :character`.
  - The audit `table_name` for both condition routes.
  - `scripts/setup_phase13c_dev_data.py`'s condition through the command (R7).
- **Inventories:**
  - the staging guard drops `campaign_character_conditions` (a listed adaptation of its G2 entry);
  - the new legacy-unused guard covers `campaign.character_conditions`;
  - the R01 manifest is regenerated with only the table name changed;
  - the documentation in §3.10.
- **Tests:**
  - new `tests/database/test_conditions_campaign_isolation.py`;
  - `tests/factories.make_campaign_character_condition(connection, campaign_id, character_id, condition_id, *, source_description=None, last_event_id=None)`, deriving `timeline_id` from the campaign. The legacy factory stays, for tests that prove legacy rows are inert;
  - the condition cases in `test_api_character_state.py` and `test_api_characters.py` switched to the campaign factory where they test current behavior, each listed.
- **Acceptance:**
  - **K1. Same-timeline isolation (T22, G2 part).** Campaigns A and B share timeline T and character K. A applies `poisoned`. A's view lists it, and B's view lists none. B's removal of `poisoned` is `changed: false`, and A's row is byte-identical. B applies `stunned`; A's set is unchanged. *(Added in §10.1: B also applies, then removes, the very condition A holds, with A's row byte-identical. The plan's steps alone use different conditions, so probe 4 could not fail K1.)* A removes `poisoned` and B's set is unchanged. Both campaigns' events are attributed to their own campaign.
  - **K2. Legacy rows are inert.** A legacy condition row for K on T, inserted by the test, is never read. A's and B's views ignore it. A's apply of the same condition is a real change (event, row). A's remove of a condition present only in the legacy table is a no-op. The legacy row is byte-identical after every K1–K5 write.
  - **K3. Branch.** Campaign C on a branch of T lists no conditions although A has some. C applies independently.
  - **K4. Ruleset boundary (C14 two-version fixture).** A, pinned to version 1, applying a version-2 condition the world allows is 400 `condition_ruleset_mismatch`, and nothing is written (no event, effect, attribution, audit or idempotency completion, no row). B, pinned to version 2, applies it. A nonexistent condition ID is still 400 `validation_failed`. *(Implementation note, §10.1: the campaign table's V1 trigger runs before the foreign key and would make this a 500, so the apply command checks the id first and raises the same 400 body. K4 asserts the exact response and the absence of durable effects.)*
  - **K5. Non-disclosure and authorization.** A caller without `canon.edit`, another campaign's member, a Foundry device without `character_state_sync`, and a device paired to B get today's 403 or 404 on apply and remove. B's answers are identical whether or not A holds the condition.
  - **K6. Atomicity, replay and concurrency.**
    - An apply forced to fail after its insert (a missing attribution, rejected by A5 at commit) leaves no row, event or effect.
    - A keyed replay returns the original receipt and writes nothing.
    - Concurrent applies of one condition in A and B both succeed without either waiting on the other.
    - Concurrent duplicate applies in A: the second is observed waiting on the first's uncommitted key. After the first commits, the second is 409 and writes nothing (IF-C18-7; observed wait, no sleep).
  - **K7. Corrections are unchanged.** For A's `condition_applied` event, the preview reason is ~~`unsupported`~~ `unsupported_effect` *(the code's existing value, §10.1)*. Void refuses and writes nothing, and both condition tables are byte-identical. B's preview of A's event is C16's 404.
  - **K8. Inventories.** The staging and legacy-unused guards pass; the R01 manifest differs only by the table name; the audit log names `campaign_character_conditions`; the development-data script's tests pass with the condition in its campaign.
- **Probes:**
  1. the view reads the legacy table → K1 and K2 fail, and the guard fails;
  2. the view filters by `timeline_id` instead of `campaign_id` → K1's B case fails;
  3. remove the version check → K4 fails on the error code (V1's 500 alone must not satisfy it);
  4. the apply's `FOR UPDATE` probe keyed by timeline → K1 fails (B's apply becomes a no-op).
- **Permitted adaptations:**
  - factory switches in existing tests, each listed;
  - the R01 manifest table name;
  - the audit table name in assertions;
  - the staging guard's G2 entry.

  No other assertion is weakened or removed.

### 6.2 <a id="c18-s01-t02"></a>S01-T02: switch resources to the route campaign's rows

- **Baseline:** the commit recording Luna's S01-T01 review, with OD-C18-1 recorded in §4.2.
- **Production changes:**
  - `_adjust_character_resource_impl` and its wrapper: campaign keying, `campaign_id` required, and docstrings.
  - `CharacterResourceNotTrackedError`'s docstring.
  - `get_character_view`'s resource query.
  - The audit `table_name`.
  - The OD-C18-1 path, as recorded (§3.5 for option (a)).
  - The development-data script's resource through that path (R7).
- **Inventories:** the staging guard drops `campaign_character_resources` (G2 empty); the legacy-unused guard adds `campaign.character_resources`; the R01 manifest; the documentation in §3.10.
- **Tests:**
  - new `tests/database/test_resources_campaign_isolation.py`;
  - `make_campaign_character_resource(connection, campaign_id, character_id, resource_definition_id, *, current_amount=1, maximum_amount=1)`;
  - the resource cases in the two API files switched, each listed.
- **Acceptance:**
  - **R1. Same-timeline isolation.** A tracks `ki_points` 3/3, and B does not. A spends 1 (2/3). B's adjust is 404 `not_found`, identical to an unknown resource, and A's row is byte-identical. B tracks it at 5/5 and spends 2. A is unchanged. Each view shows its own amounts.
  - **R2. Legacy rows are inert.** A legacy resource row for K on T (amounts 1/4) is never read. A's adjust of that resource with no campaign row is 404. After A tracks it, amounts come only from A's row. The legacy row is byte-identical after every write.
  - **R3. Branch.** C on a branch of T has no tracked resources and gets the 404.
  - **R4. Bounds.** Spending past zero, or restoring past the maximum, is 400 and writes nothing. Net zero is a no-op.
  - **R5. Tracking** (option (a); adjusted to the recorded option):
    - the internal command creates A's row administratively (no event, `last_event_id` NULL), defaulting `current_amount` to the maximum;
    - a duplicate is `CharacterResourceAlreadyTrackedError` with nothing written;
    - a definition of another version than the pin is `resource_ruleset_mismatch` with nothing written;
    - no route exists for it (the R01 manifest has no new entry).
  - **R6. Non-disclosure, atomicity, replay, concurrency.** As K5–K6, for adjust:
    - forced failure leaves nothing;
    - keyed replay writes nothing;
    - concurrent adjusts in A and B do not wait on each other;
    - concurrent adjusts in A serialize, the final amount reflects both, and each has its own event.
  - **R7. Corrections unchanged.** As K7, for a `resource_adjusted` event.
  - **R8. Inventories.** As K8. The staging guard's G2 entry is empty, and the development-data tests pass with the resource tracked in its campaign.
- **Probes:**
  1. the adjust reads the legacy row → R1 and R2 fail;
  2. the view's resource query keyed by timeline → R1 fails;
  3. tracking writes `last_event_id` from a fabricated event, or omits the version check → R5 fails.
- **Permitted adaptations:** as S01-T01, for resources.

### 6.3 <a id="c18-s02-t01"></a>S02-T01: write-block the legacy condition and resource tables

- **Baseline:** the commit recording Luna's S01-T02 review (which completes S01's review).
- **First step, the spike (record it before writing revision 162).** On a throwaway database at the baseline head, a scratch trigger implementing §5's rule on both tables must show:
  - **E0.** From `pg_constraint`: on each legacy table, `last_event_id`'s foreign key is `confdeltype = 'n'`, not deferrable and validated, and **no other** foreign key is `SET NULL` or `SET DEFAULT`. If another one exists, stop: the rule needs a plan change.
  - **E1.** Deleting an event cited by rows of both tables (several rows, and one statement deleting several events) fires the trigger, and the trigger's `NOT EXISTS` sees the event as gone.
  - **E2.** Deleting a timeline or character whose legacy rows cascade away succeeds.
  - **E3.** A direct `SET last_event_id = NULL`, as `app_read_write` and as `migration_owner`, is refused while the event exists.
  - **E4.** Under `READ COMMITTED`, a direct NULL update racing an uncommitted event deletion is observed waiting, then refused. Under `REPEATABLE READ` it is a serialization failure. No sleep.

  If E0, E1 or E2 fails, stop and report.
- **Files:**
  - `database/migrations/versions/162_conditions_resources_cutover.py`;
  - `tests/factories.legacy_condition_resource_fixture_write(connection)`: the C17 helper pattern, disabling only the two G2 block triggers inside a savepoint and re-enabling them on exit. The legacy factories use it;
  - new `tests/database/test_conditions_resources_cutover_migration.py`;
  - the existing tests that insert legacy G2 rows (§2.8), adapted to the helper and listed;
  - the documentation in §3.10.
- **The test-selection rule** (C17 §10.15 lesson). Before committing, search `tests/` for every file that names either legacy table or a legacy G2 factory, and run every one of them, listing each in the record. A file left out of the run must be named with the reason.
- **Acceptance.** Each case runs as `app_read_write` and as `migration_owner`, on both tables unless stated.
  - **W1a. Inserts** are refused with the named error.
  - **W1b. Direct NULL or re-point.** With row R citing an existing event E, `SET last_event_id = NULL` is refused and R is byte-identical. So is pointing it at another existing event.
  - **W1c. Other columns.** Updates of `current_amount`, `maximum_amount`, `source_description` or `applied_at` are refused, alone or together with `last_event_id = NULL`. So is a no-op update.
  - **W1d. Event deletion succeeds.** Deleting E nulls `last_event_id` on every citing row of both tables. Every other column (except `updated_at`) is byte-identical, and a row citing another event is untouched.
  - **W1e. Cascades and deletes.** Deleting a timeline or character with legacy rows succeeds. A direct `DELETE` of a legacy row is not refused (R8).
  - **W1f. After a deletion.** On a row whose reference is already NULL, a direct `SET last_event_id = NULL`, or any other change, is refused.
  - **W1g. Pre-cleanup trigger** (C17's W1h, from the start). A test-only `AFTER DELETE` trigger on `narrative.events`, named to sort before every `RI_ConstraintTrigger_a_…`:
    - the catalog check proves that order;
    - the control: the trigger nulling only `last_event_id` is permitted, and the delete succeeds;
    - the regression: the trigger nulling the reference **and** changing `current_amount` (or `source_description`) is refused with 55000 from the guard inside the trigger's own `UPDATE`. The event survives and every legacy row is byte-identical.
  - **W1h. The fixture helper.** Inside the helper a legacy insert succeeds, and a duplicate still fails on the legacy primary key. After it exits, an ordinary insert is refused again.
  - **W2. Migration.** Upgrade, downgrade to 161, upgrade. The downgrade restores every comment exactly. `alembic check` is clean. The G2 comments no longer say "staged". Revision 161's trigger is untouched.
  - **W3. Switched paths still work.** After revision 162, the S01 acceptance files pass unchanged, so no switched path writes a legacy row.
- **Probes:**
  1. remove the referential allowance (refuse every `UPDATE`) → W1d fails;
  2. drop condition 4 → W1b fails;
  3. drop condition 1 (`IF false AND …`) → **W1g's regression fails**, and W1c alone is not counted as evidence for it (C17 §10.9 probe 5 lesson);
  4. make the helper not re-enable the trigger → W1h fails.
- **Permitted adaptations:** wrapping existing legacy G2 inserts in the helper, each listed with a test-grading line. Every assertion they make is kept.

### 6.4 <a id="c18-s02-t02"></a>S02-T02: cross-surface isolation acceptance

- **Baseline:** the commit recording Luna's S02-T01 review.
- **Files:** new `tests/scenario/test_conditions_resources_campaign_isolation_flow.py`. Test-only; a production change here is a stop condition.
- **Acceptance (through the API):**
  - **A1. The T22 journey, G2 part.** Campaigns A and B share timeline T and character K (a published NPC), each with its own GM and player, and a legacy condition and resource row sits on T throughout.
    - A applies and removes conditions and spends a tracked resource. B applies its own condition. A's GM attempts to void one of A's G2 events and gets the `unsupported` refusal, with nothing written (G2 is not reversible).
    - After every step, B's view (GM and player), the `npc-runtime-options` list, B's rows and the legacy rows are unchanged, compared whole.
    - B's GM gets 404 for each of A's G2 events, and none is in B's event search (C16).
  - **A2. Foundry.** On the committed integration fixture with a second campaign on the timeline, the scoped Foundry calls `applyCondition`, `removeCondition` and `adjustResource` through the real routes write A's rows only. Their replays write nothing. B's rows and views are identical after each.
  - **A3. T54, G2 part.** For B's GM, player and controller, K reads no conditions and no tracked resources, and no answer includes A's or a legacy value. B's adjust is the 404.
- **Also run once, unchanged:** the affected portal tests (`NpcRuntimePanel`, `CharacterDetailPage`, `CharacterSheetPage`, `CharacterContextDetails` and `api/character`), from a PowerShell `C:\` working directory, and the Foundry `node --test` suite (`api-client`, `sync-engine`). This is the client-compatibility evidence.
- **Probe:** make the view read the timeline's other campaign's condition rows → A1 and A3 fail.
- **Known limit carried from C17 §10.13:** the Foundry route cannot run on the authoring harness's single rolled-back transaction, so A2 uses the committed fixture. Record which surfaces A2 compares; do not claim more.

## 7. Testing policy (DEVELOPMENT §11.3)

- **Per task:**
  - the task's new files, the existing files it adapts or names, and the guards and inventories in §2.8 it touches;
  - `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`;
  - `alembic check` on a throwaway database for S02-T01;
  - the documentation checker and `git diff --check`;
  - the listed probes, each restored byte-identically, with its hash recorded.
- **Not in a task:** no local full suite, broad duplicate runs, harness or timing work, or retained-data proof. Record any failure and its single permitted rerun separately.
- **Checkpoint:**
  - one C18 PR after S02-T02's review;
  - complete passing CI on the exact final head, plus the checks CI omits (the documentation checker, the PR-range `git diff --check`, `uv lock --check`), recorded;
  - changed-module coverage recorded for the owner, with its revision, scope and any failed run kept as such. No threshold binds.
- **Separate events, not PR gates:** g2-live (§8.4), activation (§8.5), actor-s and deployment.

## 8. Register, recovery, activation, lessons and stop conditions

### 8.1 Reconciliation in this planning commit

- **Register:**
  - C18: Planned; the "?" separator corrected to "·".
  - S01 retitled "Switch condition and resource readers and writers to campaign state" (was ~~"Read conditions and resources in compatibility mode"~~, IF-C18-9) and decomposed into T01–T02.
  - S02 retitled "Write-block the legacy tables and prove isolation" (was ~~"Switch conditions and resources writers"~~) and decomposed into T01–T02.
  - Criteria rows keep their struck history.
  - g2-live: next action pointed to §8.4 and §8.5.
- **Rules foundations:** §5.1 (a+C) gains a dated C18 pointer; the original text stays.
- **C17 plan:** its §8.6 G2 row gains a dated pointer to this plan. Its records are untouched.
- **Not changed here:** the topic documents (§3.10), which change only with the code.

### 8.2 Upstream evidence relied on, with limits

- **g4-live:** PASS (C16 §10.23), with the limits recorded in C17 §8.2, carried unchanged.
- **g1-live:** combined PASS with verification limits (C17 §10.18 INCOMPLETE, preserved; §10.19 supplemental PASS). C18 needs it for nothing except the G1 half of a combined activation (§8.5). Its limits are carried unchanged:
  - the direct Foundry-event correction was not exercised;
  - several setup and client errors are recorded there;
  - no served-SHA endpoint exists.

### 8.3 Fresh install and reset

- Fresh install, downgrade and reinstall of revision 162 are tested in S02-T01 on throwaway databases, and CI's migration job repeats them.
- **No C18 reset prerequisite.** Revision 162 changes no data, and legacy G2 rows become inert under A-1. The development database's disposition remains OD-C17-2's.

### 8.4 <a id="c18-g2-live"></a>g2-live: post-merge recovery verification

*(Withdrawn as a pre-release development prerequisite by ADR 0021 A-2, 2026-12-08; not run and not passed. Backup and restore is verified once at Phase 17. Kept as history.)*

- **When:** after the C18 PR merges and main push CI passes; before G2 activation. Recorded as a dated §10 subsection and on the g2-live row. Not a PR gate.
- **Isolation:** a disposable Compose project with its own name, loopback ports and volumes, following [DATABASE_RECOVERY](../operations/DATABASE_RECOVERY.md#isolated-restore-drill). Never the owner's stack, ports 8000 and 5173, port 5433's project or the development database.
- **Steps.** The full matrix is planned up front; C17's first drill missed three cases (C17 §10.18).
  1. Install fresh at the merged head. Record the image source checkout.
  2. Create synthetic data through the API:
     - campaigns A and B on timeline T, with a calendar and clocks set; campaign C on a branch of T; shared character K, a published NPC with a linked player in A;
     - in A: apply two conditions, remove one, track a resource through the recorded OD-C18-1 path (option (a): the internal command, run as an administrative step through the supported script, and recorded as such), and spend it;
     - in B: apply a different condition. In C: nothing;
     - then one legacy condition row and one legacy resource row for K on T, inserted as the migration owner with only the G2 block triggers disabled for that statement.
  3. Record the matrix:
     - the character view's conditions and resources for A's GM, A's player, B's GM and C's GM;
     - `npc-runtime-options` for A and B;
     - A's player's refusal on the three write routes;
     - B's adjust of A's resource (404);
     - B's preview of A's G2 event (404).
  4. Back up with `database_recovery.py backup` and record the dump's SHA-256. Run `restore --mode fresh` into a second project, then `verify` with `--check` queries:
     - revision 162;
     - both G2 block triggers present and enabled, and revision 161's still enabled;
     - the expected campaign G2 row counts;
     - the two legacy rows unchanged.
  5. Repeat step 3 on the restored stack; the results must be identical. Then:
     - a new apply, remove and spend in A, each attributed to A, with each row's token equal to its event;
     - keyed replay of one of them;
     - C applies a condition independently;
     - as `app_read_write`, an `INSERT` into each legacy table, and a direct `UPDATE … SET last_event_id = NULL`, are refused.
  6. Tear both projects down with the supported tool, after committing the sanitized evidence.
- **Acceptance:** every comparison identical and every check true. A difference fails g2-live and is recorded as a failure. A later pass is recorded separately and never replaces it. Setup and client errors are recorded as such.

### 8.5 <a id="c18-activation"></a>Activation criteria

*(Withdrawn as a pre-release development prerequisite by ADR 0021 A-2, 2026-12-08; not passed. Kept as history.)*

G2 is **activated** when the owner's environment runs the merged C18 code with revision 162 applied. Activation requires all of:
1. C18 merged to `main`, with exact-head PR CI and main push CI recorded;
2. g4-live satisfied (met), and g2-live PASS recorded (§8.4);
3. **G1 activated already, or activated in the same event,** meeting every C17 §8.5 criterion: g1-live (met with limits), and the owner's approval naming OD-C17-2's disposition and revision 155's prerequisite;
4. an explicit owner approval naming the environment and the commit;
5. an activation record: the commit, the revisions, the time, and a smoke check (apply a condition and spend a tracked resource in one campaign; another campaign on the timeline still reads none).

Activation is not acceptance. G2 activation unblocks the C20-S02 controller resource and condition intents (with g2-live), not their merge.

### 8.6 Cross-family dependencies and handoffs

| Family or record | Dependency | Handling |
|---|---|---|
| G1 (C17, merged) | The view combines G1 campaign fields with G2 (IF-C18-8). `exhaustion_level` is G1. | C18 never touches G1 code, revision 161 or `campaign_character_state`. |
| G3 (C19) | None. The sheet's inventory and attunement stay legacy until C19. | C19 reuses §5's pattern with its own reference set and spike. |
| C20 | OD-3 resource and self-manageable condition intents; the OD-10 designation; the anchor lock (R1) | C20 builds on campaign G2 rows. Controllers never create resources or change maxima (ADR §2.5a). |
| C16 | Attribution and disclosure of `condition_id` and `current_amount` effects | Unchanged and still required |
| Rules engine (Phase 19) | Build-derived resources, condition durations, automatic `resulting_condition_id` | Out of scope (IF-C18-4, IF-C18-5). Any such writer uses campaign rows. |
| transfer (OD-21) | Seeding conditions and resources | Disabled |

### 8.7 C17 lessons applied

| C17 record | Lesson | Where C18 applies it |
|---|---|---|
| §10.1 finding 1, §10.3 | A family's corrections must switch with its rows | G2 has no reversible component. K7 and R7 prove corrections touch neither table (§3.6). |
| §10.1 finding 2, §10.3, §10.9 | A value-only write-block exception is forgeable. Authorize only the referential transition, after a spike | §5 and spike E0–E4, including the catalog check of the reference set |
| §10.9, §10.10 (S02-T01-F1), §10.13–§10.14 | Probe 5 did not discriminate condition 1. A pre-cleanup `AFTER DELETE` trigger is the only route to it | W1g from the start. Probe 3 must fail W1g, not W1c |
| §10.15–§10.16 | A missed test selection let a deterministic failure reach checkpoint preparation | S02-T01's test-selection rule |
| §10.13 | The Foundry route cannot run on the rolled-back harness | A2 uses the committed fixture, with its limits stated |
| §10.18–§10.19 | The first recovery drill omitted planned cases | The full g2-live matrix is fixed in §8.4, including player reads and runtime options |

### 8.8 Stop conditions (every task)

Stop and report, changing nothing further, if:
- **State:**
  - HEAD is not the task baseline, or differs from `origin/phase15/completion`, or another writer is active;
  - S01-T02 would start without OD-C18-1 recorded.
- **Data:** the work would read or write a legacy G2 row from a switched path, or add a fallback, dual-read, inference, conversion, backfill, copy, marker or manifest, or create G2 state implicitly.
- **Scope:**
  - the work would touch G1 code or revision 161, G3, controller intents, lineage or copy;
  - it would add correction reversibility for G2, automatic condition application or expiry;
  - a route, method, field, status code, error code or Foundry contract would change beyond §3.8; the R01 manifest would change beyond the table names; a route or capability would appear (except under OD-C18-1 option (b));
  - a lock order would change beyond R1.
- **Migrations:** a merged migration would change, or another revision 162 appears.
- **C16:** a disclosure, attribution or correction-gate rule would change.
- **Write block:** it would rely on actor identity, a GUC, `pg_trigger_depth()` or a NULL value alone, or spike E0–E2 fails.
- **The development-data script** would need a world time or campaign it does not have (R7, as clarified: after the clock-creating section, at the clock's time; refuse if still missing). S01-T01 stopped here once, §10.1.
- **Environment:** harness work, a local full suite, or any non-test database, the owner's servers or the development database would be needed.

## 9. Prompts

### 9.1 Sonnet implementation prompt (run once per task)

> You are implementing **P15-C18-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md` and `docs/delivery/p15-c18-conditions-resources-cutover-plan.md` (§1–§5, your §6 subsection, §7, §8 and every §10 record so far). Also read ADR 0021 §3.2–§3.5 and §4.9 (A-1), the C15 plan §3.2–§3.3, the C16 plan §3.3–§3.6, and the C17 plan §5 with its records §10.9, §10.10, §10.13–§10.16.
>
> **Gate.**
> - **Baseline:** the commit named in your §6 subsection (for S01-T01, the C18 planning commit). HEAD must equal it and `origin/phase15/completion`, and the worktree must be clean apart from preserved untracked files such as `.g4-live-ids.json`. Otherwise stop.
> - **S01-T02:** OD-C18-1 must be recorded in plan §4.2. Implement the recorded option.
> - **S02-T01:** run and record spike E0–E4 on a throwaway database before writing revision 162, and stop if E0, E1 or E2 fails.
> - Check `git log` and running processes for another active writer before starting and before each commit. Never run `uv run --python X` in the main checkout.
>
> **Implement your §6 task exactly as planned.**
> - **Scope:** only the files and behavior your subsection names. No G1, G3, controller, lineage, copy, reversibility or expiry work. No route, payload or capability change beyond §3.8. Keep each command's lock order (R1).
> - **Data:** A-1. No legacy-row read, fallback, conversion, backfill, inference or implicit creation. Do not modify merged migrations. Tests run only on per-session or throwaway databases. Never touch the development database, the owner's servers (8000/5173), port 5433's project or any other database.
> - **Tests:** implement the acceptance cases and probes. Restore each probed file byte-identically and record its hash. Make only the permitted adaptations, each listed with a test-grading line. Run §7's checks, and in S02-T01 apply the test-selection rule. Observe waits in race tests; never sleep. No local full suite, broad reruns or harness work.
> - **Commits:** an implementation commit and a records commit, each pushed to `origin/phase15/completion`, ending with the co-author line. Never open a PR or merge. In the records commit, add a dated §10 subsection: baseline and implementation SHAs; every command with pass and fail counts; probes and hashes; failures and reruns kept separate; adaptations; deviations; open items. Set the register row to "⟨task⟩ ready for Luna".
>
> Stop on any §8.8 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items.

### 9.2 Luna review prompt (run once per task; S01-T02's review also covers S01 combined, and S02-T02's covers S02 and the checkpoint scope)

> Review **P15-C18-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the records HEAD Sonnet reported. Read `docs/delivery/p15-c18-conditions-resources-cutover-plan.md` (§1–§8 and the §10 records), ADR 0021 §3.2–§3.5 and §4.9, the C17 plan §5 and §10.9–§10.16, and DEVELOPMENT §11.3.
>
> 1. **Ancestry.** Baseline → implementation → records; clean worktree apart from preserved untracked files; HEAD equals origin; no concurrent writer.
> 2. **Scope.** Only the planned files changed. No G1, G3, controller, lineage, copy or reversibility change. Routes, payloads and the R01 manifest change only as §3.8 and §3.9 allow. Lock order as R1.
> 3. **Contract.**
>    - Campaign keying everywhere the task touches; no legacy or other-campaign read; missing-state and non-disclosure per §3.2; the version check (R3); attribution to the route campaign.
>    - S01-T02: confirm the recorded OD-C18-1 option is implemented as recorded.
>    - S02-T01: confirm the spike record E0–E4; rerun W1b, W1d and W1g yourself; rerun probe 3 and confirm it fails W1g (not only W1c); check that the trigger uses no actor, GUC, trigger-depth or NULL-only test; confirm the test-selection rule was applied.
> 4. **A-1.** No conversion, fallback, marker, inference or implicit creation.
> 5. **Tests.** Run the task's acceptance files and the existing files it names. Judge each adaptation against the test-grading rubric. Rerun at least one probe yourself.
> 6. **Policy.** DEVELOPMENT §11.3 fit; broaden runs only for a named concern.
>
> Record a verdict (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED, with scored findings) as a dated §10 subsection, update the register row, and commit and push the record. Do not fix code, open a PR, merge, reset or touch any non-test database.

## 10. Records

### 10.1 S01-T01 implementation: switch conditions to the route campaign's rows (Sonnet, 2026-12-07): ready for Luna's review

**Ancestry.**
- **Baseline:** `61f44ea8f4fcf6894a7cf9418e94a1d639577f09` (the C18 planning commit), equal to `origin/phase15/completion`. Tracked files were clean; untracked `.g4-live-ids.json` is preserved and was never staged. No other writer: before starting and before the commit, `origin` matched, there was no Git lock, and no other Git or Python process was running.
- **Implementation:** `13903be3cc81f6be5449d9bd0b3c24f63f871f38`, pushed.
- **Stop and resume.** The task first stopped on a §8.8 condition (below), with the implementation uncommitted. The planner authorized an R7 clarification, and the same worktree edits were resumed, not recreated. The stop is recorded here, not rewritten.

**The R7 stop and its clarification.**
- **The stop.** R7 says the script applies its condition "at the campaign's current world time" and, if there is no usable world time, to stop and report. In the first implementation the condition was applied beside the character state, before `_ensure_world_and_knowledge_fixtures`. That section is the one that gives the fixture timeline its clock, and only when none exists. On a fresh run the campaign had no clock: `_ensure_character_condition` refused with "has no campaign clock", and about 40 dev-data tests failed for that one reason. The §8.8 condition ("the script would need a world time or campaign it does not have") applied and work stopped.
- **The clarification (authorized 2026-12-07; R7 amended in the plan).** The condition is applied **after** `_ensure_world_and_knowledge_fixtures`, once the script's own campaign clock exists. The step reads the campaign's current world time then. If it is still missing, it refuses explicitly. It never creates a world time or moves the clock.
- **What the reorder preserved.**
  - **Dependencies:** nothing between the old and new position reads conditions. The only moved call is `_ensure_character_condition` with its `_resolve_condition_id`; every other call and its order are unchanged. The clock is still inserted only "ON CONFLICT DO NOTHING", so an existing clock is never moved.
  - **Repeat-run idempotency:** a second `_run` finds the campaign row and reports it reused; `test_run_is_idempotent_and_bootstrap_recognizes_the_result` and the other idempotency tests pass.
  - **Partial failure:** the script runs in one transaction, so a refusal at the condition step aborts the whole run. New test `test_the_fixture_condition_is_refused_explicitly_when_the_campaign_has_no_clock` deletes the clock and the condition row after a run, calls the step, and asserts a `SystemExit` naming the missing clock, with the counts of world times, events, clocks and condition rows unchanged.

**What changed (plan §6.1).**
- **`commands/character_state.py`:**
  - Apply and remove, and their wrappers, take a required `campaign_id` and use `campaign.campaign_character_conditions` keyed `(campaign_id, character_id, condition_id)`.
  - The insert writes `campaign_id` and `timeline_id` (K1).
  - The lock order is unchanged: authorization, session-campaign check, world check, **version check (R3)**, then the row `FOR UPDATE`.
  - New `ConditionRulesetMismatchError`: 400 `condition_ruleset_mismatch`, raised when the definition's ruleset version differs from the campaign's pin.
  - Docstrings no longer name the legacy table.
- **Unknown condition id.** The plan said it "keeps today's 400 from the foreign key". On the campaign table it did not: V1's trigger runs before that foreign key, finds no definition, and raises SQLSTATE `23000`, which surfaced as a 500. The apply command now checks existence first and raises a plain `SafeMessageError`: 400 `validation_failed` with the message "The request could not be processed.", the same body the foreign key's refusal maps to. K4 asserts that exact body and that nothing durable changed.
- **`queries/character.py`:** the conditions query is `WHERE cc.campaign_id = :campaign AND cc.character_id = :character`.
- **`api/character_state.py`:** both condition routes log `table_name="campaign_character_conditions"`; docstrings updated. The file's CRLF line endings are preserved.
- **`scripts/setup_phase13c_dev_data.py`:** the condition goes through `_apply_character_condition_impl` at the clock's time; an existing row is reused when its note matches and otherwise left as is and reported (changing a note would need a remove and a re-apply, two events).
- **Inventories:** the staging guard's G2 entry is now `("campaign_character_resources",)`; new `tests/unit/test_conditions_resources_legacy_unused.py` guards `campaign.character_conditions` (and the SQLAlchemy table's columns), with the metadata, `data_classification` and `entity_lifecycle` allowances; the R01 manifest changed in two `command_writes` entries by table name only (apply and remove).
- **Factory:** `make_campaign_character_condition(connection, campaign_id, character_id, condition_id, *, source_description=None, last_event_id=None)`, deriving `timeline_id` from the campaign. The legacy factory stays.
- **Documentation (§3.10):** play and integrations, DATABASE_MODEL §17, DATABASE_CONVENTIONS §13.6, CHARACTER_SHEET and ACCESS_CONTROL §3ac.

**Plan wording reconciled (inaccurate as written).**
- **K7:** the plan names the reason `unsupported`; the code's value is `unsupported_effect`. K7 asserts the existing value.
- **K4, unknown id:** as above.
- **K1 and probe 4:** with the plan's K1 steps, A applies `poisoned` and B applies `stunned`, so a timeline-keyed lock probe never collides and probe 4 did not fail K1 (it failed K6 only). K1 now also has B apply the same condition A holds (a real change of B's own, attributed to B), then remove it, with A's row byte-identical. This strengthens K1; no assertion was weakened.

**Acceptance** (`tests/database/test_conditions_campaign_isolation.py`, 9 tests).

| Case | What it shows |
|---|---|
| K1, K2 | On a shared timeline with legacy `poisoned` and `prone` rows for K: both campaigns list none. A's apply of `poisoned` is a real change attributed to A. B's removal is `changed: false`, A's row byte-identical. B's `stunned` leaves A's set unchanged; B applies and removes `poisoned` itself with A's row byte-identical; A's removal of legacy-only `prone` is a no-op; A's removal of `poisoned` leaves B's set unchanged. The legacy rows are byte-identical throughout. |
| K3 | A campaign on a branch lists none (although A holds one), removes `poisoned` as a no-op, and applies independently. |
| K4 | On the C14 two-version fixture, A (version 1) applying a version-2 condition is 400 `condition_ruleset_mismatch`, with identical counts of condition rows, events, effects, attributions, audit rows and idempotency rows; B (version 2) applies it. An unknown id is 400 `validation_failed` with the exact message and no durable effect. |
| K5 | A player, another world's GM, a Foundry device without `character_state_sync`, and a device paired to B each get 403 or 404 on apply and remove, and every answer, B's view and rows, and B's removal result are identical before and after A holds the condition. |
| K6 | A keyed replay returns the receipt and writes nothing. An apply whose attribution is skipped is refused at COMMIT by A5 and leaves no row, effect or event. Applies in A and B for the same character, with A's uncommitted, both succeed under `lock_timeout = 2s`. A duplicate apply in A is **observed** blocked by the holder's session (`observed_race`, `pg_blocking_pids`; no sleep) and, after the holder commits, fails with SQLSTATE `23505` (the API maps it to 409) and writes nothing. |
| K7 | For A's `condition_applied` event the preview says `unsupported_effect` and cannot correct; void and correct are 409 `correction_not_reversible` with the campaign, legacy rows and every write count unchanged; B's preview is C16's 404. |
| K8 | The audit rows of both routes name `campaign_character_conditions`. The guards and the manifest are the unit-level evidence. |

**Probes.** Each mutated one file, ran K1–K8 plus the legacy-unused guard (12 tests), and restored the file byte-identically (SHA-256 compared).

| # | Mutation | Result | Restored file, SHA-256 |
|---|---|---|---|
| 1 | The view reads the legacy table | **4 failed:** K1/K2, K3, K5 and the guard | `src/dnd_ai/queries/character.py` `ed0b4337adf275b8b8d25d3714961052db11afa891c2ee60632104f2e523afb8` |
| 2 | The view filters by `timeline_id` instead of `campaign_id` | **2 failed:** K1's B case and K5 | Same file and hash |
| 3 | The version check removed | **1 failed:** K4, on the error code (V1's 500 alone does not satisfy it) | `src/dnd_ai/commands/character_state.py` `43b494fdd6d1e3e82dbc9e997e1cf6a820b43c11dbe5dd707d83fdc1ad4ba02b` |
| 4 | The apply's `FOR UPDATE` probe keyed by timeline | First run (before K1 was extended): **1 failed, K6 only**. After the K1 extension: **2 failed, K1 and K6**. | Same file and hash (both runs) |

Probes 1 to 3 ran before the K1 extension; K1 was only strengthened afterwards, so their results stand.

**Runs** (per-session test databases only). The first run below is kept as a failed run, not rewritten by the later passes.

| Run | Scope | Result |
|---|---|---|
| First affected-set run, after the switch and before adaptation | 22 files: the existing G2, API, dev-data, schema, migration, guard and manifest files | **315 passed, 51 failed.** The failures: 3 apply/remove cases in `test_api_character_state.py` and 3 view cases in `test_api_characters.py` (fixtures built on the legacy table and an auto-pinned campaign); 1 staged-scan test; and about 40 dev-data tests that failed for the single R7 cause above. |
| K1–K8, first run | the new file | 7 passed, 2 failed (the unknown-id 500 and the K7 reason value), both reconciled above |
| Dev-data file after the reorder | `test_setup_phase13c_dev_data.py` | 48 passed, 1 failed (the reconcile test, now adapted), then 49 passed |
| The refusal test and the idempotency test | `-k "refused_explicitly or idempotent"` | 3 passed |
| API state, API characters and staged guard, after the fixture adaptations | 3 files | 56 passed |
| **Targeted set, after all adaptations** | the 29 files: K1–K8, both API files, the dev-data file, the legacy and migration schema files, G1 isolation (S1–S9), revision 161's W1/W2, the sheet API, the concurrency purge file, and the unit guards (staging, both legacy-unused guards, scripts, Foundry scope, tables package, R01 manifest, S4b shape, attribution producers, pending call sites, authorization structure) | **454 passed, none failed** (4 min 50 s) |
| Static | `ruff format --check .`, `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --check` | Clean. `alembic check` is not needed: no migration. |

**Adaptations, each with its test-grading line.**
- **Factory switches to the campaign row (permitted).** `test_api_character_state.py` (3 factory and read sites; fixture) and `test_api_characters.py` (the fixture's condition). Both fixtures now create the campaign pinned to the ruleset version of their conditions, because conditions are campaign state of the campaign's pinned version (R3, V1); before, the campaign was created first and auto-pinned. Behavior under test (apply, no-op, remove, the view lists the condition) is unchanged; exposure is low and the assertions are kept.
- **Staging guard (permitted).** The G2 entry drops conditions. Its scan test `test_the_scan_sees_the_staged_tables_where_they_are_allowed` required both allowed files to name a staged table; `data_classification.py` only classified the (now live) conditions table. It now requires the entity-lifecycle map to name staged tables and that every reference is in an allowed place. The "not vacuous" intent is kept; the one `data_classification` requirement lapses with the switch.
- **Dev-data tests.** `test_rerun_reconciles_condition_and_resource_and_leaves_drifted_character_core_as_is` is replaced by `test_rerun_reconciles_the_resource_and_leaves_drifted_condition_and_character_core_as_is` (R7: the condition is applied only through the command, so a drifted note is left as is and kept; the resource is still reconciled). The new refusal test is added.
- **R01 manifest and audit table name** (permitted), and `make_campaign_character_condition`.
- **Test cleanup.** The committed-fixture purges in `test_authoring_concurrency.py` (`_purge_user_worlds`), `test_api_characters.py` and `test_api_character_state.py` also delete `campaign_character_conditions` rows; their cleanups run with triggers off and would otherwise leave campaign condition rows behind.

**Deviations and limits.**
- The R7 stop and clarification, and the unknown-id check, K7 reason and K1 extension above, are deviations from the plan's wording.
- K6's concurrent-duplicate case is observed at the command level (`23505`); the 409 mapping is the generic handler's, not re-asserted here.
- The two version-2 conditions in K4 come from `make_condition` and the two-version fixture, not from the seed.
- Portal and Foundry client tests were not run: no client file changed and §6.1 does not name them (S02-T02 runs them).
- Two edited files keep a CRLF working-tree ending as before (`queries/character.py`, `tests/database/test_api_characters.py`), and `api/character_state.py` is CRLF in the index; I restored its CRLF after an editing step converted it, and the diff shows only real changes.

**Not done:** resources (S01-T02, which waits for OD-C18-1), revision 162, G1, G3, controller, lineage, copy, reversibility or expiry work; no PR, non-test database, reset, deployment or activation.

**Open items.** Luna's review of S01-T01. S01-T02 needs that review and OD-C18-1 recorded. OD-C17-2, g2-live, activation and actor-s remain pending.

### 10.2 S01-T01 independent review (Codex, 2026-12-07): PASS WITH VERIFICATION LIMITS

**Ancestry and checkout.** Baseline `61f44ea8f4fcf6894a7cf9418e94a1d639577f09` is an ancestor of implementation `13903be3cc81f6be5449d9bd0b3c24f63f871f38`, which is an ancestor of records head `9415123b41504de86a14149c6ddf126c2f67b53e`. The starting HEAD and `origin/phase15/completion` both equal the expected records head. The tracked worktree was clean; untracked `.g4-live-ids.json` was preserved. Process inspection found no active Python, pytest, Node or uv writer. No implementation file was changed in this review.

**Contract review.** The apply, remove and view paths use only `campaign.campaign_character_conditions` rows keyed to the route campaign. An absent campaign row yields no conditions; no legacy, sibling-campaign or ancestor fallback remains. Required `campaign_id`, authorization/session-campaign and world checks, lock placement, keyed replay, event/effect attribution, audit table names and transaction behavior match §3.2–§3.4. Apply checks condition existence and the campaign pin before the row lock. K4 asserts the exact safe 400 `validation_failed` body for an unknown ID and unchanged durable-write counts; a wrong-version condition receives the planned 400 `condition_ruleset_mismatch`.

K1's added same-condition apply/remove in B tests the missing same-key cross-campaign boundary and keeps A's row byte-identical. K6 observes the duplicate request blocked by the holder before release, then observes command-level SQLSTATE `23505` and no durable effects. The API's recognized unique-violation path maps that SQLSTATE through the generic 409 conflict contract; that mapping carries no retry promise. The K6 race itself does not assert the HTTP mapping, so that mapping is recorded as source-contract evidence rather than as a separately exercised race assertion.

**R7 and adaptations.** The authorized reorder applies the fixture condition after `_ensure_world_and_knowledge_fixtures`, using the campaign's existing clock value. It neither creates nor advances time. Repeat-run reuse and missing-clock refusal are covered; the latter step runs within the script transaction, and the test asserts world-time, event, clock and condition counts remain unchanged on refusal. A drifted condition note is left as is because reconciling it requires remove plus apply events; resource reconciliation remains intact. Campaign fixtures now pin to the ruleset version of their conditions, matching R3/V1 while retaining the original API/view behaviors. The staging scan now requires its surviving entity-lifecycle reference and constrains other references to permitted locations; the switched conditions classification is no longer required as a staged-table reference. Legacy-unused and authored-content guards still cover their respective claims. Manifest changes substitute only the two allowed command table names. Cleanup additions delete campaign condition fixtures only in the existing test-owned cleanup paths. G1, G3, resources, and G1/G3 protections are unchanged. These are accepted adaptations: factory/pin correction (exposure 2 + impact 2 + distinct evidence 2 = 6; required by the new pin contract); staging scan (1 + 1 + 2 = 4; retains the non-vacuous structural check); drifted-note behavior (1 + 1 + 2 = 4; avoids silently creating two events while retaining resource reconciliation); cleanup scope (1 + 1 + 2 = 4; removes only test-owned switched rows). No coverage reduction was found.

**Probe review.** Existing probe receipts and SHA-256 restoration hashes in §10.1 were reviewed. Probe 4's initial result remains **1 failure, K6 only**; after K1 was strengthened, its separate result remains **2 failures, K1 and K6**. Probe 1–3 receipts are preserved at their original pre-extension revision state. An independent temporary probe disabled the campaign-version comparison and ran K4: it failed as intended when V1 returned HTTP 500 instead of the required 400. `src/dnd_ai/commands/character_state.py` was restored byte-identically; SHA-256 is `43b494fdd6d1e3e82dbc9e997e1cf6a820b43c11dbe5dd707d83fdc1ad4ba02b` (matching the implementation record). This probe failure is mutation evidence, not a product-test failure.

**Independent verification.** `uv run pytest tests/database/test_conditions_campaign_isolation.py tests/database/test_api_character_state.py tests/database/test_api_characters.py tests/database/test_setup_phase13c_dev_data.py tests/unit/test_campaign_state_staged_only.py tests/unit/test_conditions_resources_legacy_unused.py tests/unit/test_scripts_no_authored_content_direct_inserts.py tests/unit/test_r01_route_manifest.py`: **131 passed**, one pre-existing Starlette/httpx deprecation warning. This includes K1–K8, affected API behavior, dev-data idempotency/refusal and structural guards. `uv run python scripts/check_documentation.py` passed; `git diff --check` passed. No client tests, full suite, migration checks or non-test database were used. The implementer's original affected-set result **315 passed / 51 failed** remains recorded in §10.1 and is not erased by later passes. The implementation's reported 454-pass broader targeted run remains implementer evidence, not this independent run.

**Scored findings and disposition.** No implementation defect found (0, informational). Verification limit: the duplicate-apply test establishes command SQLSTATE `23505`, while generic 409 mapping is not asserted by that race; source mapping is consistent with the generic conflict contract and is not a blocker (engineering evidence gap, no demonstrated defect). No portal/Foundry tests were run because no client file changed and §6.1 assigns those unchanged-client checks to S02-T02. Verdict: **PASS WITH VERIFICATION LIMITS; T01 passes review.** S01-T02 still requires OD-C18-1 to be recorded. No fix, PR, migration, activation or G2 operation was performed.

### 10.3 Owner decision OD-C18-1 recorded: option (a) (2026-12-07)

**Decision.** The owner approved **option (a), the internal administrative command**, on 2026-12-07, at baseline `a08ea38c690a20535fcfefea51ed132cac3c200e` (the S01-T01 review record, §10.2). S01-T02 implements §3.5 as written:
- a new internal command `track_character_resource(connection, *, campaign_id, character_id, resource_definition_id, maximum_amount, current_amount=None)`, with **no route**;
- callers are the development-data script and tests only, and they are responsible for authorization, as with any `_impl`;
- it checks the world and the version (400 `resource_ruleset_mismatch`), then inserts the campaign row administratively (no event, `last_event_id` NULL), defaulting `current_amount` to the maximum;
- a duplicate is `CharacterResourceAlreadyTrackedError` (409 `character_resource_already_tracked`, for internal callers) with nothing written.

**What the decision means.** The production API is unchanged: an untracked resource is the 404 it is today, and no supported user path begins tracking. Options (b) (a GM authoring route) and (c) (no creator) are not chosen; a user-facing path is left to a later owner-approved route or to rules-engine derivation (Phase 19). Under controllers, ADR 0021 §2.5a still holds: a controller never creates a resource or changes its maximum.

**What it does not do.** It does not unblock S02 (which needs S01-T02's review), and it does not decide OD-C17-2 (still open), authorize a reset, deployment, G1 or G2 activation, a PR or a merge. No code changed in this commit.

### 10.4 S01-T02 implementation: switch resources to the route campaign's rows (Sonnet, 2026-12-07): ready for Luna's review

**Ancestry.**
- **Baseline:** `cc8ed9f103817d10f608d96535e468c4a1be92a1` (the OD-C18-1 decision record, §10.3), equal to `origin/phase15/completion`. Tracked files were clean at the start; untracked `.g4-live-ids.json` is preserved and was never staged. No other writer: before the commit `origin` matched, there was no Git lock, and no other Git or Python process was running.
- **Implementation:** `cf604d40c7951c3d6a6f3173a813dfb59e646c2b`, pushed. The decision commit `cc8ed9f1` was made and pushed separately first.
- No §8.8 condition arose.

**What changed (plan §6.2, option (a)).**
- **`commands/character_state.py`:**
  - `adjust_character_resource` and `_adjust_character_resource_impl` take a required `campaign_id`; the row is locked (`FOR UPDATE`), read and updated in `campaign.campaign_character_resources` keyed `(campaign_id, character_id, resource_definition_id)`. The lock order is unchanged (R1): the campaign row replaces the legacy row.
  - New `track_character_resource(connection, *, campaign_id, character_id, resource_definition_id, maximum_amount, current_amount=None)`, with **no route**. It derives the timeline from the campaign, checks the character belongs to the campaign's world, checks the definition exists, checks its ruleset version equals the campaign's pin (`ResourceRulesetMismatchError`: 400 `resource_ruleset_mismatch`), and inserts administratively (no event, `last_event_id` NULL; `current_amount` defaults to the maximum). `INSERT … ON CONFLICT DO NOTHING RETURNING` makes a duplicate `CharacterResourceAlreadyTrackedError` (409 `character_resource_already_tracked`) with nothing written.
  - `CharacterResourceNotTrackedError` (the non-disclosing 404) now says "in campaign …".
- **`queries/character.py`:** the view's resource query is `WHERE cr.campaign_id = :campaign AND cr.character_id = :character`.
- **`api/character_state.py`:** the resource route logs `table_name="campaign_character_resources"`; docstrings updated. CRLF index endings preserved.
- **`scripts/setup_phase13c_dev_data.py`:** the fixture resource is tracked through `track_character_resource`. An existing row is reused when its amounts match and otherwise left as is and reported (resetting a spent slot would need an `adjust_character_resource` event this fixture was never caused by).
- **Guards:** `test_campaign_state_staged_only.py` drops G2 (now empty; `test_g2_is_no_longer_staged` added); `test_conditions_resources_legacy_unused.py` also matches `campaign.character_resources` and the table object's columns.
- **R01 manifest:** one `command_writes` entry changed by table name only. **Factory:** `make_campaign_character_resource(connection, campaign_id, character_id, resource_definition_id, *, current_amount=1, maximum_amount=1)`, deriving `timeline_id` from the campaign; the legacy factory stays.
- **Documentation (§3.10):** play and integrations, DATABASE_MODEL §17, DATABASE_CONVENTIONS §13.6, CHARACTER_SHEET and ACCESS_CONTROL §3ac. The documentation checker passes.

**Acceptance** (`tests/database/test_resources_campaign_isolation.py`, 12 tests).

| Case | What it shows |
|---|---|
| R1, R2 | On a shared timeline with a legacy resource row (1/4) for K, both campaigns list none (the adjust is the 404). Tracked in A, A's adjust is a real change attributed to A; B's adjust is still the 404, B's view lists none, and A's row, the legacy row and B's state are unchanged. The legacy row is byte-identical throughout. |
| R3 | A campaign on a branch timeline tracks none and gets the 404 although A holds the row. |
| R4 | Bounds are 400 and write nothing; a net-zero adjust is a 200 no-op. |
| R5 | Tracking is administrative (no event, `last_event_id` NULL, `current_amount` defaults to the maximum); a definition of another ruleset version is refused with nothing written; a duplicate is refused with the first row unchanged; **no route begins tracking** (the OpenAPI paths contain no tracking route). |
| R6 | Unauthorized callers get the same answer whether or not a campaign tracks the resource. A keyed replay returns the receipt and writes nothing new. An adjust whose attribution is skipped is refused at COMMIT by A5 (amount, event and effect unchanged). Adjusts in two campaigns never wait (`lock_timeout = 2s`); adjusts in one campaign serialize, observed through `pg_blocking_pids` with no sleep (final amounts 4 and 3, then 2; three events). |
| R7 | For A's `resource_adjusted` event the preview says `unsupported_effect` and cannot correct; B's preview is C16's 404. |
| R8 | The audit row names `campaign_character_resources`. |

**Probes.** Each mutated one file, ran R1–R8 plus the legacy-unused guard (15 tests), and restored the file byte-identically (SHA-256 compared before and after).

| # | Mutation | Result | Restored file, SHA-256 |
|---|---|---|---|
| 1 | The adjust reads and locks the legacy resource row | **7 failed:** R1/R2, R3, R4, R6 (three tests) and the guard | `src/dnd_ai/commands/character_state.py` `ffc4b11cc7b04387672b2d1c6caa76bc5be5f542119ba24c7dbe25aa14feeaaf` |
| 2 | The view's resource query keyed by `timeline_id` | **2 failed:** R1/R2 and R6's unauthorized-caller test | `src/dnd_ai/queries/character.py` `debd8020a00dad305621db22ed7454aecfbf01507ae9537b46d2db2db80efa96` |
| 3 | Tracking omits the version check | **1 failed:** R5's other-version test (V1's database error alone does not satisfy the 400 code) | `src/dnd_ai/commands/character_state.py` `ffc4b11cc7b04387672b2d1c6caa76bc5be5f542119ba24c7dbe25aa14feeaaf` |

Probe 3 covers the version-check half of the plan's probe 3. The other half ("writes `last_event_id` from a fabricated event") was not run as a mutation: R5 asserts `last_event_id` is NULL and no event exists directly, and E1 rejects an event of another campaign at the database.

**Runs** (per-session test databases only). The first run is kept as a failed run, not rewritten by the later passes.

| Run | Scope | Result |
|---|---|---|
| First affected-set run, after the switch and before adaptation | the existing G2, API, dev-data, schema, migration, guard and manifest files | **401 passed, 7 failed.** The failures: 3 resource cases in `test_api_character_state.py` and 3 view cases in `test_api_characters.py` (fixtures built on the legacy table), and the dev-data reconcile test (below). |
| R1–R8, first runs | the new file | A net-zero adjust and the "no route" test needed reconciling (below); then 12 passed. |
| API state, API characters and dev-data files, after adaptation | 3 files | 103 passed |
| **Targeted set A** | R1–R8, K1–K8, both API files, the concurrency purge file, the dev-data file, and the three unit guards (staging, both legacy-unused) | **142 passed** (1 min 12 s) |
| **Targeted set B** | the other tests that name resources: public tier, timeline state, campaign-state schema, world ruleset dependency, R01 S0 probes, entity-type-change protection, and the unit guards for public-tier structure, Foundry scope, the tables package, R01 O2 structure, pending routes, route manifest, S4b shape and scripts | **280 passed** (3 min 18 s) |
| Static | `ruff format --check .` (1108 files), `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --check` | Clean (line-ending warnings only). `alembic check` is not needed: no migration. |

**Adaptations, each with its test-grading line.**
- **Factory and fixture switches (permitted).** `test_api_character_state.py` and `test_api_characters.py` build their resource rows with `make_campaign_character_resource` and read the campaign table in their two read checks. Behavior under test (adjust, bounds, view lists the resource) is unchanged; the assertions are kept.
- **Purges.** The committed-fixture cleanups in `test_authoring_concurrency.py`, `test_api_characters.py` and `test_api_character_state.py` also delete `campaign_character_resources` rows (their cleanups run with triggers off and would otherwise leave rows behind).
- **Dev-data reconcile test (R7, OD-C18-1).** `test_rerun_reconciles_the_resource_and_leaves_drifted_condition_and_character_core_as_is` is replaced by `test_rerun_leaves_drifted_character_core_condition_and_resource_as_is`: the resource is now tracked only through the command, so a spent slot is reported "left as is" and kept (view amount 0), where it used to be reset and reported "reconciled". This weakens nothing the plan asked for; it follows R7's text.
- **Staging and legacy guards (permitted).** G2 leaves `_STAGED`; the legacy guard's pattern and its refused and accepted spellings are extended to resources.
- **R01 manifest and audit table name (permitted).**

**Plan wording reconciled.**
- **Unknown resource definition.** As for conditions, V1's trigger would raise SQLSTATE `23000` (a 500) before the foreign key; `track_character_resource` checks existence first and raises a plain `SafeMessageError` (400 `validation_failed`). No test pins this beyond the refusal writing nothing.
- **Net-zero adjust (R4).** It returns 200 and stores a keyed-replay receipt (one more `security.idempotent_requests` row), so R4 asserts every other count unchanged and exactly that one receipt more, not "nothing written".
- **R5, "no route".** `create_app().routes` does not list nested routes; the test reads `create_app().openapi()["paths"]`.

**Deviations and limits.**
- The items above are deviations from the plan's wording.
- R6's concurrent-same-campaign case is observed at the command level; the 409 mapping is the generic handler's, as in K6.
- Portal and Foundry client tests were not run: no client file changed and §6.2 does not name them (S02-T02 runs them).
- Two edited files keep a CRLF working-tree ending as before (`queries/character.py`, `tests/database/test_api_characters.py`), and `api/character_state.py` is CRLF in the index; `git ls-files --eol` was checked after the edits.

**Not done:** revision 162, G1, G3, controller, lineage, copy, reversibility or expiry work; no user-facing tracking path (options (b) and (c) not chosen); no PR, non-test database, reset, deployment or activation.

**Open items.** Luna's review of S01-T02, which also covers combined S01 (§9.2). S02-T01 may not start before it. OD-C17-2, g2-live, activation and actor-s remain pending.

### 10.5 S01-T02 and combined S01 independent review (Codex, 2026-12-07): PASS WITH VERIFICATION LIMITS

**Ancestry and checkout.** Prior T01 review `a08ea38c690a20535fcfefea51ed132cac3c200e` is an ancestor of OD-C18-1 decision/baseline `cc8ed9f103817d10f608d96535e468c4a1be92a1`; that decision is an ancestor of implementation `cf604d40c7951c3d6a6f3173a813dfb59e646c2b`, which is an ancestor of expected records head `fda5ef88f22f36d69ef83cd2098ea01b28414399`. Starting HEAD and `origin/phase15/completion` matched that expected records head. Tracked files were clean; only `.g4-live-ids.json` was untracked and preserved (SHA-256 `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`). The initial process snapshot's transient Git process coincided with this review's parallel read-only Git inspection; it was gone at final recheck. No test/application writer or Git lock was found. No implementation change was retained.

**T02 contract.** Adjustment validates the session/campaign and character/world before taking `FOR UPDATE` on only the `(campaign_id, character_id, resource_definition_id)` campaign row. The view filters by route `campaign_id`; absence returns the same safe 404 as an unknown resource. No legacy, sibling or ancestor fallback remains. Authorization precedes the route's state read; keyed replay, audit table name, campaign event/effect attribution, R01 finalization and request transaction behavior remain intact. Campaign ruleset validation is performed by tracking before insert; V1 remains the database backstop for tracking and adjustment.

`track_character_resource` implements OD-C18-1 option (a): it is an internal `Connection`-accepting command with no route, derives the timeline from the campaign, checks that the character belongs to the campaign's world, rejects unknown and wrong-version definitions before insert, and defaults the current amount to the maximum. It inserts no event and leaves `last_event_id` NULL. Its only non-test caller is the local development-data script; that script runs `_run` in one transaction and rolls the entire transaction back on any exception. The key's unique constraint plus `ON CONFLICT DO NOTHING RETURNING` ensures at most one concurrent tracker inserts; a losing caller gets the duplicate error without overwriting state. A separate simultaneous-tracker race was not run because it is not an R1–R8 requirement. There is no new HTTP route or capability.

The wrong-version, unknown-definition and duplicate paths write no row or event. The unknown-definition path uses a safe `SafeMessageError` before insert because the staged-table V1 trigger would otherwise surface the FK refusal as 500; R5 verifies status/code and no writes at the internal-command boundary. Bounds remain enforced by the existing campaign-table domain and CHECK. Adjustment still emits the event, amount effect, campaign attribution and audit together; forced A5 failure rolls them back.

**R1–R8 and combined S01.** R1/R2 compare A and B on the shared timeline, including inert legacy rows and byte-identical snapshots; R3 checks a branch campaign; R4 checks both bounds and net-zero behavior; R5 checks administrative tracking, defaulting, refusals and route absence; R6 checks authorization, rollback, keyed replay and observed same/different-campaign adjustment waits; R7 checks correction refusal; R8 checks audit and inventories. The combined K1–K8 tests also passed in the same run, preserving T01 condition behavior. A temporary independent R4 assertion replayed the net-zero adjustment with the same key and proved that the same response body is returned without another receipt; the endpoint's declared status is 200. The ordinary R6 replay remains separate evidence for a state-changing adjustment.

**Omitted probe, independently run.** The implementation record explicitly omitted probe 3's fabricated-`last_event_id` half. I temporarily changed the tracking INSERT to select an existing `narrative.events.event_id` from the same campaign, and temporarily made R5 create that event through the condition route first. PostgreSQL accepted the valid same-campaign FK; R5 then failed specifically because the inserted resource row had a non-NULL `last_event_id`, not because of an FK refusal. Thus the R5 NULL assertion detects the fabricated attribution independently of cross-campaign/database refusal. Both files were restored from the clean implementation HEAD and verified byte-identically by SHA-256: `src/dnd_ai/commands/character_state.py` `2c5f7a5ee448528fb4b4163023fd6dd79915fc1c1c6aabd837740106bfd35daa`; `tests/database/test_resources_campaign_isolation.py` `2d6526dafc981960dd2bb1ca93f506f3029d7b82cf6150d4788db5cee4761107`. The mutation's expected R5 failure is probe evidence, not a product-test failure. The temporary net-zero replay assertion was also restored; the test file's final hash matches the one above.

**R7 and adaptation dispositions.** The script begins condition and resource state only through their supported commands, after its fixture campaign clock exists. It does not create or advance time. Repeat runs reuse matching rows. Drifted condition notes and resource amounts are reported “left as is”; changing either through application commands would require causal events the fixture was not meant to produce. The refusal path rolls back the script's entire transaction. Accepted test and fixture adaptations: campaign factories/read checks now target campaign rows while retaining their behavior (test-grading exposure 2 + consequence 2 + distinct evidence 2 = 6); cleanup purges remove only run-owned campaign rows (1 + 1 + 2 = 4); R7's drifted-resource expectation keeps the spent amount and asserts the view, not an eventless reset (1 + 1 + 2 = 4); staging and legacy-unused guards now show G2 has fully switched and forbid both legacy tables (2 + 2 + 3 = 7); the R01 manifest changes only the adjust table name and no route is added (1 + 1 + 2 = 4). The net-zero receipt assertion now expects exactly one idempotency receipt, and the independent same-key replay check confirms the existing replay contract (2 + 1 + 3 = 6). These adaptations preserve unrelated assertions and G1/G3 protections. T01's reviewed adaptations and evidence remain as recorded in §10.2.

Other plan-wording reconciliations are accepted: unknown definitions are explicitly prechecked to preserve a safe 400 (internal command, no route); net-zero commits its idempotency receipt while leaving business rows/events/audit untouched; and the no-route assertion inspects OpenAPI paths because nested routes are not represented by `create_app().routes`. Each is covered by R5/R4 or source plus the manifest. No production defect was found (product finding score 0, informational). The formerly omitted probe was an evidence omission, now closed by this review; the falsifiable R5 mutation is retained as the test/tooling evidence (exposure 1 + impact 2 + additional evidence 3 = 6, keep).

**Independent verification.** The bounded command `uv run pytest tests/database/test_conditions_campaign_isolation.py tests/database/test_resources_campaign_isolation.py tests/database/test_api_character_state.py tests/database/test_api_characters.py tests/database/test_setup_phase13c_dev_data.py tests/unit/test_campaign_state_staged_only.py tests/unit/test_conditions_resources_legacy_unused.py tests/unit/test_scripts_no_authored_content_direct_inserts.py tests/unit/test_r01_route_manifest.py` passed **144 tests**, with one Starlette/httpx deprecation warning. The temporary net-zero replay check passed separately (**1 passed**). The fabricated-reference probe failed R5 as intended (**1 expected mutation failure**). `uv run python scripts/check_documentation.py` passed; `git diff --check` passed with only the repository's LF-to-CRLF working-copy warning. No full suite, client tests or non-test database was run. Unchanged Portal and Foundry verification remains for S02-T02. A concurrent tracker race was not run; the command's unique-key conflict handling was inspected, and no R1–R8 acceptance case requires that race. The implementation's initial **401 passed / 7 failed** run remains exactly as recorded in §10.4; it is not erased by the later targeted passes. T01's **315 passed / 51 failed** run likewise remains in §10.1.

**Verdicts.** **S01-T02: PASS WITH VERIFICATION LIMITS. Combined S01: PASS WITH VERIFICATION LIMITS.** Limits are deferred Portal/Foundry compatibility evidence, which S02-T02 explicitly owns, and the unrun non-required tracker-vs-tracker race; no client file changed here. The omitted same-campaign fabricated-reference probe is independently demonstrated. S02-T01 may start after this review record is committed and pushed. OD-C18-1 remains option (a). No migration, production fix, PR, merge, reset, deployment or G2 activation was performed.

### 10.6 S02-T01 implementation: write-block the legacy condition and resource tables (Sonnet, 2026-12-08): ready for Luna's review

**Ancestry.**
- **Baseline:** `b2067de9e25a7669aa947f7adb972d0596cf6dd2` (the S01-T02 review record, §10.5), equal to `origin/phase15/completion`. Tracked files were clean; untracked `.g4-live-ids.json` is preserved and was never staged. No other writer: before the work and before each commit `origin` matched, there was no Git lock, and no other Git or Python process was running.
- **Implementation:** `53acd1fb200da375359c1d7d7ea5f86d04e742f5`, pushed.
- No §8.8 condition arose. No merged migration changed; revision 162 is the only new revision and follows 161.

**The spike (run before revision 162 was written).** A throwaway database (created and dropped by the test helpers; the development database and the owner stack were never touched) was migrated to revision 161. A scratch trigger implementing §5's rule was installed on both legacy tables, with a log table recording each firing. The spike script is scratch (not in the repository); its output is summarized here.

| Case | Observed |
|---|---|
| **E0** | `pg_constraint` on both tables: `last_event_id`'s foreign key is `confdeltype = 'n'` (`ON DELETE SET NULL`), **not deferrable and validated**, on `character_conditions_last_event_id_fkey` and `character_resources_last_event_id_fkey`. **No other** foreign key is `SET NULL` or `SET DEFAULT`: `timeline_id` and `character_id` are `CASCADE` (`c`), `condition_id` and `resource_definition_id` are `RESTRICT` (`r`). |
| **E1** | One statement deleting **two** events cited by three rows in each table fired the trigger six times (three per table). In every firing the `NOT EXISTS` over `narrative.events` saw the event as **gone** (trigger depth 2). Every other column of the citing rows (except `updated_at`) was byte-identical afterwards, and the row citing a third event was untouched. |
| **E2** | Deleting a timeline and deleting a character whose legacy rows (both tables) cascade away both succeeded; zero legacy rows remained. |
| **E3** | As `app_read_write` and as `migration_owner`, on both tables, a direct `SET last_event_id = NULL` and a re-point to another existing event were each refused with SQLSTATE `55000`; the row stayed unchanged. |
| **E4** | A holder deleted an event uncommitted; a racer's direct `SET last_event_id = NULL` on the citing row was **observed blocked by the holder's backend** through `pg_blocking_pids` (the wait was observed by polling the catalog every 50 ms, not by sleeping to decide the outcome). After the holder committed: under `READ COMMITTED` the racer was refused with `55000` (re-evaluated against the nulled row); under `REPEATABLE READ` it failed with `40001` (serialization failure). Both on both tables. |

E0–E4 all held. The rule and the design were not changed.

**What changed (plan §5, §6.3).**
- **`database/migrations/versions/162_conditions_resources_cutover.py`:**
  - Shared function `campaign.refuse_legacy_condition_resource_write()` and `BEFORE INSERT OR UPDATE … FOR EACH ROW` triggers `tr_character_conditions_legacy_write_block` and `tr_character_resources_legacy_write_block`. Every insert is refused (`object_not_in_prerequisite_state`, naming the table and P15-C18). An update is permitted only if `to_jsonb(NEW) - ARRAY['last_event_id','updated_at']` equals the same for `OLD` **and** `last_event_id` changes **and** goes from non-NULL to NULL **and** the event it named no longer exists. No actor identity, GUC, `pg_trigger_depth()` or NULL-only test is used.
  - Comments: both legacy table comments, the two live G2 tables' comments and the two V1 functions' comments (the "staged" text becomes "Live G2 storage since the cutover (P15-C18)"). No table, column, index, foreign key or grant changes; no data step.
  - Downgrade drops both triggers and the function and restores all six prior comments exactly.
- **`src/dnd_ai/persistence/tables/campaign.py`:** the four table comments in the SQLAlchemy metadata match the new comments, so `alembic check` is clean (the two legacy tables' comments, and a `_CAMPAIGN_STATE_LIVE` constant for the live G2 tables; `_CAMPAIGN_STATE_STAGED` stays for the item families).
- **`tests/factories.py`:** `legacy_condition_resource_fixture_write(connection)` disables only the two block triggers inside a savepoint and re-enables them on exit (a no-op before revision 162). `make_character_condition` and `make_character_resource` (the legacy factories) use it.
- **New `tests/database/test_conditions_resources_cutover_migration.py`** (28 tests): W1a–W1h and W2 below.
- **Documentation (§3.10):** DATABASE_MODEL §17, DATABASE_CONVENTIONS §13.6, and rules foundations §5.1 (G2 leaves (a+C) for (b)). The documentation checker passes.

**Acceptance** (each write case runs as `app_read_write` and `migration_owner`, on both tables).

| Case | What it shows |
|---|---|
| W1a | Inserts are refused with 55000 naming the table and P15-C18; the table is unchanged. |
| W1b | With a row citing an existing event, `SET last_event_id = NULL` and a re-point to another existing event are refused and the row is byte-identical. |
| W1c | `source_description`, `applied_at` (conditions) and `current_amount`, `maximum_amount` (resources) are refused alone, together with `last_event_id = NULL`, and as a no-op. |
| W1d | One statement deleting two events nulls `last_event_id` on every citing row of **both** tables; every other column except `updated_at` is byte-identical; a row citing another event is untouched. A single-event deletion likewise. |
| W1e | Deleting a timeline or a character cascades legacy rows away; a direct `DELETE` of a legacy row is not refused. |
| W1f | On a row whose reference is already NULL, `SET last_event_id = NULL` and any other change are refused. |
| W1g | A test-only `AFTER DELETE` trigger named `A_w1g_before_fk_cleanup`: (1) the catalog proves it sorts before every `RI_ConstraintTrigger_a_…` and shows that, when it runs, the event is gone and the citing rows still cite it (three rows per table); (2) control: nulling only the reference is permitted and the delete succeeds; (3) **regression:** nulling the reference **and** changing `source_description` or `current_amount` is refused with 55000 from the guard inside the trigger's own `UPDATE` (the probe function is in the error context), the event survives and every legacy row of both tables is byte-identical. |
| W1h | Inside the helper a legacy insert succeeds and a duplicate fails on the legacy primary key (`IntegrityError`); after it exits an ordinary insert is refused (55000) and the trigger is enabled (`tgenabled = 'O'`). |
| W2 | Upgrade 161 → 162, downgrade to 161, upgrade again, on a throwaway database holding a legacy row with a cited event in each table: the rows are byte-identical throughout; the catalog (columns, constraints, indexes, grants, other triggers) is unchanged; revision 161's trigger definition is unchanged; the downgrade restores all six comments exactly and drops the function; the G2 comments no longer say "staged"; `alembic check` is clean. A second test proves 162 is the only 162 and follows 161. |
| W3 | The S01 acceptance files (`test_conditions_campaign_isolation.py` K1–K8, `test_resources_campaign_isolation.py` R1–R8) pass **unchanged** after the revision (second run below). |

**Probes.** Each mutated one file, ran the 28 tests in the new file, and restored the file byte-identically (SHA-256 compared before and after).

| # | Mutation | Result | Restored file, SHA-256 |
|---|---|---|---|
| 1 | Remove the referential allowance (refuse every update: `IF true OR …`) | **9 failed:** W1d (both), W1f (4), W1g ordering test and W1g control (2) | `database/migrations/versions/162_conditions_resources_cutover.py` `05bbfc4983bbc2871296bbb08fdeb277d2c2342fee74d2cd742dd3881677304e` |
| 2 | Drop condition 4 (the event no longer exists) | **4 failed:** W1b (both tables, both roles) | same file, same hash |
| 3 | Drop condition 1 (`IF false …`) | **2 failed: the W1g regression, on each table, and nothing else.** W1c passes (it is refused by condition 4), so it is not evidence for condition 1. | same file, same hash |
| 4 | The helper does not re-enable the triggers | **20 failed:** W1h (both) and also W1a, W1b, W1c, W1f and the W1g regression, because the scene seeds its rows through the helper and the triggers stay off for the whole test | `tests/factories.py` `735359dcf4ceb5696d18831e0d015b371fe77ec192b9d1fe195ecc56b889dee5` |

**Test-selection rule** (C17 §10.15). Before the commit, `tests/`, `scripts/`, `src/` and `database/` were searched for either legacy table name and for the legacy factories. Every executable test file found was run:
- **Database:** `test_api_characters`, `test_api_character_state`, `test_authoring_concurrency`, `test_campaign_character_state_migration`, `test_campaign_character_state_schema`, `test_campaign_item_state_migration`, `test_character_timeline_state` (adapted), `test_conditions_campaign_isolation`, `test_resources_campaign_isolation`, `test_role_grants`, `test_setup_phase13c_dev_data`, `test_world_ruleset_dependency_and_concurrency` (adapted).
- **Also run for the revision:** `test_character_core_cutover_migration` (adapted), `test_effect_authoring_rule_r01`, the new `test_conditions_resources_cutover_migration`.
- **Unit:** `test_campaign_state_staged_only`, `test_conditions_resources_legacy_unused`, `test_persistence_tables_package`, `test_scripts_no_authored_content_direct_inserts`.
- **Inventories (§2.8):** `test_schema_documentation`, `test_data_classification_schema`, `test_entity_reference_classification`, `tests/unit/test_data_classification`.
- **Helpers and data, not executable tests:** `tests/factories.py` (the helper and the legacy factories), `tests/r01_route_manifest.json` (names only the campaign tables; unchanged), and the non-test sources that name the legacy tables (`scripts/setup_phase13c_dev_data.py`, `src/dnd_ai/…`).
- **Named but absent:** plan §2.8 lists `test_effect_attribution_writers.py`; no such source file exists at the baseline (only a stale compiled cache), so it was not run.
  - **Corrected (2026-12-08, §10.7; the statement above is kept as written).** The statement was inaccurate. The independent review verified that `tests/database/test_effect_attribution_writers.py` was present at baseline `b2067de9` (`git ls-tree` returned tracked blob `3c25ff256c56d56b0a6cfa95438b7d4d3a5ef3f8`, and the same source exists at later heads) and ran it in its 153-test selection. It contains the condition apply and remove attribution route test. It was not run in the implementation's selection above, which was therefore short by that one file; it was run by the review and again in S02-T02's targeted set (§10.8). The error is in the record and the test selection, not in the product.

**Runs** (per-session and throwaway test databases only). Failed runs are kept as such.

| Run | Scope | Result |
|---|---|---|
| **First affected-set run, after revision 162 and before any adaptation** | the 18 existing test files above plus the unit guards | **234 passed, 12 failed, 14 errors.** Failures: `test_character_timeline_state` (5: legacy inserts, the one-instance, check, and event-timeline cases), `test_world_ruleset_dependency_and_concurrency` (4: two V2 inserts and two concurrent-creation inserts), `test_campaign_character_state_migration` and `test_campaign_item_state_migration` (1 each) and `test_character_core_cutover_migration` (1): the three **alembic drift** checks, because the SQLAlchemy metadata still carried the old comments (and the 161 test's check ran at a database not at head). Errors: the setup of 6 K and 8 R acceptance tests, which seed inert legacy rows through the legacy factories (the block refused them). |
| Adapted files | the files above, after the helper, the metadata comments and the two 161-test edits | 95 passed, 1 failed (the 161 test's `alembic check`: "Target database is not up to date", resolved by the adaptation below) |
| New file | `test_conditions_resources_cutover_migration.py` | 28 passed |
| Probes 1–4 | as above | as above |
| **Second affected-set run** | the first run's 18 files plus the new file | **288 passed**, 2 warnings (2 min 26 s) |
| Inventories | the four listed | 19 passed |
| `alembic` cycle (throwaway database) | `upgrade head`, `check`, `downgrade 161`, `upgrade head`, `check` | all exit 0; the only head is `162_conditions_resources_cutover` |
| Static | `ruff format --check .` (1110 files), `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --check` | Clean (line-ending warnings only) |

**Adaptations, each with a test-grading line.**
- **Legacy factories use the helper (permitted).** `make_character_condition` and `make_character_resource` seed through `legacy_condition_resource_fixture_write`. This restores the K and R acceptance fixtures (their purpose, proving legacy rows are inert, is unchanged) and the dev-data tests; no assertion changed. Exposure 2 (the fixture is shared) + consequence 1 + distinct evidence 2.
- **`test_character_timeline_state.py`: 11 legacy inserts wrapped in the helper** (5 were failing; the others are the negative cases that the world and ruleset triggers refuse first). Each keeps its assertion and its error type or message (`IntegrityError` for the duplicate key, `ck_character_resources_current_within_max`, "belongs to world", "not allowed for world"); the helper sits inside `pytest.raises` so a failed insert rolls back its savepoint first. The negative cases were also wrapped so that none can pass merely because the block trigger fires (or sorts) before the constraint under test. Exposure 2 + consequence 1 + distinct evidence 2.
- **`test_world_ruleset_dependency_and_concurrency.py`: 4 legacy inserts wrapped** (two V2 cases, two concurrent-creation cases). The concurrent cases insert from the racing connection; the helper's `ALTER TABLE … DISABLE TRIGGER` precedes the blocking insert in that connection and the race is still observed through its own mechanism (the tests passed unchanged otherwise). Exposure 2 + consequence 2 + distinct evidence 2.
- **`test_character_core_cutover_migration.py` (revision 161's test): its drift check runs at `head`.** It upgraded to 161 and ran `alembic check`, but the metadata now carries revision 162's comments, so a database at 161 cannot be drift-free. The test now upgrades to head before the check. Its other assertions (the 161 catalog, rows, comments and downgrade) are unchanged. Exposure 1 + consequence 1 + distinct evidence 2.
- **`persistence/tables/campaign.py` metadata comments** (required by `alembic check`; the same pattern as revision 161).

**Deviations and limits.**
- The two migration-comment texts for the live G2 tables ("Live G2 storage since the cutover (P15-C18)") and for the legacy tables are mine; the plan names the intent, not the words.
- The E4 spike observed the wait by catalog polling at 50 ms (never by a sleep that decides the result). No E4 test is in the repository: the plan's acceptance list has no concurrency case, and the rule's behavior under both isolation levels is the spike's evidence. If Luna wants a committed E4 test, it needs committed fixtures and the `LockRace` harness.
- Probe 4 fails more than W1h because the shared scene seeds through the helper; W1h is among the failures and is the case that names the helper.
- The spike used a scratch trigger, not the shipped function; the shipped function was exercised by W1a–W1h and W2.
- No portal, Foundry or full-suite run (§7); no non-test database was accessed.

**Not done:** S02-T02, the G2 live check (g2-live), activation, a PR, a merge, a reset, a deployment. OD-C17-2 and operational activation remain pending. No G1, G3, controller, lineage, copy, reversibility or expiry change.

### 10.7 S02-T01 independent review (Codex, 2026-12-07): PASS WITH VERIFICATION LIMITS

**Ancestry and checkout.** Baseline `b2067de9e25a7669aa947f7adb972d0596cf6dd2` is an ancestor of implementation `53acd1fb200da375359c1d7d7ea5f86d04e742f5`, which is an ancestor of expected records head `748d146d7a9ce6d8ee689dbfddb5d7e63c05474f`. Starting HEAD and `origin/phase15/completion` matched the expected records head. Tracked files were clean; `.g4-live-ids.json` was the sole untracked file, preserved at SHA-256 `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`. No active test/application writer or Git lock was found. Temporary probe edits were restored byte-identically; no implementation change was retained.

**Revision 162 and the S02-T01 contract.** The shared trigger refuses every `INSERT`. Its sole `UPDATE` allowance requires (1) JSONB equality of every column except the explicit `last_event_id` and `updated_at` exclusions, (2) a changed reference, (3) non-NULL to NULL, and (4) the old event no longer exists. Thus it cannot re-point a reference or change any protected current column; JSONB comparison keeps later-added columns protected by default. `updated_at` is intentionally excluded for the resource FK cleanup's existing trigger. No actor, GUC, trigger-depth or NULL-only shortcut is present. The triggers are BEFORE INSERT OR UPDATE only; direct deletes and FK cascades remain available. W2 snapshots catalog grants, columns, constraints, indexes, unrelated triggers, legacy rows and revision 161's trigger, and compares them across upgrade/downgrade/re-upgrade. It asserts exact restoration of all six comments on downgrade and verifies the live G2 and V1 comments after upgrade. The SQLAlchemy comments match the migration, which `alembic check` confirms.

**E0–E4 and C17 design comparison.** E0's recorded catalog evidence says each legacy table has one validated, non-deferrable `last_event_id` FK with `ON DELETE SET NULL`; the other FKs are CASCADE or RESTRICT. E1's scratch-trigger trace observed the event absent before FK cleanup and showed multi-row cleanup; shipped W1d and W1g independently exercise that result and ordering. E2's scratch cascade cases are covered against the shipped trigger by W1e. E3's scratch refusals as `app_read_write` and `migration_owner` correspond to shipped W1b's same-role direct-null/re-point checks. E4's original spike used a scratch function, so its lock ordering was not direct evidence for the shipped body. I ran a narrow, temporary check on a database migrated to revision 162: on each table, a holder deleted the cited event without committing; a racer direct-null update was observed blocked through `pg_blocking_pids`; after holder commit, READ COMMITTED was refused with `55000` and REPEATABLE READ received `40001`. **1 passed** across both tables and both isolation levels. The check used the test database's migration connection, not the two named application roles; E4 role-specific concurrency remains untested, while E3/W1b cover their direct refusal path. The temporary check was removed; `tests/database/test_conditions_resources_cutover_migration.py` is restored to SHA-256 `14c774d4fa528169a612f0efc4fe5bda1592f741e800c9a38f87d200da882ea`.

**W1a–W1h, W2 and probe discrimination.** The bounded test run exercises W1a inserts, W1b null/re-point, W1c protected/no-op changes, W1d FK cleanup, W1e cascades/deletes, W1f already-cleared rows, W1g trigger ordering/control/regression, W1h helper scope/restoration, and W2's round trip. W1g is the protected-column regression: when the user's AFTER DELETE trigger sorts before the RI cleanup trigger, the event is gone but the legacy row still cites it. The W1g control proves the FK-shaped NULL-only update succeeds; the rider then changes `source_description` or `current_amount`.

Probe 3 was rerun narrowly with only the JSONB protected-column comparison disabled. The W1c cases still passed (**4 passed**) because the event-exists condition refused those ordinary writes. Both W1g rider cases failed at their intended refusal assertion (**2 failed**); 22 unrelated tests were deselected. This confirms W1g, not W1c, distinguishes condition 1. The migration file was restored to SHA-256 `05bbfc4983bbc2871296bbb08fdeb277d2c2342fee74d2cd742dd3881677304e`, matching the implementation's receipts. Probes 1 and 2 were reviewed; their recorded 9-failure and 4-failure receipts test different referential allowance and absent-event conditions, respectively, and use the same restoration hash.

Probe 4's implementation result was broad: **20 failed**, including W1h and other tests whose scene setup uses the fixture helper while its re-enable mutation leaves both triggers disabled. I reran only W1h under that mutation. Both table cases failed specifically at the ordinary insert after helper exit (`Failed: DID NOT RAISE DBAPIError`); there were **2 failed, 26 deselected**, with no setup errors. This proves W1h detects the helper's intended restoration boundary rather than merely failing because scene setup broke. `tests/factories.py` was restored to SHA-256 `735359dcf4ceb5696d18831e0d015b371fe77ec192b9d1fe195ecc56b889dee5`, matching the implementation receipt.

The helper's scope is exactly the two block triggers. Its savepoint makes trigger DDL and fixture inserts transactional: normal exit explicitly re-enables both; an exception, including a duplicate-key insert, rolls the savepoint back and restores trigger state. Other FKs, CHECKs and row triggers remain active. W1h verifies the duplicate still fails on the PK, a subsequent ordinary insert is refused, and the trigger is `O`. The historical test adaptations put the helper inside the original expected-error contexts, so the write block cannot mask the original duplicate, world, ruleset or amount constraint. The two concurrent-creation adaptations run the helper on the racing connection before the insert, preserving the race under test.

**Test-file reference discrepancy.** §10.6 says `tests/database/test_effect_attribution_writers.py` was absent at baseline. It was present: `git ls-tree` at baseline `b2067de9` returns tracked blob `3c25ff256c56d56b0a6cfa95438b7d4d3a5ef3f8`, and the same source exists at this head. It contains the condition apply/remove attribution route test; no renamed replacement was needed. I ran the file in the bounded selection. This is a documentation/test-selection record error, not a product defect; score **3/10 Low** (review-path exposure 1, evidence impact 1, triggerability 1, recovery 0, blast radius 0), closed for this review by verifying the baseline object and running its tests. Its coverage score is 2 + 1 + 2 = 5 (keep as distinct route-attribution evidence alongside K1/K8).

**Adaptation dispositions.** The fixture helper/factory change keeps the K/R legacy rows seedable after revision 162 while disabling only these refusal triggers (test-grading exposure 2 + consequence 1 + distinct evidence 2 = 5). Historical raw fixture inserts remain inside the helper and original error assertions remain intact (2 + 1 + 2 = 5). Moving the revision-161 drift check to head is required because revision 162 changes metadata comments; the 161 catalog/row/downgrade assertions remain (1 + 1 + 2 = 4). The four metadata comments and live/staged constants are required for clean Alembic comparison, with no schema/grant change. W1g's control plus rider is the necessary first direct proof of the protected-column condition in the FK-before-cleanup ordering (1 + 2 + 4 = 7; keep). The false “named but absent” statement in §10.6 is corrected here without rewriting the first-run record.

**Independent verification.** `uv run pytest tests/database/test_conditions_resources_cutover_migration.py tests/database/test_character_timeline_state.py tests/database/test_world_ruleset_dependency_and_concurrency.py tests/database/test_conditions_campaign_isolation.py tests/database/test_resources_campaign_isolation.py tests/database/test_effect_attribution_writers.py tests/database/test_character_core_cutover_migration.py tests/database/test_campaign_character_state_migration.py tests/database/test_campaign_item_state_migration.py tests/unit/test_campaign_state_staged_only.py tests/unit/test_conditions_resources_legacy_unused.py tests/unit/test_scripts_no_authored_content_direct_inserts.py`: **153 passed**, one Starlette/httpx deprecation warning. This includes the full W1/W2 file, both adapted historical-fixture files, the present baseline attribution-writer file, K1–K8 and R1–R8, migration checks and structural guards. The independent E4 shipped-trigger check passed separately (**1 passed**); probe 3 produced **4 passed / 2 expected mutation failures**; narrow probe 4 produced **2 expected W1h mutation failures**. Documentation and whitespace results are recorded after this entry is finalized. The initial **234 passed / 12 failed / 14 errors** remains as reported in §10.6 and is not erased by the independent passes. The implementer's later 288-pass run remains separate evidence.

**Scored findings and verdict.** No production defect found (product score 0, informational). The inaccurate absent-file statement is the single Low test-selection record finding above, closed by baseline verification and test execution. Limits: the independent E4 race used the disposable test database's migration connection, not app_read_write/migration_owner; no full suite or client suite was run. **S02-T01: PASS WITH VERIFICATION LIMITS.** S02-T02 may start after this review record is committed and pushed. No production code was fixed and no non-test database, PR, merge, reset, deployment or G2 activation was used.

**Open items.** Luna's review of S02-T01 (§9.2 checklist: confirm E0–E4; rerun W1b, W1d and W1g; rerun probe 3 and confirm it fails W1g; check the trigger uses no actor, GUC, trigger-depth or NULL-only test; confirm the test-selection rule). S02-T02 starts only after it.

### 10.8 S02-T02 implementation: cross-surface isolation acceptance (Sonnet, 2026-12-08): ready for Luna's review

This task, combined S02 and the C18 checkpoint scope (§9.2) are **ready for Luna, not passed**.

**Ancestry.**
- **Baseline:** `8ea68eac62694acea69a82493018e8c8bb2252ff` (the S02-T01 review record, §10.7), equal to `origin/phase15/completion`. Tracked files were clean; untracked `.g4-live-ids.json` is preserved and was never staged. No other writer: before the work and before each commit `origin` matched, there was no Git lock, and no other Git or Python process was running.
- **Test commit:** `c87574ea77a2231cecf651e3f0ec0562f27985a3`, pushed. It adds one file; no production file changed.
- No §8.8 condition arose and no test showed a production defect.

**What was added.** `tests/scenario/test_conditions_resources_campaign_isolation_flow.py` (4 tests). Campaigns A and B share a timeline and one character K (a published NPC). A's GM and player are the world owner's campaign members; B's GM and player are added to B, and B's player controls K in B so the player's answer is the controller tier. Legacy condition rows (`poisoned`, `prone`) and a legacy resource row (`ki_point`, 1 of 4) for K sit on the timeline throughout, written through the revision-162 fixture helper.

| Case | What it shows |
|---|---|
| **A1** (T22, G2) | B first applies its own `stunned` and has its own tracked `ki_point` (5 of 5); A tracks 3 of 3. Then A applies `poisoned` (held only by a legacy row) and `stunned` (held by B), a keyed replay writes nothing, A removes `poisoned`, A spends a resource, and a keyed replay of that writes nothing. Unauthorized callers (A's player, B's GM, B's player) on A's paths are refused and write nothing. A's GM's preview of each G2 event says `can_correct: false` with `unsupported_effect`, and `void` and `correct` are each 409 `correction_not_reversible` with every count unchanged. **After every step B's view (GM and player), B's `npc-runtime-options` answer, B's condition and resource rows and the legacy rows are identical, compared whole.** Every A event is attributed to A alone. B's GM gets 404 for each of A's G2 events and for their correction previews, none is in B's event search, and B's own event is. End state: A `stunned`, `ki_point` 2 of 3; B `stunned`, `ki_point` 5 of 5. |
| **A2** (Foundry) | On the committed integration fixture with a second campaign on the timeline (same pinned version), a real paired `FoundryAccess` device scoped to A calls `applyCondition`, `adjustResource` and `removeCondition` through the paths `api-client.mjs` builds. A's rows change (and A's resource row is 2 of 3: not the legacy 1 of 4 and not B's 5 of 5), each event is attributed to A, and a replay of the apply and of the adjust writes nothing. A device paired to A used on B's path is refused (403 or 404). A device paired without `character_state_sync` is 403 on all three routes. After each step B's condition and resource rows, B's event count, the legacy rows, and B's character view and sheet read through the query layer are identical. **Surfaces compared:** exactly those; nothing about B's HTTP surfaces is claimed here (A1 covers them). The fixture's campaigns are `pending`, which the correction routes refuse as archived, so corrections are not exercised in A2 (A1 covers them). |
| **A3** (T54, G2) | With A holding two conditions and a tracked resource, and the legacy rows present, B's GM and B's player-controller each read `conditions` and `resources` as none, and no answer contains the legacy or A's source notes, the condition ids, the resource id or `ki_point`. B's adjust is 404 (`not_found`) and writes nothing; B's removal is a no-op writing no row, event, effect, attribution or audit row. |
| **Client contract** | The three routes keep POST as their only method and keep their request and response fields (pinned in the test); the API module's diff over C18 (`git diff 61f44ea8 HEAD -- src/dnd_ai/api/character_state.py`) is the audit table names and docstrings only. No path or operation names tracking: a resource is tracked only by the internal administrative `track_character_resource` (OD-C18-1 option (a)). |

**Probe** (plan §6.4). One mutation of `src/dnd_ai/queries/character.py`, restored byte-identically (SHA-256 compared before and after):

| # | Mutation | Result | Restored file, SHA-256 |
|---|---|---|---|
| 1 | The view's condition query reads the timeline's other campaigns' rows (`campaign_id IN` the timeline's campaigns) | **3 failed:** A1, A3 and A2 (A2's query-layer view of B shows A's condition). The client-contract test passes, as it should. | `src/dnd_ai/queries/character.py` `debd8020a00dad305621db22ed7454aecfbf01507ae9537b46d2db2db80efa96` |
| 2 (extra) | The same for the resource query | **3 failed:** A1, A3, A2 | same file, same hash |

**Runs** (per-session and throwaway test databases only; no non-test database).

| Run | Scope | Result |
|---|---|---|
| Development runs of the new file | before the commit | Failures kept as development history, each a wrong expectation of mine and not a production behavior: (1) A1's first player comparison failed because a refusal body carries a per-request `correlation_id` (the player is now a controller, so the answer is a 200 body); (2) A3 expected a tracking-specific 404 code (the code is the non-disclosing `not_found`); (3) the contract test used a request field list I had guessed (the real fields are pinned from the models); (4) A3's removal compared a total write snapshot, but a no-op removal stores a keyed replay receipt (one more `security.idempotent_requests` row), as S01-T01 and S01-T02 recorded. After correcting those: **4 passed**. |
| **Targeted backend set** | the new file, K1–K8, R1–R8, the revision-162 migration file, `test_effect_attribution_writers`, and the unit guards (staging, legacy-unused, scripts, R01 route manifest, Foundry scope mapping) | **91 passed** (1 min 14 s) |
| Portal (Vitest, PowerShell, `C:\` working directory) | `NpcRuntimePanel`, `CharacterDetailPage`, `CharacterSheetPage`, `CharacterContextDetails`, `api/character` | **5 files, 116 passed**, at the baseline and again at the test commit (unchanged: no client file changed) |
| Foundry (`node --test`) | `test/api-client.test.mjs`, `test/sync-engine.test.mjs` | **17 passed** (cwd `foundry-module`), at the baseline and at the test commit. A bare `node --test` at the baseline also ran the whole directory: 77 passed. |
| Static | `ruff format --check .` (1111 files), `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --check` | Clean (the new file also has no trailing whitespace) |

**Adaptations.** None. No existing test or fixture changed; the helper `legacy_condition_resource_fixture_write` and the legacy factories are used as S02-T01 left them.

**Plan wording reconciled.**
- The plan's "`unsupported` refusal" is the existing 409 `correction_not_reversible`, with the preview reason `unsupported_effect` (as K7 and R7).
- The plan's "B's adjust is the 404" is asserted with the non-disclosing code `not_found`.

**Corrected history.** §10.6's "Named but absent" statement about `tests/database/test_effect_attribution_writers.py` was inaccurate; the correction is recorded in §10.6 and cited to §10.7's verification (a tracked blob at the baseline, run in the reviewer's 153-test selection). That file was also in this task's targeted run (91 passed).

**Deviations and limits.**
- A1 adds steps beyond the plan's list (replays, authorization refusals, B's own tracked resource and condition); A2's device-scope and exact-campaign refusals are likewise additions. They only strengthen the listed cases.
- **Role-specific E4 concurrency was not exercised here or in S02-T01:** the independent shipped-function race in §10.7 used the migration connection, not `app_read_write` or `migration_owner`. W1b covers those roles' direct refusal path only.
- A2 is on the committed fixture and compares only the surfaces named above (the C17 §10.13 limit).
- Portal and Foundry runs are compatibility evidence (the existing client tests, unchanged); no browser or live Foundry run was made.
- No full suite, broad rerun or harness change; no non-test database was accessed.

**Not done:** g2-live, the G2 activation, owner acceptance, a PR, a merge, a reset, a deployment. OD-C17-2, g2-live and owner acceptance remain separate and pending.

**Open items.** Luna's review of S02-T02, combined S02 and the C18 checkpoint scope (§9.2): confirm the acceptance inventory A1–A3, rerun the probe and see it fail A1 and A3, check the restoration hash, and judge the client evidence. The checkpoint (one C18 PR, exact-head CI, changed-module coverage) starts only after that review.

### 10.9 S02-T02, combined S02 and C18 checkpoint-scope review (Codex, 2026-12-07): PASS WITH VERIFICATION LIMITS

**Ancestry and scope.** Baseline `8ea68eac62694acea69a82493018e8c8bb2252ff` is an ancestor of test commit `c87574ea77a2231cecf651e3f0ec0562f27985a3`, which is an ancestor of expected records HEAD `e2d10a8742befaf5e292bd8035576cd25791f82d`. Starting HEAD and `origin/phase15/completion` matched the expected HEAD. Tracked files were clean; the test commit adds only `tests/scenario/test_conditions_resources_campaign_isolation_flow.py`. `.g4-live-ids.json` remained untracked and was preserved at SHA-256 `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`. No Git/Python test writer or Git lock was present. The test commit changes no production files.

**S02-T02 acceptance.** A1 keeps the populated legacy rows throughout and begins with nonempty B condition/resource state. After A's applies, removal, adjustment, keyed replays, authorization refusals and refused G2 corrections, it compares B's whole GM/player view bodies, `npc-runtime-options`, B's condition/resource rows and both legacy row sets. A event attribution is checked campaign-locally; B's event lookup and correction preview return 404 for each A event, while search still finds B's own event. This is a non-vacuous snapshot. A3 separately proves that B's GM and its player who controls K (covering the player/controller view tier, as in C17's T54 acceptance) see no condition/resource or A/legacy identifiers and notes. B's resource adjustment is the nondisclosing `404 not_found`; removal changes no business row/event/effect/attribution/audit, while correctly adding its one keyed idempotency receipt under the existing no-op replay contract.

A2 uses a committed integration fixture and a real paired Foundry device scoped to A. It calls the three existing routes and checks A's attribution and campaign rows, its resource amount against both B and legacy values, exact replay response bodies, the unscoped device refusal, and the device-on-B-path refusal. After each call, B's campaign rows, B event count, legacy rows, and B character view/sheet read directly through the query layer compare unchanged. Those are the stated A2 surfaces; this test does not claim B HTTP response coverage (A1 supplies it). The client-contract assertions pin POST-only methods, request/response schema fields and absence of any resource-tracking route. The route calls also exercise their actual response bodies. The recorded portal compatibility result (5 files/116 passed) and Foundry `api-client`/`sync-engine` result (17 passed) are reused; no browser or live Foundry check is implied.

**Probe and restoration.** The recorded condition-query sibling-row mutation fails A1, A2's B query-layer view, and A3; the separate resource-query mutation also fails A1/A2/A3. Both receipts give the restoration SHA-256 `debd8020a00dad305621db22ed7454aecfbf01507ae9537b46d2db2db80efa96`, which matches the current `src/dnd_ai/queries/character.py`. I did not replay these mutations. The distinct condition and resource mutations demonstrate each disclosure path.

**Scored finding.** No production defect found (product finding 0, informational). A2's `writes()` snapshot counts campaign state rows, events, effects, attribution, and command audit, but omits `security.idempotent_requests`. The repeated Foundry calls return the original body and do not add those counted writes, but the assertion would not detect an extra or modified idempotency receipt. Score this test-evidence gap **5/10 Low** (exposure 2: ordinary Foundry retry; consequence 1: receipt state/retention; additional evidence 2: a distinct device principal/path beyond A1). A1's full snapshot and A3's exact one-receipt no-op assertion establish the neighboring HTTP contract, but do not directly fill A2's device-specific receipt comparison. Carry this as a checkpoint-preparation test follow-up: include the receipt table in A2's before/after snapshot. It does not demonstrate a production error. No per-request correlation-ID equality assumption was found; response replay equality compares the cached response body for the same key.

**Combined S02 and checkpoint scope.** S01's condition/resource campaign-row evidence and OD-C18-1(a) internal tracking command remain as reviewed. Revision 162's write block, fixture helper and W1/W2/probe evidence remain as reviewed in §10.7, including the corrected history that `test_effect_attribution_writers.py` existed at baseline and the limit that E4 concurrency was not run as `app_read_write` or `migration_owner`. The revised dev-data script uses the supported tracker; its repeat-run and rollback/refusal evidence remains in §10.5. The new scenario adds the cross-surface journey and client compatibility assertions without changing production code or existing tests. No adaptations were made. The test commit's recorded backend 91 passed and compatibility runs remain separate from this independent verification.

**Independent verification.** `uv run pytest tests/scenario/test_conditions_resources_campaign_isolation_flow.py`: **4 passed**, one Starlette/httpx deprecation warning. Bounded integration selection `uv run pytest tests/database/test_conditions_campaign_isolation.py tests/database/test_resources_campaign_isolation.py tests/database/test_effect_attribution_writers.py`: **37 passed**, one same deprecation warning. These address the new journey, K1–K8/R1–R8 and the historical attribution-writer path. No broad suite, migration rerun, routine mutation replay, non-test database or new client run was used. The 153-pass S02-T01 review, its separate **234 passed / 12 failed / 14 errors** original run, S02-T02's **91 passed** implementation selection, and the reused client results remain separate records; later passes do not erase earlier failures.

**Separate verdicts.** **S02-T02: PASS WITH VERIFICATION LIMITS, 8/10. Combined S02: PASS WITH VERIFICATION LIMITS, 8/10. C18 checkpoint scope: PASS WITH VERIFICATION LIMITS, 8/10; checkpoint preparation may start.** The A2 receipt-count assertion is a named test follow-up for preparation before final PR verification. Exact-head CI, CI-omitted checks, changed-module coverage, g2-live, G2 activation and owner acceptance remain outstanding. OD-C17-2 remains open. No PR was opened, and no merge, reset, deployment, G2 activation or non-test database access occurred.

### 10.10 A2 receipt-snapshot follow-up (Sonnet, 2026-12-08): ready for Luna's bounded confirmation

**Ancestry.** Baseline `0982f15a7aee056499b0fc13739030d91abcf616` (the checkpoint-scope review, §10.9), equal to `origin/phase15/completion`; tracked files were clean, `.g4-live-ids.json` was preserved and never staged, and no other writer was active. Test commit: `66bc59aec6b33041a50234e855268db330f7d88e`, pushed. It changes only `tests/scenario/test_conditions_resources_campaign_isolation_flow.py`; no production or harness change.

**The follow-up requested by §10.9** (the 5/10 Low test-evidence gap). In A2:
- `writes()` now also counts `security.idempotent_requests` **scoped to the fixture's two campaigns** (`campaign_id = ANY(A, B)`), so unrelated receipts of the shared test database cannot affect the comparison.
- A new `receipts()` reads the **whole stored rows** of those campaigns' receipts (status, response body, timestamps and every other column), ordered by campaign and key. Before the first call it records the baseline; after the apply and after the adjust it asserts exactly one more receipt each (so the comparison is not vacuous), and after each keyed replay it asserts the count snapshot and the complete receipt rows are unchanged, in addition to the business rows, events, effects, attributions and audit already compared.

**Run.** `uv run pytest tests/scenario/test_conditions_resources_campaign_isolation_flow.py`: **4 passed** (A1, A2, A3 and the client-contract check; A2 included). `ruff format --check .` (1111 files), `ruff check`, `mypy src` (321 files) and `git diff --check` are clean. No production change, no adaptation, no mutation probe was added (the receipt assertions are proven non-vacuous by the +1 receipt asserts).

**Not done.** Luna's bounded confirmation of this follow-up is the next step; the CI-omitted checks, coverage, the readiness record, the draft PR and CI follow only after it. No PR, merge, reset, deployment or G2 activation; OD-C17-2, g2-live and owner acceptance remain pending.

### 10.11 Bounded independent confirmation of the A2 receipt-snapshot follow-up (Codex, 2026-12-07): PASS

**Ancestry and checkout.** Baseline `0982f15a7aee056499b0fc13739030d91abcf616` is an ancestor of test correction `66bc59aec6b33041a50234e855268db330f7d88e`, which is an ancestor of expected records HEAD `0fc35be14bdbc2ec9a009528ba0f7896cb1f4d29`. Starting HEAD and origin matched the expected HEAD. The tracked worktree was clean; `.g4-live-ids.json` remained untracked and was preserved at SHA-256 `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`. The test correction changes only the A2 scenario test; no production source changed.

**Receipt evidence.** A2 scopes the receipt count and full-row query to campaigns A and B, so receipts in the shared test database from unrelated fixtures cannot affect the result. The full-row query uses `SELECT *`, including the receipt primary key, actor/campaign/key, fingerprint, correlation, status/body and timestamps. The baseline is populated by the committed fixture; after apply and adjust, the scoped count must be exactly baseline +1 and +2 respectively. Thus the complete-row comparisons are non-vacuous. After each same-key Foundry replay, the count snapshot and every stored A/B receipt row are compared to the post-original-request snapshot. Both replay response bodies must equal their original responses. The pre-existing assertions still compare campaign rows, events, effects, attribution and command audit counts, and B's rows, event count, legacy rows, character view and sheet. A1/A3 and client-contract assertions are untouched.

**Verification.** `uv run pytest tests/scenario/test_conditions_resources_campaign_isolation_flow.py`: **4 passed**, with one Starlette/httpx deprecation warning. `uv run ruff format --check tests/scenario/test_conditions_resources_campaign_isolation_flow.py` and `uv run ruff check tests/scenario/test_conditions_resources_campaign_isolation_flow.py` passed. The documentation checker passed, and `git diff 0fc35be14bdbc2ec9a009528ba0f7896cb1f4d29..HEAD --check` passed. No mutation probe or broader suite was run; neither was needed for this bounded receipt-state assertion.

**Disposition.** The §10.9 A2 receipt-evidence follow-up is **closed**. **Bounded verdict: PASS. Checkpoint preparation may resume.** This confirms only the receipt-snapshot follow-up; exact-head CI, CI-omitted checks, changed-module coverage, g2-live, G2 activation and owner acceptance remain outstanding. OD-C17-2 remains open. No PR, merge, reset, deployment, activation or non-test database access occurred.

### 10.12 C18 checkpoint readiness (Sonnet, 2026-12-08)

**Ancestry.** Baseline `27a18405bce60ef340d63b5f3ff16921512f5115` (§10.11), equal to `origin/phase15/completion`; the merge base with `origin/main` is `96968be38e761616e885deb400f1432c801b6c72` (the C17 merge, PR #87), so the PR range is C18's 20 commits. Tracked files were clean; `.g4-live-ids.json` is preserved and was never staged. No other writer was active.

**Reviews, all confirmed in the records.**

| Scope | Verdict | Record |
|---|---|---|
| S01 combined (T01, T02) | PASS WITH VERIFICATION LIMITS | §10.2, §10.5 |
| S02-T01 | PASS WITH VERIFICATION LIMITS, 8/10 | §10.7 |
| S02-T02, combined S02 and the C18 checkpoint scope | PASS WITH VERIFICATION LIMITS, 8/10 | §10.9 |
| A2 receipt-snapshot follow-up | PASS (closed) | §10.10, §10.11 |

**History kept, not rewritten.** The §10.4 (S01-T02) and §10.6 first runs: 401 passed / 7 failed and 234 passed / 12 failed / 14 errors, with the later passes recorded separately. The §10.6 "named but absent" statement about `test_effect_attribution_writers.py` stays as written, with its correction. Probe receipts and restoration hashes are in §10.1, §10.4, §10.6 and §10.8. Limits carried: role-specific E4 concurrency (`app_read_write`, `migration_owner`) was never exercised (§10.7's independent race used the migration connection); the portal and Foundry client evidence is compatibility evidence from the existing client tests only, with no browser or live Foundry run; A2 is on the committed fixture and compares only the surfaces named in §10.8; G2 corrections are not exercised on pending-campaign fixtures.

**Checks CI omits** (at `27a18405`).

| Check | Result |
|---|---|
| Documentation checker | Clean ("Local Markdown links, API operation coverage and declared table names agree") |
| `uv lock --check` | Clean (54 packages resolved) |
| `git diff --check origin/main..HEAD` | Clean, plain and with `core.whitespace=cr-at-eol` |

**Changed-module coverage** (recorded for the owner; no threshold binds).
- **Revision and tool:** `27a18405bce60ef340d63b5f3ff16921512f5115`; a transient `uv run --with coverage` overlay, `coverage run --branch --source=src/dnd_ai`, data file outside the repository; no lockfile or environment change.
- **Scope:** 68 test files, a targeted selection and not a full suite: every test file changed in the PR range, every test file naming the G2 tables or commands, the §2.8 inventories and structural guards, and the R01 and integration files that touch the changed routes.
- **Result of the passing run:** **1115 passed** in 8 min 14 s. The four changed live `src` modules reach **99.1%** of statements combined (535 of 540) and **97.2%** of branches (70 of 72): `commands/character_state` 98.6% (141/143), `api/character_state` 98.6% (137/139), `queries/character` 98.5% (64/65), `persistence/tables/campaign` 100% (193/193). **33 of 33** changed statements are covered (31 in `commands/character_state`, 2 in the table metadata; no changed line is uncovered).
- **Exclusions and limits:** migrations (revision 162) run in `alembic` subprocesses outside the measured process; `scripts/setup_phase13c_dev_data.py` and the portal and Foundry module are outside `--source`; the changed lines in `api/character_state` and `queries/character` are docstrings and keyword arguments inside multi-line statements, which a line-based changed-statement count attributes to the statement's first line, so their 0-of-0 means "not separately countable", not "uncovered" (both modules are 98.5% to 98.6% covered as a whole).
- **The failed first run is kept.** The first coverage run of this selection reported **1114 passed, 1 error** (9 min 21 s): the setup of `test_a2_scoped_foundry_calls_write_a_rows_only_and_leave_campaign_b_untouched` failed its own fixture assertion that campaign B pins the same ruleset version as A (two different version ids). That run overlapped a second launch of the same command that I had started by mistake (both wrote the same output and coverage data file; the coverage data of that run was not used). Per the one-rerun policy for an apparent intermittent failure the selection was rerun once, as a single process with a fresh coverage file: **1115 passed**. The cause of the first error was **not established**: the fixture lets `make_campaign` choose B's version, and a fresh world has exactly one ruleset (checked on a throwaway session database), so my first hypothesis (an unordered `LIMIT 1` across two rulesets) is **disproved**; the A2 file alone, and the three scenario and integration files together, passed. The test is unchanged. **Open item:** if A2's fixture assertion recurs in CI, the planned correction is to pass B's `ruleset_version_id` explicitly, as a test-only correction through a review cycle; it was not applied silently.

**Pending, not claimed.** OD-C17-2 (the development database's disposition) remains open; post-merge g2-live (§8.4), operational activation (§8.5) and owner acceptance are not done. No non-test database was accessed and no reset, merge, deployment or G2 activation occurred. The draft PR and exact-head CI are recorded in the PR description, not in a further commit.

### 10.13 A2 fixture correction after the first CI attempt (Sonnet, 2026-12-08): ready for Luna's bounded review

**Ancestry.** Baseline `9a321bd5fc0c56115c0b45163e375905368deaff` (§10.12), equal to `origin/phase15/completion`; tracked files clean; `.g4-live-ids.json` preserved and never staged; no concurrent writer. Correction commit: `0b805ae2810c620093ccb43aa8283ebe6baf2e23`, pushed. It changes only `tests/scenario/test_conditions_resources_campaign_isolation_flow.py` (one call, 9 lines added, 1 removed). No production, factory, migration or harness change.

**Evidence preserved separately (none of it is replaced by the later pass).**
- **First coverage run (§10.12):** **1114 passed, 1 error**: the setup error of `test_a2_scoped_foundry_calls_write_a_rows_only_and_leave_campaign_b_untouched` (its fixture's equality assertion on the two campaigns' ruleset versions).
- **Coverage rerun (§10.12):** **1115 passed** (the one permitted rerun, on the unchanged head).
- **CI run `47947633117`, attempt 1, failed at the original head `9a321bd5`** (`pull_request`, tested synthetic merge `90a0145e69fef89e2972b96a952a58ead7106514`, base `96968be38e761616e885deb400f1432c801b6c72`): Tests (PostgreSQL 18, shard 3/8) reported `1683 passed, 1 error`, the same A2 fixture error. That run is not rerun and not edited; its record stands.
- **Job total, reconciled against GitHub's job list.** The run has **14 jobs, 13 succeeded and 1 failed**: Lint and Type Check; Application image and compose smoke test; Portal tests, lint, and build; Migrations (PostgreSQL 18); Foundry module tests and packaging; Named volume survives container recreation (those six); Tests shards 1, 2, 4, 5, 6, 7 and 8 (seven); and the failed Tests shard 3/8. The PR description said "12 of 13" passed, which was an arithmetic error (the enumerated jobs add up to 13 passed plus 1 failed); the PR description is corrected to "13 of 14" and this record is the correction. Nothing else in the CI record changes.

**The correction.** In the `g2` fixture, campaign B is now created with `ruleset_version_id=<A's pinned version>`, read from A's row as before. How `make_campaign` treats the argument was inspected (`tests/factories.py`): when `ruleset_version_id` is given it skips its own selection (the world's first ruleset, then that ruleset's current version) and inserts exactly that pin, and the database's ruleset-allowed trigger accepts it because A already pins it in the same world. So the fixture establishes the same-version setup directly. The shared factory defaults, A's campaign and every existing pin are untouched. The equality assertion is **kept**, and so is every isolation, authorization, replay, receipt and refusal assertion.

**What this does and does not establish.** Explicit pinning removes A2's reliance on the factory's default selection. It does **not**, by itself, establish why the default selection produced a different version in the first coverage run and in CI: that cause is still not established (§10.12 disproved only the first hypothesis, an unordered choice across two rulesets in a fresh world).

**Runs** (per-session test database only): `uv run pytest tests/scenario/test_conditions_resources_campaign_isolation_flow.py tests/database/test_api_integration.py`: **39 passed** (the scenario file's 4 tests and the integration file's fixtures that A2 builds on). `ruff format` and `ruff check` on the file are clean. No repeated broad run, retry, timing or harness change was made to try to reproduce the failure, and no mutation probe is needed for a fixture argument.

**Not done.** No rerun of the failed CI run. The push started a new CI run on the correction head; the final merge evidence must cover the eventual reviewed head, not this one, and the PR stays draft. OD-C17-2, post-merge g2-live, operational activation and owner acceptance remain pending; no production change, broad suite, non-test database access, reset, merge, deployment or activation.

### 10.14 Bounded independent review of the A2 explicit-ruleset fixture correction (Codex, 2026-12-07): PASS WITH VERIFICATION LIMITS

**Ancestry and checkout.** Baseline `9a321bd5fc0c56115c0b45163e375905368deaff` is an ancestor of correction `0b805ae2810c620093ccb43aa8283ebe6baf2e23`, which is an ancestor of records commit `98eaa8345d0abf61ff36b6473877fa09df2966a3` and expected HEAD `af9630e351434142b226feda6de26e12e91844a3`. Starting HEAD and `origin/phase15/completion` matched expected HEAD. Tracked files were clean; `.g4-live-ids.json` remained untracked and preserved at SHA-256 `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`. The correction changes only the A2 scenario test. No production, shared factory, harness, migration or timing behavior changed.

**Fixture correction.** A2 reads the actual `ruleset_version_id` pinned by campaign A and passes that value to B through the existing `make_campaign(..., ruleset_version_id=version)` keyword. The factory's default-selection branch runs only when the argument is `None`; with this explicit value it inserts that exact version. A and B retain the same timeline/world and B's pin is valid for that world. The equality assertion immediately after creation remains, directly checking the intended same-version fixture. The correction avoids depending on the factory's default ruleset selection; it does not establish the cause of the earlier differing-version fixture result.

The diff adds the explicit argument and explanatory comment. The equality assertion and A2's existing cross-campaign isolation, authorization, replay, receipt, attribution and refusal assertions remain unchanged. The prior shared-world setup still creates B on A's timeline and reuses condition/resource definitions from the pinned version.

**Verification.** `uv run pytest tests/scenario/test_conditions_resources_campaign_isolation_flow.py tests/database/test_api_integration.py`: **39 passed**, with one Starlette/httpx deprecation warning. This covers the scenario and the existing campaign/integration fixture paths it uses. No broad rerun or mutation probe was needed. No non-test database was accessed.

**History and limits.** The original coverage result (**1114 passed, 1 setup error**), its one permitted unchanged-head rerun (**1115 passed**), and CI run `47947633117` attempt 1 (**1683 passed, 1 error** in PostgreSQL 18 shard 3/8; **13 of 14 jobs succeeded**) remain separate. The old CI workflow was not rerun. The mismatch's cause remains unestablished: do not attribute it to default selection, which is merely the dependency this test correction removes. Any passing run on the correction head is not final-head evidence. The final PR head still needs complete passing CI and the plan's CI-omitted checks.

**Verdict.** **A2 explicit-ruleset fixture correction: PASS WITH VERIFICATION LIMITS (test-only, 6/10 coverage value: exposure 1 + consequence 2 + additional evidence 3).** The equality assertion remains and the setup is now explicit and valid for the shared-world isolation scenario. No product finding. This bounded review does not establish the old failure's cause or final-head CI. Checkpoint preparation can continue; merge readiness still requires complete passing CI on the resulting final PR head, not an earlier correction-head run. No workflow rerun, PR creation, merge, reset, deployment or activation was performed by this review.

### 10.15 C18 merge verification and pre-release policy reconciliation (Opus, 2026-12-08)

**Starting state.** `phase15/completion` and `origin/phase15/completion` were both `3499cc311f5cac7d2196bd9ffff254d4ec82b3fe` (§10.14's review record). The worktree held only the preserved untracked `.g4-live-ids.json`. No other writer was active: only PostgreSQL service processes were running, and there was no git, Python, uv or Node process.

**Merge.** PR #88 ("P15-C18: cut over conditions and resources to campaign-keyed storage") was merged by the owner at 2026-12-08T04:12:29Z as `091471fec3ceef418f18084f259a10fda4a65fa7`:
- Its parents are `96968be38e761616e885deb400f1432c801b6c72` (the C17 merge) and the reviewed head `3499cc311f5cac7d2196bd9ffff254d4ec82b3fe`. The PR's `headRefOid` is that head; it had 25 commits.
- **Tree equivalence.** The merge tree `42bd0abe86d78ced48d30f94694db6bb9cb69495` equals the reviewed head's tree; `git diff 3499cc31 091471fe` is empty.
  - The base `96968be3` is an ancestor of the head, so the PR's synthetic merge tree equals the head tree too.
  - The reviewed and tested tree is therefore the merged tree.
- **CI.**
  - Exact-head PR CI run `47969009538` (`pull_request`, head `3499cc31`, attempt 1) succeeded with **14 of 14 jobs**.
  - Main push CI run `47984758532` (`push`, `091471fe`, attempt 1) succeeded with **14 of 14 jobs**.
  - The earlier failed run `47947633117` (13 of 14 jobs, shard 3/8 A2 fixture error, §10.13) and the cancelled intermediate runs stand as recorded; neither is replaced by these passes.
- **Synchronization.** `phase15/completion` was fast-forwarded (`--ff-only`) from `3499cc31` to `091471fe` and pushed. No history was rewritten.

**Limits carried.**
- §10.12's CI-omitted checks (documentation checker, `uv lock --check`, PR-range `git diff --check`) were recorded at `27a18405`. Between that commit and the merged head, only the A2 scenario test file (§10.13), this plan and the register changed. This record does not rerun those checks.
- The limits in §10.12–§10.14 stand, including the unestablished cause of the original A2 ruleset mismatch.

**Pre-release policy (owner decision 2026-12-08, ADR 0021 [A-2](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#410-amendment-a-2-pre-release-until-phase-17-owner-decision-2026-12-08)).** The policy is recorded once, in ADR 0021 §4.10, and reconciled as follows:
- **g2-live (§8.4)** is **withdrawn, not passed**. No drill was run.
- **The G2 activation criteria (§8.5)** are **withdrawn** as a development prerequisite.
- **C20-S02** waits for the C18 merge (met), not for g2-live.
- **The legacy G2 tables and revision 162's write block** are removed by P15-C19 revision 164 ([C19 plan §3.10](p15-c19-item-state-cutover-plan.md#310-removing-retired-storage-s02-t01-revision-164)). Revision 162 itself is not edited.
- **Backup and restore** of the release schema is verified once at Phase 17 ([restore](work-register.md#restore)).
- **Unchanged:** g4-live (C16 §10.23) and g1-live (C17 §10.18–§10.19) evidence. OD-C17-2 stays open as the owner's own choice and gates no development task.

The full list of reconciled documents is in [C19 plan §8.2](p15-c19-item-state-cutover-plan.md#82-pre-release-policy-a-2-reconciliation-recorded-once-here-and-in-c18-1015).

**Not done.** No database was accessed, and no reset, restore, deployment, PR or activation occurred. Only documentation checks were run for this record (C19 planning commit).
