# P15-C19 plan: cut over item state, possession and attunement, and remove retired timeline state

**Status (2026-12-10): merged by the owner, PR #89 at `452aca8f0f23e611e90afcca4687bacd907cdb17`; exact-head CI and post-merge CI each passed 14/14 (Section 10.21). Merged is not accepted: owner acceptance of P15 and the actor gates remain separate.** Earlier status (2026-12-09): S02-T01, S02-T02 and the checkpoint corrections independently reviewed PASS WITH VERIFICATION LIMITS (Sections 10.13, 10.15, 10.18). PR #89 remained draft and unmerged at that record. CI run 48392001942 passed 14/14 for head `0ab6adf8a3c0735baf7251bfe96647715faf0106`; this record update advances the head and requires final-head CI again. Owner acceptance and merge remain pending; activation is not required under A-2.** Earlier status (2026-12-08): Planned (Opus). **S01-T01 and S01-T02 passed with verification limits (§10.4, §10.6); F2 (award audit family), originally 6/10 Medium, is confirmed corrected (§10.8). OD-C19-2 is decided (§4.2), and independent review confirms policy alignment and DEF-023 corrected: PASS WITH VERIFICATION LIMITS (§10.10). Combined S01 is accepted with verification limits.** Owner decision OD-C19-1 (what the removal revision does on a database whose retired tables still hold rows) is **decided: option (b), drop with the rows** (2026-12-08, §4.2); the earlier recommendation (a) is superseded. By the owner's direction there is no separate mandatory plan-review round: each task follows Opus planning, then Sonnet implementation, then Luna review. Nothing in this plan authorizes a database reset, deployment, a PR or a merge, or any operation on the owner's databases.

