# P15-C19 plan: cut over item state, possession and attunement, and remove retired timeline state

**Status (2026-12-08):** Planned (Opus). No implementation has started. S01-T01 is the first unblocked task; its baseline is this planning commit. Owner decision OD-C19-1 (what the removal revision does on a database whose retired tables still hold rows) blocks S02-T01 only. By the owner's direction there is no separate mandatory plan-review round: each task follows Opus planning, then Sonnet implementation, then Luna review. Nothing in this plan authorizes a database reset, deployment, a PR or a merge, or any operation on the owner's databases.

**Baseline:** `phase15/completion` at `091471fec3ceef418f18084f259a10fda4a65fa7`, the C18 merge (PR #88), equal to `origin` and `origin/main`. Migration head: `162_conditions_resources_cutover`. Untracked and preserved: `.g4-live-ids.json`. The merge, its CI and the owner's pre-release policy (ADR 0021 amendment A-2) are recorded in [C18 plan §10.15](p15-c18-conditions-resources-cutover-plan.md#1015-c18-merge-verification-and-pre-release-policy-reconciliation-opus-2026-12-08).

**Register rows:** [P15-C19](work-register.md#p15-c19), [S01](work-register.md#p15-c19-s01), [S01-T01](work-register.md#p15-c19-s01-t01), [S01-T02](work-register.md#p15-c19-s01-t02), [S02](work-register.md#p15-c19-s02), [S02-T01](work-register.md#p15-c19-s02-t01), [S02-T02](work-register.md#p15-c19-s02-t02). Withdrawn record: [g3-live](work-register.md#g3-live). Downstream: [P15-C20-S03](work-register.md#p15-c20-s03), [actor-s](work-register.md#actor-s), [restore](work-register.md#restore).

**Governing sources:**
- [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md): §3.1, §3.1.1 (OD-20, OD-22, R19-11 split revision checks, R19-12 ownership intent), §3.2, §3.3, §3.5, §3.7 (ED-12), §3.9, §3.10, A-1 (§4.9) and **A-2 (§4.10)**.
- [Rules foundations](rules-foundations.md): §5.1, X19, X22, T34, T36–T39, T50, T51, T57, T65, T80.
- The [C15 plan](p15-c15-campaign-state-staging-plan.md) §2.3, §3.1–§3.3 and §5.2 (the staged item tables); the [C16 plan](p15-c16-origin-aware-event-visibility-plan.md) §3.3–§3.6 (disclosure, attribution, correction gate); the [C17](p15-c17-character-core-cutover-plan.md) and [C18](p15-c18-conditions-resources-cutover-plan.md) plans §8.7 and their records.
- [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification) and [test grading](test-grading.md).
- [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md): §13.6, §25 (with the A-2 note in §25.5), and the sections on triggers, comments, grants and migrations, with the §34 anti-patterns.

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

**Kept:** fresh-schema install and the full downgrade round trip (CI); authorization, campaign isolation, refusal, atomic writes, keyed replay and concurrency; event attribution and the C16 disclosure rules; required client compatibility (§3.9). Events, effects, attributions, audit rows and receipts are never rewritten or deleted. Merged migrations are never edited. **No reset is authorized.** No agent runs a migration, reset or restore against the owner's databases. Upgrading one of them past revision 164 is the owner's own act and follows OD-C19-1 (§4.2).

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
- **No references.** No foreign key, view or rule references any retired table. Event effects name components as strings, and historical audit rows name tables as strings; neither is a reference, and neither is rewritten.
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

- **Tables:** all six retired tables are dropped (§2.9). Revision 164 drops them explicitly, never with `CASCADE` (DATABASE_CONVENTIONS §25.3).
- **Functions:**
  - every function that, by catalog evidence (E0), only a dropped table's triggers use is dropped;
  - `rules.enforce_world_ruleset_still_in_use()` is rewritten without its legacy branches;
  - every shared function is kept, and its comment is updated where it names a dropped table.
- **Empty-table precondition:** per OD-C19-1 (§4.2).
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
| **(a) Refuse (recommended)** | 164's upgrade checks the six tables first. If any holds a row it raises with a message naming the [reset procedure](../operations/reset-development-database.md), and nothing changes | Destruction happens only through the separately authorized reset, matching revision 155's precedent for retained builds. A database with legacy rows must be reset before it passes 164. The owner's development database likely needs that already for revision 155 (OD-C17-2) |
| (b) Drop unconditionally | The upgrade discards legacy rows | The data needs no preservation (A-2), but the upgrade itself becomes a destructive operation on whichever database it reaches |
| (c) Defer removal | 164 is not written; legacy tables stay, with G3 left unblocked | Retention without a dependency, which A-2 withdraws. It needs another write block, which the owner asked to avoid |

It blocks S02-T01 only.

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

### 5.1 `163_item_ownership_change_event_type` (S01-T01)

- **Upgrade:** seed `narrative.event_types` row `item_ownership_changed` ("Item ownership changed"), following revision 133's pattern.
- **Downgrade:** refuse if an event uses it; otherwise delete the row.
- **Seeds and pins:** no seed file is edited (§25.4). Event-type count pins, if any, are adapted and listed.

### 5.2 `164_remove_retired_timeline_mechanical_state` (S02-T01)

- **Precondition:** per OD-C19-1.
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
  - **E2. Precondition.** A row in any retired table makes the upgrade behave as OD-C19-1 records, and changes nothing else.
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
  - **D3. Precondition.** As OD-C19-1 records: under (a), a seeded row makes the upgrade fail with the reset-procedure message, and every table and function is unchanged.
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
  - **A1. Independence (T36, T38).**
    - A awards X to K with `unchanged`, then equips, consumes and attunes it.
    - B's GM and A's player read their own campaign's inventory (A's player reads A).
    - The party inventory in A lists X, and in B it does not.
    - B awards X to another character with `unchanged`.
    - Every read in both campaigns matches its own writes only.
    - `item_ownership` is unchanged throughout.
  - **A2. Shared ownership (T37, T39 part).**
    - A's GM changes X's owner to K with `change_item_ownership`.
    - B's authoring view shows the new owner, and possession is unchanged in both campaigns.
    - A's player is refused on `…/ownership` and on award and transfer, with no event.
  - **A3. Mixed correction end to end.** The ADR R19-11 sequence and variant through the routes, with a keyed replay of the correction returning its receipt.
  - **A4. Branch.** C reads X unheld and unattuned, and C's award is independent.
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

No records yet.
