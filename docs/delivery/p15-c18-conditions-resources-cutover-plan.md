# P15-C18 plan: cut over conditions and resources to campaign-keyed storage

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
- **R7. The development-data script** applies its condition through `_apply_character_condition_impl`, in its campaign at the campaign's current world time, and tracks its resource through the OD-C18-1 path. If the script's campaign has no usable world time, stop and report; do not invent one.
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
  - **K1. Same-timeline isolation (T22, G2 part).** Campaigns A and B share timeline T and character K. A applies `poisoned`. A's view lists it, and B's view lists none. B's removal of `poisoned` is `changed: false`, and A's row is byte-identical. B applies `stunned`; A's set is unchanged. A removes `poisoned` and B's set is unchanged. Both campaigns' events are attributed to their own campaign.
  - **K2. Legacy rows are inert.** A legacy condition row for K on T, inserted by the test, is never read. A's and B's views ignore it. A's apply of the same condition is a real change (event, row). A's remove of a condition present only in the legacy table is a no-op. The legacy row is byte-identical after every K1–K5 write.
  - **K3. Branch.** Campaign C on a branch of T lists no conditions although A has some. C applies independently.
  - **K4. Ruleset boundary (C14 two-version fixture).** A, pinned to version 1, applying a version-2 condition the world allows is 400 `condition_ruleset_mismatch`, and nothing is written (no event, effect, attribution, audit or idempotency completion, no row). B, pinned to version 2, applies it. A nonexistent condition ID is still 400 `validation_failed`.
  - **K5. Non-disclosure and authorization.** A caller without `canon.edit`, another campaign's member, a Foundry device without `character_state_sync`, and a device paired to B get today's 403 or 404 on apply and remove. B's answers are identical whether or not A holds the condition.
  - **K6. Atomicity, replay and concurrency.**
    - An apply forced to fail after its insert (a missing attribution, rejected by A5 at commit) leaves no row, event or effect.
    - A keyed replay returns the original receipt and writes nothing.
    - Concurrent applies of one condition in A and B both succeed without either waiting on the other.
    - Concurrent duplicate applies in A: the second is observed waiting on the first's uncommitted key. After the first commits, the second is 409 and writes nothing (IF-C18-7; observed wait, no sleep).
  - **K7. Corrections are unchanged.** For A's `condition_applied` event, the preview reason is `unsupported`. Void refuses and writes nothing, and both condition tables are byte-identical. B's preview of A's event is C16's 404.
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
- **The development-data script** would need a world time or campaign it does not have (R7).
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

*(None yet. Each task adds its implementation and review records here, dated, with failures and reruns kept separate.)*