**Baseline:** `phase15/completion` at `091471fec3ceef418f18084f259a10fda4a65fa7`, the C18 merge (PR #88), equal to `origin` and `origin/main`. Migration head: `162_conditions_resources_cutover`. Untracked and preserved: `.g4-live-ids.json`. The merge, its CI and the owner's pre-release policy (ADR 0021 amendment A-2) are recorded in [C18 plan §10.15](p15-c18-conditions-resources-cutover-plan.md#1015-c18-merge-verification-and-pre-release-policy-reconciliation-opus-2026-12-08).

**Register rows:** [P15-C19](work-register.md#p15-c19), [S01](work-register.md#p15-c19-s01), [S01-T01](work-register.md#p15-c19-s01-t01), [S01-T02](work-register.md#p15-c19-s01-t02), [S02](work-register.md#p15-c19-s02), [S02-T01](work-register.md#p15-c19-s02-t01), [S02-T02](work-register.md#p15-c19-s02-t02). Withdrawn record: [g3-live](work-register.md#g3-live). Downstream: [P15-C20-S03](work-register.md#p15-c20-s03), [actor-s](work-register.md#actor-s), [restore](work-register.md#restore).

**Governing sources:**
- [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md): §3.1, §3.1.1 (OD-20, OD-22, R19-11 split revision checks, R19-12 ownership intent), §3.2, §3.3, §3.5, §3.7 (ED-12), §3.9, §3.10, A-1 (§4.9) and **A-2 (§4.10)**.
- [Rules foundations](rules-foundations.md): §5.1, X19, X22, T34, T36–T39, T50, T51, T57, T65, T80.
- The [C15 plan](p15-c15-campaign-state-staging-plan.md) §2.3, §3.1–§3.3 and §5.2 (the staged item tables); the [C16 plan](p15-c16-origin-aware-event-visibility-plan.md) §3.3–§3.6 (disclosure, attribution, correction gate); the [C17](p15-c17-character-core-cutover-plan.md) and [C18](p15-c18-conditions-resources-cutover-plan.md) plans §8.7 and their records.
- [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification) and [test grading](test-grading.md).
- [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md): §13.6, §25 (with the A-2 note in §25.5), and the sections on triggers, comments, grants and migrations, with the §34 anti-patterns.

<a id="material-history-boundary"></a>

## Remaining acceptance under the owner clarification

The [owner clarification](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#material-timeline-history) preserves campaign-local routine accounting. S01's completed implementation and review records retain their original scope. Current item rows, including placement and destruction, can disagree on the same timeline. The runtime checks the latest route row and the applicable tokens. It does not reconcile material history at occurrence time. S02 acceptance verifies current route isolation, explicit shared ownership, correction and disclosure. Independent material item histories are an interim limitation. Shared material consistency and classification of ownership, possession and location are [P16-C04](work-register.md#p16-c04) requirements. This documentation changes no runtime behavior.

The destroyed-item legal-ownership decision is recorded ([OD-C19-2](#c19-owner-decisions)) and implemented with the DEF-023 correction (§10.9); combined S01 awaits independent review. Dispose of [DEF-023](defects.md#def023-ownership-acquisition-time) under the finding rubric. Then S02-T01 follows its existing prerequisites and S02-T02 follows the retirement review. This scope does not add a P16 prerequisite to C19, C20 routine work or P15 exit.

Revision 164 may drop the six retired tables with their disposable rows under OD-C19-1(b). Those rows could contain snapshots or intervals that the retained effects cannot reconstruct, but no Phase 15 reader requires them and no retained-data conversion is required. P16 should plan and prove a fresh, explicit material baseline without relying on those tables or assuming replay completeness. An identified need for specific evidence from a pre-release installation would be a narrow retention question. No such dependency is established and no new gate is added.

## 1. Entry, policy and boundaries

### 1.1 Entry

- **Checkpoint entry** (register): [P15-C15](work-register.md#p15-c15) merged (met, PR #85 `a8e3911e`); [P15-C16-S01](work-register.md#p15-c16-s01) independently reviewed (met).
- **Merged code relied on:** C16 (PR #86: the registry, `record_effect_attributions`, the correction gate), C17 (PR #87: the G1 switch and revision 161) and C18 (PR #88 `091471fe`: the G2 switch and revision 162).
- **No live drill or activation is an entry condition.** Under A-2 the per-family recovery drills and activation gates are withdrawn as pre-release prerequisites (§8.2).
- **Task gates:** S01-T01 starts from this planning commit. S01-T02 waits for S01-T01's review. S02-T01 waits for S01's combined review (recorded with S01-T02's) and OD-C19-1. S02-T02 waits for S02-T01's review.

### 1.2 Pre-release policy carried through C19 (A-1 and A-2)

| Withdrawn | What C19 does instead |
|---|---|
| Conversion, copy, backfill or inference of legacy `item_state`, `inventory_entries` and `item_attunements` rows (A-1) | **None.** The campaign tables start empty. An item has campaign state only after an operation in that campaign. |
| Dual-read, GM-only fallback, quarantine of incompatible migrated item state (A-1) | **None.** No reader consults a legacy row. ED-12's version rule applies to new operations only (§3.5). |
| A legacy write block kept so retired tables can be retained (A-2) | **None for G3.** Readers and writers switch in S01-T02, and S02-T01 removes the legacy item tables, together with the retired G1 and G2 tables, revisions 161 and 162's triggers and their test helpers. |
| The g3-live recovery drill and a G3 activation gate (A-2) | **Withdrawn, not passed.** Backup and restore of the release schema is verified once, at Phase 17 ([restore](work-register.md#restore)). Revision 164's own install, downgrade and reinstall are tested on throwaway databases (§6.3). |

**Kept:** fresh-schema install and the full downgrade round trip (CI); authorization, campaign isolation, refusal, atomic writes, keyed replay and concurrency; event attribution and the C16 disclosure rules; required client compatibility (§3.9). Events, effects, attributions, audit rows and receipts are never rewritten or deleted. Merged migrations are never edited. **No reset is authorized.** No agent runs a migration, reset or restore against the owner's databases. Upgrading one of them past revision 164 is the owner's own act and follows OD-C19-1 (§4.2): under the decided option (b) the upgrade drops the retired tables with any rows they hold, so it is destructive by design and is never run by an agent against them.

### 1.3 Exact scope

**In C19 (G3 and retirement):**
- Shared fictional ownership is decoupled from mechanical possession (ADR §3.1.1). This covers:
  - the required `ownership` intent on award and transfer (R19-12, T51);
  - split revision checks (R19-11, T50);
  - the dedicated `change_item_ownership` command and route (T37);
  - ownership corrections keyed on the ownership row's own token.
- Every reader and writer of the three legacy item tables (§2) moves to the route campaign's `campaign_item_state`, `campaign_inventory_entries` and `campaign_item_attunements` rows. This includes:
  - the per-campaign containment and attunement-limit locks;
  - the ED-12 attunement version rule;
  - item corrections;
  - the inventory, party, item-authoring and World Explorer readers;
  - the portal;
  - the development-data script.
- Revision 164 removes the six retired timeline-keyed state tables (G1, G2 and G3), the database objects only they use, and the temporary test helpers, guards and tests that existed only for them (§3.10, §6.3).

**Not in C19:**
- **G1 and G2 behavior.** C17 and C18 behavior is unchanged. Only their retired legacy tables and temporary helpers are removed.
- **Shared narrative state.** `campaign.item_ownership` and `campaign.character_location_history` keep their timeline keys (OD-20). Movement and travel are untouched.
- **Item identification** (`knowledge.item_identification`), which stays per knower.
- **C20:** controller equipment and attunement intents, and T80.
- **transfer (OD-21):** lineage seeding and copy.
- **Phase 19:** charges and other definition mechanics, and calculation.
- **Portal additions.** A portal control for `change_item_ownership` is not added (R3).
- **Subtype retirement** ([retire-subtypes](work-register.md#retire-subtypes)), which is a separate concern.

### 1.4 Stages

| Stage | What it is | What it does not supply |
|---|---|---|
| Implementation | A task's implementation and records commits on `phase15/completion`, with targeted checks and probes | Review or merge |
| Review | Luna's bounded independent review, as a dated §10 subsection | Merge |
| Merge | The C19 checkpoint PR, merged by the owner after every task review and complete passing CI on its exact head. The merge is also the owner's sign-off of the ownership-intent behavior change (ADR §3.9) | Owner acceptance, or any operation on the owner's databases |
| Owner acceptance | [actor-s](work-register.md#actor-s), after C19 merges | — |

There is no per-family recovery drill and no activation event (A-2). Intermediate task heads are never merge candidates.

## 2. Inventory

Verified at the baseline by source search over `src/dnd_ai`, `scripts/`, `portal/src`, `foundry-module/scripts`, `database/migrations` and `tests/` for the three item tables, `item_ownership`, the item commands, their routes and callers, and, for §2.9, the six retired tables and their helpers. All runtime access is raw SQL text.

### 2.1 The item tables

| Table | Key today | After C19 |
|---|---|---|
| `campaign.item_state` | `item_state_id`; one row per `(timeline_id, item_instance_id)`; `last_event_id` is the item's single token | **Removed** (revision 164). Replaced by `campaign_item_state`, one per `(campaign_id, item_instance_id)`, whose `last_event_id` is the campaign token |
| `campaign.inventory_entries` | One per `(timeline_id, item_instance_id)`; at most one of holder, container or location | **Removed.** Replaced by `campaign_inventory_entries`, one per `(campaign_id, item_instance_id)` |
| `campaign.item_attunements` | One open row per `(timeline_id, item_instance_id)` | **Removed.** Replaced by `campaign_item_attunements`, one open row per `(campaign_id, item_instance_id)` |
| `campaign.item_ownership` | `(timeline_id, item_instance_id)` → `owner_entity_id`, with its own `last_event_id` | **Unchanged and shared** (OD-20). Its `last_event_id` becomes the ownership token |

Revision 158 created the three campaign tables with K1, K2, W1, E1 and F1, possession and attunement uniqueness, and the mirrored checks (C15 §3.2). They are empty and unread at the baseline. The staging guard (`tests/unit/test_campaign_state_staged_only.py`) holds only G3.

### 2.2 Writers

| Site | Writes | Notes |
|---|---|---|
| `commands/item_operations._load` | Locks `item_state`, `inventory_entries`, `item_ownership` and the open `item_attunements` row `FOR UPDATE`, by timeline | The single read path of every operation |
| `_write_state` | Upserts `item_state` and sets `last_event_id`; emits the `item_state` effect carrying the token before and after | Runs for **every** operation, including ownership-only ones today |
| `_write_place` | Upserts `inventory_entries`; `inventory_entries.location` effect | Award, transfer |
| `_write_owner` | Upserts `item_ownership`; `item_ownership` effect | Award with `set_owner` (default **true**), transfer with `transfer_ownership` |
| `transfer_in_context` | Place, optional owner, state | Called only by `commands/items._transfer_item_possession_impl` |
| `award_item`, `_state_operation` (equip, unequip, consume, damage, repair, destroy), `attune_item`, `end_item_attunement` | As above, plus attunement insert and close | Routes in `api/item_authoring.py` |
| `commands/items._transfer_item_possession_impl` and the engine wrapper | Through `transfer_in_context` | Route `…/transfer` in `api/items.py`; the token may be omitted (`UNSET`) |
| `commands/event_corrections._compensate_item` | Restores `item_state` (with its token), `inventory_entries`, `item_ownership`, and attunement rows by timeline | `void_event`, `correct_event` |
| `scripts/setup_phase13c_dev_data.py` `_ensure_item_state`, `_ensure_inventory_entry` | Direct legacy inserts with charges | Marked `authored-content-direct-insert: allowed` |

Advisory locks: `campaign.item_containment:{timeline_id}` (container placements) and `campaign.item_attunement:{timeline_id}:{character_id}` (the three-attunement limit).

### 2.3 Readers

| Site | Reads |
|---|---|
| `commands/item_operations._load`, `_check_destination` (container walk), `attune_item` (limit count), `end_item_attunement` (ordering) | Legacy rows by timeline |
| `commands/event_corrections._assess_effect` | The `item_state` token by timeline, for **every** item component including `item_ownership` |
| `queries/inventory.get_inventory_view` | Possession, state, open attunement by timeline; `item_ownership` (shared) |
| `queries/item_authoring.get_item_authoring`, `list_item_instances` | State, possession, ownership, attunement by timeline |
| `queries/world_explorer.get_item_view` | `item_state` by timeline |
| `queries/world_explorer.item_instance_in_context` | Any state, possession or ownership row on the timeline, or the author's own unawarded item: gates GM-only `origin_notes` for another campaign (D8) |
| `api/characters.py` (`…/inventory`, full and `inventory_only`; `sections.inventory`) | Through `get_inventory_view` |
| `api/item_authoring.py` party inventory | Through `get_inventory_view` per member |

### 2.4 Routes (paths and methods unchanged; payload changes in §3.9)

- `POST /campaigns/{id}/items/{item}/award`
- the operations under `_RUNTIME`: `equip`, `unequip`, `consume`, `damage`, `repair`, `destroy`, `attune`, `end-attunement`
- `POST /campaigns/{id}/items/{item}/transfer` and `…/identify` (`api/items.py`; identify is unchanged)
- `GET /campaigns/{id}/characters/{character}/inventory`
- `GET /campaigns/{id}/parties/{party}/inventory`
- `GET /campaigns/{id}/authoring/items` and `…/{item}`
- `GET /campaigns/{id}/world/items/{item}`
- **New (S01-T01):** `POST /campaigns/{id}/items/{item}/ownership` (R3).

All item writes require `canon.edit` in the route campaign.

### 2.5 Effects, classes and attribution

| Component | Class (revision 159) | Attributed |
|---|---|---|
| `item_state`, `inventory_entries.location`, `item_attuned`, `item_attunement_ended` | `campaign_mechanical` | To the route campaign, at write |
| `item_ownership` | `shared_narrative` | No; visible to every campaign on the timeline |

`_effect` calls `record_effect_attributions` once per effect with `ctx.campaign_id`. An award with ownership is therefore a **mixed** event: fully visible only to its origin campaign, so only that campaign can correct it (C16 §3.6). Its ownership effect is visible to the other campaigns.

### 2.6 Corrections

`_ITEM_COMPONENTS` makes every item effect reversible only while `item_state.last_event_id` (by timeline) equals the event. This includes `item_ownership`. `domain/event_corrections.REVERSIBLE_COMPONENTS` does not list item components; the item path is separate. Compensation writes legacy rows by timeline.

### 2.7 Clients

- **Portal:**
  - `api/items.ts` (`runItemOperation`);
  - `components/AwardItemSection.tsx`, which posts `{expected_last_event_id, holder_entity_id}` **without** an ownership choice (X19);
  - `components/items/ItemPlaySections.tsx`, which sends `set_owner` or `transfer_ownership` from an explicit choice;
  - `useItemOperation.tsx`, which always sends `expected_last_event_id`;
  - `useItemDrafts.ts` and `types/items.ts`;
  - `pages/CharacterInventoryRoutePage.tsx`, `ItemWorkspacePage.tsx`, `ItemPages.tsx` and `CampaignWorldDetailPage.tsx`.
- **Foundry:** **none.** No item route is called. Combat actions carry an `item_instance_id` for display only.
- **AI context:** none reads item state.

### 2.8 Tests and shared inventories

- **Item behavior:**
  - `tests/database/test_api_items.py`, `test_api_item_corrections.py`, `test_item_domain.py`, `test_item_runtime_concurrency.py`;
  - `test_api_characters_inventory.py`, `test_api_characters_inventory_only.py`;
  - `test_api_world_explorer.py`, `test_scoped_roles_current_surfaces.py`;
  - `test_effect_attribution_writers.py`, `test_event_origin_corrections.py`, `test_event_origin_visibility.py`;
  - `tests/scenario/test_item_commands.py`;
  - the portal item tests (`ItemWorkspace.test.tsx` and the award section).
- **Staged item schema:** `test_campaign_item_state_schema.py`, `test_campaign_item_state_migration.py`.
- **Factories:** `make_item_state`, `make_inventory_entry`, `make_item_attunement` (legacy) and `make_item_ownership` (shared).
- **Shared inventories:** as C15 §2.7.
  - `test_role_grants.py`, `test_schema_documentation.py`, `test_data_classification_schema.py`, `test_entity_reference_classification.py`;
  - `test_scripts_no_authored_content_direct_inserts.py`, `test_persistence_tables_package.py`, `test_campaign_state_staged_only.py`;
  - `docs/reference/tables.md` and `alembic check`.
- **Route inventories for the new route:**
  - the R01 route plans and manifest with their count pins;
  - `test_world_gate_registry.py`;
  - the scenario route manifest;
  - [operations](../api/operations.md), which the documentation checker compares with the API;
  - [ACCESS_CONTROL](../api/ACCESS_CONTROL.md).

### 2.9 Retired C17/C18 storage and its temporary helpers

| Kind | Items | Disposition |
|---|---|---|
| Tables | `campaign.character_state` (G1), `campaign.character_conditions`, `campaign.character_resources` (G2) | Unread since C17/C18, write-blocked by revisions 161 and 162. No inbound foreign key. **Removed by revision 164** with the three G3 tables |
| Write-block objects | `campaign.refuse_legacy_character_state_write()` and its trigger (161); `campaign.refuse_legacy_condition_resource_write()` and its two triggers (162) | Dropped with their tables by 164. Revisions 161 and 162 are not edited |
| Functions whose body reads a retired table | `rules.enforce_world_ruleset_still_in_use()` (revision 157's body has `EXISTS` branches over the legacy condition and resource tables) | **Rewritten** by 164 without the legacy branches, keeping every campaign-table branch (V2) |
| Trigger functions shared with campaign tables | Revision 157 reuses the legacy character-state world function, and 158 reuses `campaign.enforce_item_state_world()` and `campaign.enforce_inventory_entry_world()` (C15 W1). `campaign.enforce_state_event_timeline()` serves many timeline tables | **Kept.** Spike E0 classifies every function from the catalog; only a function used by no remaining trigger and named by no remaining body is dropped |
| Test helpers | `tests/factories.legacy_character_state_fixture_write`, `legacy_condition_resource_fixture_write`, `make_character_state`, `make_character_condition`, `make_character_resource`, and the legacy `make_item_state`, `make_inventory_entry` and `make_item_attunement` | Removed in S02-T01; their remaining users move to the campaign factories |
| Source guards | `tests/unit/test_character_core_legacy_unused.py`, `test_conditions_resources_legacy_unused.py`; C15's `test_campaign_state_staged_only.py` | Replaced in S01-T02 by one permanent guard over all six retired tables (R11). The staging guard retires in S01-T02, when its last family switches |
| Tests whose subject is a retired table | The revision 161 and 162 write-block tests (`test_character_core_cutover_migration.py`, `test_conditions_resources_cutover_migration.py`); the legacy-row inertness cases in the C17 and C18 isolation files; `test_character_timeline_state.py`'s legacy-table cases; the legacy branches of `test_world_ruleset_dependency_and_concurrency.py`; legacy entries in the shared inventories | Retired or reduced in S02-T01 under A-2, each with a rubric line naming the surviving coverage (§6.3) |
| Metadata and documentation | `persistence/tables` definitions and exports; the `commands/entity_lifecycle` reference map; `COLUMN_CLASSES` (`character_conditions.source_description`); `MANAGED_TABLES`; the scripts guard lists; `tables.md`, DATABASE_MODEL, DATABASE_CONVENTIONS §13.6, CHARACTER_SHEET | Updated in S02-T01 |

**Concrete dependencies checked before proposing retention:**
- **No reader.** No runtime reader of any retired table remains after S01-T02; the guard proves it.
- **No references, except one view (amended 2026-12-09, §10.12).** No foreign key or rule references any retired table. The view `campaign.character_inventory` reads two of them (found by E0, §10.11); revision 164 drops it explicitly first, and its downgrade recreates it. Event effects name components as strings, and historical audit rows name tables as strings; neither is a reference, and neither is rewritten.
- **Corrections.** No correction path needs a legacy row. Pre-cutover mechanical effects are unattributed, withheld and uncorrectable (C16).
- **Backups.** The recovery tool dumps whole schemas. An older dump restores at its own revision.
- **Downgrade.** CI's downgrade round trip needs the tables to be recreatable, which 164's downgrade does.

**Nothing requires retention.**

### 2.10 Findings

- **IF-C19-1. One token spans shared and campaign state.** `item_state.last_event_id` guards ownership too, both for staleness and for correction. Once state is campaign-keyed, a mixed operation checked only against the campaign token could overwrite a shared owner that another campaign changed (a lost update). So ownership must get its own token **before** the switch (S01-T01, R19-11).
- **IF-C19-2. Implicit ownership (X19, R19-12).** `AwardRequest.set_owner` defaults to `true`, and `AwardItemSection` omits it, so every portal award changes the legal owner.
- **IF-C19-3. No ownership-only command.** Ownership changes only as a side effect of award or transfer. `change_item_ownership` (ADR §3.9, T37) needs an event type; revision 163 seeds `item_ownership_changed`.
- **IF-C19-4. Timeline-keyed advisory locks.** The containment and attunement locks serialize across campaigns, and the limit count spans every campaign on the timeline (ADR §3.5 needs per (campaign, character)).
- **IF-C19-5. No version check (X22, ED-12).** Attuning an item whose definition belongs to another ruleset version than the campaign's pin is allowed today.
- **IF-C19-6. The `origin_notes` context gate** reads any timeline row (D8). After the switch it must read the route campaign's rows, plus the shared ownership row (R7).
- **IF-C19-7. The transfer route's `UNSET` token** skips the check for "adapters that predate it". No such adapter exists: the portal always sends the token and Foundry has no item path. A-2 withdraws compatibility layers kept only for pre-release callers (R2).
- **IF-C19-8. The development-data script** inserts legacy item rows with charges. No command sets charges (definition mechanics are Phase 19), and the scripts guard forbids direct inserts into campaign tables (R8).
- **IF-C19-9. Audit.** Item operations audit one row naming `item_state` or `inventory_entries`. ADR R19-11 asks for one row per state family in a mixed operation (R9).
- **IF-C19-10. Stale titles and criteria.** S01 "Read items and inventory in compatibility mode" assumes the withdrawn dual-read. S02's criteria name quarantine resolution (withdrawn by A-1) and "the separate family record" (g3-live, withdrawn by A-2). T68 still reads as live although quarantine is withdrawn. Reconciled in this planning commit (§8.1).
- **IF-C19-11. Shared trigger functions.** Some legacy trigger functions serve campaign tables too, and one live function body reads the legacy G2 tables (§2.9). Removal must be catalog-driven (spike E0), not name-driven.
- **IF-C19-12. CI downgrades to base.** Revision 164's downgrade must recreate the six tables exactly, revision 161 and 162 triggers included, or the round trip fails. The spike pins the expected DDL from the catalog at 163 (E1).

## 3. Contracts

### 3.1 The switch (S01-T02)

Every item read and write in §2.2–§2.3 uses the **route campaign's** rows: `campaign_item_state`, `campaign_inventory_entries` and `campaign_item_attunements`, `WHERE campaign_id = :campaign AND item_instance_id = :item`. There is no fallback to the legacy tables, another campaign on the timeline, or an ancestor timeline. `item_ownership` and `character_location_history` stay timeline-keyed and shared.

### 3.2 Missing state (C15 §3.3, unchanged)

| Family | No row in the route campaign means |
|---|---|
| Item state | The definition defaults: quantity 1, not equipped, not destroyed, condition and charges unset. Campaign token `null` |
| Possession | Unheld, with no recorded place in this campaign (OD-22) |
| Attunement | Not attuned, and not counted toward the limit |

The answer is the same for every authorized caller. Route authorization precedes every state read, and an unauthorized caller gets today's non-disclosing answer. Nothing initializes item state implicitly: not campaign creation, a read, or another campaign's operation.

### 3.3 Split revision checks (R19-11, T50)

| Token | Value | Wire field (request) | View field (response) | Checked by |
|---|---|---|---|---|
| **Campaign item token** | The route campaign's `campaign_item_state.last_event_id`; `null` with no row | `expected_last_event_id` (name kept, R1; meaning narrowed to the route campaign) | `last_event_id` | Every operation that changes campaign item state, which is every operation except `change_item_ownership` |
| **Ownership token** | `item_ownership.last_event_id` on the timeline; `null` with no row | `expected_ownership_event_id` (new) | `ownership_last_event_id` (new) on the item authoring and full inventory views | `change_item_ownership`, and award or transfer with `ownership = assign_to_holder` |

- **Mechanical-only operations** check only the campaign token. Neither another campaign's operations nor a shared ownership change ever make it stale.
- **Ownership-only operations** (`change_item_ownership`) check only the ownership token, and write neither campaign item state nor its token.
- **Mixed operations** (award or transfer with `assign_to_holder`) supply and check both tokens under lock, and commit both effects in one event and transaction, or neither.
  - A stale token refuses the whole operation with 409 `stale_write` and `detail.side` `campaign_item` or `ownership`, without disclosing another campaign's values.
  - A missing ownership token is 422 `ownership_token_required`.
- **S01-T01** introduces the ownership token while mechanical rows are still timeline-keyed. The item token is then still the timeline row's. S01-T02 narrows it to the route campaign without changing any wire field.

### 3.4 Ownership intent and `change_item_ownership` (R19-12, OD-20, T37, T51)

- **`ownership`** is required on award and transfer: `Literal["unchanged", "assign_to_holder"]`. It replaces `set_owner` (default `true`) and `transfer_ownership` (default `false`).
  - A missing field is 422 `ownership_intent_required`.
  - The command parameters are keyword-only with **no default**, so a missing argument is a `TypeError`.
  - Every internal caller passes an explicit intent.
- **`unchanged`** writes no ownership effect and touches neither the ownership row nor its token.
- **`assign_to_holder`** needs a holder. Without one it is 422 `validation_failed`, and a transfer to a container or location cannot assign ownership. It is a mixed operation (§3.3). When the holder already owns the item it writes no ownership effect, but the ownership token is still checked.
- **`change_item_ownership(campaign_id, item_instance_id, owner_entity_id | None, expected_ownership_event_id, world_time_id?, session_id?, note?)`** is a temporal narrative command:
  - **Authority:** `canon.edit` in the route campaign, on that campaign's timeline. This is the existing canonical authority over shared timeline state, never a control assignment.
  - **Locks:** the item instance, then the ownership row.
  - **Writes:** one `item_ownership_changed` event at the explicit world time or the campaign clock, the row upsert, and one `item_ownership` effect (`shared_narrative`, not attributed). The new owner is a `beneficiary` participant.
  - **Refusals:** the same owner is 409 `item_operation_invalid` ("already owned by them"). An owner that is not a published character or organization of the world is today's holder rule, 400.
  - **Never writes:** possession, item state, attunement or any campaign token.
  - **Route:** `POST /campaigns/{id}/items/{item}/ownership` (R3). It returns the item authoring view, uses the campaign idempotency store, and writes one audit row on `item_ownership`.
- **Mechanical use never changes ownership** (T38). Equip, unequip, consume, damage, repair, destroy, attune and end attunement write campaign rows only.

### 3.5 Authorization and the version rule (ED-12)

- Every item write requires `canon.edit` in the route campaign, as today. A player or another campaign's member gets today's 403 or 404, with no effect.
- **ED-12:** `attune_item` in campaign C is refused with 400 `item_definition_version_mismatch` when the item definition's `ruleset_version_id` differs from C's pin. The check runs after the scope lock and before any row lock or write. The message names no other campaign.
- Every other operation is allowed across versions (ADR §3.7 table): award, transfer, place, ownership, equip, unequip, consume, damage, repair, destroy and end attunement. No operation in C19 sets or interprets charges.

### 3.6 Locks (ADR §3.5, §3.1.1)

1. Operation scope (world, membership, account, campaign `FOR SHARE`).
2. Advisory locks, campaign-keyed (R5): `campaign.item_containment:{campaign_id}` when the destination is a container, and `campaign.item_attunement:{campaign_id}:{character_id}` for attunement.
3. Named entities `FOR SHARE`, in id order (unchanged).
4. The item instance `FOR UPDATE`, which anchors every item operation and correction on every campaign.
5. The `item_ownership` row `FOR UPDATE`, only for operations that check or write ownership.
6. The route campaign's item state, possession and open attunement rows `FOR UPDATE`.

Items 5 and 6 swap today's relative order (state and possession before ownership). This cannot deadlock, because every item operation and item correction takes item 4 first. The attunement limit counts open rows `WHERE campaign_id = :campaign AND character_id = :character`. The container walk follows `campaign_inventory_entries` of the route campaign.

### 3.7 Corrections

- **Mechanical item effects** (`item_state`, `inventory_entries.location`, `item_attuned`, `item_attunement_ended`) are reversible only while the **origin campaign's** `campaign_item_state.last_event_id` equals the event. Compensation writes that campaign's rows, and the restored `item_state` effect restores the campaign token.
- **The `item_ownership` effect** is reversible only while `item_ownership.last_event_id` equals the event. Compensation restores or deletes the ownership row and sets its token to the correcting event.
- **Mixed events** are corrected atomically. If either part is no longer reversible, nothing is reversed, and the preview names the stale component.
- **C16 rules are unchanged:**
  - the correction gate (fully visible to the route campaign, else 404) precedes every diagnostic;
  - correcting effects are attributed to the route campaign;
  - lock order: operation scope, event row, then the item instance, the ownership row and the campaign rows.
- **The ADR R19-11 regression is an acceptance case:**
  - **Steps:** A awards X to K with ownership (E1); B changes B's possession of X (E2); A corrects E1 → A's possession and the shared owner revert, and B is untouched.
  - **Variant:** after E1, B changes the shared owner → E1's correction is refused (`state_changed`, side `ownership`), and B's rows are never read.

### 3.8 Replay, audit and attribution

- **Keyed replay:** the idempotency fingerprint is the item id plus the request body, which now carries `ownership` and both tokens. The reservation is keyed by actor, route campaign and key. A replay returns the original receipt and writes nothing.
- **Audit (R9):**
  - A mechanical operation audits one row on `campaign_item_state`. Award and transfer audit it on `campaign_inventory_entries`, as today but with the new table name.
  - A mixed operation adds a second row on `item_ownership`, with the same event and command name.
  - `change_item_ownership` audits one row on `item_ownership`.
- **Attribution:** unchanged (C16 §3.5). Each mechanical effect is attributed to the route campaign in the same transaction, and `item_ownership` takes none.

### 3.9 Compatibility

| Surface | Change | Why it is permitted |
|---|---|---|
| Award and transfer requests | `ownership` required; `set_owner` and `transfer_ownership` removed; `expected_ownership_event_id` for `assign_to_holder` | ADR §3.1.1 R19-12 (accepted), T51. The only client is the portal, updated in the same task |
| Transfer request | `expected_last_event_id` required (R2) | IF-C19-7: no caller omits it |
| Item authoring and full inventory views | Gain `ownership_last_event_id`; `last_event_id` now means the route campaign's token | Additive field and a narrowed meaning |
| `inventory_only` view | Unchanged allowlist | — |
| New route `…/ownership` | Added | ADR §3.9, T37 |
| Paths, methods, other payloads, status codes | Unchanged, except the new 422 codes, the 400 `item_definition_version_mismatch`, and the 409 `detail.side` | — |
| Foundry | **Unchanged.** No item path | — |

The portal changes with its contracts in S01-T01:
- `AwardItemSection` gains the same required ownership choice as `ItemPlaySections`;
- both send `ownership`, and the ownership token when assigning;
- the types are updated.

No portal change is needed in S01-T02 or later.

### 3.10 Removing retired storage (S02-T01, revision 164)

- **View (owner-authorized amendment 2026-12-09):** `campaign.character_inventory` is dropped explicitly before the tables, never with `CASCADE`; the downgrade recreates it after its tables with its definition, comment, grants and every catalog-discovered property; E1 pins it and D1/D2 check it.
- **Tables:** all six retired tables are dropped (§2.9). Revision 164 drops them explicitly, never with `CASCADE` (DATABASE_CONVENTIONS §25.3).
- **Functions:**
  - every function that, by catalog evidence (E0), only a dropped table's triggers use is dropped;
  - `rules.enforce_world_ruleset_still_in_use()` is rewritten without its legacy branches;
  - every shared function is kept, and its comment is updated where it names a dropped table.
- **~~Empty-table precondition~~ (superseded 2026-12-08):** OD-C19-1 is decided as option (b) (§4.2). Revision 164 has no precondition on the tables' contents: it drops them with their rows, never demands that they be empty, and never refers the operator to a reset first. The original text was "per OD-C19-1 (§4.2)" under the then-recommended option (a).
- **Comments:** the three G3 campaign tables lose "Staged (P15-C15)…" and gain the live text, as revision 162 did for G2.
- **Downgrade:** recreates the six tables empty, with their exact columns, defaults, constraints, indexes, triggers (revision 161 and 162 write blocks included), comments and grants, and restores the rewritten function body and comments exactly. Spike E1 proves it.
- **The application side** follows in the same task: metadata, classification, grants and reference maps; factories, helpers and guards; retired tests (§6.3); documentation.

### 3.11 Schema, grants, classification and documentation, by task

| Task | Changes |
|---|---|
| **S01-T01** | Revision 163 (`item_ownership_changed` event type). The new route in the R01 plans and manifest, the world-gate registry, the scenario route manifest, [operations](../api/operations.md) and ACCESS_CONTROL. `domain/item_runtime` errors and codes. ADR-referenced docstrings |
| **S01-T02** | No revision. DATABASE_CONVENTIONS §13.6 and DATABASE_MODEL note G3 as switched. The staging guard retires, and the consolidated guard is added (R11) |
| **S02-T01** | Revision 164. `persistence/tables`, `entity_lifecycle`, `data_classification`, `test_role_grants`, schema documentation, the scripts guard, `tables.md`, DATABASE_MODEL, DATABASE_CONVENTIONS §13.6, CHARACTER_SHEET |
| **S02-T02** | Tests only |

## 4. Decisions

### 4.1 Already decided (reused, not reopened)

- **OD-1, OD-20 and OD-22:** per-campaign item mechanics, shared ownership and location, campaign-specific whereabouts.
- **ADR acceptance (2026-11-06):** R19-11 split checks, R19-12 required intent and ED-12, all in the accepted ADR, with T50 and T51 in Phase 15 acceptance. The behavior-change sign-off ADR §3.9 names is the owner's merge of the C19 PR (§1.4).
- **C16 disclosure, attribution and correction gate:** unchanged.
- **A-1** (no conversion) and **A-2** (no retention mechanisms; no per-family drills or activation; consolidated Phase 17 restore).
- **OD-C17-2** stays open as the owner's choice about their own development database. It gates no development task (A-2).

### 4.2 <a id="c19-owner-decisions"></a>Owner decision

**OD-C19-1: what revision 164 does on a database whose retired tables still hold rows.** CI and every test database are fresh, so this matters only when the owner upgrades a real database.

| Option | Effect | Trade-off |
|---|---|---|
| ~~**(a) Refuse (recommended)**~~ **Superseded 2026-12-08** | 164's upgrade checks the six tables first. If any holds a row it raises with a message naming the [reset procedure](../operations/reset-development-database.md), and nothing changes | Destruction happens only through the separately authorized reset, matching revision 155's precedent for retained builds. A database with legacy rows must be reset before it passes 164. The owner's development database likely needs that already for revision 155 (OD-C17-2) |
| **(b) Drop unconditionally. DECIDED 2026-12-08** | The upgrade discards legacy rows | The data needs no preservation (A-2), but the upgrade itself becomes a destructive operation on whichever database it reaches |
| (c) Defer removal | 164 is not written; legacy tables stay, with G3 left unblocked | Retention without a dependency, which A-2 withdraws. It needs another write block, which the owner asked to avoid |

It blocks S02-T01 only.

**Decision (owner, 2026-12-08): option (b).** Pre-release data in the six obsolete tables is disposable (A-1, A-2). Revision 164 may drop those tables with their rows. It must not require them to be empty and must not demand a reset first. This authorizes the migration's destructive behavior when the owner deliberately applies it; it does not authorize any agent to access or modify the owner's actual database, and no reset, deployment or activation is authorized. Option (a), formerly recommended, is **superseded** (kept above as history); (c) was not chosen. S02-T01 is no longer blocked on this decision. S01-T01's scope and sequence are unchanged.

**OD-C19-2: legal ownership of a destroyed item. DECIDED (owner, 2026-12-08).** Open since §10.1; it blocked combined S01 only.

- Destruction preserves the item's identity, history and legal owner.
- An explicit legal ownership change (`change_item_ownership`, and its correction) remains permitted after destruction. It does not restore the item or imply it is usable.
- Ordinary award, equip and attune (and transfer, whose existing behavior is kept) reject a destroyed item.
- Restoration needs an explicit restoration event. This decision does not authorize building that feature.
- Destruction and restoration are material timeline events. Shared material-history consistency and temporal conflict handling belong to P16 ([ADR 0021 §4.11](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#material-timeline-history)). Routine campaign-specific mechanical accounting stays permitted.

Effect on the contract: the §3.4 ownership-only boundary is confirmed as written, so `change_item_ownership` reads no mechanical row and needs no refusal rule. "Which campaign's destroyed flag governs" (§10.5, §10.6) no longer arises for it. The mixed award and transfer paths keep refusing by the route campaign's flag. This resolves the gate; it adds no runtime refusal and no P16 prerequisite. Earlier review records keep their original scope.

### 4.3 Routine choices (made here; the owner may override)

- **R1. Token field names.** Keep `expected_last_event_id` and `last_event_id` for the campaign token, and add `expected_ownership_event_id` and `ownership_last_event_id`. This is ADR §3.1.1's `expected_campaign_item_event_id` concept under the existing wire name, so the portal's token plumbing is unchanged.
- **R2. The transfer token is required.** The `UNSET` path is removed from the route and the command (IF-C19-7). Tests that omitted it pass it.
- **R3. The ownership route** is `POST /campaigns/{id}/items/{item}/ownership` with body `{expected_ownership_event_id, owner_entity_id, world_time_id?, session_id?, note?}`. It uses event type `item_ownership_changed` and returns the item view. No portal control is added in C19; the portal already chooses ownership when giving an item. A standalone control is a later portal slice if wanted.
- **R4. Lock order** as §3.6.
- **R5. Advisory keys** as §3.6.
- **R6. ED-12 error:** 400 `item_definition_version_mismatch`, raised before any row lock.
- **R7. `item_instance_in_context`:** true when the route campaign has an item state or possession row, or the timeline has an ownership row, or the caller authored the item and **no campaign** has state or possession for it. The `origin_notes` gate thus stays "this campaign's context" (D8), now precisely per campaign.
- **R8. Development data:** the script awards the held item with `ownership = "unchanged"` and places the loose item with `transfer`, both through the commands, at the campaign clock's time, after the clock-creating section (C18 R7's ordering). Charges are not seeded; no command sets them. The script refuses explicitly if the campaign or clock is missing.
- **R9. Audit:** one row per state family (§3.8).
- **R10. Removal lives in C19 as S02-T01**, one revision for all six tables, so the owner considers one destructive upgrade instead of two. The owner may move it to a separate checkpoint; S01's tasks do not depend on it.
- **R11. One permanent guard:** `tests/unit/test_retired_mechanical_tables_unreferenced.py`. It scans `src/dnd_ai` and `scripts/` for the six retired table names as schema-qualified text and identifiers.
  - **S01-T02** adds it, with the metadata package, the classification and reference maps, and the scripts-guard lists still allowed. The two family guards it replaces are deleted.
  - **S02-T01** empties the allowance.

## 5. Revisions

### 5.1 `163_item_ownership_event_type` (S01-T01)

> **Revision id corrected 2026-12-08 (§10.1 D1).** The planned id `163_item_ownership_change_event_type` is 36 characters; `alembic_version.version_num` is `varchar(32)`, so that id cannot be applied. The implemented id is `163_item_ownership_event_type` (29). References to the longer id in this plan (§6.1 and the prompts) mean this revision. **Revision 164's planned id `164_remove_retired_timeline_mechanical_state` is 44 characters and will fail the same way**; S02-T01 must choose an id of at most 32 characters (§10.1 open item 2).

- **Upgrade:** seed `narrative.event_types` row `item_ownership_changed` ("Item ownership changed"), following revision 133's pattern.
- **Downgrade:** refuse if an event uses it; otherwise delete the row.
- **Seeds and pins:** no seed file is edited (§25.4). Event-type count pins, if any, are adapted and listed.

### 5.2 `164_remove_retired_timeline_mechanical_state` (S02-T01)

- **Precondition:** ~~per OD-C19-1 (recommended (a): refuse on rows)~~ none. OD-C19-1 is decided as (b) (§4.2, 2026-12-08): the upgrade drops the six tables with whatever rows they hold, and writes no emptiness check, refusal or reset message.
- **Upgrade, in one transaction:**
  1. rewrite `rules.enforce_world_ruleset_still_in_use()`;
  2. drop the 161 and 162 triggers and functions;
  3. drop the six tables;
  4. drop the legacy-only functions found by E0;
  5. update the comments of the shared functions and the G3 campaign tables.
- **Downgrade:** the exact inverse (§3.10), proven by E1. The six tables come back empty.
- **Data and locking:** no data step. The upgrade takes `ACCESS EXCLUSIVE` on six unread tables, which is brief. The migration header records both, per §25.2.

## 6. Tasks

Each task is an implementation commit and a records commit, pushed to `origin/phase15/completion`.

### 6.1 <a id="c19-s01-t01"></a>S01-T01: decouple shared ownership from item operations

- **Baseline:** this planning commit.
- **Production changes:**
  - **`domain/item_runtime`:** the intent literal, the new error classes and codes (`ownership_intent_required`, `ownership_token_required`, the stale-side detail), and an `OPERATION_EVENTS` entry for `change_ownership`.
  - **`commands/item_operations`:**
    - `award_item` and `transfer_in_context` take keyword-only `ownership` (no default) and `expected_ownership` (§3.3–§3.4);
    - the ownership row is locked and checked only when needed (§3.6);
    - `_write_state` is not called by the new ownership-only command;
    - new `change_item_ownership`.
  - **`commands/items._transfer_item_possession_impl` and its wrapper:** `ownership` and the required token (R2).
  - **`commands/event_corrections`:** `item_ownership` reversibility and compensation keyed on the ownership token; atomic mixed correction (§3.7). Mechanical item components keep the item token, still timeline-keyed in this task.
  - **`api/item_authoring.py`:** `AwardRequest.ownership` and the ownership token; the `…/ownership` route; audit per family (R9).
  - **`api/items.py`:** the transfer request.
  - **Views:** `queries/item_authoring` and `queries/inventory` gain `ownership_last_event_id`.
  - **Revision 163.**
  - **Portal:** `types/items.ts`, `AwardItemSection.tsx` (required choice), `ItemPlaySections.tsx`, `useItemDrafts.ts`, `useItemOperation.tsx`, with their tests.
- **Inventories:**
  - the route inventories (§2.8);
  - `alembic check`;
  - the event-type pins;
  - the effect registry coverage, unchanged (no new component).
- **Tests:**
  - new `tests/database/test_item_ownership_decoupling.py` (O1–O7);
  - portal tests (O8);
  - existing item tests adapted to pass `ownership` and tokens explicitly, each listed.
- **Acceptance:**
  - **O1. Intent required (T51).**
    - Award and transfer without `ownership` are 422 `ownership_intent_required` and write nothing (no event, effect, audit or idempotency completion).
    - A unit test proves the command keywords have no default.
    - An unknown intent value is 422.
  - **O2. `unchanged`.** An award, and a transfer between holders, with `unchanged`: the ownership row, its token and its absence of a row are byte-identical, and no `item_ownership` effect exists.
  - **O3. Mixed tokens (T50).** With `assign_to_holder`:
    - a missing ownership token is 422 `ownership_token_required`;
    - a stale ownership token (another event changed ownership) is 409 with side `ownership`, and nothing is written;
    - a stale item token is 409 with side `campaign_item`;
    - both fresh: one event carrying both effects, two audit rows, and the ownership token now names the event;
    - a container or location destination with `assign_to_holder` is 422.
  - **O4. `change_item_ownership` (T37).**
    - **Writes:** one `item_ownership_changed` event at the clock time or an explicit one, and one `item_ownership` effect.
    - **Leaves unchanged:** item state, possession, attunement and the item token are byte-identical, and a later mechanical operation with the earlier item token succeeds.
    - **Ownership values:** `null` owner records unowned; the same owner is 409; a stale ownership token is 409; an owner that is not a published character or organization of the world is 400.
    - **Refusals:** a member without `canon.edit` gets today's refusal, with no effect.
  - **O5. Corrections.**
    - The ownership effect of an award is reversible while the ownership token names it. After a later `change_item_ownership`, the award's correction is refused (`state_changed`) and nothing is reversed, including its mechanical effects.
    - Correcting a `change_item_ownership` event restores the previous owner, or deletes a row the event created, and sets the token to the correcting event.
    - A mechanical-only event stays correctable after an ownership change.
  - **O6. Replay.**
    - A keyed replay of an `assign_to_holder` award returns the original receipt and writes nothing.
    - The same key with a different intent or ownership token is today's 409 key-reuse refusal.
  - **O7. Disclosure (C16).**
    - The `change_item_ownership` event is visible to a second campaign B on the timeline (shared narrative), and its effect carries no attribution.
    - An `assign_to_holder` award from A is visible to B with only its ownership effect, and B's preview is 404.
  - **O8. Portal.**
    - `AwardItemSection` cannot submit without an ownership choice, and sends `ownership`, plus the ownership token when assigning.
    - `ItemPlaySections` sends `ownership` instead of `set_owner` and `transfer_ownership`.
    - A stale-side 409 shows the existing stale-write recovery.
    - vitest passes for the changed files.
  - **O9. Views.** The authoring and full inventory views return `ownership_last_event_id`, and `inventory_only` does not.
- **Probes:**
  1. `AwardRequest.ownership` defaults to `"unchanged"` → O1 fails;
  2. skip the ownership-token comparison → O3's stale-ownership case fails;
  3. make `item_ownership` reversibility read the item token → O5's first case fails;
  4. `change_item_ownership` calls `_write_state` → O4's byte-identity fails.
- **Permitted adaptations:**
  - existing item tests pass `ownership`, the ownership token and the transfer token explicitly, each listed with its old implicit value;
  - audit-row counts for mixed operations go from one to two;
  - the route inventory pins.

  No other assertion is weakened or removed.

### 6.2 <a id="c19-s01-t02"></a>S01-T02: switch item state, possession and attunement to the route campaign's rows

- **Baseline:** the commit recording Luna's S01-T01 review.
- **Production changes:**
  - **`commands/item_operations`:**
    - `_load` reads and locks the route campaign's rows (`ctx.campaign_id`, now required);
    - `_write_state`, `_write_place`, `attune_item` and `end_item_attunement` write campaign rows, with `campaign_id` and `timeline_id` from the campaign;
    - `_check_destination` walks campaign possession;
    - advisory keys (R5); the attunement count by campaign; ED-12 (§3.5).
  - **`commands/event_corrections`:** mechanical item reversibility and compensation by the origin (route) campaign (§3.7).
  - **Readers** (§2.3): `queries/inventory`, `queries/item_authoring`, `queries/world_explorer.get_item_view` and `item_instance_in_context` (R7). Each takes the route campaign from the caller's `AccessContext`.
  - **Audit table names** (R9).
  - **Docstrings** that describe the single timeline token.
  - **`scripts/setup_phase13c_dev_data.py`** (R8).
- **Inventories:**
  - the staging guard is deleted, its contract having ended;
  - the consolidated guard is added, and the two family guards are deleted (R11);
  - DATABASE_CONVENTIONS §13.6 and DATABASE_MODEL notes.
- **Tests:**
  - new `tests/database/test_item_state_campaign_isolation.py` (I1–I9);
  - new campaign factories `make_campaign_item_state`, `make_campaign_inventory_entry` and `make_campaign_item_attunement(connection, campaign_id, …)`, deriving `timeline_id`;
  - existing item tests switched to them where they test current behavior, each listed;
  - the legacy factories stay until S02-T01, used only by I2;
  - every multi-campaign fixture pins each campaign's ruleset version explicitly (C18 §10.13 lesson).
- **Acceptance:**
  - **I1. Same-timeline independence (T34, T36).** A and B share timeline T, character K and item X, each pinned to one version.
    - A awards X to K, equips, consumes, damages and attunes it.
    - B's views (GM full inventory, player `inventory_only`, authoring view, World Explorer item) show X unheld with defaults and unattuned, with campaign token `null`.
    - B awards X to another character with `unchanged`, without being stale and without waiting on A's state.
    - A's rows are byte-identical after every B write, and the reverse.
    - Each event is attributed to its own campaign.
  - **I2. Legacy rows are inert.**
    - Legacy `item_state`, possession and open attunement rows for X on T, seeded with the legacy factories (no write block exists for G3), are never read.
    - A's first operation is a real change from defaults, and the legacy rows are byte-identical after I1–I6.
  - **I3. Token independence (R19-11).**
    - B's operations and a shared `change_item_ownership` never make A's item token stale.
    - A's mechanical operation with A's token succeeds after them.
  - **I4. Attunement limit per (campaign, character) (T34).**
    - K attuned to three items in A: a fourth in A is refused, and attuning in B succeeds.
    - **Race:** with two items attuned in A, two concurrent attunes in A for K are observed one waiting on the other's advisory lock. Exactly one succeeds and the other is refused (`attunement_not_allowed`).
    - Concurrent attunes of K in A and B do not wait on each other.
  - **I5. Containment per campaign.**
    - Placing X inside container Y in A while B has Y inside X is allowed.
    - A loop within one campaign is refused, as today.
  - **I6. ED-12.**
    - In C, pinned to a version other than X's definition: attune is 400 `item_definition_version_mismatch` and writes nothing.
    - In C: award, transfer, equip, consume, damage, repair, destroy and end attunement succeed.
  - **I7. Corrections (T65).**
    - Correcting A's item event restores A's rows only.
    - B's preview, void and correct of A's event are 404.
    - The ADR R19-11 regression and its variant (§3.7) pass with campaign rows.
    - Ending K's attunement in A leaves B's attunement row, limit count and events unchanged.
  - **I8. Readers and non-disclosure.**
    - Character inventory (both tiers), party inventory, authoring list and view, and World Explorer item detail each answer from the route campaign only.
    - `origin_notes` follows R7: B sees A's notes only when B has its own row for X, or ownership exists on T.
    - A caller without access gets today's answer, whether or not A has state.
  - **I9. Replay, audit and the development data.**
    - A keyed replay writes nothing.
    - Audit rows name `campaign_item_state` and `campaign_inventory_entries`.
    - The development-data script's tests pass, with the held item possessed by A's character in A and the loose item placed.
    - The consolidated guard passes.
- **Probes:**
  1. `_load` keyed by `timeline_id` → I1's B case fails;
  2. the attunement count without the campaign predicate → I4's B attune fails;
  3. remove the ED-12 check → I6 fails on the code;
  4. reference `campaign.item_state` from `queries/inventory.py` → the consolidated guard fails;
  5. correction reversibility reads the token without the campaign predicate → I7's variant or I1's correction case fails.
- **Permitted adaptations:**
  - factory switches in existing tests, each listed;
  - audit table names;
  - the staging and family guards replaced (R11).

  No other assertion is weakened or removed.

### 6.3 <a id="c19-s02-t01"></a>S02-T01: remove the retired timeline state (revision 164)

- **Baseline:** the commit recording Luna's S01-T02 and combined S01 review, with OD-C19-1 recorded in §4.2.
- **Spike first, on a throwaway database at 163, recorded before 164 is written:**
  - **E0. Catalog inventory** for the six tables:
    - triggers and their functions;
    - inbound and outbound foreign keys;
    - dependent views, rules and policies;
    - grants and sequences;
    - every `pg_proc` whose `prosrc` names a retired table.
    - Classify each function as legacy-only (drop), shared (keep) or reads-retired-in-body (rewrite).
    - **Stop if any inbound reference or dependent view exists.**
  - **E1. DDL pin.** A normalized schema-only dump of the six tables and every classified function at 163. After writing 164: upgrade, downgrade to 163, dump again. The diff must be empty.
  - **E2. Rows present.** With a seeded row in each retired table, the upgrade (OD-C19-1 option (b)) succeeds, drops the six tables with their rows, and changes no other object; events, effects, attributions, audit rows and receipts are untouched. (Originally: a row makes the upgrade behave as OD-C19-1 records, under the then-recommended option (a).)
  - **E3. Round trip.** `downgrade base` and `upgrade head` succeed.
- **Production changes:**
  - revision 164;
  - `persistence/tables` definitions and exports for the six tables;
  - `commands/entity_lifecycle` reference-map entries;
  - `COLUMN_CLASSES` entries;
  - scripts-guard table lists;
  - documentation (§3.11).
- **Test changes, each listed with a rubric line** (exposure 0 at head: no table, no caller):
  - **Removed:**
    - the revision 161 and 162 write-block test files and their probes' targets;
    - `legacy_*_fixture_write`;
    - the legacy factories;
    - the legacy-inertness cases (C17 K-series, C18 K2 and R2, C19 I2);
    - `test_character_timeline_state.py`'s legacy-table cases;
    - legacy branches in `test_world_ruleset_dependency_and_concurrency.py`;
    - legacy entries in `MANAGED_TABLES`, schema-documentation and reference-classification expectations.
  - **For each removal, name the surviving assertion that still covers the live rule:** isolation, version, attribution and the campaign-table V2 branch.
  - **New:** `tests/database/test_retired_state_removal_migration.py` (D1–D4).
- **Test-selection rule** (C17 §10.15–§10.16 lesson): run every test file that, at the baseline, names any of the six tables, the 161 or 162 objects, or a removed helper. Compute the list by search at the baseline and record it.
- **Acceptance:**
  - **D1. Head schema.**
    - None of the six tables exists.
    - No function body names one (catalog scan).
    - No trigger references a dropped function.
    - `alembic check` is clean.
  - **D2. Downgrade.**
    - E1's diff is empty.
    - At 163 the recreated tables carry revisions 161's and 162's triggers, enabled.
    - `upgrade head` again succeeds.
  - **D3. Rows present.** As OD-C19-1 records, option (b): a seeded row in each retired table does not stop the upgrade, there is no reset-procedure message, the six tables are gone afterwards, and the downgrade recreates them empty. (Superseded text: under (a), a seeded row makes the upgrade fail with the reset-procedure message, and every table and function is unchanged.)
  - **D4. Live rules intact.**
    - V2 still refuses removing a world's allowed ruleset version that a campaign condition or resource row uses.
    - The world checks on `campaign_character_state`, `campaign_item_state` and `campaign_inventory_entries` still refuse a cross-world row.
    - The C15 schema files for the campaign tables pass.
  - **D5. Code.**
    - The consolidated guard has no allowance left.
    - `test_persistence_tables_package`, role grants, classification, reference classification and schema documentation pass.
  - **D6. Selection.** Every file in the recorded selection passes, or each failure is recorded and resolved within scope.
- **Probes:**
  1. keep one legacy `EXISTS` branch in the rewritten guard → D1's body scan fails;
  2. omit one index or trigger from the downgrade DDL → D2's diff fails;
  3. drop a shared function → D4 fails (or the upgrade fails);
  4. remove the precondition → D3 fails.
- **Permitted adaptations:** only the listed removals and reductions, which are authorized by A-2 for retired storage. No assertion about live behavior is weakened.

### 6.4 <a id="c19-s02-t02"></a>S02-T02: cross-surface isolation acceptance (test-only)

- **Baseline:** the commit recording Luna's S02-T01 review.
- **New** `tests/scenario/test_item_state_campaign_isolation_flow.py`, through the API only. Fixture: campaigns A and B on timeline T, each pinned explicitly; C on a branch of T; shared character K, a player of K in A, and items X and Y.
  - **A1. Routine mechanics and campaign scope (T36, T38).**
    - A awards X to K with ownership unchanged. Exercise routine equipment, attunement and non-terminal consumption in A. Use quantities that leave X live.
    - Compare A and B's route-scoped rows, stale mechanical token behavior, A's authorized player projection and refusal to read A's private effects from B. A's and B's balances may differ. Check the party inventory and verify the shared owner does not change.
    - A missing placement in B's current view documents the interim limitation. Acceptance does not depend on an incompatible second award or a post-destruction operation succeeding on the same timeline.
  - **A2. Shared ownership (T37, T39 part).**
    - A's GM changes X's owner to K. B's authorized authoring view shows the new owner and the current possession rows are untouched.
    - A's player is refused on ownership, award and transfer, with no event.
  - **A3. Mixed correction and replay.** Exercise origin-campaign compensation, atomic stale-ownership refusal after a later shared owner change, and keyed replay. A sibling's routine mechanical write must not stale the origin token. Keep the previously executed R19-11 possession variant as evidence of the interim implementation.
  - **A4. Different-timeline control.** Show C's current mechanics and ownership writes do not modify T's rows. The existing absence of inherited item mechanics describes the Phase 15 implementation. Material inheritance belongs to P16.
- **Probe:** the inventory view's state join without the campaign predicate → A1 fails.
- **Also run:** the portal item tests, unchanged since S01-T01. **Foundry: not run.** No Foundry file or route it calls changes (§2.7), and CI runs its suite.
- **Its review covers S02 and the checkpoint scope.**

## 7. Testing policy (DEVELOPMENT §11.3)

- **Per task:**
  - the task's new files, the existing files it adapts or names, and the inventories in §2.8 it touches;
  - `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`;
  - `alembic check` on a throwaway database for S01-T01 and S02-T01;
  - the documentation checker and `git diff --check`;
  - portal vitest for S01-T01;
  - the listed probes, each restored byte-identically, with its hash recorded.
- **Races:** observe the wait; never sleep (I4).
- **Not in a task:** a local full suite, broad duplicate runs, harness or timing work. Record any failure and its single permitted rerun separately.
- **Checkpoint:**
  - one C19 PR after S02-T02's review;
  - complete passing CI on the exact final head, plus the checks CI omits (the documentation checker, the PR-range `git diff --check`, `uv lock --check`), recorded;
  - changed-module coverage recorded for the owner, with its revision, scope and any failed run kept as such. No threshold binds.
- **Not PR gates, and not development prerequisites (A-2):** a per-family recovery drill and an activation event. Backup and restore of the release schema is verified at Phase 17 ([restore](work-register.md#restore)).

## 8. Register, policy reconciliation, dependencies, lessons and stop conditions

### 8.1 Reconciliation in this planning commit

- **Register:**
  - C19: Planned, with the "?" separator corrected to "·".
  - S01 retitled "Decouple ownership and switch item readers and writers to campaign state" (was ~~"Read items and inventory in compatibility mode"~~, IF-C19-10) and decomposed into T01–T02.
  - S02 retitled "Remove retired timeline state and prove isolation" (was ~~"Switch items and inventory writers"~~) and decomposed into T01–T02.
  - Criteria rows keep their struck history.
- **Rules foundations:** T68 marked withdrawn under A-1, and C19 pointers added. The A-2 reconciliation itself is recorded in §8.2.
- **C15 plan:** §8.2's assignment of restore drills to g1/g2/g3-live gains a dated A-2 note.

### 8.2 Pre-release policy (A-2) reconciliation, recorded once here and in C18 §10.15

| Document | Change (dated 2026-12-08, originals kept) |
|---|---|
| [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) | Status entry and new §4.10 **Amendment A-2**; §3.2's "legacy tables are retained" and §3.8 item 7's "never dropped in Phase 15" marked superseded; §3.9 legacy-table rows annotated |
| [Rules foundations](rules-foundations.md) | A dated A-2 entry after A-1; the P03-S list's "g1/g2/g3-live" recovery checks, T55, T62, T69 and the Phase 17 notes annotated |
| [Roadmap §17.3](roadmap.md#173-production-packaging) | The backup bullet annotated: one consolidated release verification |
| [DATABASE_CONVENTIONS §25.5](../DATABASE_CONVENTIONS.md#255-backward-compatibility) | A-2 note: before Phase 17, steps 2–3 are not required, and step 5 may follow once nothing reads the old structure |
| [C17 plan](p15-c17-character-core-cutover-plan.md) | Status note; §8.5 activation marked withdrawn as a development prerequisite; g1-live records untouched |
| [C18 plan](p15-c18-conditions-resources-cutover-plan.md) | §10.15 merge record; §8.4 g2-live and §8.5 activation marked **withdrawn, not passed** |
| Register | C18 merged; g2-live and g3-live withdrawn, not passed; g1-live and g4-live results preserved; actor-s, C20-S02, C20-S03 and restore prerequisites and actions updated; C17's activation note |

### 8.3 Dependencies

| Item | Needs | Does not need |
|---|---|---|
| S01-T01 | This planning commit | Any drill, activation or owner decision |
| S01-T02 | S01-T01's review | — |
| S02-T01 | S01's combined review; OD-C19-1 | Operations on the owner's databases |
| S02-T02 | S02-T01's review | — |
| C19 PR and merge | Every task review; exact-head CI | g3-live (withdrawn) |
| C20-S03 (controller equipment and attunement) | C19 merged | g3-live (withdrawn) |
| actor-s | C19 merged; g1-live and g4-live as recorded | g2-live or g3-live (withdrawn) |
| The owner upgrading a real database past 164 | The owner's own decision, under OD-C19-1 | Any agent action |

### 8.4 Lessons applied

| Source | Lesson | Where C19 applies it |
|---|---|---|
| C17 §10.1, C18 §8.7 | A family's corrections switch with its rows | §3.7, I7 |
| C17 §10.9–§10.14 | Probes must discriminate the exact rule | Each probe names the case it must fail |
| C17 §10.15–§10.16 | A missed test selection reached checkpoint preparation | S02-T01's selection rule |
| C18 §10.12–§10.14 | A two-campaign fixture relied on default ruleset selection | Explicit version pins in every multi-campaign fixture |
| C18 §10.1 (R7) | The dev script needs the clock before state writes | R8 |
| C17 §10.18 | Planned cases were missed in a drill | The acceptance cases are fixed here; there is no drill (A-2) |

### 8.5 Stop conditions (every task)

Stop and report, changing nothing further, if:
- **State:**
  - HEAD is not the task baseline, or differs from `origin/phase15/completion`, or another writer is active;
  - S02-T01 would start without OD-C19-1 recorded.
- **Data:** the work would read a legacy row from a switched path, or add a fallback, dual-read, inference, conversion, backfill, copy, marker or write block, or create item state implicitly.
- **Scope:**
  - the work would change G1 or G2 behavior, shared location, item identification, controller intents, lineage or copy, or charges;
  - a route, field, status or code would change beyond §3.9;
  - a portal change would be needed outside S01-T01.
- **Migrations:**
  - a merged migration would change;
  - another revision 163 or 164 appears;
  - E0 finds an inbound reference or dependent view;
  - E1's diff is not empty.
- **C16:** a disclosure, attribution or correction-gate rule would change.
- **Environment:** harness work, a local full suite, the owner's servers (8000/5173), port 5433's project, the development database or any non-test database would be needed.

## 9. Prompts

### 9.1 Sonnet implementation prompt (run once per task)

> You are implementing **P15-C19-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md` and `docs/delivery/p15-c19-item-state-cutover-plan.md` (§1–§5, your §6 subsection, §7, §8 and every §10 record so far). Also read ADR 0021 §3.1.1, §3.5, §3.7, §4.9 (A-1) and §4.10 (A-2), the C15 plan §3.2–§3.3, the C16 plan §3.3–§3.6, and the C18 plan §10.12–§10.14.
>
> **Gate.**
> - **Baseline:** the commit named in your §6 subsection (for S01-T01, the C19 planning commit). HEAD must equal it and `origin/phase15/completion`, and the worktree must be clean apart from preserved untracked files such as `.g4-live-ids.json`. Otherwise stop.
> - **S02-T01:** OD-C19-1 must be recorded in plan §4.2; implement the recorded option. Run and record spike E0–E3 on a throwaway database before writing revision 164, and stop if E0 finds an inbound reference or E1's diff is not empty.
> - Check `git log` and running processes for another active writer before starting and before each commit. Never run `uv run --python X` in the main checkout.
>
> **Implement your §6 task exactly as planned.**
> - **Scope:** only the files and behavior your subsection names. No G1 or G2 behavior change, no shared-location, identification, controller, lineage, copy or charges work, and no route or payload change beyond §3.9. Keep the §3.6 lock order.
> - **Data:** A-1 and A-2. No legacy-row read, fallback, conversion, backfill, inference, write block or implicit creation. Do not modify merged migrations. Tests run only on per-session or throwaway databases. Never touch the development database, the owner's servers (8000/5173), port 5433's project or any other database, and never run a migration, reset or restore against them.
> - **Tests:**
>   - Implement the acceptance cases and probes. Restore each probed file byte-identically and record its hash.
>   - Make only the permitted adaptations and removals, each listed with a test-grading line.
>   - Pin every campaign's ruleset version explicitly in multi-campaign fixtures.
>   - Run §7's checks; in S02-T01, apply the test-selection rule.
>   - Observe waits in race tests; never sleep.
>   - No local full suite, broad reruns or harness work.
> - **Commits:** an implementation commit and a records commit, each pushed to `origin/phase15/completion`, ending with the co-author line. Never open a PR or merge. In the records commit, add a dated §10 subsection: baseline and implementation SHAs; every command with pass and fail counts; probes and hashes; spike results (S02-T01); failures and reruns kept separate; adaptations and removals; deviations; open items. Set the register row to "⟨task⟩ ready for Luna".
>
> Stop on any §8.5 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items.

### 9.2 Luna review prompt (run once per task; S01-T02's review also covers S01 combined, and S02-T02's covers S02 and the checkpoint scope)

> Review **P15-C19-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the records HEAD Sonnet reported. Read `docs/delivery/p15-c19-item-state-cutover-plan.md` (§1–§8 and the §10 records), ADR 0021 §3.1.1, §3.5, §3.7, §4.9 and §4.10, the C16 plan §3.3–§3.6, and DEVELOPMENT §11.3.
>
> 1. **Ancestry.** Baseline → implementation → records; clean worktree apart from preserved untracked files; HEAD equals origin; no concurrent writer.
> 2. **Scope.** Only the planned files changed. No G1 or G2 behavior, shared-location, identification, controller, lineage or copy change. Routes and payloads change only as §3.9 allows. Lock order as §3.6.
> 3. **Contract.**
>    - S01-T01: intent required with no default; split tokens, with the stale side named; `change_item_ownership` writes ownership only; ownership corrections on the ownership token; mixed atomicity; portal choice.
>    - S01-T02: route-campaign keying everywhere; no legacy or other-campaign read; §3.2 missing state; per-campaign locks and limit; ED-12; corrections by origin campaign; R7.
>    - S02-T01: confirm E0–E3, rerun E1's diff and D3 yourself, check that no shared function was dropped and that the guard rewrite keeps every campaign branch, and confirm the selection rule and that each removal names its surviving coverage.
> 4. **Policy.** A-1 and A-2: no conversion, fallback, write block or retention; no operation on any non-test database.
> 5. **Tests.** Run the task's files and the existing files it names. Judge each adaptation and removal against the rubric. Rerun at least one probe yourself.
>
> Record a verdict (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED, with scored findings) as a dated §10 subsection, update the register row, and commit and push the record. Do not fix code, open a PR, merge, reset or touch any non-test database.

## 10. Records

### 10.1 S01-T01 implementation (Sonnet, 2026-12-08, ready for Luna's review)

**Status: ready for Luna, not passed.** S01-T01 only; S01-T02, S02 and the checkpoint are untouched.

**Ancestry.** Baseline (the C19 planning commit) `1e2354cfc4eafbb110d3c7b0e4dbce6f7a2c45cf` = `origin/phase15/completion`, clean apart from the preserved untracked `.g4-live-ids.json` (never staged), no other writer (checked before starting and before each commit). Implementation commit `19217053400f386a0f1a110ef4b989c30f56b5f3` (43 files), pushed. This records commit follows it; its own SHA is the HEAD Luna reviews. The same records commit also carries the OD-C19-1 decision (§4.2), recorded on the owner's instruction during this task; S01-T01's scope and sequence are unchanged.

**What was built (plan §6.1).**
- **Intent:** `ownership` (`unchanged` or `assign_to_holder`) is keyword-only with no default on `award_item`, `transfer_in_context`, `_transfer_item_possession_impl` and `transfer_item_possession`. A missing value is 422 `ownership_intent_required`, raised in the route before any reservation or write; `set_owner` and `transfer_ownership` are gone.
- **Ownership token:** request `expected_ownership_event_id` (required, as the key, for `assign_to_holder`: 422 `ownership_token_required`), view `ownership_last_event_id` (authoring view and full character inventory row only), 409 `stale_write` with `error.detail.side` `campaign_item` or `ownership`. Both tokens are compared under the locks. A holder who already owns writes no ownership effect, but the token is still checked.
- **Transfer token required** (R2): `UNSET` remains only as "ownership token not supplied".
- **`change_item_ownership`** and `POST /campaigns/{id}/items/{item}/ownership` (R3): one `item_ownership_changed` event, one `item_ownership` effect, the row upsert, no state/possession/attunement/token write, no `_write_state`. Same owner is 409 `item_operation_invalid`; a non-character, non-organization owner is 400 `item_destination_invalid`. Revision `163_item_ownership_event_type` seeds the event type.
- **Corrections:** an `item_ownership` effect is reversible while `item_ownership.last_event_id` names the event; mechanical components keep the item token; a mixed event is still corrected atomically by `can_correct`. Compensation is unchanged (it already set the token to the correcting event or deleted the row).
- **Audit (R9):** a mechanical or mixed operation writes its existing row, plus a second row on `item_ownership` when an ownership row was written; `change_item_ownership` writes one row on `item_ownership`.
- **Lock order (§3.6):** the ownership row (`FOR UPDATE`, only when checked or written) is now taken before the item-state, possession and attunement rows; the item instance lock still comes first.
- **Route inventories:** the R01 manifest, pending-routes file and count pins (the route is a finalized `operation_scope` route), docs (`world-and-authoring.md` route table, ACCESS_CONTROL, ENTITY_LIFECYCLE). The world-gate registry and the scenario route manifest needed no edit (their tests derive from the route table and pass).
- **Portal:** `AwardItemSection` has a required, unselected-by-default ownership choice; `ItemPlaySections` sends `ownership` (placing sends `unchanged`); `useItemOperation` adds the ownership token when assigning; types updated.

**Tests added.** `tests/database/test_item_ownership_decoupling.py` (19 tests: O1 3, O2 1, O3 4, O4 4, O5 3, O6 2, O7 2; O9's authoring view and full inventory row are asserted there and in the withheld-key list of `test_api_characters_inventory_only`), `tests/unit/test_item_ownership_intent_signature.py` (7), `tests/database/test_item_ownership_event_type_migration.py` (2: round trip with `alembic check` at head, and the downgrade refusal with an event present), portal O8 cases in `AwardItemSection.test.tsx` and `ItemWorkspace.test.tsx`. Multi-campaign cases (O7) use the existing two-campaign fixture, which pins campaign B's ruleset version explicitly; no new campaign is created without a pin.

**Commands, results (all counts are final results of the stated command).**

| Command | Result |
|---|---|
| `uv run ruff format --check`, `ruff check`, `mypy src` | clean; 1115 files formatted; mypy 321 source files |
| `uv lock --check` | clean (54 packages) |
| documentation checker (`scripts/check_documentation.py`) | clean |
| `git diff --check` (with `core.whitespace=cr-at-eol`) | clean (plain mode flags only the CRLF-in-index `api/errors.py` lines, as for every edit of that file) |
| New files: decoupling + signature + migration | 28 passed |
| Selection run (`s01t01_selection`: the §2.8 item files, inventory files, effect/origin files, state-target guards, staged item schema, shared inventories, the R01 operation/route files, scenario `test_item_commands` and `test_phase15_completion_flow`, and all of `tests/unit`) | **2704 passed, 1 failed** (569 s) |
| `alembic check` | clean, run at head on a throwaway database inside the revision 163 migration test |
| Portal `vitest run` (PowerShell, `C:\` path): `AwardItemSection.test`, `components/items`, `ItemPages.test`, `App.itemsNavigation.test`, `InventoryPanels.test`, `itemState.test` | 7 files, 132 passed |
| Portal `tsc -b`, `eslint` on the changed files | clean |

**The one failure of the selection run (kept separate).** `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production` fails because the machine's gitignored `.env` holds a `*.trycloudflare.com` allowed origin that the test does not expect. It reads no code this task changed, fails alone in isolation the same way, and CI has no `.env`. It was not fixed or retried into a pass; it is environment-dependent and unrelated.

**Failure history, kept (each from my own work, none hidden).**
1. First test run after revision 163 was written: the upgrade failed (`value too long for type character varying(32)`), which is D1 below.
2. First affected-set run after the production change, before any adaptation (9 existing files): **41 failed, 91 passed** (62 s). Every failure was the intended contract change (a missing intent, a missing transfer token, an audit count, or an old signature).
3. After adapting: **1 failed, 131 passed**: `test_a_correction_is_refused_once_the_item_has_moved_on`, whose preview now has the ownership effect reversible on its own token; adapted (A3).
4. `tests/r01_manifest` regeneration: the committed-manifest test failed until the manifest and pending-routes file were regenerated; then nine count pins failed until adapted (A9).
5. First run of the new O1 test: failed because my test created a character after taking its snapshot (the creation wrote receipts); fixed in the test.
6. An unrelated unit test, `test_gate_arrival_deadline::test_a_nested_session_leaves_its_outer_sessions_hooks_in_place`, failed once in a `-x` run that selected unit tests by name (a garbage-collection timing probe, nothing to do with items). It passed in the full `tests/unit` run inside the selection run. Not investigated further; not rerun separately.

**Probes (each restored byte-identically; SHA-256 before and after the probe are equal).** Run against `test_item_ownership_decoupling.py`.

| # | Probe | Result (the planned case in bold) | File SHA-256 |
|---|---|---|---|
| 1 | `AwardRequest.ownership` defaults to `"unchanged"` | **O1 fails** (1 failed, 18 passed) | `api/item_authoring.py` `325a7522efe571fd4a15789051e15e306a46c7f9dafbc18ab70c9168759b115e` |
| 2 | Skip the ownership-token comparison | **O3 stale-ownership fails**, also O3 already-owns and O4 stale (3 failed) | `commands/item_operations.py` `15c4995555ec2f485a40879ebf54fc719e417d317d6ac59f77a05935f567116d` |
| 3 | `item_ownership` reversibility reads the item token | **O5 first case fails**, and O5 second (2 failed) | `commands/event_corrections.py` `040c381a562eedac5a996c878a9f97ab2dd308b6f0e65e4e4498192c06643bd1` |
| 4 | `change_item_ownership` calls `_write_state` | **O4 byte-identity fails** among 9 failures (O2, O3, O4 x3, O5 x3, O7), the broad failure being the probe's own side effects | same as probe 2 |

**Adaptations to existing tests (plan §6.1 "Permitted adaptations"), each with a grading line (exposure + consequence + additional evidence = total, action).**
- **A1 `test_api_item_runtime.py` helpers:** an award sent no intent (old implicit `set_owner=true`) and a transfer none (old `transfer_ownership=false`); they now send `assign_to_holder` with the ownership token read from the view, and `unchanged`. The same helper serves `test_api_item_corrections`, `test_effect_attribution_writers` and `test_event_origin_corrections`. 3+2+0 = 5, keep unchanged coverage at the cheapest layer: the helper change preserves every old assertion.
- **A2 `test_api_item_runtime.py` audit counts:** `award_item` audit rows 1 to 2 (two assertions, including the replay test; R9, the plan's listed adaptation). 2+1+1 = 4.
- **A3 `test_api_item_runtime.py::..._without_a_token_for_adapters` (renamed `..._and_the_token_is_required`):** the old step posted a transfer with the token omitted and expected it to be unchecked and succeed (the retired adapter path, IF-C19-7); it now asserts 422 and that nothing moved, then picks the item up with the token. 3+2+3 = 8, keep: the new assertion is the R2 contract.
- **A4 `test_api_items.py` (10 transfer request bodies):** gain `expected_last_event_id: null` and `ownership: "unchanged"` (old implicit: token omitted and unchecked, ownership unchanged). 2+1+0 = 3, keep (inputs only).
- **A5 `test_api_item_corrections.py::test_a_correction_is_refused_once_the_item_has_moved_on`:** the preview's reasons were all `state_changed`; now the ownership effect has no reason (its own token is unchanged) and the mechanical effects are `state_changed`, with the whole correction still refused. 3+3+2 = 8, keep, and O5 adds the opposite case.
- **A6 `test_item_runtime_concurrency.py`:** the award fixture assigns the owner explicitly with a token read in the racer's transaction (old default `set_owner=true`), and the transfer racer states `unchanged`. 2+2+0 = 4, keep: same races, same results.
- **A7 `test_state_target_guards.py` (`item_holder`):** `expected_last_event_id=None`, `ownership="unchanged"` added. 2+1+0 = 3, inputs only.
- **A8 `tests/scenario/test_item_commands.py`:** calls pass the token and intent (`None`/`unchanged`, then the first event for the second call). One assertion **changed**, not just its inputs: `test_two_concurrent_first_placements_for_the_same_item_serialize` used to expect two clean sequential writes (both with the token omitted); under R2 both racers read "no state yet", so the serialized loser is a `StaleWriteError`, and the test now asserts exactly one winner, one stale refusal, one inventory row and one `item_transferred` event (was two). The property it protects (no unique violation on the inventory entry) is kept. 3+3+2 = 8.
- **A9 R01 pins:** the manifest and pending-routes file regenerated; counts 196 to 197 finalized (e2, e4, pending-routes, s5e6), deferred 131 to 132 (e1, e2, o2) and 133 to 134, post-write families 158 to 159, S4 inventory 54 to 55 (test renamed `..._resolves_to_55_handlers`), `operation_scope` 54 to 55. 1+1+0 = 2, mechanical inventory pins; each carries a note naming this task.
- **A10 `tests/scenario/test_phase15_completion_flow.py`:** the award sends `assign_to_holder` with the token (old implicit owner assignment; its next assertion expects an owner). 3+2+0 = 5.
- **A11 `test_api_characters_inventory_only.py`:** `ownership_last_event_id` added to the withheld-key list (a strengthening, not a weakening; O9's restricted half). 3+3+3 = 9.
- **A12 portal `ItemWorkspace.test.tsx` and `AwardItemSection.test.tsx`:** request bodies now carry `ownership` (and the ownership token when assigning) instead of `set_owner`/`transfer_ownership`; the place bodies carry `ownership: "unchanged"`; lost-answer retry tests choose an ownership first. New cases: no default choice, intent without a token when `unchanged`, and the stale-ownership 409 showing the ordinary Load latest recovery. 3+2+2 = 7.

No assertion was removed, and the only changed assertion with new semantics is A8 and A3 (both required by R2).

**Deviations (each a change from the plan as written).**
- **D1. Revision id.** `163_item_ownership_event_type`, not `163_item_ownership_change_event_type` (36 characters exceeds `alembic_version.version_num varchar(32)`); the migration test asserts the length. Plan §5.1 now says so.
- **D2. `error.detail`.** The plan's `detail.side` needed a field on the error envelope. `SafeMessageError` gained a fixed, type-level `safe_detail` (never built from input, like `safe_message`), and the safe-message handler returns it as `error.detail`. Used only by the two new stale classes; every other error is unchanged. This touches `domain/errors.py` and `api/errors.py`, which §6.1 does not list.
- **D3. Request models.** `AwardRequest.ownership` and the transfer's are typed `Literal | None = None` so a missing value reaches the route as 422 `ownership_intent_required` (a bare required field would be a generic 422); the check runs before the idempotency reservation. The command parameters themselves have no default.
- **D4. Second audit row** is written only when an ownership row was actually written (a holder who already owns writes none).
- **D5.** The party inventory rows keep their current fields (§3.9 names the authoring view and the full character inventory).
- **D6. OD-C19-1** recorded in this records commit (§4.2, register), on the owner's mid-task instruction.

**Open items.**
1. **Destroyed items.** `change_item_ownership` follows §3.4 literally (its lock list excludes the mechanical rows), so it does not refuse a destroyed item; the rule "a destroyed item takes no further operation" is not applied to it. Luna to confirm.
2. **Revision 164's id** is 44 characters (D1) and must be shortened in S02-T01.
3. **No race test for the ownership lock.** The plan lists none for S01-T01; I did not add one, and nothing here claims the ownership-row lock order is exercised under contention.
4. Not run, by plan: Foundry (no item route is called), a local full suite, any harness work. No migration, reset or restore ran against any database except per-session or throwaway test databases.
5. Still pending, unchanged: OD-C17-2, owner acceptance, and S01-T02 (which waits for Luna's review).

### 10.2 Independent review of S01-T01 (Codex, 2026-12-08)

**Verdict: CHANGES REQUIRED.** One required request-ordering behavior is not met; S01-T02 must wait for a correction and a fresh independent review. No production code was changed in this review.

**Starting state and preservation.** Baseline `1e2354cfc4eafbb110d3c7b0e4dbce6f7a2c45cf` is an ancestor of implementation `19217053400f386a0f1a110ef4b989c30f56b5f3`, which is an ancestor of records `6cff410f675b79da3d4fce72aafa769fe76903b4`, which is an ancestor of expected HEAD `140a2d5194dbf542e000d0aacfee4f277634a452`. HEAD equals `origin/phase15/completion`. The worktree began with only `.g4-live-ids.json` untracked; it was not modified or staged (SHA-256 `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`). Two other registered worktrees were clean and on unrelated branches; no concurrent writer was found.

**Contract review.** The implementation and plan §3.3–§3.9, ADR 0021 §3.1.1, §3.5, §3.7, §4.9–§4.10, C15 §3.2–§3.3, C16 §3.3–§3.6, DEVELOPMENT §6.1/§10.1/§11.3 and the current grading rubrics were reviewed. Ownership intent is explicit, has no command defaults and does not change on mechanical-only operations. The ownership and mechanical tokens are read and checked separately; both are checked for mixed writes. The item-instance `FOR UPDATE` lock precedes the optional ownership-row lock and all operations use that same item anchor, so simultaneous first writes do not depend on a nonexistent ownership row lock. Corrections use the ownership token for ownership effects and remain transaction-atomic. Audit rows match the state families actually written. `safe_detail` is a fixed optional field; only the two stale-item subclasses set it, while existing errors serialize with no detail as before. Revision 163's shortened id is valid (29 characters), and its migration test passes. The route is present in the auth registry, R01 manifests and API registry; no issue found with the shortened revision identifier.

**Scored finding.**

- **F1 — Missing ownership-token validation occurs after idempotency lookup/reservation** (`api/item_authoring.py` `_operate` and award route; `api/items.py` transfer route; `commands/item_operations.py` `_validate_intent`). Track: application/API contract. Exposure 2 (ordinary authorized award/transfer); impact 1 (a caller receives replay or key-reuse behavior instead of the required 422); triggerability 2 (repeatable using a keyed request with `ownership="assign_to_holder"` and an omitted token); detection/recovery 0 (visible response, no extra durable business write); blast radius 0 (bounded to request/key): **5/10, Medium**. For item-authoring writes, `_operate` calls `start_campaign_idempotency` before invoking the command; transfer likewise begins idempotency before `_transfer_item_possession_impl` reaches `_validate_intent`. With the defaulted optional request field, omitted and explicit `null` serialize alike, so an omitted-token keyed replay can return a completed receipt without enforcing token presence. The reservation transaction rolls back on a later exception, but that does not repair the replay-order violation. This fails §3.3/§6.1 O3's missing-token-before-reservation requirement and is **blocking for this task's acceptance**, not a data-corruption claim. Bounded correction: reject missing ownership token for `assign_to_holder` in each route before idempotency lookup/reservation; add a keyed replay regression that proves 422 and no additional write, then rerun affected API checks.

**The five implementation deviations (D1–D5) are adjudicated.** D1 (29-character revision id) is necessary and covered by the length/round-trip test. D2 (`safe_detail`) is a compatible, fixed structured extension and does not alter existing error responses. D3 (optional request field to produce the task-specific intent error) is sound for intent, but its accompanying claim that token validation precedes reservation is false and is covered by F1. D4 (second audit row only when ownership was actually written) matches the “actual writes” audit contract and the no-op same-owner case. D5 (no ownership token on party inventory rows) matches §3.9's deliberately narrower named views. D6 is the owner decision record, not an implementation deviation; OD-C19-1(b) is accurately recorded: revision 164 may drop obsolete tables together with their rows, with no empty-table/reset prerequisite. This authorizes migration behavior only; no owner database was accessed.

**Changed assertions and first placement.** A3's formerly tokenless adapter behavior now expects 422 under R2; audit-count changes match R9. In A5, only the ownership component remains reversible after a mechanical event, while the mixed correction is still wholly refused; this is correct under split tokens. A8 changes the prior two-success expectation: both transactions read a null token, the item lock serializes their writes, then the loser correctly gets stale-write. The surviving invariant is one inventory row, one event and no unique violation. The test was independently run and passed; it still proves the intended first-placement serialization guarantee.

**Destroyed-item decision remains unresolved.** `change_item_ownership` does not load mechanical rows, so it can change ownership on a destroyed item. The approved ownership-only contract and §3.6 lock boundary do not expressly state whether destroyed status blocks this legal-ownership correction. Existing mechanical operations use the destroyed guard. No policy has been inferred here; the owner/contract must resolve whether shared ownership change is allowed after destruction before that behavior is treated as settled.

**Ownership-lock race coverage.** No dedicated ownership-row race test exists. This is an Informational coverage gap (0/10 product score), not a material unresolved production concern: the same per-item row lock is taken before checking whether the ownership row exists, serializing ownership-only and mixed writers, including first placement. A separate race test would add evidence of that lock path, but no concrete ordering concern warrants a new timing check for this review.

**Independent verification.** `uv run pytest tests/database/test_item_ownership_decoupling.py tests/database/test_api_item_corrections.py tests/database/test_api_items.py tests/database/test_api_item_runtime.py tests/database/test_item_runtime_concurrency.py tests/unit/test_item_ownership_intent_signature.py`: **63 passed**, one upstream Starlette deprecation warning. This covers O1–O9 plus correction/replay/authorization/runtime and signature behavior. `uv run pytest tests/scenario/test_item_commands.py::test_two_concurrent_first_placements_for_the_same_item_serialize tests/database/test_item_ownership_event_type_migration.py`: **3 passed** (the first-placement race and both revision tests). Portal: `npm test -- --run src/components/AwardItemSection.test.tsx src/components/items/ItemWorkspace.test.tsx`: **65 passed**. The implementation's full targeted-selection result remains **2704 passed / 1 failed**, with the `.env` config failure described in §10.1; earlier adaptation failures remain separate as recorded there. I did not rerun that broad selection or modify `.env`. No mutation probes were rerun because the one acceptance defect is ordering-specific and the existing probes do not discriminate it. No local full suite, database migration against a non-test database, recovery/activation gate, Foundry run, PR, merge, reset or deployment was performed.

**Verification limits.** This review did not independently rerun ruff, mypy, lock checks, documentation checker, or changed-module coverage; the executable-code checks recorded by the implementation remain at their original revision. The review record itself requires documentation validation and whitespace checking before commit. The targeted tests do not include a regression for the missing-token keyed replay path. The implementation's earlier full-unit-inclusive selection is recorded as out of scope for the task and was not repeated.

**S01-T02 may not start** until F1 is corrected and this task passes a new independent review. OD-C19-1 remains recorded as option (b); no owner-database access is authorized or was attempted.

### 10.3 S01-T01 correction of F1 (Sonnet, 2026-12-08, corrected, pending Luna's confirmation)

**Status.** F1 (§10.2, 5/10 Medium) is corrected and awaits Luna's confirmation. **S01-T01 remains CHANGES REQUIRED** until a fresh independent review; S01-T02 may not start. The original verdict, the F1 score, the §10.1 results (including 2704 passed / 1 failed and the adaptation failures) and the §10.2 verification are unchanged above.

**Gate.** Baseline `88a7d5e5f1dd09091063e96b564634aa08f9c257`, equal to `origin/phase15/completion`; tracked files clean; only `.g4-live-ids.json` untracked (not modified, not staged); no other writer found. Correction commit: `049562eabf7804c9b0829c550c17bd575f4d99cd`.

**Change.** `require_ownership_token(ownership, expected_ownership)` in `commands/item_operations.py` raises 422 `ownership_token_required` for `assign_to_holder` when the token was not supplied; `_validate_intent` calls it too, so the command-level check is unchanged. The award route (`api/item_authoring.py`) and the transfer route (`api/items.py`) now compute the supplied-or-`UNSET` token from `model_fields_set` and call it right after the intent check, before `start_campaign_idempotency` / `begin_idempotent_request`. An explicit `null` is still a supplied token (a first placement). The change-ownership route needs no change: its token is a required request field, so a missing one is a schema 422 before the handler. Current-authority checks, replay, the key-reuse conflict, locking and atomicity are untouched.

**Regression evidence** (`tests/database/test_item_ownership_token_ordering.py`, 8 cases: award and transfer each for four behaviors).

- Missing token, unkeyed and fresh key: 422 `ownership_token_required`, footprint (events, effects, mechanical and ownership rows, audit rows, receipts) unchanged.
- Missing token on a key that already holds a receipt (created by a valid request with an explicit null token): 422, footprint and receipt count unchanged.
- A valid keyed request succeeds and replays with the same body and no further effects.
- The same key with a different valid body is still a 409 key-reuse refusal, not `stale_write`.
- **Pre-correction run** (the unmodified baseline source, no mutation): 2 failed, 6 passed. The failures are the existing-receipt case for award and transfer, which returned 200 instead of 422. The unkeyed and fresh-key cases already passed, because the command validated before any write.
- **Post-correction:** 8 passed.
- **Mutation probes** on the corrected source (the call replaced by `pass`): the award route alone fails the award existing-receipt case (1 failed, 7 passed); the transfer route alone fails the transfer one (1 failed, 7 passed). Both files were restored byte-identically.

| File | SHA-256 before the probes = after restore |
| --- | --- |
| `src/dnd_ai/api/items.py` | `b2a80f898f16b314caef38a00b604160f89c7d024222732fe8ab9041ca11a00b` |
| `src/dnd_ai/api/item_authoring.py` | `698622f10b471fdd269c61d63c38060b0ad3abf0219967e8d7c16576cd144186` |

Other hashes: `commands/item_operations.py` `7bef6e77754a00730973b220fc5c1e9466120f6fe19c6a063f1326e0f5ad02fb` (pre-correction `15c4995555ec2f485a40879ebf54fc719e417d317d6ac59f77a05935f567116d`); the new test file `c0eee4598a00b6007c74550fa9e2a7d88ce3ab6a2f3ddab158733aa3b099a633`.

**Affected checks.** `uv run pytest` over the new file, `test_item_ownership_decoupling`, `test_api_item_corrections`, `test_api_items`, `test_api_item_runtime`, `test_item_runtime_concurrency`, `tests/unit/test_item_ownership_intent_signature.py` and `tests/unit/test_r01_authorization_structure.py`: **87 passed** (run before a comment-only `ruff` noqa line was added to the new test file; that file alone then passed 8). `ruff check`, `ruff format --check` (924 files), `mypy src` (321 files) and the cr-at-eol `git diff --check` are clean. No broad suite, portal, Foundry or harness run; only per-session throwaway test databases were used.

**Unchanged and unresolved.** Whether `change_item_ownership` may change ownership on a destroyed item is still unresolved (§10.1 open item 1, §10.2); this fix neither chooses nor changes that policy.

### 10.4 Independent re-review of S01-T01 F1 (Codex, 2026-12-08)

**Verdict: PASS WITH VERIFICATION LIMITS.** F1 is corrected. S01-T01 may proceed to its next planned task, subject to the unresolved destroyed-item decision noted below. This re-review made no production-code changes.

**Starting state and preservation.** Correction baseline `88a7d5e5f1dd09091063e96b564634aa08f9c257` is an ancestor of correction `049562eabf7804c9b0829c550c17bd575f4d99cd`, which is an ancestor of expected records HEAD `92712c1644685303e5e55327e9764c64e8372a54`. HEAD equals `origin/phase15/completion`. The worktree was clean except for the preserved, untracked `.g4-live-ids.json`; its SHA-256 before review was `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`. Two other registered worktrees were clean on unrelated branches; no concurrent writer was found.

**F1 disposition: corrected.** Both the item-authoring award route and the transfer route derive the token as either the request's supplied value or `UNSET` by checking `model_fields_set`, then call `require_ownership_token` before any idempotency lookup/reservation. An omitted `expected_ownership_event_id` with `assign_to_holder` yields 422 `ownership_token_required`, including when the key already has a successful receipt. Explicit JSON `null` remains supplied and is accepted as the initial ownership token for first placement. `_validate_intent` still calls the shared helper at command level, preserving validation for non-route callers; it retains its holder-shape check before token validation. The endpoint-level helper call is after the route's access dependencies, so authorization still precedes the new validation. The ownership-only endpoint's `ChangeOwnershipRequest.expected_ownership_event_id` has no default and is required by request validation before the endpoint runs.

**Behavior retained.** The helper performs no database access or mutation. Valid keyed requests still reach the existing idempotency flow, replay returns the recorded receipt, and a different valid body with the same key remains a key-reuse conflict. Current route authority is still established by the access dependencies and `AuthorizationPlan`; replay still finalizes the plan. The transaction and locking paths were not changed by the correction. The new tests show refused missing-token requests leave their event/effect/state/audit/receipt footprint unchanged, while successful first placement and replay remain atomic. No evidence suggests an authorization bypass, additional write, or locking regression.

**Independent verification.** `uv run pytest tests/database/test_item_ownership_token_ordering.py tests/database/test_api_item_runtime.py::test_replay_returns_the_same_response_with_one_event tests/database/test_api_items.py::test_a_non_member_gets_not_found tests/database/test_api_items.py::test_a_member_without_the_capability_gets_forbidden tests/database/test_api_items.py::test_a_sequential_replay_returns_the_original_response_with_no_new_effects tests/database/test_api_items.py::test_same_key_with_a_different_payload_is_rejected tests/unit/test_item_ownership_intent_signature.py`: **20 passed**, one upstream Starlette deprecation warning. The 8 ordering cases passed on the final test file; the five selected API controls cover authorization, valid replay and key/body conflict, and the seven signature checks passed. The two baseline failures before the correction were the award and transfer existing-receipt cases (2 failed, 6 passed), returning 200 rather than the required 422. The route-specific mutation probes each failed only its corresponding existing-receipt case (1 failed, 7 passed); the correction record reports both files restored byte-identically. The recorded restoration SHA-256 values are preserved in §10.3; this review did not mutate those files or rerun the probes.

The **87-test affected run occurred before** a comment-only `ruff` noqa edit to the new test file; the subsequent **8-test run was on the final file**. These remain distinct recorded runs. This review's 20-test run includes that final 8-test file but does not rewrite either earlier result. No broad suite was run. No non-test database, owner database, PR, merge, reset or deployment was accessed or performed.

**Remaining decision and limits.** Whether `change_item_ownership` may change ownership on a destroyed item remains explicitly unresolved (§10.1–§10.3). It does **not block starting S01-T02**: the approved ownership-only contract and lock boundary do not specify a destroyed-item refusal, and this correction adds no such policy. Carry the question into the combined S01 review and resolve it before declaring the full S01 contract settled. This re-review did not rerun the 87-test affected set, broad checks, portal, mutation probes or changed-module coverage; prior implementation and probe evidence remain at their recorded revisions. The original **CHANGES REQUIRED, 5/10 Medium** finding remains in §10.2 as history; F1's current disposition is corrected and the T01 verdict is now PASS WITH VERIFICATION LIMITS.

### 10.5 S01-T02 implementation (Sonnet, 2026-12-08, ready for Luna's review)

**Status.** S01-T02 and combined S01 are **ready for Luna's review, not passed**. Baseline `6fe807be92b25eacccbfb55a21fb0e151352b27a` (equal to `origin/phase15/completion`; tracked files clean; only `.g4-live-ids.json` untracked, never staged; no other writer found). Implementation commit `daf2740cc2c780ec7ef31ae5e017f9cc85408f4c`. F1's original CHANGES REQUIRED and 5/10 Medium score (§10.2), its correction (§10.3) and the PASS WITH VERIFICATION LIMITS re-review (§10.4) are unchanged.

**What changed.**
- `commands/item_operations`: `_load` locks the route campaign's `campaign_item_state`, `campaign_inventory_entries` and open `campaign_item_attunements` rows, after the item instance and the optional ownership row (§3.6); `campaign_id` is required throughout (`_Context`, `_load`, `_begin`, `transfer_in_context`, and `_transfer_item_possession_impl` and its wrapper, now with no default). Writes carry `campaign_id` and the campaign's `timeline_id`. The container walk follows the campaign's possession rows. Advisory keys are `campaign.item_containment:{campaign_id}` and `campaign.item_attunement:{campaign_id}:{character_id}`; the limit counts open rows per (campaign, character). ED-12: `attune_item` is refused with 400 `item_definition_version_mismatch` (new `ItemDefinitionVersionMismatchError`) after the scope lock and before any advisory or row lock.
- `commands/event_corrections`: a mechanical item effect is reversible only while the origin (route) campaign's `campaign_item_state.last_event_id` names the event; compensation writes that campaign's rows; the ownership effect still uses the timeline `item_ownership` token.
- Readers take the route campaign: `queries/inventory.get_inventory_view` (the unused `timeline_id` parameter is replaced by `campaign_id`), `queries/item_authoring` (view and list), `world_explorer.get_item_view` and `item_instance_in_context` (R7), with the callers in `api/characters`, `api/item_authoring` and `api/world_explorer`. Audit rows name `campaign_item_state` and `campaign_inventory_entries`.
- `scripts/setup_phase13c_dev_data.py` (R8): the held item is awarded and the loose item placed through `award_item` and the transfer command, `ownership="unchanged"`, at the campaign clock, in the section after the one that gives the timeline its clock; no charges are seeded; a missing clock is an explicit refusal. The old direct inserts are gone.
- Guards: `tests/unit/test_retired_mechanical_tables_unreferenced.py` (R11) replaces `test_campaign_state_staged_only.py`, `test_character_core_legacy_unused.py` and `test_conditions_resources_legacy_unused.py` (deleted). Docs: DATABASE_CONVENTIONS §13.6, DATABASE_MODEL, ACCESS_CONTROL and READ_API. No migration, route or payload change.

**New tests.** `tests/database/test_item_state_campaign_isolation.py` (15): I1 (1), I2 (1), I3 (1), I4 HTTP (1) and I4 races (2: one waiting on the other's advisory lock in one campaign, observed through `pg_blocking_pids`, exactly one succeeds and the other is `attunement_not_allowed`; two campaigns do not wait on each other, B running under `lock_timeout = 2s` while A holds its uncommitted attune), I5 (1), I6 (1), I7 (3: the ADR R19-11 regression, its variant, and ending A's attunement), I8 (3), I9 (1). The development-data case is `test_the_fixture_items_are_recorded_in_campaign_a_through_the_commands` in `test_setup_phase13c_dev_data.py`. The guard file has 3 tests. Factories `make_campaign_item_state`, `make_campaign_inventory_entry` and `make_campaign_item_attunement(connection, campaign_id, …)` derive `timeline_id`; the legacy factories stay (used by I2 and `test_item_domain`). Campaign B is pinned to the dnd5e version and campaign C (I6) to another version made for the world, both explicitly.

**Commands and counts.**
- First targeted run (the 47 files below, run once as one command): **715 passed, 3 failed** (582 s). The failures were all test-side and are listed under "Failures and reruns".
- Rerun of the three failing files plus `test_r01_pending_call_sites.py`: **79 passed, 1 failed** (the pin below); then `tests/scenario/test_phase15_acceptance_guards.py` after the second pin: **17 passed**.
- Before that run, while adapting: an initial pass of the item and inventory files had 23 failures (legacy factories and legacy-table queries, listed under adaptations) and one more after the first fixes (`test_two_attunements_cannot_pass_the_three_item_limit`, a count over the legacy table).
- Files in the targeted run: the new isolation, decoupling, token-ordering and event-type migration files; the character inventory (both tiers), `test_api_characters`, items, item runtime, item corrections, item definitions and World Explorer API files; the item schema and migration files; effect attribution, disclosure aliases and event origin (corrections and visibility) files; `test_item_domain`, `test_item_runtime_concurrency`, `test_state_target_guards`, `test_scoped_roles_current_surfaces`, party roster and party membership files; character revelations (HTTP) and public tier; `test_r01_o2_unreached_adopters`, `test_r01_s3_authoring_routes`, `test_role_grants`, `test_entity_reference_classification`, the two dev-data files, `test_scrub_replay_and_future_writes`; the scenario item, completion-flow and acceptance-guard files; and the unit files for the guard, the intent signature, the tables package, the scripts guard, the public-tier structure, the R01 call sites, manifest and authorization structure, the world-gate registry and replay body.
- Static: `ruff format --check` (941 files), `ruff check`, `mypy src` (321 files), `uv lock --check` (54 packages), the documentation checker and the cr-at-eol `git diff --check` are clean. `alembic check` and portal vitest are not required for this task (no revision, no portal change).
- Not run: a local full suite, a broad unit run, harness work, Foundry. Only per-session throwaway databases were used.

**Probes** (each file restored byte-identically; SHA-256 before = after).

| Probe | File | Result | SHA-256 |
|---|---|---|---|
| 1 `_load` keyed by `timeline_id` | `commands/item_operations.py` | I1 fails: B's first award is `stale_write`, because B read A's token | `0c80df6a78581622b01ec4ad4ea7a6ec00fabaaab8b364adcbf38c2caf9ad3c3` |
| 2 attunement count without the campaign predicate | `commands/item_operations.py` | I4 HTTP fails (B's attune refused) | same |
| 3 ED-12 check removed | `commands/item_operations.py` | I6 fails on the code | same |
| 4 `queries/inventory.py` names `campaign.item_state` | `queries/inventory.py` | the guard fails (2 of 3 tests) | `3f4ac5de42be6d1d08626cecb77e3258623ae99e91ad0a04196660e8d27d34d7` |
| 5 reversibility reads the token without the campaign predicate (as planned) | `commands/event_corrections.py` | **Does not fail**: 2 passed. An event names only its origin campaign's row (E1), so the predicate-less read is equal in behavior. The planned probe does not discriminate | `8960dff10938dbebe609fec0b58a2b1d043d9add00848c2e44d2d02ede7124b1` |
| 5b compensation writes without the campaign predicate | `commands/event_corrections.py` | I7 regression fails: the correction touches B's row and the E1 trigger refuses it (500) | same |
| 5c reversibility reads another campaign's row | `commands/event_corrections.py` | I7 regression fails: `correction_not_reversible` | same |

**Adaptations (each replaces a contract and keeps its intent; grading line in the last column).**

| # | Test | Replacement contract | Grading |
|---|---|---|---|
| A1 | `test_api_characters_inventory.py` (5 tests, fixture and cleanup) | Rows seeded with the campaign factories for the fixture's campaign instead of legacy rows | Same assertions on gating by identification; only the seeding changes |
| A2 | `test_api_characters_inventory_only.py` (8 tests and the world fixture) | Same; the "branch timeline" cases use a campaign on the branch timeline; the attunement test is renamed "…in this campaign" | Isolation intent kept: another campaign's rows are invisible |
| A3 | `test_api_items.py::test_transferring_possession_updates_the_inventory_entry` | Reads `campaign_inventory_entries` by campaign | Same assertion on the holder |
| A4 | `test_api_world_explorer.py::test_gm_only_free_text_…` | Seeds the campaign's `campaign_item_state` (R7) | Same assertions on `origin_notes` |
| A5 | `test_scoped_roles_current_surfaces.py::test_item_origin_notes_stay_with_the_campaign…` | Seeds campaign A's row | Passed before and after; now exercises R7 |
| A6 | `test_item_ownership_decoupling.py` (footprint helper and 2 audit lists) | Reads the campaign tables; audit names `campaign_item_state` and `campaign_inventory_entries` | A footprint over the retired tables would have passed vacuously |
| A7 | `test_item_runtime_concurrency.py` (token reads and four counts, one a legacy count that read 0) | Campaign tables, by campaign | Same assertions (1, 1, 1 destroyed, 3 attuned) |
| A8 | `tests/scenario/test_item_commands.py` (the helper and three counts, one a vacuous rolled-back-count) | Campaign table, by campaign | Same assertions |
| A9 | `tests/database/test_authoring_concurrency.py` purge | Also deletes the three campaign item tables | Test cleanup only |
| A10 | The three guard files | Replaced by the consolidated guard (R11) | Planned |
| A11 | `tests/r01_route_manifest.json` regenerated | The table-name lists name the campaign tables; also gains the `require_ownership_token` entry that S01-T01's F1 correction did not regenerate | The committed-manifest test compares with the regeneration |
| A12 | `test_phase15_acceptance_guards.py` pins 261→262 and 209→210 | The ownership route of S01-T01 was never counted; **not caused by this task**, caught by this run | Pin bump only, with the reason in the comment |
| A13 | `test_setup_phase13c_dev_data.py` | New case (above), scoped to the two fixture items | The first version counted every row in the session database; scoped after the first run |

**Failures and reruns, kept separate.**
1. The first targeted run: `test_the_fixture_items_…` (the new dev-data case asserted global counts and met rows other tests had committed to the session database; scoped to the fixture items, rerun passed), `test_the_manifest_covers_every_phase15_family_and_its_size_is_pinned` (A12; T01's omission) and `test_the_committed_manifest_is_the_regenerated_one` (A11). After the manifest was regenerated and the first pin bumped, the acceptance file failed once more on the second pin (209→210); then it passed.
2. Earlier, while writing the new file: I6 used an invalid ruleset code and a wrong sequence, I7's attunement end needed a later time, and I9 moved an equipped item; all test-side, fixed before the run above.
3. Not a regression and unchanged: the `.env`-dependent `test_config` failure recorded in §10.1 was not in this selection.

**Deviations.**
- **D1.** `_transfer_item_possession_impl`, `transfer_item_possession` and `get_inventory_view` change signature (required `campaign_id`; `timeline_id` removed from the reader). Callers and tests are updated; nothing outside the repository calls them.
- **D2.** The `inventory_only` tier is exercised in I1 through `get_inventory_view` and `restrict_inventory_view` for campaign B (the tier shares the query), not through a second B account and route; the route-level tier tests are A2.
- **D3.** §3.8 says award and transfer audit on `campaign_inventory_entries`. Award still audits on the item-state row (as before the switch, `_operate`), and only transfer audits on possession; I9 asserts exactly that. Luna may require a possession audit row for award too.
- **D4.** Plan probe 5 as worded cannot fail (see above); 5b and 5c were run in its place and 5 is recorded.
- **D5.** Two pins and a regenerated manifest belonged to S01-T01 (A11, A12).
- **D6.** `docs/api/READ_API.md` and `docs/architecture/DATABASE_MODEL.md` were edited beyond the two sections the plan names, to remove statements the switch made false.

**Destroyed-item question: unchanged and unresolved.** `change_item_ownership` still loads no mechanical row and does not refuse a destroyed item. Consequences for the combined S01 review, none chosen here: (1) "destroyed" is now per campaign, so a refusal would have to name a rule: the route campaign's flag (then B could change the owner of an item A destroyed, and A could not), any campaign's flag (a read of every campaign's rows by an operation §3.4 says reads none), or none. (2) The mixed paths already differ: an award or transfer with `assign_to_holder` is refused by the route campaign's destroyed flag, while the standalone ownership change is not, so the same owner change is allowed or refused by the route taken. (3) An ownership correction does not depend on destroyed state. (4) The new `item_ownership` token and the lock order do not change under either choice. This must be resolved before S01 is accepted.

**Open items.** Revision 164's id (44 characters) must still be shortened in S02-T01 (§10.1). Foundry, a local full suite and harness work were not run, by plan. The checkpoint PR, exact-head CI and coverage, OD-C17-2 and owner acceptance remain pending. No S02 work started.

### 10.6 Independent review of S01-T02 and combined S01 (Codex, 2026-12-08)

**Separate dispositions.** **S01-T02: PASS WITH VERIFICATION LIMITS.** Its campaign isolation, locking, corrections, readers, dev-data flow, guard and acceptance cases passed the bounded independent selection. **Combined S01: CHANGES REQUIRED.** Finding F2 below contradicts the explicit award audit mapping in §3.8/R9. Independently, combined S01 remains pending the unresolved owner decision on ownership changes after destruction (§10.1, §10.2, §10.4 and §10.5). No production code was changed.

**Starting state and preservation.** Baseline `6fe807be92b25eacccbfb55a21fb0e151352b27a` is an ancestor of implementation `daf2740cc2c780ec7ef31ae5e017f9cc85408f4c`, which is an ancestor of expected records HEAD `c833d21c438618609f61d2e5a198c9e32054623a`. HEAD equals `origin/phase15/completion`. The starting worktree had no tracked changes and only `.g4-live-ids.json` untracked; its SHA-256 was `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`. Two other registered worktrees were clean on unrelated branches; no concurrent writer was found.

**Implementation trace.** `_load` selects and locks only the route campaign's `campaign_item_state`, `campaign_inventory_entries` and open `campaign_item_attunements`, then locks timeline-shared ownership only when the command needs it. Every mechanical write carries the route `campaign_id` and campaign timeline; `_check_destination`, attunement counts, end-attunement checks, audit attribution, and campaign token checks use that same scope. Containment and attunement advisory keys include `campaign_id`; the attunement cap counts `(campaign_id, character_id)`. The I4 same-campaign race observes the waiter and enforces a single winner/cap refusal; the cross-campaign race establishes A's held lock and B's independent completion under a bounded lock timeout.

Award, transfer, mechanical operations and corrections keep item-instance anchoring and the §3.6 lock order. Mixed writes check campaign and ownership tokens while locked and remain in one request transaction. Correction assessment/compensation uses the origin campaign for mechanical components and the timeline row/token for ownership. Event effects use the route campaign for mechanical attribution; shared ownership effects remain unattributed. Replay still returns the receipt without further effect or audit writes, and the selected auth/replay cases remain sound.

ED-12 checks the item's definition version against the route campaign after `_scope_and_time` acquires the world/membership/account/campaign operation scope and before the attunement advisory lock, named-entity locks, item lock, state reads/writes or event creation. The API's idempotency reservation is established before command entry, as for the existing command wrapper; the refusal rolls the request transaction back, and I6 verifies no business-state write. No separate lock-order regression was found.

All SQL in the operation, correction and query paths uses campaign tables for mechanical state and possession; no runtime fallback reads legacy timeline state or another campaign's values. The item context gate has the narrow R7 exception: it checks whether *any* campaign has state/possession only to suppress the author-owned, unawarded-item `origin_notes` exception. It never returns a sibling row as this campaign's state. Other reads—including the full and restricted inventory, party inventory, authoring list/view and World Explorer fields—join the route campaign's rows; ownership remains timeline-shared. The replacement guard scans runtime/script source for retired table references and its positive controls pass.

The dev-data script now makes the held-item award and loose-item placement through commands with `ownership="unchanged"`, the campaign clock, and no charges. It runs these after clock setup and refuses if no clock is available. The new fixture-specific assertion limits its comparison to the two fixture items, avoiding unrelated rows in the session database. No direct legacy item-state inserts remain.

**I1–I9, races and query/auth separation.** The full new isolation file passed: B's item starts at defaults despite A's data; state, possession and attunement operations remain independent; legacy rows are seeded and verified byte-identical; shared ownership changes do not stale the campaign token; both I4 races pass; containment loops are campaign-local; ED-12 refuses only the cross-version attune; mixed correction restores A and leaves B untouched; and reader/context cases and replay/audit pass. `inventory_only` has separate evidence at two layers: I1 exercises the query result and `restrict_inventory_view` projection for B; the full `test_api_characters_inventory_only.py` suite exercises HTTP grant/deny/revocation, former-controller, world/timeline and non-disclosure behavior. The tests do not substitute one layer for the other.

**A1–A13 and structural changes.** A1–A8 move fixtures, counts and lookups to campaign rows; formerly vacuous row counts now query the route campaign, and the A1/I2 fixtures prove both actual campaign writes and untouched seeded legacy rows. A9 only extends run-owned fixture cleanup. A10 replaces the three retiring source guards with the consolidated guard and tests its scan and allowed references. A11's route manifest now includes the T01 ownership route/helper; its regeneration test passed. A12 updates the phase-15 guard pins from 261 to 262 and 209 to 210 because that T01 ownership route was previously omitted; the pins are corrected, not relaxed, and the manifest-size test passed. A13 scopes the dev-data assertion to fixture item IDs rather than global session totals. No migrated assertion was weakened or removed. The only audit adaptation with incorrect semantics is D3/F2 below. D2's direct query/projection evidence is reported separately from HTTP authorization evidence. D4 is accepted as an honest probe disposition, not a code exception. D5 corrects pins omitted by the earlier T01 commit, and D6's additional READ_API/DATABASE_MODEL edits remove stale statements and match the new contract.

**Probe 5 and variants.** Planned probe 5 (remove the campaign predicate from reversibility) is nondiscriminating in its recorded test: the event UUID names its origin campaign row, so the predicate-less query returns the same result; the preserved 2-pass result is not represented as proof. Variant 5b removes campaign qualification from compensation. Its case fails because the database trigger rejects the cross-campaign update and the transaction rolls back with a visible 500; this shows database containment and command failure, not a committed cross-campaign mutation or that the SQL predicate is the only safety barrier. Variant 5c reads a sibling campaign's token for a mechanical correction; the origin campaign's valid correction is falsely refused (`correction_not_reversible`). It demonstrates the correctness consequence of selecting the sibling token. The records report both variants' tests failing their intended assertion and the files restored byte-identically. I independently verified the recorded file hashes against the final tree: `event_corrections.py` `8960dff10938dbebe609fec0b58a2b1d043d9add00848c2e44d2d02ede7124b1`, `item_operations.py` `0c80df6a78581622b01ec4ad4ea7a6ec00fabaaab8b364adcbf38c2caf9ad3c3`, and `queries/inventory.py` `3f4ac5de42be6d1d08626cecb77e3258623ae99e91ad0a04196660e8d27d34d7`.

**Scored finding F2 — Award audit uses the wrong state-family row** (`api/item_authoring.py::_operate`, `tests/database/test_item_state_campaign_isolation.py::test_i9_a_keyed_replay_writes_nothing_and_the_audit_names_the_campaign_tables`). Track: application/audit contract. Exposure 2 (a routine authorized GM award); impact 1 (the possession change is absent from its specified audit table and the record is labeled as item state, reducing traceability but not altering game state); triggerability 2 (every award); detection/recovery 1 (the durable audit row looks plausible but its `table_name` does not identify the changed possession family); blast radius 0 (bounded to the awarded item/event): **6/10, Medium**. Award actually writes a `campaign_inventory_entries` row/effect and a `campaign_item_state` row/effect; with `assign_to_holder`, it can also write shared `item_ownership`. The current `_operate` always writes the award's non-ownership audit row under `campaign_item_state`; I9 explicitly asserts that. Section 3.8/R9 instead specifies the award/transfer audit row on `campaign_inventory_entries`, with a second `item_ownership` row only when ownership changed. This is a concrete combined-S01 acceptance mismatch, not a claim that every underlying SQL table requires its own audit row. Disposition: **blocks combined S01** until award audit mapping and the exact event audit assertion match R9 (or the owner amends that contract); it does not block the independent T02 task verdict. Bounded correction: use the award result's actual possession row for the R9 audit entry and assert the exact table/record for unchanged and assigning awards, retaining the ownership audit only when that row was written. No data corruption or transaction-atomicity failure was observed.

**Destroyed-item contract remains open; no policy chosen.** Campaign-local destruction means: if the owner chooses the route campaign's flag, B can change the shared owner while A has destroyed the item, and A may be refused; if the owner chooses any campaign's flag, `change_item_ownership` must inspect other campaigns' mechanical state, contrary to the ownership-only read/lock boundary; if destruction does not block ownership-only changes, that route remains available after destruction. Today mixed award/transfer is blocked by the route campaign's destroyed flag, while `change_item_ownership` does not read that flag, so equivalent ownership changes differ by route. T02 can pass independently while this owner decision remains open. **Combined S01 cannot be accepted until the owner resolves this policy**, even after F2 is corrected. This does not require a per-family recovery or activation gate (A-2).

**Independent verification.** `uv run pytest tests/database/test_item_state_campaign_isolation.py tests/database/test_api_characters_inventory_only.py tests/database/test_api_item_corrections.py tests/database/test_item_ownership_decoupling.py tests/database/test_setup_phase13c_dev_data.py::test_the_fixture_items_are_recorded_in_campaign_a_through_the_commands tests/unit/test_retired_mechanical_tables_unreferenced.py tests/unit/test_r01_route_manifest.py::test_the_committed_manifest_is_the_regenerated_one tests/unit/test_r01_pending_routes.py::test_the_committed_pending_module_is_the_regenerated_one tests/scenario/test_phase15_acceptance_guards.py::test_the_manifest_covers_every_phase15_family_and_its_size_is_pinned`: **73 passed**, one upstream Starlette deprecation warning. The UI contract shapes did not change and no portal source changed, so no client run was needed. No full suite or rerun was performed.

**Historical results, preserved separately.** The implementation's initial targeted 47-file run remains **715 passed / 3 failed**; the separate rerun remains **79 passed / 1 failed**; the subsequent acceptance-guard run remains **17 passed**. Those are not combined or relabeled as one clean final-tree run; §10.5 retains the test-side fixture failure and the missed manifest/pin adaptation failures and their separate follow-ups. The `.env` failure from §10.1 is not part of those results. F1's original **CHANGES REQUIRED, 5/10 Medium** remains at §10.2; the correction and final re-review (§10.3–§10.4) are confirmed, with F1 resolved.

**Verification limits.** The 73-test selection is bounded, not a full test inventory. I did not rerun the 47-file selection, historical reruns, mutation probes, lints/type checks, `uv lock --check`, portal, Foundry, or changed-module coverage; their implementation results remain at their recorded revisions. No migration, non-test database, owner database, reset, S02 work, PR, merge or deployment occurred. Documentation and whitespace checks apply to this review-record edit and are recorded by its commit.

**Next step.** T02's independent verdict is PASS WITH VERIFICATION LIMITS; S02 must still wait for the combined S01 review and is not started here. Combined S01 remains CHANGES REQUIRED by F2 and pending the owner's destroyed-item decision. After the audit correction, a follow-up combined review must confirm F2, secure the owner decision, and retain this historical evidence.

### 10.7 S01 correction of F2: award audit family (Sonnet, 2026-12-08, corrected, pending Luna's confirmation)

**Baseline** `5605ec857c6bea781baacf02c8954428e1872e82` (equal to `origin/phase15/completion`; only `.g4-live-ids.json` untracked and preserved). **Correction commit:** `5a3cd9649b423f0b542f95dd1cfac9624768f802`. F2's original finding, its 6/10 Medium score (§10.6) and the combined-S01 CHANGES REQUIRED disposition are preserved unchanged; this section records the correction only and does not confirm it.

**Fix.** `api/item_authoring.py::_operate` now audits an `award` on `campaign.campaign_inventory_entries`, with `record_id` the possession row the command actually wrote (`result.inventory_entry_id`, the id `_write_place` returned) and the command's holder before/after diff. Every other mechanical operation keeps its `campaign_item_state` row (id = item instance, as before). The second `item_ownership` row (its own id and owner diff) is still written only when an ownership row was written; `change_item_ownership` is unchanged. Transfer already audited on the possession row. No destroyed-item behavior, route, payload, lock or token changed.

**Assertions corrected.** I9 (`test_i9_a_keyed_replay_writes_nothing_and_the_audit_names_the_campaign_tables`) now requires the award's audit rows to be exactly `[("campaign_inventory_entries", <the possession row's id in the route campaign>, {"holder_entity_id": {"from": None, "to": <holder>}})]` for an unchanged award (the earlier version asserted `campaign_item_state`, the F2 defect), and still asserts equip is audited on `campaign_item_state` and a move on `campaign_inventory_entries`. `test_o6_a_keyed_replay_returns_the_receipt_and_writes_nothing` (assigning award) now requires the tables `[campaign_inventory_entries, item_ownership]` and checks each row's recorded id (the possession row and the `item_ownership` row) and before/after values (holder from none; owner from none to the holder). The counts in `test_api_item_runtime` (two rows for an assigning award) did not change.

**Fail-then-pass.** With only the production file reverted (stashed), both corrected tests failed (`'campaign_item_state' != 'campaign_inventory_entries'`; 2 failed). With the correction restored they passed (2 passed, rerun after formatting).

**Targeted run (restored correction):** `test_item_state_campaign_isolation.py`, `test_item_ownership_decoupling.py`, `test_item_ownership_token_ordering.py`, `test_api_item_runtime.py`, `test_api_items.py`, `test_item_runtime_concurrency.py` and `tests/scenario/test_item_commands.py`: **80 passed**, no failures, on per-session throwaway databases (this covers award, audit, replay and mixed-operation cases). Static: `ruff format --check` (941 files, after one formatting pass on a changed test), `ruff check`, `mypy src` (321 files), the documentation checker and the `cr-at-eol` `git diff --check` are clean. No broad suite, no non-test database, no migration.

**Open.** Luna must confirm F2. Combined S01 remains **CHANGES REQUIRED** until she does and the owner settles the destroyed-item policy (§10.5, §10.6). S02 is not started.

### 10.8 Independent re-review of F2: award audit state-family mismatch (Codex, 2026-12-08)

**Ancestry and starting state.** Baseline `5605ec857c6bea781baacf02c8954428e1872e82` is an ancestor of correction `5a3cd9649b423f0b542f95dd1cfac9624768f802`, which is an ancestor of expected records HEAD `01dea113ef2150cda344881d282fc3bc191bfc93`. HEAD and `origin/phase15/completion` both matched `01dea113ef2150cda344881d282fc3bc191bfc93`. The only initial worktree entry was the untracked `.g4-live-ids.json`; its SHA-256 was preserved as `5c5e6b53c7cd45d0eec528412e0b2b2198f1d121abe595588b43714c2069c6c2`. The other registered worktrees were on unrelated branches; no concurrent writer was visible.

**F2 confirmation.** The original finding remains **6/10 Medium** (§10.6), with its original factor scores and explanation unchanged. The correction changes only the award audit selection in `api/item_authoring.py::_operate`: award now audits `campaign.campaign_inventory_entries` using `result.inventory_entry_id`, the row returned by the actual placement write. It retains `result.changed_fields`, which on award records the holder's actual before/after values. An assigning award continues to write a separate `item_ownership` audit using `result.ownership_record_id` and `ownership_changed_fields`; the ownership audit is conditional on an ownership row having been written. Transfer still audits possession, ordinary mechanical operations still audit `campaign_item_state`, and ownership-only changes still audit `item_ownership`. The change does not alter route or payload handling, authorization, token checks, lock order, transaction behavior, or destroyed-item behavior.

**Assertions and replay.** The strengthened unchanged-award regression requires the exact possession table, possession row ID, and holder diff, and confirms replay adds no writes. The assigning-award replay regression requires the possession and ownership audit rows with their actual row IDs and holder/owner before-and-after diffs, while replay returns the receipt without additional audit effects. The unchanged-award test also retains equip-on-state and move-on-possession controls. Implementer-reported fail-then-pass evidence in §10.7 is consistent with the assertions: both strengthened expectations failed against the reverted production mapping and passed with the correction restored. Independent focused execution of those two regressions passed: **2 passed**, with one upstream Starlette deprecation warning. No broad rerun was needed or performed.

**Disposition.** F2 is **resolved** at correction `5a3cd9649b423f0b542f95dd1cfac9624768f802`; retain its historical **6/10 Medium** score and prior CHANGES REQUIRED verdict as the original finding, not as the current correction disposition. This review confirms the narrow correction with the listed controls; it is not a full S01 re-acceptance. The destroyed-item ownership behavior remains an owner decision, and **combined S01 remains pending that policy** even though F2 is resolved. T02's independent PASS WITH VERIFICATION LIMITS remains valid; no S02 work started.

**Verification limits and record checks.** This re-review ran only the two strengthened database tests. The implementer's broader 80-test targeted run and static checks remain separately attributed to §10.7; no broad suite, portal/client check, mutation replay, non-test database, migration, reset, PR, merge or deployment was run here. The documentation checker and `git diff --check` passed for this record update. `.g4-live-ids.json` remained untracked and untouched.


### 10.9 Destroyed-item policy alignment and DEF-023 (Sonnet, 2026-12-08, ready for independent review)

**Start.** Baseline `55241a26933ff2f2138e1b5aa100e57876080e3e` (documentation commit present; equal to `origin/phase15/completion`; only `.g4-live-ids.json` untracked and preserved). No later owner decision on destroyed-item ownership existed, so OD-C19-2 was recorded in §4.2 with the owner's text. Earlier review records keep their original scope. Implementation and records commits are named in the register row (full SHAs in the final handoff).

**Policy trace (no behavior change needed).** `change_item_ownership` loads no mechanical row (`with_mechanics=False`), so it already permits an explicit title change, and its correction, on a destroyed item without touching state, possession or the item token. Award, transfer, equip, attune and the other state operations call `_require_live` and already refuse a destroyed item with 409 `item_destroyed`; transfer keeps refusing it, unchanged. Destruction writes only the route campaign's item state, so the legal owner is untouched. No refusal rule was added and nothing was broadened. Remaining ambiguity, not decided here: a destroyed flag is per campaign, so a sibling campaign that has not recorded the destruction can still award or move the item. That is the interim material-history limitation owned by P16 (ADR 0021 §4.11), not a C19 gate. There is no restoration operation and none was built.

**DEF-023 reproduction (runtime, not source inspection).** The four DEF-023 tests were first run against the unmodified production code (production files stashed): 4 failed, 5 passed (the five include the three policy tests and two controls). The failures were the restoration of a non-null prior time, of a prior null time, the mixed award correction, and the legacy-payload refusal.

**Fix.** `commands/item_operations.py`: the context carries the ownership row's `acquired_world_time_id`; `_write_owner` records `{"owner_entity_id", "acquired_world_time_id"}` as the effect's previous value whenever a row existed (the key is always present and null is a recorded value), and still records no previous value when there was no row. `commands/event_corrections.py`: compensation of `item_ownership` restores owner and acquisition time and the token; a prior-absent row is still deleted. The standalone `change_item_ownership` and the ownership part of mixed award and transfer share this one writer and one compensation, so both are covered. Token, lock order, authorization, idempotency, audit and attribution are unchanged.

**Historical payloads.** An existing-row effect written before the fix has a previous value without `acquired_world_time_id`. An omitted field is not a null, and restoring only the owner would leave the later time. Under ADR 0021 A-1/A-2 (no inference, no conversion; pre-release data) the correction is **not reversible**, reason `unsupported_effect`, in preview and in the void, with nothing written. No existing reason code, route or payload was added. A prior-absent effect (previous value null) is unaffected.

**Tests** (new `tests/database/test_item_ownership_acquisition_and_destruction.py`, 9 tests): time restored on void; prior null time restored as null (key present with null); absent prior row deleted; mixed award correction restores owner, time and possession; a stale ownership revision refuses with nothing written; legacy payload refused and unchanged; destruction preserves the owner; an explicit title change after destruction (to another owner and to none) succeeds without restoring the item and is correctable; equip, attune, award and transfer all refuse a destroyed item and title is untouched.

**Runs, each separate.** (1) Pre-fix: 4 failed, 5 passed (above). (2) With the fix: the new file, 9 passed. (3) Targeted: the new file plus `test_item_ownership_decoupling`, `test_item_ownership_token_ordering`, `test_item_state_campaign_isolation`, `test_api_item_corrections`, `test_api_item_runtime`, `test_event_origin_corrections` and `tests/scenario/test_item_commands.py`: 89 passed, 0 failed. (4) Effect-visibility, attribution, concurrency and inventory neighbors (`test_effect_attribution_writers`, `test_event_origin_visibility`, `test_item_runtime_concurrency`, `test_api_characters_inventory`, `test_item_domain`): 80 passed, 0 failed. `ruff format --check` (942 files), `ruff check`, `mypy src` (321 files), the documentation checker and the cr-at-eol `git diff --check` are clean. No broad suite, no full local suite, no portal or Foundry run (no route or payload changed), no non-test database, no migration.

**Limits and status at implementation handoff.** No existing test asserted the acquisition time, so none was changed or weakened; the earlier ownership correction test is unmodified and still passes. DEF-023's original grade (5/10 Medium) is unchanged. At this handoff DEF-023 was **corrected, ready for independent review; not yet verified or closed**, and combined S01 awaited the review recorded next in §10.10. S02-T01 (revision 164 and its id shortening) had not started. No PR, merge, activation or non-test database use.

### 10.10 Independent review of OD-C19-2 and DEF-023 (Codex, 2026-12-08)

**Boundary and tree.** Reviewed baseline `55241a26933ff2f2138e1b5aa100e57876080e3e`, implementation `cd5cf470a42a5490b572ce25f1f4a861a1d44300`, and records head/actual HEAD `c5976b018610c9aaeb1ccb0216adf18740c469f9`. The three commits form the direct chain baseline → implementation → records; actual HEAD is the records head, with no later commits. Branch is `phase15/completion`, tracking `origin/phase15/completion`. The only pre-existing working-tree item was untracked `.g4-live-ids.json`; it was not read, changed, staged or removed. No production or committed test files were changed in this review.

**OD-C19-2 policy alignment.** The owner decision in §4.2 matches the implementation. Destruction writes campaign mechanical state and does not delete or rewrite the timeline ownership row. Standalone `change_item_ownership` loads without mechanics and remains available after destruction; the existing correction uses the ownership component and does not touch the destruction flag or mechanical state. Award, transfer and the state-operation paths retain `_require_live` and return `item_destroyed` for destroyed items. No restoration operation or restoration behavior was introduced. Destruction remains campaign-specific; the documented sibling-campaign material-history limitation belongs to P16 and is not a C19 gate. Routine campaign resource differences remain permitted.

**DEF-023 implementation.** `item_operations._load` now carries the existing row's `acquired_world_time_id`; `_write_owner` records the prior owner and the prior-time key whenever the row existed, preserving explicit null, and records `previous_value = null` only when no ownership row existed. Standalone ownership, award and transfer assignment all call this shared writer. `event_corrections._assess_effect` recognizes an existing-row legacy ownership payload missing that key as `unsupported_effect`; it does not infer null. `_compensate_item` restores owner, acquisition time (including null), and the ownership token, while deleting a row whose prior value was absent. The shared compensation is used for standalone and mixed award/transfer effects. This follows ADR 0021 A-1/A-2: no historical conversion, inference or backfill; unsupported old effects remain immutable and uncorrectable.

**Atomic refusal.** `_apply` assesses the complete ordered effect set before inserting a correcting event or applying compensation. A disposable review-only PostgreSQL regression constructed a mixed award with a legacy ownership payload, confirmed multiple effects and `unsupported_effect`, then verified the 409 refusal left the event recorded and the ownership/mechanical/effect/audit/idempotency footprint unchanged, with no correction receipt/link. Result: **1 passed** (one existing Starlette/httpx deprecation warning). The temporary test file was removed. Its initial attempts are recorded separately: two fixture-setup errors and one invalid mixed-award setup failure; these did not exercise the assertion and are not application failures. A separate first invocation of the four-file focused selection returned only progress output without a final result and is incomplete, not counted as a pass.

**Independent bounded selection.** `uv run pytest -q tests/database/test_item_ownership_acquisition_and_destruction.py tests/database/test_item_ownership_decoupling.py tests/database/test_api_item_corrections.py tests/database/test_event_origin_corrections.py`: **44 passed**, one existing Starlette/httpx deprecation warning, 73.53 seconds. This directly exercised standalone previous non-null/null restoration, prior-absent deletion, mixed award correction, stale ownership token refusal, legacy single-effect refusal, destroyed-item policy, item correction routes, event visibility/correction and attribution controls. Source and tests were inspected directly for mixed transfer use of the same writer/compensation. No mutation probe was run; the multi-effect disposable regression establishes refusal atomicity on the corrected implementation, not mutation sensitivity of that regression.

**Regression controls and carry-forward.** No change was found to explicit ownership intent, split item/ownership revision checks, stale-token protection, authorization, idempotency, effect attribution or cross-campaign correction guards. F1 is carried forward as independently resolved in §10.4; T02's isolation/correction evidence and limits are carried forward from §10.6; F2 is carried forward as independently resolved in §10.8. Their original run histories and verdicts remain unchanged. This focused review does not independently reverify every historical claim, portal/client behavior, complete S01 acceptance inventory, or full-suite behavior. No broad suite, migration, live/non-test database, portal/Foundry check, PR or merge was run.

**Verdicts.** OD-C19-2 alignment: **PASS WITH VERIFICATION LIMITS**. DEF-023: **PASS WITH VERIFICATION LIMITS; verified and closed** at the implementation reviewed above; retain its historical 5/10 Medium score and original defect description. No remaining concrete implementation finding was identified. Combined C19 S01: **PASS WITH VERIFICATION LIMITS**, carrying forward the distinct T01/T02/F1/F2 records and limits above; owner policy is recorded and DEF-023 is verified. Therefore S02-T01 is eligible under the existing register gate, but remains unstarted. S02-T02, revision 164, PR, merge, activation and owner-database work were not started or authorized by this review.

**Documentation verification.** Documentation checker, changed local-link/anchor check and `git diff --check` are recorded after the review edits below. No executable-code evidence was rerun beyond the bounded checks above.

### 10.11 S02-T01 spike E0 stop (Sonnet, 2026-12-08, stopped; no revision 164 written)

**Start.** Baseline `a7f398a9b9ce2a98562564d3c61d534f51aee091` (the review records commit, an ancestor of HEAD and equal to `origin/phase15/completion`; only `.g4-live-ids.json` untracked and preserved). Revision head `163_item_ownership_event_type`. Revision 164's planned id (44 characters) still exceeds `alembic_version.version_num` (32); the implementation would use an id of at most 32 characters (for example `164_retire_timeline_mech_state`, 30).

**Run.** E0 only, on a throwaway database created for this run, upgraded from nothing to 163 with the repository's Alembic chain (upgrade exit 0), queried through the catalog, and dropped afterwards (`DROP DATABASE ... WITH (FORCE)` on that one database; no other database was touched). All six retired tables held 0 rows there.

**Result: the plan's stop condition (§6.3 E0, §8.5; "stop if any inbound reference or dependent view exists") is met.**
- **Inbound foreign keys:** none. Outbound keys, 27 in all, go to retired-table parents that remain (timelines, characters, entities, events, `rules.conditions`, `rules.resource_definitions`, world items and world times). Sequences, rules and policies: none. Grants: the standard three roles on each table.
- **A dependent view exists: `campaign.character_inventory`** (revision 077; owner `migration_owner`; grants to the three standard roles). Its definition joins `campaign.inventory_entries` and `campaign.item_state` (with the live `campaign.item_ownership`). A plain `DROP TABLE` of either table without `CASCADE` fails on it (DATABASE_CONVENTIONS §25.3 forbids `CASCADE`). The plan (§2.9 "No foreign key, view or rule references any retired table") did not know of it.
- **Use of the view:** the search found no application, query, test or script reader. `queries/inventory.py` and `persistence/tables/items.py` mention it only in docstrings (the latter says it is not declared there), and documentation (DATABASE_MODEL §11 and §17, DOMAIN_MODEL) describes it as a derived read index. Because it joins the retired tables it can only describe legacy rows, which no runtime path reads or writes since S01-T02.

**Preliminary function classification (from the catalog at 163; E0 is otherwise incomplete).** Only `campaign.refuse_legacy_character_state_write()` and `rules.enforce_world_ruleset_still_in_use()` (its body names `campaign.character_conditions` and `campaign.character_resources`) name a retired table. Triggers on the retired tables use these functions; those used by no other trigger, and so droppable together with the tables (E0's "legacy-only" class): `refuse_legacy_character_state_write`, `refuse_legacy_condition_resource_write`, `enforce_condition_ruleset_allowed`, `enforce_resource_ruleset_allowed` and `enforce_item_attunement_world`. Shared and kept: `enforce_character_state_world` (6 triggers, three on campaign tables), `enforce_character_state_build_character`, `enforce_character_state_transformation_world`, `enforce_item_state_world`, `enforce_inventory_entry_world` (each also used by a campaign table), `enforce_state_event_timeline` and `core.set_updated_at`. No function's body names another function by name. No other function body names a retired table.

**Stopped, as the plan requires.** E1, E2 and E3 were **not run** (E1 needs revision 164 and E1's diff would have to include this view), and no migration, production or test code was written. The decision needed is not mine to make under the plan: either amend the plan so revision 164 drops `campaign.character_inventory` first (explicitly, no `CASCADE`) and its downgrade recreates it with its comment and grants, or retain the view by another route. The plan's own text points to the first: the view is derived, unread, a pre-release read index over retired storage (A-1, A-2, OD-C19-1(b)). Whoever approves the amendment should also pin the view's definition and comment in E1's normalized dump and add its absence to D1. Nothing here authorizes a PR, merge, S02-T02 or any non-test database.

**Checks.** Documentation checker and `git diff --check` for this record: see the commit. No test suite was run.

### 10.12 S02-T01 implementation under the owner-authorized view amendment (Sonnet, 2026-12-09, implemented, ready for independent review)

**Owner-authorized plan amendment (2026-12-09).** Revision 164 may explicitly drop `campaign.character_inventory` before the legacy tables it reads, with no `CASCADE`. The downgrade recreates the view after its tables, preserving its definition, comment, grants and every other catalog-discovered property. The view is pinned in E1's schema evidence and checked in D1 (absent at head) and D2 (rebuilt at 163). The revision id is at most 32 characters: `164_retire_timeline_mech_state` (30), parent `163_item_ownership_event_type` (verified). This amends §2.9 (the view is the one dependent object), §3.10 and §6.3 (E0 stop condition, E1, D1, D2); the §10.11 stop stays as historical evidence. The amendment authorizes migration behavior only: no owner or live database was touched.

**Start and result.** Start `cde1e5e7dc5b034c83e7d23129b208cdb55e219e` (the §10.11 records commit, equal to its tracking branch; only `.g4-live-ids.json` untracked and not staged). Implementation `5d50124d4ab539a2569a80c58deb198c957b7ea0`. Migration `164_retire_timeline_mech_state`.

**E0 (fresh throwaway database at 163).** Re-run completely. The view is `campaign.character_inventory`, owner `migration_owner`, with a comment, grants to the three standard roles, and no dependents of its own; it reads `campaign.inventory_entries` and `campaign.item_state` (and live `campaign.item_ownership`). No inbound foreign keys, rules or policies on the six tables. No supported runtime reader of the view exists (docstrings and documentation only). Function classification, from catalog dependencies and bodies: legacy-only and dropped: `refuse_legacy_character_state_write`, `refuse_legacy_condition_resource_write`, `enforce_condition_ruleset_allowed`, `enforce_resource_ruleset_allowed`, `enforce_item_attunement_world`; rewritten: `rules.enforce_world_ruleset_still_in_use()`; kept because live triggers use them: `enforce_character_state_world`, `enforce_character_state_build_character`, `enforce_character_state_transformation_world`, `enforce_item_state_world`, `enforce_inventory_entry_world`, `enforce_state_event_timeline`, `core.set_updated_at`. The earlier preliminary classification is superseded by this one, which matches it.

**Migration.** Upgrade order: rewrite the guard and its comment, `DROP VIEW`, `DROP TABLE` for the six tables, `DROP FUNCTION` for the five, then update 15 comments (the staged "P15-C15" text of live objects and comments naming a dropped table). No `CASCADE`, no precondition on the tables' contents (OD-C19-1(b)). The downgrade recreates, from DDL captured from the 163 catalog, the functions, tables, constraints, indexes, triggers (the 161 and 162 write blocks enabled), comments, grants, the view, the previous guard and the old comments. Rows dropped by the upgrade are not recovered.

**E1 (DDL pin).** A normalized `pg_dump -s` of a fresh database at 163 (tables, view with definition, owner, ACL and comment, functions, guard, comments) was compared after upgrade to 164 and downgrade to 163: identical (normalized hashes equal; one earlier "identical" result was a false positive from empty files and was rerun with real files). One mismatch found and fixed first: an `item_instances` comment wording in the migration differed from the metadata, found by `alembic check`/the dump comparison; regenerated and rerun.

**E2 (rows present).** `test_d1_d2_d3_...` seeds a row in each of the six tables (the view returns one row) plus live campaign-keyed state, ownership and an audit row at 163. The upgrade succeeds, the six tables, the view and five functions are gone, live row counts, live catalog (comments aside) and the audit count are unchanged, and the held values read back. Passed.

**E3 (round trip).** On a throwaway database at head: `downgrade base` exit 0, `upgrade head` exit 0, head `164_retire_timeline_mech_state`, none of the seven retired relations present, `alembic check` clean.

**View downgrade evidence.** After upgrade and downgrade the test compares, for the six tables and the view, relkind, owner, ACL, options, row-security, replica identity, comment, column definitions with defaults and column comments and ACLs, constraints, indexes, triggers (enabled state included), plus the stored view definition, the five functions (definition, owner, ACL, volatility, security, comment), the guard and every comment in the `campaign`, `rules`, `world` and `core` schemas: equal to the 163 values. The recreated tables and view are empty. The re-upgrade repeats D1 and `alembic check` is clean.

**Application side.** Removed: table metadata and exports, the entity_lifecycle reference-map entries, data-classification entries, the guard allowance (the guard now also refuses the view name), the factories (`make_character_state`, `make_character_condition`, `make_character_resource`, `make_item_state`, `make_inventory_entry`, `make_item_attunement`) and both `legacy_*_fixture_write` helpers, the `test_role_grants` legacy entries. Test removals, each with its surviving coverage: `test_character_core_cutover_migration.py` and `test_conditions_resources_cutover_migration.py` (write blocks gone with the tables; the new D tests cover the removal); `test_character_timeline_state.py` (campaign-keyed counterparts in `test_campaign_character_state_schema.py`, `test_campaign_item_state_schema.py` A2-A7, B2-B6); the legacy item sections of `test_item_domain.py` (same files); K2, R2 and I2 legacy-inertness halves (the per-campaign K1, R1, I1 and the new I2 defaults case remain); legacy halves of the two scenario isolation flows (A1-A3 per-campaign assertions remain); the two legacy-table ruleset tests and two concurrency tests in `test_world_ruleset_dependency_and_concurrency.py` (`test_campaign_character_state_schema.py` A7 covers the campaign-keyed condition and resource branches; the pinning race is covered by the campaign-creation race test; the campaign-keyed row inserts take no `world_rulesets` lock, which is a coverage reduction recorded here, not a regression). The 157 and 158 migration tests, which upgrade to their own revisions, pass unchanged.

**Checks.** Focused selection (the files changed here plus the 157/158 migration tests, 25 files): 286 passed, 2 failed on the first run, both from tuple indexes shifted by removing the legacy count column in my own test edits; fixed, the three affected files rerun: 25 passed. The remaining baseline files that named a retired object (10 files, listed by search of the baseline `git grep`): 125 passed. Unit suite: 2139 passed, 5 failed, none in code this task changed: `test_config` (origin override in the local `.env`), `test_gate_arrival_deadline`, and three `test_r01_s4*_route_shape` cases naming `item_operations.require_ownership_token` and the 21-versus-22 command count, in files this task did not touch; not run at the starting commit, so they are recorded as observed and out of scope, not as proven pre-existing. `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, the documentation checker and `git diff --check`: clean. `alembic check` clean (E3 and the D test). No broad or full-suite run.

**Probes (each mutation restored byte-identically; migration sha256 `323fae5f...c88c6` before and after).** 1: a legacy table in the rewritten guard: D1's reference scan failed. 2: one index omitted from the downgrade DDL: D2's catalog comparison failed. 3: a shared function added to the drops: the upgrade failed (no `CASCADE`). 4: an emptiness precondition added: the upgrade failed with rows present, so D3 failed.

**Limits.** No Foundry or portal suite was run (no route or contract changed). The unit failures above are unresolved and unattributed to this task. Not reviewed or accepted. S02-T02 and C20 have not started.

### 10.13 Independent review of S02-T01 (Codex, 2026-12-09)

**Disposition.** **S02-T01 implementation: PASS WITH VERIFICATION LIMITS.** No migration, runtime or authorization defect was found in the reviewed range. The focused disposable migration test independently confirms populated upgrade, schema restoration and re-upgrade. This is a review verdict only; it is not owner acceptance, checkpoint acceptance, merge approval or activation. **S02-T02 is eligible** under its existing §6.4 scope after this review. No S02-T02 or C20 work was started.

**Reviewed commits and workspace.** Start `cde1e5e7dc5b034c83e7d23129b208cdb55e219e`; implementation `5d50124d4ab539a2569a80c58deb198c957b7ea0`; records/current HEAD `0639eda1b8b1ab6285a42371be4fd5fe4fda4732`. Start is an ancestor of implementation and implementation an ancestor of records. The verified tracking branch is `phase15/completion` / `origin/phase15/completion`. The only pre-existing worktree item was untracked `.g4-live-ids.json`; it was preserved and not staged. Isolated baseline and reviewed worktrees were used for the bounded unit comparisons and removed after review.

**Migration and schema review.** Revision 164 names parent `163_item_ownership_event_type` and has a 30-character revision id. `upgrade()` rewrites the live ruleset guard, explicitly drops `campaign.character_inventory` before the six tables it reads, and explicitly drops each table and the five obsolete-only helpers; no `CASCADE` appears. The live guard keeps the campaign pin, default, species, build, language, check-request, area-connection and campaign-keyed condition/resource consumers, removing only the two retired-table branches. The functions used by surviving campaign triggers and `core.set_updated_at()` remain. The migration does not alter events/effects, ownership, attributions, audit or receipts. OD-C19-1(b) is implemented without an empty-table precondition; deleted rows are not represented as recovered on downgrade.

E0–E3 were assessed against the §10.12 evidence and migration code. E0 identifies the view dependency and classifies the five removed functions against the surviving trigger graph. E1's recorded normalized dump comparison is not accompanied by retained dump artifacts or hashes in the repository, so its exact normalization cannot be independently reproduced from the record. The committed catalog comparison is stronger for the specifically required view attributes: `_view_fingerprint` checks definition, owner, ACL, relation comment, column definitions/defaults/comments/ACLs, with the six tables and relevant function/guard/comment fingerprints compared at revision 163. These fingerprints do not inventory every possible PostgreSQL catalog feature (for example table policies); E0 records no such policy or other dependency, and the revision-163 downgrade comparison passes. Schema restoration returns empty tables and view; it cannot restore the rows discarded by upgrade.

**Disposable verification.** `uv run pytest tests/database/test_retired_state_removal_migration.py tests/database/test_campaign_character_state_schema.py -q`: **9 passed**, one upstream Starlette deprecation warning (17.49s). This exercised E2/D1–D4, including seeded rows in all six retired tables, preserved live rows/audit, exact catalog restoration of the view and tables, empty restored data, re-upgrade, Alembic metadata check, and the retained campaign-keyed condition/resource ruleset refusals. No live or owner database was used. The implementation's separate initial 286-pass/2-fail run, corrected 25-pass rerun, 125-pass baseline-object selection, mutation probes 1–4, and unit failures remain separate historical evidence; none was conflated with this review run. Probes were inspected in the record; they were not repeated because the migration regression suite directly exercises the same distinctions.

**Retired-test disposition.** The two legacy ruleset-removal tests asserted that a condition/resource row in a table no longer present could protect the allowed-ruleset association. The retained A7 case in `test_campaign_character_state_schema.py` proves the campaign-keyed condition and resource rows still block removal. The two removed concurrency cases exercised revision 035's `FOR SHARE` behavior for those legacy writes. Campaign-keyed rows pin to the campaign's version; while the campaign exists it independently blocks removal/repointing, and campaign creation retains the supported create-vs-removal race test. The campaign-keyed state triggers do not take the world-ruleset lock, but this does not open a removal race: the campaign row is itself the protected dependency, and the FK protects the in-flight campaign reference. Thus these cases protected retired-storage mechanics, not a missing current invariant. The migration's D3 path replaces write-block tests for the dropped relations. Under `test-grading.md`, these four cases score exposure 0 + consequence 0 + additional evidence 0 against supported head behavior (0 total), so retirement is appropriate; no required live invariant was removed. The implementation's phrase “coverage reduction” describes fewer legacy assertions, not an owner-approved reduction in required current coverage; this review does not infer owner approval from that note.

**Application-side review.** Removed metadata, exports, lifecycle mappings, classification entries, fixture helpers, and retired-object guard entries match the deleted schema. Repository searches found no supported reader or writer of `campaign.character_inventory` or the six legacy tables; remaining references are historical migrations, the migration test, and explicit no-reintroduction guards/documentation. Campaign-keyed readers/writers and authorization paths remain. Reviewed changed positional assertions around removed legacy columns; no surviving consumer uses a shifted tuple incorrectly. The bounded migration and campaign-state tests pass. No current runtime or authorization behavior was found unintentionally removed.

**Five reported unit failures: bounded exact-case comparison.** At both start and reviewed revisions, isolated checkouts ran `uv run pytest tests/unit/test_r01_s4_route_shape.py tests/unit/test_r01_s4b_route_shape.py -q` (89 collected): the same three failures occurred, with 86 passes. `test_a_nested_session_leaves_its_outer_sessions_hooks_in_place` was also run at both revisions and passed at both. The exact local-origin test failed at both with the same extra local `.env` origin; its classification is **configuration-dependent, reproduced at baseline**. The nested-session deadline test is **reproduced as a historical one-off, not reproduced in this comparison** (pass at both revisions). The three R01 route-shape failures are **reproduced at baseline, not introduced**: the award route-shape finding and command-plan signature count both result from `require_ownership_token` already appearing in the route manifest after the S01 correction; the S4b inventory count is 22 versus its pinned 21 after that same pre-existing manifest addition. No source in those test files changed in S02-T01. No unrelated production code was changed.

**Finding grades and limits.** No concrete implementation finding meets the current issue rubric. Retired-test coverage is an informational disposition (0/10 product impact; unsupported retired storage, surviving A7 and campaign-creation race assertions). Unit failures are environmental or baseline/test-manifest issues, not S02-T01 findings. Limits: normalized E1 dump artifacts are unavailable for independent replay; this review relied on committed catalog assertions and the passing disposable migration test. No full local suite, broad rerun, Foundry/portal test, migration activation, live database, PR, merge or deployment was performed. Documentation checks are recorded with the records commit.

### 10.14 S02-T02 implementation (Sonnet, 2026-12-09, implemented, ready for independent review)

**Start and result.** Start `6bfc2c13fa0923959fd684ba41dd1174a71bc427` (the §10.13 review record, equal to `origin/phase15/completion`; only `.g4-live-ids.json` untracked and not staged). Implementation commit `69e09b7accfdd805106be1730a5ae33631247d16`: one new file, `tests/scenario/test_item_state_campaign_isolation_flow.py`, six tests, no production change. Test-only; no production defect was found. One setup problem (below) was a fixture error, not a product defect.

**New versus reused coverage.** The earlier suites already prove each rule in isolation; the new file adds only the cross-surface journeys they lack: party inventory from the second campaign, a restricted-projection comparison in both campaigns, player refusals with a whole-footprint comparison, a destroyed item observed from the other campaign, DEF-023 observed from the other campaign, and a branch-timeline campaign. Nothing is duplicated line for line.

| Criterion | Reused evidence (unchanged) | New evidence (`test_item_state_campaign_isolation_flow.py`) |
|---|---|---|
| Item detail, inventory and party-inventory reads | `test_item_state_campaign_isolation.py` I1, I8 (detail, listing, world read, restricted view); `test_api_item_runtime.py` (A's party inventory, editors only) | A1: one journey reads detail, both character inventories, both campaigns' party inventories, a foreign party (404) and the restricted projection in A and in B |
| State, possession, equipment and attunement commands | I1, I4, I5, I6; `test_item_commands.py` | A1 routine award, equip, attune and non-terminal consume in A, with different quantities in B |
| Routine campaign-specific differences | I1 | A1: A holds 2, B holds 7, each campaign's rows unchanged by the other's writes; B's missing placement is read, not endorsed (P16) |
| Shared ownership and its protections | `test_item_ownership_decoupling.py` O1–O7; I3, I7 | A2: the owner change appears in B's authoring view, both campaigns' mechanical rows untouched |
| Explicit intent and independent tokens | O1–O3; `test_item_ownership_token_ordering.py` | A1: B's token is stale in A (`side` `campaign_item`); A3: a sibling's routine writes leave A's token and the correction preview intact |
| Authorization, attribution, disclosure | O4; I8; I7 | A1: non-member refused as an unknown item, player refused editing views and parties, attribution names the writing campaign; A2: player refused ownership, award and transfer with events, effects, rows, ownership, audit and receipts equal |
| Idempotent replay | I9; O6 | A3: a keyed mixed award replays the same event and writes nothing |
| OD-C19-2 destroyed item | `test_item_ownership_acquisition_and_destruction.py` | A3: A destroys; B still sees it live with the same owner; A's equip is refused (`item_destroyed`) with no footprint; B's explicit owner change succeeds; the item stays destroyed with the same token |
| DEF-023 (including null and unsupported payloads) | the same file: restoration, null restoration, unsupported effect refusal | A3: voiding a reassignment restores owner and acquisition time and B's view follows. Null and unsupported payloads stay in the reused tests; no overlapping test was added |
| Continued operation without the retired relations | `test_retired_state_removal_migration.py` | A1 asserts none of the seven retired relations exists, then runs the whole journey |
| Different-timeline control (A4) | — | A4: a campaign on a branch writes its own award, equip and ownership; T's rows, T's ownership and A's and B's views are unchanged; C reads no inherited mechanics (Phase 15 behavior, P16 owns inheritance) |

**Material-history boundary.** The new file asserts campaign-local routine differences (B holds 7 where A holds 2), authorization and disclosure isolation, and documented limits only: B's missing placement of an item A holds, and C's lack of inherited item mechanics, are read as the current limitation. No test claims an incompatible second award or an operation on a destroyed item as the intended contract, and no conflict detection, canonization, viewing-time behavior or restoration command was added.

**Setup note (fixture, not product).** The first branch-campaign attempt made an active campaign whose only member was a GM; the campaign-ownership constraint then rejected the commit after the response was sent, so the writes were rolled back. The final test creates C through `POST /campaigns` as the world owner, which holds the owner role, and gives the branch its own clock.

**Probe.** Removing the campaign predicate from the inventory view's state join (`ist.campaign_id = ie.campaign_id`): A1 failed; the other five passed. `src/dnd_ai/queries/inventory.py` restored byte-identically (sha256 `0f205676…34c7cb0` before and after; `git status` clean for it).

**Runs, each separate.**
1. New file alone, first runs: failed on my own mistakes (a wrong attribution table name; a wrong event-table column; a stale ownership token; the branch fixture above). Final: 6 passed.
2. Focused selection, 9 files (the new file, `test_item_commands.py`, the four item ownership and isolation files, `test_api_item_corrections.py`, `test_api_item_runtime.py`, `test_retired_state_removal_migration.py`): 88 passed, 1 warning, 125.5 s. A 2-minute tool timeout moved it to the background; it completed.
3. Portal item tests, run from `C:\` as in earlier records (`App.itemsNavigation`, `AwardItemSection`, `components/items`, `useItemDetail`, `ItemDefinitionPages*`): 8 files, 150 tests passed. Foundry: not run; no Foundry file or route it calls changed.
4. `ruff format --check` (1116 files), `ruff check`, `mypy src` (321 files), `uv lock --check`: clean. `alembic check` not run: no migration or metadata changed.
5. The documentation checker and `git diff --check`: see the records commit.

**Unit failures, dispositions preserved (not fixed, not weakened).** One bounded rerun of the named cases: `test_config` local-origin case, the two R01 route-shape files (three cases) failed again as in §10.13: 4 failed, 194 passed. The three R01 cases are reproduced at baseline and the local-origin case is configuration-dependent (local `.env`), exactly as dispositioned. The nested-session and gate-arrival cases were selected once with 1 failed and 47 passed (the failing name was not captured), and the immediate rerun gave 48 passed; this is another one-off of the historical deadline case, still unreproduced as a stable failure. None of these files touches item mechanics, and none is in this task's required selection; they would affect a checkpoint-level full run, which this task did not do.

**Outstanding checkpoint obligations.** Luna's independent review of S02-T02 (also covering combined S02 and the checkpoint scope); the one C19 PR after that review; complete passing CI on the exact final head plus the checks CI omits; the changed-module coverage record; the three R01 route-shape failures and the local-origin test, which a full run would show. Not done and not claimed: review, acceptance, merge, activation, CI, C20.

### 10.15 Independent review of S02-T02, combined S02 and C19 checkpoint scope (Codex, 2026-12-09)

**Separate verdicts.** **S02-T02: PASS WITH VERIFICATION LIMITS.** The six scenario tests make supported API journeys across campaign-specific mechanics, shared timeline ownership, authorization, correction/replay, attribution, retirement and a distinct branch timeline. No production behavior changed. Their shared `AuthoringHarness` runs requests in savepoints on one outer test transaction, so scenario snapshots themselves do not prove that each response is visible after a committed transaction. The app-wide commit boundary is independently supported by the dedicated commit test below; no product defect was found. **Combined S02: PASS WITH VERIFICATION LIMITS**, carrying S02-T01's separate migration/catalog limitations from §10.13 without re-verifying every prior migration claim. **C19 checkpoint review scope: READY FOR PR PREPARATION, NOT MERGE-READY.** This review does not create the PR, accept the checkpoint, or establish CI/merge/activation readiness.

**Range and workspace.** Start `6bfc2c13fa0923959fd684ba41dd1174a71bc427`; test implementation `69e09b7accfdd805106be1730a5ae33631247d16`; records/current HEAD `0c9411610fd43c7cffe3b2038808b24b6a06f658`. The commits are ancestral in that order. `phase15/completion` tracks `origin/phase15/completion` at records HEAD. No later changes were included. The worktree was clean at review start. No nested `AGENTS.md` applies; root `AGENTS.md`, DEVELOPMENT §11.3, the current grading rubrics, this plan and the prior §10.13 S02-T01 / §10.10 combined-S01 records were reviewed.

**A1–A4 and route trace.** A1 asserts all seven retired relations absent; performs actual award/equip/attune/nonterminal consume routes; checks item detail and both character inventories, each campaign's party inventory and foreign-party 404; compares restricted query projections for A and B; shows routine quantities 2 and 7; refuses a foreign mechanical token with `stale_write` on `campaign_item`; and checks nonmember-as-unknown disclosure plus player refusals. The restricted projections call `get_inventory_view`/`restrict_inventory_view` directly, while route-level inventory and party reads use the HTTP API; existing I8 covers the restricted inventory authorization boundary. A2 uses the ownership route and confirms B sees the shared owner while both campaigns' mechanical rows remain unchanged; the three player write refusals compare events, effects, both campaigns' mechanical rows, ownership, audit and idempotency receipts before/after. A3 proves keyed replay adds no footprint; sibling B writes preserve A's mechanical token and correction preview; origin correction leaves B's rows intact; OD-C19-2 behavior is shown across A/B; and DEF-023 restores the previous owner/acquisition time, with null and unsupported-payload cases carried forward in `test_item_ownership_acquisition_and_destruction.py`. The shared-owner-change stale-correction refusal is reused from I7/O5 and DEF-023 tests, not duplicated in this flow. A4 creates a genuine child timeline, gives it its own clock, creates campaign C through the campaign API as the world owner, writes a successful C award/equip/ownership change, asserts C has its own ownership row, and compares parent timeline rows/ownership and A/B views before and after. It checks Phase 15's no-inherited-mechanics behavior as a limitation, without imposing P16 inheritance or conflict requirements.

The trace matches the current boundaries: `api/item_authoring.py` authorizes detail and party reads; character inventory is served through the campaign-scoped inventory query; `queries/inventory.py` joins mechanical tables by `campaign_id` and ownership by `timeline_id`; `commands/item_operations.py` keeps separate campaign mechanical and timeline ownership tokens; correction code applies origin-campaign mechanical effects and the shared ownership token independently. The flow exercises routes for mutations and detail/party reads. No direct unsupported write is used for the item behavior. `make_timeline` and `make_timeline_clock` are test fixture setup for the branch, not product calls.

**Coverage and probe.** The criterion map in §10.14 distinguishes the new cross-surface journeys from reused I/O/O7/DEF-023 evidence; I verified the named reused assertions, including the stale owner-correction refusal, rather than treating them as rerun evidence. The recorded mutation removes `ist.campaign_id = ie.campaign_id` from the inventory state join; A1 fails, demonstrating sensitivity to quantity leakage in that join. It does not establish all reader, writer, authorization, ownership or correction guarantees; those are covered by their named tests, not by this probe. The production query file was recorded byte-identical after restoration. The seven retired-relation absence check is in A1 and the six-table migration test from T01 covers the historical schema transition.

**Transaction completion.** The scenario's `x` fixture comes from `AuthoringHarness`: every HTTP request uses a savepoint on `db_connection`, flushes deferrable constraints except the explicitly deferred idempotency campaign FK, releases the savepoint, and the test fixture later rolls back the outer transaction. Therefore A4's `POST /campaigns` success and same-connection follow-up reads are not themselves proof of committed visibility from a subsequent connection. The existing application-wide transaction ownership path is exercised separately here: `uv run pytest tests/database/test_request_transaction.py::test_a_2xx_is_sent_only_after_the_commit_and_the_key_lock_is_free -q` — **2 passed**, one upstream deprecation warning. Those real-engine HTTP controls assert state, audit and receipt at response start and query the committed receipt on a separate connection. The commit dependency is installed app-wide; the scenario's savepoint harness remains a stated limit, not a claim that its own writes committed.

**Independent checks (separate runs).** `uv run pytest tests/scenario/test_item_state_campaign_isolation_flow.py tests/scenario/test_item_commands.py tests/database/test_item_ownership_decoupling.py tests/database/test_item_ownership_acquisition_and_destruction.py tests/database/test_item_ownership_token_ordering.py tests/database/test_item_state_campaign_isolation.py tests/database/test_api_item_corrections.py tests/database/test_api_item_runtime.py tests/database/test_retired_state_removal_migration.py -q`: **88 passed**, one upstream Starlette deprecation warning (129.98s), on current records HEAD. This independently reran the new flow and its ownership, correction, replay, runtime and retirement controls. An initial command mistakenly named nonexistent `tests/database/test_item_commands.py`; pytest exited before collecting tests. The corrected command used the actual scenario path above. The dedicated commit-boundary test result is separate. Implementer's 150 portal tests across eight files remain historical evidence, not rerun in this review; Foundry was not run. No broad suite or migration activation was performed.

**Unit-failure accounting.** The four reproduced failures (local-origin `test_config` and three R01 route-shape cases) retain §10.13's classifications: configuration-dependent/reproduced at baseline for the local `.env` origin, and baseline route-manifest/signature-count failures for the three R01 assertions. They remain visible in checkpoint accounting even though they are outside item mechanics. The latest separate 1-failed/47-passed, then 48-passed rerun has no captured failure name. Its identity and cause remain unresolved; the passing rerun does not establish absence, and this review does not attribute it to the deadline case. Historical 2139/5, 4/194 and 1/47 then 48/48 results are not merged into this review's 88-pass run.

**Combined S02 / C19 readiness.** S02-T01's independent PASS WITH VERIFICATION LIMITS and the earlier S01 task/combined review verdicts carry forward with their recorded limits; this review did not repeat all T01 migrations, the S01 portal run, historical probes or all application modules. No integration conflict was found among ownership/correction, campaign item mechanics, retired tables/view, API read surfaces or authorization. C19's task reviews are complete and the scope is eligible for PR preparation. Still pending: creation of the one C19 PR; complete passing CI on the exact final PR head; final-head documentation checker, PR-range `git diff --check` and `uv lock --check`; changed-module coverage record; resolution of the three known R01 route-shape failures before a green full-suite gate (the local `.env` test is configuration-dependent and absent from CI's configuration); and identity/cause disposition of the unnamed 1-of-48 failure. Owner checkpoint acceptance, merge and activation also remain pending. These obligations are not waived by this review. C20 is outside scope.

**Review-document checks.** `uv run python scripts/check_documentation.py`: PASS (local Markdown links, API operation coverage and declared table names agree). `git diff --check`: PASS for the review documentation diff. Repeat the required checks against the final PR range/head; `uv lock --check` was not rerun for this documentation-only review.

### 10.16 C19 checkpoint preparation (Sonnet, 2026-12-09): range, route-manifest correction, coverage and unit-failure accounting

**Range.** Start `d890469f6f023b89ede7399847cfe81844d01943` (the §10.15 review record), equal to `origin/phase15/completion`; `origin/main` is `091471fec3ceef418f18084f259a10fda4a65fa7` (the C18 merge, PR #88), also the merge base. `origin/main..d890469f` is 25 commits, every one a C19 commit (the planning commit `1e2354cf` through the §10.15 review), so the whole range is the single C19 PR. 114 files changed, 8095 insertions, 4179 deletions. No open PR existed for the branch. `.g4-live-ids.json` was preserved and never staged.

**Correction requiring independent review (route-manifest tracer, test-only).** Commit `890bc062`. The three R01 route-shape failures dispositioned as "baseline" in §10.13 and §10.15 are not baseline relative to `main`: they were introduced inside this PR range by S01-T01 F1, which added `commands.item_operations.require_ownership_token` and calls it from two handlers (`api/items.py`, `api/item_authoring.py`) before any idempotency lookup. The manifest tracer counts every commands-layer function a handler calls as a command, so the helper was listed as a command of the award route (`takes no plan`) and the S4b inventory counted 22 commands against the pinned 21. The helper takes no connection, plan, lock or write and makes no authorization decision. The fix adds `PURE_VALIDATORS` (with the stated reason) to `tests/r01_manifest.py`, skipped like `commands._shared`, and regenerates `tests/r01_route_manifest.json` with `python -m tests.r01_manifest`. The regeneration only removes that helper's entries from three route records (`r01_pending_routes.py` is unchanged). No production code, assertion or authorization behavior changed, and no assertion was weakened. Separate run: `uv run pytest tests/unit -q -k "r01 or manifest"`: **492 passed**; `tests/database/test_r01_s0_probes.py tests/database/test_r01_s4_operation_routes.py`: **81 passed**. **This correction needs independent review before merge readiness can be claimed.** An alternative, moving the helper and its `UNSET` token types into `commands/_shared`, was not chosen because it changes production modules.

**Unit-failure accounting (separate runs, none erases another).**
1. Before the correction: `test_config` local-origin case and the three R01 cases failed (§10.14's 4 failed, 194 passed run).
2. After the correction: full `uv run pytest tests/unit -q -rf` (output kept): **2 failed, 2142 passed** (125 s): the `test_config` local-origin case and `tests/unit/test_gate_arrival_deadline.py::test_a_nested_session_leaves_its_outer_sessions_hooks_in_place`. The three R01 cases pass.
3. Rerun of `test_gate_arrival_deadline.py`: 1 failed, 47 passed (the same test). Five single-test runs of it: **5 of 5 failed**, whereas earlier passes were recorded in §10.13 and the 48-passed rerun in §10.14. Its probe runs an outer pytest on `test_completed_collection_time_never_goes_backwards_and_a_running_one_is_reported_apart` inside a fresh interpreter; with the probe's output captured, that outer test fails `assert readings[3] >= readings[2] + 0.05` with 0.3900 versus 0.3430 + 0.05 (a measured 0.047 s interval for a 0.05 s `time.sleep`), so the nested run's exit code is 1, not 0. The same assertion passes when run alone and as a plain file (10 collection tests passed). This is a clock-resolution dependence of the existing harness test on this Windows machine at this time; no file it uses is changed by the PR (`git diff origin/main..HEAD` for the test, `tests/deadline_diagnostics.py` and `tests/http_race_support.py` is empty), and no item code is on its path. It is not fixed (timing and harness work is out of scope) and not claimed as an explanation of the earlier unnamed 1-of-48 failure: that failure's identity and cause stay unresolved, although this test is now a named candidate with direct evidence of its intermittency.
4. `test_config` local-origin case: unchanged; configuration-dependent on the local `.env` origin.

**Checks CI omits (at `890bc062` plus this records commit's documentation).**
| Check | Result |
|---|---|
| `uv run python scripts/check_documentation.py` | Clean |
| `uv lock --check` | Clean (54 packages) |
| `ruff format --check` / `ruff check` | Clean (1116 files) |
| `git -c core.whitespace=cr-at-eol diff --check origin/main..HEAD` | Clean |
| `git diff --check origin/main..HEAD` (plain) | 9 lines of `src/dnd_ai/api/errors.py` report trailing whitespace: the file is CRLF throughout on `main` (719 of 719 lines) and at HEAD (727 of 727), and the added lines match its existing line endings. Not a stray whitespace defect |

**Changed-module coverage** (for the owner; no threshold binds).
- **Revision and tool:** `890bc062`; transient `uv run --with coverage`, `coverage run --branch --source=src/dnd_ai`, data file outside the repository; no lockfile or environment change.
- **Scope:** a targeted 94-file selection, not a full suite: every added or modified test file in the range, every test file naming the C19 objects or modules (item operations and instances, the three campaign item tables, item ownership, the inventory and item-authoring queries, the world explorer), all R01 unit files, the R01 S0 and S4 database files, the integration file and the Phase 15 scenario files. Compared against the 23 added or modified `src/dnd_ai` modules in the range.
- **Result:** **1714 passed** in 25 min 22 s (one warning), no failure or error. The 23 changed modules together: **92%** (2690 of 2843 statements; 370 of 472 branches covered, 58 partial). **145 of 146 changed statements are covered.** The one uncovered changed statement is the unknown-intent `raise OwnershipIntentRequiredError` in `item_operations._validate_intent`, a defensive check behind the request schema (which answers 422 first). By module: `item_operations` 98%, `item_authoring` 98%, `inventory` 100%, `item_authoring` queries 97%, `items` API 96%, `characters` API 95%, `world_explorer` API 95%, `world_explorer` queries 91%, `item_runtime` 94%, `item_instances` 91%, `items` commands 86%, `event_corrections` 82%, `errors` 81%, `entity_lifecycle` 74%; the five table modules, `data_classification`, `domain.errors` and `r01_pending_routes` 98–100%. Lower figures belong to large modules of which this PR changes a small part.
- **Exclusions and limits:** migrations 163 and 164 run in `alembic` subprocesses outside the measured process (their evidence is the migration tests, §10.1 and §10.12); `scripts/setup_phase13c_dev_data.py`, the portal and the Foundry module are outside `--source`; the unit gate test above is outside the selection.

**Not done and not claimed.** Independent review of the `890bc062` correction; exact-head CI on the final PR head (recorded in the PR description, not in a further commit); owner acceptance; merge; activation (none required, A-2). No migration was run against any owner or live database, no merge, no auto-merge, and no C20 work.

### 10.17 CI attempt 1 on the PR head and the portal test correction (Sonnet, 2026-12-09)

**Attempt 1 (kept).** PR #89 (draft). CI run `48356943831` (event `pull_request`) at PR head `b2ed87dbd270523993131283108fd9bb220b77fc`: 13 of 14 jobs succeeded (Lint and Type Check; Migrations (PostgreSQL 18); Foundry module tests and packaging; Application image and compose smoke test; Named volume survives container recreation; Tests shards 1 to 8), and **Portal tests, lint, and build failed** at "Run portal tests": 1 failed, 6065 passed (466 files, 465 passed). The failing case was `src/App.sessionRun.test.tsx > stages and sections > operations from their new sections > awards an item to a present participant` (`expected [] to have a length of 1`: no award POST was sent). The run is not rerun and not edited; the portal lint and build steps did not run after the failed test step in that run.

**Cause (reproduced locally, deterministic).** S01-T01 made the ownership choice mandatory on the run-page award (no default; ADR 0021 R19-12), so the award section answers "Choose who owns it afterwards." and sends nothing until a radio is chosen. `App.sessionRun.test.tsx` was not updated and was not in the portal selection run for S01-T01 or S02-T02 (the 150-test selection named the item files only). It was a stale test, not a product defect.

**Correction (test-only, commit `99602e34`).** The test now clicks "Leave ownership as it is" before submitting and asserts `ownership: "unchanged"` in the request body, in addition to the existing token and holder assertions. No assertion was weakened and no product file changed. **It needs independent review** (a second test correction in this PR, after the route-manifest one in §10.16).

**Local runs, separate.** `vitest run src/App.sessionRun.test.tsx` before the fix: failed at that case; after: 75 passed. `eslint .`, `tsc -b` and `vite build` (the CI portal steps after the tests): exit 0 (the build's only output is the existing large-chunk warning). The full portal suite was not rerun locally; CI's run of the new head is the evidence, recorded in the PR description.


### 10.18 Independent review of checkpoint corrections and readiness (Codex, 2026-12-09)

**Range and state.** Checkout and tracking branch were clean at `445d52aca9919090ad58ca4402938419d344ffbd` before this documentation change. PR #89 is open, draft and unmerged. Current GitHub metadata: head `445d52aca9919090ad58ca4402938419d344ffbd`, base `main` at `091471fec3ceef418f18084f259a10fda4a65fa7`, synthetic merge SHA `97e61910f6863bfed472de9258690ed1ba754d00` (not the PR head). Implementation `5d50124d4ab539a2569a80c58deb198c957b7ea0`, records `0639eda1`, corrections `890bc0627b29c8ff03cc46a039abc5ff14e489d6` and `99602e34fcd3d5d6887d7263bbba9f53cf573230`, and reviewed head are in ancestry. No later code changes were reviewed.

**R01 correction: PASS WITH VERIFICATION LIMITS.** `require_ownership_token` (`src/dnd_ai/commands/item_operations.py:616-621`) only checks whether `assign_to_holder` omitted its ownership token; it accepts no connection, authorization plan, lock or state, and performs no read/write. `tests/r01_manifest.py:157-158, 193-198, 216-217` excludes only its fully qualified name in both tracer branches. The module and siblings still traverse; scope markers, writes and unresolved-call detection remain. Regeneration removes only the helper's entries from three route records; `r01_pending_routes.py` is unchanged. R01 manifest and S4/S4b shape selection: **96 passed**; regeneration left no diff. The pinned 21-route S4b inventory and real item command/write edges remain, including campaign state, possession, ownership, event and effect writes. The exclusion does not hide a supported authorization/write path. No assertion or production behavior was weakened.

**Historical attribution correction.** The three R01 route-shape failures were introduced inside the C19 PR range by `049562ea` (S01-T01 F1 added the helper), relative to base `091471fec3ceef418f18084f259a10fda4a65fa7`. They existed at the later S02 comparison baseline `cde1e5e7dc5b034c83e7d23129b208cdb55e219e`; earlier S02 records therefore describe only that narrower comparison and must not imply they predated C19. Section 10.16 records their PR-range origin. `890bc062` corrects them. Historical runs remain unaltered.

**Portal correction: PASS WITH VERIFICATION LIMITS.** `App.sessionRun.test.tsx` selects the rendered "Leave ownership as it is" radio before submit, then asserts one award POST with mechanical token `ev3`, holder `c9`, and `ownership: "unchanged"`. Adjacent `AwardItemSection.test.tsx` retains the no-default and refusal-before-choice behavior: both radios start unchecked, no POST or ownership-token read occurs, and the choice prompt appears. `npm test -- --run src/App.sessionRun.test.tsx`: **75 passed**.

**Retired tests and current ruleset invariants: PASS WITH VERIFICATION LIMITS.** The two removed dependency tests and two removed concurrency tests seeded only retired timeline-keyed conditions/resources. Current campaign rows are pinned to a campaign ruleset version; the campaign itself prevents allowed-ruleset deletion/repoint. The current guard retains checks for both campaign-keyed tables and surviving campaign, species, build, language, check-request, route and default consumers. Campaign creation remains protected by revision-035 `FOR SHARE` and `test_concurrent_campaign_creation_blocks_a_concurrent_removal`. The old child-row race requires unsupported legacy storage; no supported writer can create those rows. Under the test rubric, the deleted cases add no evidence for supported use (0 exposure, 0 consequence, 0 additional evidence); current campaign pinning and campaign-creation concurrency coverage remain. Focused checks `test_removing_a_ruleset_a_campaign_depends_on_is_rejected` and `test_concurrent_campaign_creation_blocks_a_concurrent_removal`: **2 passed**.

**Coverage.** The recorded scope is 23 changed source modules in a targeted 94-file selection: 1,714 passed; 2,690/2,843 statements (92%), 370/472 branches and 145/146 changed statements. The uncovered branch is the defensive unknown-intent raise; request schemas reject values outside the supported intents before command dispatch. C19 checkpoint policy requires a changed-module record and has no percentage threshold. The general unit-coverage target does not require full coverage across all changed modules or unsupported defensive inputs; the record discloses the branch. Migrations 163/164, portal, Foundry and dev-data remain outside the measured source scope, with separate evidence and limits carried forward.

**Prior evidence and local failures.** This review carries forward Sections 10.13-10.17 and does not re-review all implementation, migrations, historical probes or prior assertions. Migration round-trip, E0-E3/D1-D4, downgrade view metadata, runtime retirement and earlier C19 verdicts retain their original limits. The inventory-join mutation probe demonstrated its named quantity-leakage assertion; no uncertainty warranted repeating it. Keep separate runs: initial 286-pass/2-fail, corrected targeted runs, S02 selections, CI attempt 1 and unit-suite failures. `test_config` remains configuration-dependent on local `.env`. The Windows nested-session deadline test failed 5/5 at 0.047 s for a 0.05 s wait in unchanged harness code. The earlier unnamed 1-of-48 failure remains unresolved and unattributed; its passing rerun does not explain it. These observations are not attributed to the corrections. No broad suite was rerun.

**CI and remaining gates.** Run `48356943831` is historical: at head `b2ed87dbd270523993131283108fd9bb220b77fc`, 13/14 jobs passed; the portal test failed because it did not choose an ownership intent. Run `48362067437` completed all 14 jobs successfully for reviewed head `445d52aca9919090ad58ca4402938419d344ffbd` and base `091471fec3ceef418f18084f259a10fda4a65fa7`, with synthetic merge SHA `97e61910f6863bfed472de9258690ed1ba754d00`. Head and base match the PR state observed. This records commit advances the PR head, so the green run covers only the earlier head. Per DEVELOPMENT Section 11.3, complete passing CI on the new exact final head remains required.

**Disposition.** R01 correction: **PASS WITH VERIFICATION LIMITS**. Portal correction: **PASS WITH VERIFICATION LIMITS**. Retired-test coverage/current invariants: **PASS WITH VERIFICATION LIMITS**, no supported invariant lost. `test_config` is configuration-dependent; three R01 failures were introduced within C19 and corrected; Windows timing failure reproduces locally outside changed code; unnamed 1-of-48 remains unresolved. Checkpoint CI passed at the reviewed head, but does not erase historical failures. Prior S02 and C19 reviews carry forward; this is not a full PR re-review. No concrete correction finding was identified. Remaining gates: complete passing CI after this records commit, final-head CI-omitted documentation checker/PR-range whitespace/lock check, owner acceptance and the owner's separate merge decision. PR remains draft. A-2 requires no activation gate. No owner acceptance/merge approval is granted; C20 is not started.

**Review checks.** R01 manifest/shape selection: 96 passed; portal session-run test file: 75 passed; retained ruleset campaign checks: 2 passed. `uv run python scripts/check_documentation.py`: passed; `uv lock --check`: passed (54 packages); review-diff `git diff --check` and `git -c core.whitespace=cr-at-eol diff --check`: passed. PR-range plain `git diff --check origin/main..HEAD` reports 9 trailing-CR lines in `src/dnd_ai/api/errors.py`; that file is CRLF throughout on both base (719/719 lines) and reviewed head (727/727), and the changed lines follow its existing CRLF convention. `git -c core.whitespace=cr-at-eol diff --check origin/main..HEAD` passes. The plain-diff CRLF report is not stray whitespace. The Git warning that the LF working copy of this plan will be converted to CRLF follows `core.autocrlf=true`; no line-ending churn is in the diff. No migration activation, live/non-test database, portal browser, Foundry, merge or C20 work was performed.


### 10.19 Final-head CI follow-up after review records (Codex, 2026-12-09)

**Head and base.** The first review-record commit `f20ec8274d1f88127900d9a00b7a43e819b94ab1` advanced PR #89 beyond the reviewed code head `445d52aca9919090ad58ca4402938419d344ffbd`. The base remained `091471fec3ceef418f18084f259a10fda4a65fa7`; the synthetic merge SHA was `77d93648ee6dfebe6081413e9510aa894aabd0f9`. CI run `48385412001` was associated with PR head `f20ec8274d1f88127900d9a00b7a43e819b94ab1` (not that synthetic SHA).

**Attempt 1.** The full workflow completed with 13/14 jobs successful. Eight backend shards, migrations, lint/type, Foundry, image/compose and named-volume jobs passed. The portal job failed `WorldsPage.filter.test.tsx > WorldsPage filter > F11: campaign-visible worlds are added to a limited response, and the note says so truthfully`: expected the announcement spy call, got zero. Portal totals were 6,065 passed, 1 failed (466 files; 465 passed, 1 failed). Lint and build were skipped after the test step failed.

**One failed-job rerun (same run, latest attempt).** The failed portal job was rerun once under DEVELOPMENT Section 11.3. The F11 case passed, but a different test failed: `ItemDefinitionPages.save.test.tsx > item definition save: request identity > re-sends an unresolved attempt by Save or Retry with the same key, body and version`, expected two POSTs, observed one. Totals again were 6,065 passed, 1 failed (465 files passed, 1 failed); portal lint/build were skipped. The eight passing backend shards and other successful jobs were retained; this was a failed-job rerun, not a new full workflow.

Both failing test files and their application code are unchanged in the C19 PR range. No portal files changed between `445d52aca9919090ad58ca4402938419d344ffbd` and `f20ec8274d1f88127900d9a00b7a43e819b94ab1`. The earlier complete green CI run `48362067437` at the code head included the whole portal suite. A local exact-case selection of the second failure at `f20ec827` passed: `npm test -- --run src/pages/ItemDefinitionPages.save.test.tsx -t "re-sends an unresolved attempt by Save or Retry with the same key, body and version"` (1 passed, 16 skipped). This is separate evidence, not an explanation of either CI failure. The first case passed in the failed-job rerun. No source fix or further broad rerun was made; cause of the two one-off failures remains unresolved.

**Gate result.** Complete passing CI on exact PR head is required by DEVELOPMENT Section 11.3. The green run for `445d52...` does not cover later head `f20ec827...`; run `48385412001` and its one rerun are not green. Therefore the final-head CI gate is **not satisfied**. This record update will advance the PR head again; its green status cannot be inferred from either earlier run and must be checked at the resulting exact head. Owner acceptance and the owner's merge decision remain separate. No activation gate applies under A-2. The PR remains draft and unmerged; no C20 work started.


### 10.20 Exact-head CI completion after the failed-job rerun (Codex, 2026-12-09)

**Result at records head.** CI run `48392001942` completed successfully with **14/14 jobs passed** at PR head `0ab6adf8a3c0735baf7251bfe96647715faf0106`, base `091471fec3ceef418f18084f259a10fda4a65fa7`, synthetic merge SHA `4c9d95f2ce2f66c1d0cb3e5b2be674c6f16cd971`. All eight PostgreSQL test shards, migrations, lint/type, portal tests/lint/build, Foundry tests/packaging, image/compose smoke and named-volume jobs succeeded. The initial failed run `48385412001` and its failed portal-job rerun remain separate historical evidence as recorded in Section 10.19; neither is erased by this succeeding run.

This CI result covers the reviewed code plus first documentation-only record commit `f20ec8274d1f88127900d9a00b7a43e819b94ab1`. This follow-up record commit advances the PR head again. Under DEVELOPMENT Section 11.3, check complete CI on the resulting exact head before claiming the CI gate is satisfied. No PR status change, merge, activation or C20 work was performed.


### 10.21 Merge verification and bookkeeping (Opus, 2026-12-10)

The owner reported the merge and a passing CI/CD run. Verified from GitHub and git at `phase15/completion`:

| Fact | Evidence |
|---|---|
| Merge | PR #89 merged by the owner at 2026-12-10 00:51:02 UTC as `452aca8f0f23e611e90afcca4687bacd907cdb17` into `main`. Parents: `091471fec3ceef418f18084f259a10fda4a65fa7` (the C18 merge, the PR base) and `91cc996300d05dd32d7eb8ab35d18bb33ed5621f` (the PR head). |
| Merged equals reviewed | The merge tree `fb3f71814d6111520df0b25b7d24c9f9bab49c84` equals the PR head's tree. The head adds only documentation records to the reviewed code head `445d52aca9919090ad58ca4402938419d344ffbd` (§10.18–§10.20). |
| Pre-merge PR CI | Run `48396346212` (`pull_request`, attempt 1) on PR head `91cc9963…`: 14/14 jobs passed. This is the exact-head gate §10.20 left open. |
| Post-merge CI | Run `48443356660` (`push` to `main`, attempt 1) on merge `452aca8f…`: 14/14 jobs passed (eight PostgreSQL 18 shards, migrations, lint and type, portal tests/lint/build, Foundry, image and compose smoke, named volume). The repository's only workflow is CI; there is no separate deployment workflow, so "CI/CD" here is this run. |
| Integration | `phase15/completion` was fast-forwarded from `91cc9963…` to `452aca8f…` and pushed; no rebase, reset or force. |

**Preserved.** The failed run `48385412001` and its failed portal-job rerun (§10.19), the earlier failed attempts (§10.17), every PASS WITH VERIFICATION LIMITS verdict with its limits, the changed-module coverage record (§10.16) and the T02 savepoint-harness limit stay as recorded.

**Acceptance scope.** The merge establishes only what the register's rules give a merge: C19's included slices were independently reviewed, its acceptance cases passed, and CI passed on the integration head. It is the owner's sign-off of the ownership-intent behavior change (§1.1). It is **not** P15 acceptance, [actor-s](work-register.md#actor-s) or [actor-b](work-register.md#actor-b) acceptance, a browser, persona, accessibility or zoom check, or evidence that revision 164 has run against any real database. Upgrading the owner's database past revision 164 remains the owner's own act under OD-C19-1 (b). Under A-2 no activation or recovery drill applies; the consolidated backup and restore check stays at Phase 17 ([restore](work-register.md#restore)). The interim material-state limitation (ADR 0021 §4.11) stays recorded.

**Downstream.** C19 merged satisfies the stated prerequisite of [P15-C20-S03](work-register.md#p15-c20-s03). It does not change C20's execution order: [C20-S01](work-register.md#p15-c20-s01) is planned first ([C20-S01 plan](p15-c20-s01-hit-points-plan.md)).
