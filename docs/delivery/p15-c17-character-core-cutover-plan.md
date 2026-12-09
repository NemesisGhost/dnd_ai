# P15-C17 plan: cut over character core state to campaign-keyed storage

> [Owner clarification on material timeline history](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#material-timeline-history). Ordinary HP and other routine accounting remain campaign-scoped. Death, revival and persistent transformation belong to the P16 material-history contract. Completed G1 evidence and its limits remain at the recorded heads.

**Pre-release policy note (2026-12-08, ADR 0021 [A-2](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#410-amendment-a-2-pre-release-until-phase-17-owner-decision-2026-12-08)):** the §8.5 activation criteria are withdrawn as a development prerequisite (withdrawn, not passed). The g1-live records (§10.18 INCOMPLETE and §10.19 supplemental PASS, combined PASS with verification limits) are preserved unchanged. The legacy `campaign.character_state` table and revision 161's write block are removed by P15-C19 revision 164 ([C19 plan §3.10](p15-c19-item-state-cutover-plan.md#310-removing-retired-storage-s02-t01-revision-164)). OD-C17-2 stays open as the owner's own choice and gates no development task. Nothing else below is changed.

**Plan review state (2026-12-05):** The two plan findings and their corrections were reviewed and recorded in §10.3; historical scores 9/10 and 8/10 remain at §10.1. The owner approved OD-C17-1 option (a) in §10.8. S02-T01–T03 and combined S02 are independently reviewed in §§10.10, 10.12 and 10.14; W1h resolves S02-T01-F1 while retaining its historical 7/10 score. OD-C17-2 remains open; these records authorize no database reset, activation, deployment, PR or merge.

**Status (2026-12-05):** S01 and combined S02 are independently reviewed. The C15 A2 schema-test correction is reviewed in §10.16; checkpoint preparation may resume, subject to exact-head CI and the checks CI omits. OD-C17-2 remains open. No reset, G1 activation, deployment, PR or merge is authorized by this plan record.

**Status update (2026-12-06):** Combined g1-live acceptance is PASS with verification limits; the original Section 10.18 INCOMPLETE verdict is preserved and the supplemental three-case completion is recorded in Section 10.19. OD-C17-2, operational activation and actor-s acceptance remain pending; this update authorizes no development reset, deployment or activation.

**Baseline:** `phase15/completion` at `523a998365ccffe074270abda2563228fe6c535c`, equal to `origin`. It contains the C16 merge `f803e0a450cf948c8b3bc70d269a7adfb04b456e` (PR #86) and the C16 merge, g4-live and cleanup records. Migration head: `160_effect_authoring_rule`. Untracked and preserved: `.g4-live-ids.json` (synthetic g4-live IDs, no credentials).

**Register rows:** [P15-C17](work-register.md#p15-c17), [S01](work-register.md#p15-c17-s01), [S01-T01](work-register.md#p15-c17-s01-t01), [S01-T02](work-register.md#p15-c17-s01-t02), [S02](work-register.md#p15-c17-s02), [S02-T01](work-register.md#p15-c17-s02-t01), [S02-T02](work-register.md#p15-c17-s02-t02), [S02-T03](work-register.md#p15-c17-s02-t03); records [g1-live](work-register.md#g1-live) and [g4-live](work-register.md#g4-live). Downstream: [P15-C18](work-register.md#p15-c18), [P15-C19](work-register.md#p15-c19), [P15-C20](work-register.md#p15-c20), [actor-s](work-register.md#actor-s), [transfer](work-register.md#transfer).

**Governing sources:** [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) §3.1, §3.2, §3.3 (corrections), §3.4, §3.5, §3.7, §3.9, §3.10 and amendment A-1 with its Phase 15-wide application (§4.9), §5; [rules foundations](rules-foundations.md) §5.1 (a+C), X13, the P03-S obligations and T1, T18, T22, T24, T33, T54, T55, T57, T62; the [C15 plan](p15-c15-campaign-state-staging-plan.md) §2.1, §3.1–§3.3 and §8.3; the [C16 plan](p15-c16-origin-aware-event-visibility-plan.md) §3.3–§3.6, §8.3, §8.4 and §10.22–§10.24; [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification); [test grading](test-grading.md); [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md) §13.6 and the sections on triggers, comments, migrations and grants, with the §34 anti-patterns.

## 1. Entry, policy and boundaries

### 1.1 Entry

- **Checkpoint entry** (register): [P15-C15](work-register.md#p15-c15) merged (met, PR #85 `a8e3911e`) and [P15-C16-S01](work-register.md#p15-c16-s01) independently reviewed (met, [C16 plan §10.10](p15-c16-origin-aware-event-visibility-plan.md#1010-bounded-re-review-of-c16-t02-f1-codex-2026-12-04)).
- **G4 before G1.** C16 merged (PR #86, `f803e0a4`; [C16 §10.22](p15-c16-origin-aware-event-visibility-plan.md#1022-pr-86-merge-verification-codex-2026-12-05)). [g1-live](work-register.md#g1-live) requires g4-live: satisfied by the committed evidence (§8.2).
- **Slice gates.** S01 has no gate beyond checkpoint entry and this plan's review (including Luna's bounded re-review of the §10.2 corrections). S02 is gated on S01's independent review (register criteria). S02-T01 is also gated on owner decision OD-C17-1 (§4.2).

### 1.2 Disposable-data policy (A-1) carried through C17

| Withdrawn under A-1 | What C17 does instead |
|---|---|
| Conversion, copy, backfill or inference of legacy `campaign.character_state` rows into campaign rows | **None.** `campaign.campaign_character_state` starts empty. A campaign row exists only after `initialize_character_state` in that campaign. |
| The dual-read period, the GM-only `legacy_shared_state` fallback and its label | **None.** No reader ever consults a legacy row, for any caller. |
| The family manifest, membership hashes, markers, drift, retained-data review, stopped-writer windows | **None.** The g1-live record keeps a recovery check on synthetic disposable data (§8.4). |
| Lineage seeding of branch campaigns | Stays disabled ([transfer](work-register.md#transfer)). A campaign without a lineage starts without character-core state (ADR §3.4 item 3, T24). |

Kept: fresh-schema install and upgrade, authorization, campaign isolation, refusal, atomic writes, keyed replay, concurrency, backup and restore of the switched schema, and client compatibility. Historical rows (legacy state rows, events, effects, attributions, audit, receipts) are never rewritten or deleted. Legacy rows stay in place, **unread and write-blocked** (§3.10).

### 1.3 Exact scope

**In C17 (G1, character core: `campaign.campaign_character_state`).**
- Every reader and writer of the legacy `campaign.character_state` row (§2), switched together to the route campaign's `campaign_character_state` row: starting state, hit points, the active build and its activation, encounter damage (and the Foundry combat sync that reaches it), corrections of `current_hit_points` and `character_build_id` effects, the character view, the character sheet, the builds list, encounter preparation and AI context assembly.
- `resolve_campaign_active_build`, replacing `queries/character_build_resolution.resolve_effective_character_build_id` (C16's transitional RC10 lapses).
- The encounter-damage `last_event_id` repair (X13) and the explicit refusal of campaign-less encounter damage.
- Lifting the transitional `campaign_build_activation_requires_isolation` guard, once its preconditions hold (§3.6).
- Revision 161: the legacy write block for `campaign.character_state` and the G1 table comments (§5).
- The development-data script's G1 writes, and the G1 entries of the staging guard.

**Not in C17.**
- **G2 (C18):** `character_conditions` and `character_resources` and their commands, routes, Foundry calls and the portal `NpcRuntimePanel` condition and resource writes. They keep reading and writing the legacy timeline tables, and `campaign_character_conditions` / `campaign_character_resources` stay staged.
- **G3 (C19):** item state, possession and attunement, split tokens, ownership intent, ED-12. Inventory and attunement on the sheet route stay legacy.
- **C20:** controller intents, including the HP intents, and the ADR §2.8 controller lock scope.
- **transfer (OD-21):** lineage seeding and cross-campaign copy stay disabled and unbuilt.
- **belief-token** and every C16 disclosure rule: unchanged.

**Cross-family dependencies** are stated explicitly in §8.6; none is silently absorbed.

### 1.4 Stages and what each supplies

| Stage | What it is | What it does not supply |
|---|---|---|
| Implementation | A task's implementation and records commits on `phase15/completion`, with the task's targeted checks and probes | Review, merge, recovery evidence, activation or acceptance |
| Review | Luna's independent bounded review of a task, recorded as a dated §10 subsection | Merge or activation |
| Merge | The C17 checkpoint PR merged by the owner after every task review and complete passing CI on its exact head; main push CI recorded | Recovery evidence, activation or acceptance |
| Recovery verification (g1-live) | A post-merge synthetic backup/restore drill of the switched schema with an API visibility and write matrix (§8.4) | Activation or acceptance |
| Activation | The owner-approved event that runs the merged code and revision 161 against the owner's environment (§8.5) | Acceptance |
| Owner acceptance | [actor-s](work-register.md#actor-s), after g1-, g2- and g3-live | — |

Intermediate task heads on `phase15/completion` are never activation candidates. Only the merged checkpoint is.

## 2. Inventory

Verified at the baseline by source search over `src/dnd_ai`, `scripts/`, `portal/src`, `foundry-module/scripts` and `tests/` for `campaign.character_state`, the commands and queries that touch it, and their callers. All access is raw SQL text.

### 2.1 The table

`campaign.character_state` (legacy, PK `(timeline_id, character_id)`) and its staged replacement `campaign.campaign_character_state` (PK `(campaign_id, character_id)`, revision 157) hold the same columns: `current_hit_points`, `maximum_hit_points`, `temporary_hit_points`, `exhaustion_level`, `death_save_successes`, `death_save_failures`, `initiative`, `transformed_into_id`, `character_build_id`, `last_event_id` and the timestamps. The campaign table adds `campaign_id`, the denormalized `timeline_id` (K1) and `origin_id` (`mechanical_state_origins`, seeded `initialized` only). Its triggers already enforce K1, K2, W1, B1 and E1 ([C15 §3.2](p15-c15-campaign-state-staging-plan.md#32-integrity)).

### 2.2 Writers

| Site | Writes | Today's lock and token |
|---|---|---|
| `commands/character_builds.initialize_character_state` | `INSERT … ON CONFLICT (timeline_id, character_id) DO NOTHING`; 409 `character_state_exists` | Operation scope, character `FOR SHARE`; administrative (no event, `last_event_id` NULL) |
| `commands/character_builds.activate_character_build` (`_lock_state`) | `character_build_id`; the first activation on untouched state is administrative, later ones write a `character_build_activated` event, a `character_build_id` effect and its attribution, and `last_event_id` | Operation scope, character `FOR SHARE`, build lookup, X4 (400 `build_ruleset_mismatch`), the transitional guard (409), state row `FOR UPDATE`; token `expected_active_build_id` |
| `commands/character_state._adjust_hit_points_impl` (route `POST …/hit-points`, also Foundry) | `current_hit_points`, `last_event_id`; event `hit_points_adjusted`, effect, attribution | Route authorization only; state row `FOR UPDATE`; no character anchor lock |
| `commands/encounters._resolve_combat_turn_impl` (`_character_hit_points`; encounter `turns`; Foundry `combat-sync` through `commands/integration.apply_foundry_combat_sync`) | `current_hit_points` **without `last_event_id`** (X13); event `combat_damage_dealt`, effect, attribution to the **asserted** campaign | Encounter `FOR UPDATE` with the campaign assertion, state row `FOR UPDATE` |
| `commands/event_corrections._compensate` | `current_hit_points` or `character_build_id` restored to `previous`, `last_event_id` = correcting event | Operation scope, event row `FOR UPDATE`, C16 full-visibility gate, state rows |
| `scripts/setup_phase13c_dev_data.py` (`_ensure_character_state`) | Calls `initialize_character_state`, then reconciles the legacy row with direct `UPDATE` | Development tooling |
| Referential actions on the legacy row (schema, not application code) | `ON DELETE CASCADE` from `timeline_id` and `character_id` deletes the row; `ON DELETE SET NULL` from `last_event_id` (revision 066), `character_build_id` (revision 028) and `transformed_into_id` (revision 021) updates it. All three foreign keys are created inline, so they are validated and not deferrable. | Run by PostgreSQL when the referenced timeline, character, event or build is deleted |

**Who the legacy write block (§5) stops.** Every SQL writer of `campaign.character_state`: the application commands above (switched away in S01-T02, so they no longer issue such statements), the development-data script, and any direct statement by `app_read_write` or `migration_owner`. It does not stop `DELETE`, which stays intentionally permitted (R8), or the referential `SET NULL` outcome it is designed to allow. A superuser, a session in `session_replication_role = replica`, or the table owner disabling the trigger bypasses it, as for every trigger in this schema.

**No writer exists** for `temporary_hit_points`, `exhaustion_level`, the death saves, `initiative` or `transformed_into_id` (IF-C17-1). They are read-only columns: a campaign row gets their defaults at initialization and keeps them.

### 2.3 Readers

| Site | Reads | Callers |
|---|---|---|
| `queries/character.get_character_view` | HP, temporary HP, exhaustion, death saves (full tier) | `GET /campaigns/{id}/characters/{id}` (portal, Foundry `GET` character); `domain/context_assembly` (AI NPC conversation, NPC full view and requester summary) |
| `queries/character_sheet.get_character_sheet_view` | The active build through `resolve_effective_character_build_id` | `GET …/characters/{id}/sheet` (portal `api/characterSheet.ts`) |
| `queries/character_builds.get_character_builds` | `state.initialized`, current and maximum HP, the active build through the resolver | `GET …/authoring/characters/{id}/builds` (portal `CharacterBuildPages.tsx`) |
| `queries/character_build_resolution.resolve_effective_character_build_id` | Local row, then attributed build effects in `campaign.effective_events(timeline)` (C16 RC10), then ancestors' administrative rows | Sheet and builds list |
| `queries/encounter_preparation.get_encounter_preparation` | Participant HP, `LEFT JOIN` on the **timeline** | `GET` encounter preparation (portal) |
| `commands/encounters._character_hit_points` | HP `FOR UPDATE` | Encounter damage |
| `commands/event_corrections._assess_effect` | HP and build, compared **by value** with the effect's `new_value` (IF-C17-5) | Preview, void, correct |

### 2.4 Routes (paths, methods and payloads unchanged by C17)

`POST /campaigns/{id}/authoring/characters/{id}/state/initialize`; `GET …/authoring/characters/{id}/builds`; `POST …/builds/{build_id}/activate`; `POST /campaigns/{id}/characters/{id}/hit-points`; `GET /campaigns/{id}/characters/{id}` and `…/sheet`; the encounter `turns`, `end` and preparation routes; `POST /campaigns/{id}/integration/foundry/combat-sync`; the event-correction preview, void and correct routes. No route is added or removed.

### 2.5 Indirect callers

- **AI context assembly** reads the NPC's HP through `get_character_view` with the route campaign. It switches with the view.
- **The Foundry combat sync** applies damage through `_resolve_combat_turn_impl`, always scoped to the authorized campaign since R01 E3. Its keyed replay (`external_operation_id`) rebuilds the HP result from its own event's `current_hit_points` effect and reads no state table; it is unchanged.
- **Idempotent replay** (`security.idempotent_requests`, campaign store) returns stored receipts and reads no state; fingerprints are unchanged.
- **The R01 route manifest** (`tests/r01_route_manifest.json`) records each command's written tables. Six entries name `campaign.character_state` and change to `campaign.campaign_character_state`; nothing else in it may change.
- **The audit change log**: the HP, initialize and activate routes record `schema_table=("campaign", "character_state")`.
- **The effect registry** already classifies `current_hit_points` and `character_build_id` as `campaign_mechanical`. No new code or event type is emitted.

### 2.6 Clients

- **Portal:** `api/characterBuilds.ts`, `pages/CharacterBuildPages.tsx` (`state.initialized`, initialize, activate; error codes `character_state_missing`, `character_state_exists`), `api/characterSheet.ts`, `components/NpcRuntimePanel.tsx` (HP write; code `character_state_not_initialized`), the encounter preparation view. The portal has no handling for `campaign_build_activation_requires_isolation`; the code reaches its generic error path.
- **Foundry:** `foundry-module/scripts/api-client.mjs`: `GET` character, `POST hit-points`, `POST combat-sync`, `sync-state`. Conditions and resources are G2.
- **No client change is planned.** Each task runs the affected portal and Foundry tests to prove it (§7).

### 2.7 Timeline and branch behavior

| Situation | Today | After C17 |
|---|---|---|
| Two campaigns on one timeline | Share one row per character: HP, build and activation leak across campaigns | Each campaign has its own row or none (OD-1) |
| A campaign on a branch timeline, no local row | The resolver inherits the parent's build (bounded ancestry; since C16 only this campaign's attributed effects or an administrative baseline) | **Uninitialized.** No ancestry read. The GM initializes and activates explicitly (ADR §3.4, T24) |
| A parent change after the branch | Not visible (bounded history) | Not visible (nothing is read across campaigns) |
| Branch creation, campaign creation, archival | Write no state | Unchanged. Archived campaigns keep their rows (`ON DELETE RESTRICT`) |
| The activation event's world time | The campaign's effective clock on its timeline | Unchanged |

`campaign.effective_events()` and branch ancestry are no longer used by any G1 reader. They stay for events and the disabled lineage seeding.

### 2.8 Tests and shared inventories

- **Tests touching the table, its commands or its factory:** 35 modules (25 database, 4 scenario, 6 unit), plus `tests/factories.make_character_state` (32 call sites). The five branch-inheritance tests named in CHARACTER_SHEET are in `test_query_character_sheet.py`; `test_character_timeline_state.py` and `test_api_character_sheet.py` may hold equivalents. The ADR supersedes them (IF-C17-9).
- **Guards:** `tests/unit/test_campaign_state_staged_only.py` (G1 entry to be removed); `tests/unit/test_scripts_no_authored_content_direct_inserts.py`; `tests/unit/test_effect_attribution_producers.py`; `tests/unit/test_r01_pending_call_sites.py`; `tests/unit/test_foundry_scope_route_mapping.py`.
- **Schema inventories:** `test_role_grants.py`, `test_schema_documentation.py`, `test_data_classification_schema.py`, `test_entity_reference_classification.py` and `alembic check`. C17 adds no table or column, so only revision 161's trigger and comments touch them.

### 2.9 Findings

- **IF-C17-1. No writer for exhaustion, temporary HP, death saves, initiative or transformation.** The S02 criteria say "HP/build/exhaustion writers", but there is no exhaustion writer. These columns switch as read-only campaign columns. Writers belong to the rules or controller work that introduces them (C20, Phase 19).
- **IF-C17-2. Encounter damage omits `last_event_id`** (X13). Repaired in S01-T02.
- **IF-C17-3. The HP route takes no character anchor lock** (ADR §3.5). C17 keeps each command's lock order (§4.3 R1). The anchor `FOR SHARE` arrives with the C20 controller lock scope.
- **IF-C17-4. Campaign-optional mechanical writes.** `_adjust_hit_points_impl`, `adjust_hit_points` and `resolve_combat_turn` accept `campaign_id=None`. Since C16 such a write fails only at commit, through the A5 trigger, with a generic error. C17 makes `campaign_id` required for HP and refuses unscoped damage explicitly (§3.5).
- **IF-C17-5. Correction reversibility for HP and builds compares values,** not tokens. It can reverse an effect whose value was later changed and restored (ABA). After the switch it could also match a legacy-era event against a re-initialized campaign row. Owner decision OD-C17-1.
- **IF-C17-6. The character view mixes families until C18.** After S01-T02 the core fields come from the campaign row and conditions and resources from the legacy timeline tables. This is the restated (a+S) state in rules foundations §5.1, documented in the view's docstring and in CHARACTER_SHEET.
- **IF-C17-7. g4-live limits carried.** See §8.2.
- **IF-C17-8. The S01 title assumes dual-read** (IF-C15-3). Retitled in this commit.
- **IF-C17-9. The superseded branch-inheritance contract.** CHARACTER_SHEET §2.1, DATABASE_MODEL §17, ENTITY_LIFECYCLE §9 and five named sheet tests describe the resolver that C17 removes. S01-T02 replaces them under ADR §3.4 and T24, listing each replaced test.
- **IF-C17-10. The audit table name.** Three routes log `campaign.character_state`. After the switch they log `campaign.campaign_character_state` (§4.3 R6).
- **IF-C17-11. The development-data script writes the legacy row directly.** It would fail against the write block. It switches in S01-T02 (C15 handoff).

## 3. Contracts

### 3.1 The switch

- **One source of truth.** After S01-T02, character-core state is the route campaign's `campaign_character_state` row, and nothing else. Every G1 read and write is keyed `(campaign_id, character_id)` with `campaign_id` = the authorized route campaign (or, for encounter damage, the locked encounter's campaign, which must equal it; §3.5).
- **Legacy rows.** After S01-T02 no runtime path reads or writes `campaign.character_state`, corrections included (§3.7). After S02-T01 revision 161 also refuses new writes at the database (§3.10, §5). *(Corrected 2026-12-05 for finding §10.1-1; was: "After S01-T02 no runtime path reads `campaign.character_state` except the correction code until S02-T01. After S02-T01 none reads or writes it".)*
- **No coexistence.** No reader combines a campaign row with a legacy row, another campaign's row or an ancestor's value, for any caller.

### 3.2 Resolution and read semantics

A new module, `src/dnd_ai/queries/campaign_character_core.py` (S01-T01), owns:

- `read_campaign_character_core(connection, *, campaign_id, character_id) -> CampaignCharacterCore | None`: the campaign row's columns, or `None` ("uninitialized").
- `resolve_campaign_active_build(connection, *, campaign_id, character_id) -> ActiveBuildResolution`, with `status` one of:
  - `usable` — the row names a build whose version equals the campaign's pin and whose scope is `world_shared`, or `campaign` with `origin_campaign_id` = this campaign;
  - `none` — no row, or the row's `character_build_id IS NULL` ("explicitly no active build");
  - `incompatible_ruleset_version` and `out_of_scope` — defensive only: no command can produce them under A-1 with lineage disabled (a test produces them by an administrator statement).

| Reader | Initialized row | No row (uninitialized) |
|---|---|---|
| Character view (full tier) | The row's values | HP, temporary HP, exhaustion and death saves `null` (today's no-row shape) |
| Builds list | `state.initialized = true`, HP, `active_build_id` if `usable` | `state.initialized = false`, HP `null`, `active_build_id` `null` |
| Sheet | The `usable` build's sheet | Today's empty sheet (`character_build_id` `null`) |
| Encounter preparation | Participant HP from the encounter campaign's row | `null` |
| HP write | Applies | 409 `character_state_not_initialized` |
| Activation | Applies | 409 `character_state_missing` |
| Encounter damage | Applies (§3.5) | Turn recorded, no HP event (today's untracked-target rule; §4.3 R4) |

A non-`usable` status other than `none` reads as no active build everywhere. No response gains a field (§4.3 R3).

- **One answer for every authorized caller:** GM, player, controller, Foundry device and audience mode alike. There is no GM-only fallback.
- **Non-disclosure first.** Each route's existing authorization, visibility and player-character gates run before any state read. An unauthorized caller gets today's non-disclosing answer, never an "uninitialized" signal. Nothing distinguishes "uninitialized here" from "initialized in another campaign".
- **Initialization stays explicit and per campaign.** Nothing creates a row implicitly: not campaign creation, branching, activation, encounter damage, a Foundry sync, a correction or a read.

### 3.3 Authorization and boundaries

| Boundary | Rule after C17 |
|---|---|
| Campaign | State is read and written only in the route campaign (ADR §3.5). No command reads or writes another campaign's row. Corrections act only in the effect's origin campaign, which C16's gate already requires to equal the route campaign. |
| World | The character belongs to the campaign's world. Commands check it as today, and the W1 trigger refuses otherwise. The transformation target is checked by W1. |
| Ruleset | X4 compares the build's version with the **route campaign's** pin, so it is per campaign without change. The resolver re-checks the version on read (`incompatible_ruleset_version`). |
| Build scope | `world_shared` builds are usable by any campaign on the world with a matching version. `campaign` builds only by their origin campaign: listed, read, activated and resolved there. Another campaign's build is the activation's 404, exactly as an unknown id. |
| Capabilities | Unchanged: `canon.edit` (with the Foundry `character_state_sync` scope on the HP route) for writes; the existing tier rules for reads. C17 grants no player or controller a new write. |
| Visibility | The C13 player-character reference gate on initialize, activate and the builds list is unchanged. |

### 3.4 Writes: lock order, final checks, keyed replay and atomicity

Each command keeps its existing lock order. The legacy row lock is replaced by the campaign row lock at the same position (§4.3 R1).

| Command | Lock order after C17 | Final checks |
|---|---|---|
| `initialize_character_state` | Operation scope (world, membership, account, campaign `FOR SHARE`) → character `FOR SHARE` → `INSERT INTO campaign.campaign_character_state (campaign_id, timeline_id, character_id, current_hit_points, maximum_hit_points, origin_id) … ON CONFLICT (campaign_id, character_id) DO NOTHING` | 409 `character_state_exists` when not inserted. `origin_id` = `initialized`. Administrative: `last_event_id` NULL. |
| `activate_character_build` | Operation scope → character `FOR SHARE` → build lookup (scope filter) → X4 → [the guard until S02-T02] → campaign row `FOR UPDATE` | Token `expected_active_build_id` under the lock; 409 already active; the first activation on an untouched row stays administrative (§4.3 R2); later ones write the event, effect, attribution (route campaign) and `last_event_id`. |
| `_adjust_hit_points_impl` | Route authorization → session-campaign check → world check → campaign row `FOR UPDATE` | 409 `character_state_not_initialized`; the event, effect, attribution and row update with `last_event_id`; `campaign_id` is a **required** keyword (IF-C17-4). |
| `_resolve_combat_turn_impl` | Encounter `FOR UPDATE` with the campaign assertion → turn rows → the encounter campaign's row `FOR UPDATE` | §3.5. |
| Corrections (keying in S01-T02; decided rule in S02-T01) | Operation scope → event `FOR UPDATE` → C16 visibility gate → the origin campaign's row `FOR UPDATE` | The interim value rule, then OD-C17-1's rule (§3.7); the correcting event's effects are attributed to the same campaign. |

- **Route final checks are unchanged:** R01 `plan.finalize(connection)` stays the last statement of every route; the C16 A5 trigger checks attributions at commit; E1 refuses a `last_event_id` of another campaign or a campaign-less event; K1, W1 and B1 refuse cross-campaign, cross-timeline and cross-world rows.
- **Keyed replay is unchanged.** The HP, initialize and activate routes replay from the campaign idempotency store, with the same fingerprints. The combat sync replays from its operation record and its own event's effects. A replay never reads or writes a state row, and never a legacy row. A receipt stored before C17 replays as stored.
- **Atomicity.** Each command commits its state row, event, effects, attributions, audit row and idempotency completion in one transaction, or nothing. No command writes both a legacy and a campaign row. After S02-T01 the database refuses any legacy write.
- **Concurrency.** Two campaigns' writes take different row locks and never wait on each other (T22). Two writes in one campaign serialize on that row, as today.

### 3.5 Encounter damage

- **State campaign.** Damage reads and writes the row of `locked.campaign_id`, the just-locked encounter's campaign.
- **Campaign required.** When damage would apply (`hit` is not false, `damage_amount > 0` and a target is named) and the caller asserted no campaign (`campaign_id is None`, the unscoped mode), the command refuses with a new `SafeMessageError` 409 `encounter_campaign_required` **before writing anything**, including the turn rows. A campaign-less encounter can be reached only in the unscoped mode, because a scoped assertion against it is already the non-disclosing 404. No route uses the unscoped mode. The Foundry sync is always scoped (R01 E3). A turn without damage keeps working unscoped.
- **Token repair (X13).** The damage update sets `last_event_id` to the damage event. That event's `campaign_id` equals the row's campaign (E1).
- **Attribution.** The attribution campaign is the asserted campaign, which equals `locked.campaign_id` under the lock.
- **Uninitialized target.** A target with no row in the encounter's campaign is treated as today's untracked target: the turn is recorded, with no event, and `previous_hit_points` and `new_hit_points` are `null` (§4.3 R4). The target's rows in other campaigns are never read.

### 3.6 Build activation and the isolation guard

- **Campaign-only activation.** Activation writes only the route campaign's row (ADR §3.7). Two campaigns on one timeline may activate different builds, including builds of different ruleset versions.
- **Why the guard exists.** `campaign_build_activation_requires_isolation` stops a campaign-private build from becoming active in a timeline-wide row ([rules foundations §5.1 (a+C)](rules-foundations.md#51-actor-contract-owner-phase-15)).
- **When it can safely change.** The guard is removed (S02-T02) only when all of these hold, and the review of S02-T02 confirms each:
  1. activation writes only campaign rows (S01-T02);
  2. every G1 reader resolves the build through `resolve_campaign_active_build`, which re-checks scope and version (S01-T02);
  3. corrections restore a build only in the origin campaign's row (S01-T02, under the rule S02-T01 records);
  4. the legacy table refuses writes at the database, so no path can place any build in a timeline-wide row (S02-T01, revision 161).
- **Until then** (S01-T02 to S02-T01 heads), the guard stays, and its existing test stays green.
- **After removal**, a `campaign` build activates only in its origin campaign. Elsewhere it is the 404 of an unknown build, and X4's 400 still precedes the state lock. The error class `CampaignBuildActivationRequiresIsolationError` and its code are deleted. The portal needs no change, because it never handled the code.

### 3.7 Corrections

C16's gate (fully visible to the route campaign, which is the attributed origin) runs first and is unchanged. Then, for `current_hit_points` and `character_build_id` effects:

- **Switched with the row (S01-T02; corrected 2026-12-05 for finding §10.1-1).** `_assess_effect` and `_compensate` read and write the origin campaign's row only (`campaign_id` = the route campaign), in the **same commit** as every other G1 reader and writer. No head after S01-T02 has a correction path that reads or writes the legacy row. A missing campaign row makes the effect not reversible (`state_changed`).
- **Why switch rather than refuse.** Luna's two options were to switch corrections with the row, or to make them refuse until S02-T01. Switching is chosen:
  - A refusal would remove the only reversible mechanical family that C16's correction tests use as their vehicle (`test_api_event_corrections.py`, `test_event_correction_concurrency.py` and the C16 gate cases). Those tests would have to be rewritten around another family for one interim task, and then rewritten back.
  - Switching keeps the reversal and the readers on the same row at every head. That is the coherence the finding requires: a correction that reports success changes the value the readers return.
- **Interim rule (historical, S01-T02).** From S01-T02 until S02-T01, reversibility used today's value comparison alone. Those interim heads could reverse ABA and equal-valued pre-switch events; they were never activation candidates (§1.4). S02-T01 applies the now-recorded owner decision.
- **Reversibility (S02-T01; OD-C17-1 option (a)).** An HP or build effect is reversible only if the origin campaign row's `last_event_id` equals the corrected event **and** its component equals the effect's `new_value`. This closes ABA and legacy-era matches. Because the token is shared by HP and build, a later HP change makes an earlier build activation non-reversible; the GM can activate the earlier build directly.
- **Atomic.** "Nothing is reversed unless every effect is reversible" is kept. The correcting event's effects are attributed to the same campaign in the same transaction, and the row's `last_event_id` becomes the correcting event.
- **Diagnostics** derive only from that campaign's row and the event's own effects. No other campaign's row is read, so no reason discloses one.

### 3.8 Legacy references to the last state-changing event

- **Never carried over.** A legacy `character_state.last_event_id` is never read, copied, compared or returned by a switched path. No campaign row ever inherits it. Nothing is rewritten in the legacy row.
- **Not exposed today, and not added.** No route returns `last_event_id` for character state. C17 adds no such field. The activation token is `expected_active_build_id`, a build id the caller already sees.
- **Campaign tokens are campaign events.** Every event-backed G1 writer sets the campaign row's `last_event_id`, now including encounter damage. The E1 trigger guarantees it names an event of the same campaign, so a token can never point at another campaign's event, a campaign-less event or a withheld legacy event.
- **Pre-switch events.** An HP or build event recorded before S01-T02 changed only a legacy row. From S01-T02 its correction never reads or writes that legacy row. With no campaign row or a different value, it reports `state_changed`. The interim S01-T02 head could still match an equal-valued reinitialized row. Under the recorded option (a), the campaign token cannot name a pre-switch event, so the preview reports `state_changed` and void or correct writes nothing. C16 still decides whether the event is reachable at all, so an unattributed retained event stays the single 404, with no reason.

### 3.9 Compatibility

- **Unchanged:** every route, method, path, request field, response field and type; every status code; the error codes `character_state_not_initialized`, `character_state_exists`, `character_state_missing`, `build_ruleset_mismatch`, `build_already_active`, `clock_required`, `stale_write`, the build's 404 `not_found` and the other existing 404s; the Foundry calls and the combat sync's receipt and replay; the portal pages.
- **Intended visible changes** (ADR-approved; documented by the task that makes them):
  1. State is per campaign: a character initialized in A reads uninitialized in B on the same timeline (OD-1, T1, T22).
  2. A branch campaign no longer inherits a parent timeline's build; it starts uninitialized (ADR §3.4, T24).
  3. After the upgrade every existing campaign reads uninitialized until initialized, because legacy rows are unread (A-1).
  4. `campaign` builds activate in their origin campaign (S02-T02). The 409 `campaign_build_activation_requires_isolation` disappears.
  5. Unscoped encounter damage is refused with 409 `encounter_campaign_required` instead of failing at commit (internal callers only).
  6. The audit change log names `campaign.campaign_character_state` for the three routes.
  7. The HP 409's safe message says "in this campaign" instead of "on this timeline". The code is unchanged, and the portal and Foundry key on the code (§4.3 R7).

### 3.10 Schema, grants, metadata, classification, lifecycle and registry

| Item | C17 change |
|---|---|
| Revision 161 `161_character_core_cutover` (S02-T01) | The legacy write block and the G1 comments (§5). No table, column, index, foreign key or grant. No data step. |
| Grants | None. `campaign_character_state` already has the campaign schema's default privileges, and `mechanical_state_origins` is read-only to `app_read_write` (revision 157). |
| SQLAlchemy metadata | None (the tables exist). `alembic check` must stay clean. |
| Data classification | None (no new TEXT or JSONB column). |
| Entity lifecycle | None. Both tables' references are already `BLOCKING`. |
| Effect registry | None. Both G1 codes are already `campaign_mechanical`. |
| Staging guard | S01-T01 allows the new query module. S01-T02 removes the G1 entry (`campaign_character_state`, `mechanical_state_origins`); G2 and G3 stay staged. |
| Legacy-unused guard (new, S01-T02) | `tests/unit/test_character_core_legacy_unused.py`: no runtime file names `campaign.character_state` except the metadata package, `entity_lifecycle`, `data_classification` and migrations. ~~and, until S02-T01 only, `commands/event_corrections.py`~~ *(withdrawn 2026-12-05 for finding §10.1-1: corrections switch in S01-T02).* |
| R01 route manifest | Regenerated. The only permitted difference is `campaign.character_state` → `campaign.campaign_character_state` in `command_writes`. |
| Scripts guard | The development-data script writes campaign rows only through commands. |

### 3.11 Documentation, by task

- **S01-T02:** CHARACTER_SHEET (§2.1 resolution replaced by campaign resolution; the branch note), DATABASE_MODEL §17 (live G1 table; legacy row unread), ENTITY_LIFECYCLE §9 (a branch campaign starts uninitialized), DATABASE_CONVENTIONS §13.6 (G1 switched), [play and integrations](../api/play-and-integrations.md) (HP, encounter damage and `encounter_campaign_required`), ACCESS_CONTROL §3ac (state is per route campaign), ENTITY_LIFECYCLE (corrections of G1 effects act on the origin campaign's row).
- **S02-T01:** DATABASE_MODEL §17 and conventions (the legacy write block and its referential exception), ENTITY_LIFECYCLE (the decided reversibility rule).
- **S02-T02:** ACCESS_CONTROL §3ac, play and integrations, DATABASE_MODEL §7.4 (campaign builds activate), rules foundations §5.1 (a+C) → (b) for G1.
- Each describes the implemented behavior only, never ahead of the code.

## 4. Decisions

### 4.1 Already decided (reused, not reopened)

- **OD-1** (per-campaign mechanical state), **OD-6** as reconciled (campaign builds permitted on any timeline), ADR §3.4 (no ancestry read; branch campaigns start empty), §3.5 (route campaign = state campaign), §3.7 (campaign-only activation, per-campaign X4), **OD-21** (seeding and copy disabled), **A-1** and its Phase 15-wide application, the C15 initialization semantics ([C15 §3.3](p15-c15-campaign-state-staging-plan.md#33-initialization-and-read-semantics-handed-to-c17c19)) and the C16 disclosure and correction rules.
- **OD-C16-2 and OD-C16-3** are unaffected.

### 4.2 Owner decisions

**OD-C17-1. Correction reversibility for character-core effects. Blocks S02-T01 until the owner decides; decision recorded below.**

Today an HP or build effect is reversible when the row's current value equals the effect's `new_value` (IF-C17-5). That reverses an effect whose value was later changed and changed back. After the switch, it could also match a pre-switch event against a re-initialized campaign row with the same value.

| Option | Rule | Effect |
|---|---|---|
| **(a) Campaign token (recommended)** | Reversible only if the origin campaign's row has `last_event_id` = the corrected event **and** the component equals `new_value` | Matches ADR §3.3 corrections item 2 and R19-11 ("only if the effect's own campaign token still equals the corrected event"). Closes ABA and every legacy-era match (§3.8). Cost: one row token covers HP and build, so an activation is no longer correctable after a later HP change in that campaign; the GM activates the previous build directly instead. |
| (b) Value rule plus a provenance floor | Today's value comparison on the origin campaign's row, plus "the event is not older than the row" | Keeps today's tolerance across components. Keeps the ABA flaw. Relies on timestamp comparison. |
| (c) Per-component latest effect | Reversible only if no later event of this campaign changed the same component, and the value matches | Most precise, and avoids the cross-component cost of (a). More code and test surface, over the campaign's own attributed effects. |

**Recommendation: (a).** It is the rule the ADR already states, it needs no new state, and it cannot match a legacy or another campaign's event. S01-T01 to S01-T02 do not depend on it.

*Clarification (2026-12-05, before the owner decision; no option chosen in this proposal):*
- All three options share today's value comparison, which S01-T02 carries onto the campaign row as the interim rule (§3.7).
- Option (c), as written, does not by itself exclude a pre-switch event when no post-switch effect of the component exists. Choosing (c) would also need (b)'s provenance floor to close that case.
- At this proposal stage, the decision remained the owner's and gated S02-T01 only.

**Owner decision (2026-12-05): option (a), campaign token, approved.** An effect is reversible only when the origin campaign's `last_event_id` equals the corrected event and the component still equals that effect's `new_value`. This closes ABA and legacy-era matches. The cross-component consequence is accepted: a later HP change in the same campaign makes an earlier build activation no longer correctable; the GM may activate the previous build directly. S02-T01 is authorized to implement this condition. OD-C17-2 remains open and does not authorize reset or activation.

**OD-C17-2. Development-database disposition at G1 activation. Does not block implementation, review, merge or g1-live.**

After activation every existing campaign reads uninitialized, and legacy rows stay unread and write-blocked (A-1). The owner chooses, at the activation event (§8.5):
- **(a) Reset first (recommended)** with the [reset procedure](../operations/reset-development-database.md). This also discharges revision 155's standing prerequisite (reset before upgrading past 154 if the database holds builds).
- **(b) Upgrade in place,** accepting uninitialized campaigns and inert legacy rows. This is possible only if revision 155's prerequisite is already met.

No other decision is open. The remaining choices are routine (§4.3).

### 4.3 Routine choices (made here; the owner may override)

- **R1. Lock order is preserved.** Each command keeps its lock sequence, with the campaign row lock replacing the legacy row lock. The ADR §3.5 character anchor `FOR SHARE` for HP and encounter damage is added with the C20 controller scope, not here (IF-C17-3).
- **R2. The first activation on an untouched campaign row stays administrative** (no event), as today.
- **R3. No new response field.** No `state_origin` and no status field: the origin is always `initialized` until OD-21 enablement, and the non-`usable` statuses are unreachable.
- **R4. Uninitialized encounter targets keep the untracked-target rule** (turn only, `null` HP). A refusal would break Foundry combat syncs that damage untracked creatures. A later refusal for character targets would be a separate change.
- **R5. Unscoped damage is refused explicitly,** before any write, with 409 `encounter_campaign_required`.
- **R6. The audit change log names the table actually written.**
- **R7. The HP safe message names the campaign.** The code is unchanged.
- **R8. The legacy write block** refuses every `INSERT` and every `UPDATE` except one that produces exactly the outcome of a referential `ON DELETE SET NULL` whose referenced row **no longer exists** (§5). ~~"except the referential `ON DELETE SET NULL` of `last_event_id` (an update that changes only `last_event_id` to NULL and `updated_at`)"~~ *(withdrawn 2026-12-05 for finding §10.1-2: a value-only predicate cannot tell the FK action from a direct `SET last_event_id = NULL`).* `DELETE` is not blocked, intentionally: no application path deletes state rows, the rows' entity references are already `BLOCKING`, the `CASCADE` foreign keys from timelines and characters must keep working, and a future owner-approved cleanup stays possible.
- **R9. Five tasks** (§6): a staged foundation, the atomic row switch **including corrections**, the decided correction rule with the write block, the guard lift, and the isolation acceptance. The row cannot be split further: HP and the build share it, and corrections write it, so switching any of them without the others breaks the head (finding §10.1-1).
- **R10. The development-data script** creates and changes campaign state only through the commands.

## 5. Revision 161 `161_character_core_cutover` (S02-T01)

- **`down_revision`:** `160_effect_authoring_rule`. Renumber only with owner consent if another 161 appears.
- **Upgrade:**
  1. Create `campaign.refuse_legacy_character_state_write()` and the trigger `tr_character_state_legacy_write_block`, `BEFORE INSERT OR UPDATE ON campaign.character_state FOR EACH ROW`. It raises the project's refusal style (`object_not_in_prerequisite_state`, as revision 155), naming the table and P15-C17. ~~It refuses `INSERT`, and `UPDATE` unless only `last_event_id` (to NULL) and `updated_at` differ (R8).~~ *(Replaced 2026-12-05 for finding §10.1-2 by the rule below.)*

     **The implemented rule (S02-T01; E1-E4 spike recorded at §10.9).**
     - Every `INSERT` is refused.
     - An `UPDATE` is permitted only if all of these hold:
       1. every column other than `last_event_id`, `character_build_id`, `transformed_into_id` and `updated_at` is unchanged (`IS NOT DISTINCT FROM`);
       2. at least one of those three columns changes;
       3. each changed one goes from non-NULL in `OLD` to NULL in `NEW`;
       4. for each changed one, the row `OLD` named **does not exist** when the trigger runs: `NOT EXISTS (SELECT 1 FROM narrative.events WHERE event_id = OLD.last_event_id)`, and likewise in `character.character_builds` and `character.characters`.
     - Everything else is refused, including a direct `SET last_event_id = NULL` while the event exists, a no-op update, and any update of another column.

     **Why this distinguishes the FK action from a direct write.** It authorizes the state transition the foreign key itself would perform, and only in the one situation in which the foreign key performs it. It does not identify the actor.
     - **Direct writes cannot pass.** All three foreign keys are validated and not deferrable (§2.2). So, outside a referential action, every non-NULL reference names a row that exists, and condition 4 is false. A direct `UPDATE … SET last_event_id = NULL` by `app_read_write` or `migration_owner` is refused, and so is a direct NULL of the build or the transformation target.
     - **The FK action can pass.** PostgreSQL runs `ON DELETE SET NULL` as an `UPDATE` on the referencing table, from the system `AFTER DELETE` trigger on the referenced table, after the referenced row is deleted in the same statement. That `UPDATE` fires ordinary `BEFORE UPDATE` row triggers, and a query in this trigger sees the deletion, so condition 4 is true.
     - **No other change rides along.** Condition 1 refuses a referential update combined with any other change.
     - **Concurrency.** A direct writer racing a concurrent event deletion either sees the event still present (refused), or, under `READ COMMITTED`, re-evaluates against the row version the committed `SET NULL` produced: that version has `OLD.last_event_id` NULL, so conditions 2 and 3 fail and it is refused. Under `REPEATABLE READ` the row's concurrent update raises a serialization failure.
     - **What it does not rely on.** A NULL value alone is not sufficient (conditions 3 and 4 together are). `pg_trigger_depth()` is not used: trigger nesting does not identify the foreign key.
     - **Residual equivalence.** If any other code (for example another user trigger firing in the same deleting statement) issues the identical update after the referenced row is gone, it is permitted. The result is byte-identical to what the foreign key is about to write, so no state the block protects can change.
     - **Rejected alternatives:**
       - *a transaction-local GUC or session marker*: any `app_read_write` session can set a custom GUC, so it is forgeable;
       - *checking `current_user` against the table owner*: referential actions run as the referencing table's owner, but so do direct statements by `migration_owner`, which the finding requires to be refused;
       - *a `SECURITY DEFINER` pre-delete cleanup with a private marker table, or a dedicated `NOLOGIN` cleanup role*: workable, but they add a role or table and a second trigger on `narrative.events` for the same guarantee. They stay the fallback if the spike disproves condition 4's visibility;
       - *changing the foreign keys to `RESTRICT`/`NO ACTION`*: deleting a referenced event, build or transformation target would then fail. The task requires event deletion to keep succeeding.
     - **`updated_at`.** Condition 1 excludes it because the legacy `tr_character_state_set_updated_at` trigger may set it on any update. The block's trigger name sorts before it, so the block sees the statement's own `NEW`. The rule does not depend on that order either way.
  2. `COMMENT ON` the legacy table: "Legacy timeline-keyed character state (read-only since the G1 cutover, P15-C17). Unread by the application; new writes refused."
  3. `COMMENT ON` `campaign_character_state` and `mechanical_state_origins`: live G1 storage, replacing the C15 "staged" text. The G2 tables keep theirs.
- **Downgrade:** drop the trigger and function, and restore the three comments exactly as revision 157 and the legacy table's prior comment had them. No data change.
- **Data:** none. Upgrading any database at 160 needs no reset (§8.3).

## 6. Tasks

Each task is one implementation commit and one records commit, pushed to `origin/phase15/completion`. Baselines are fixed by the preceding review record.

### 6.1 S01-T01: campaign character-core resolution (staged)

- **Baseline:** the commit recording Luna's review of this plan.
- **Files:**
  - new `src/dnd_ai/queries/campaign_character_core.py` (§3.2);
  - `tests/factories.py`: `make_campaign_character_state(connection, campaign_id, character_id, *, current_hit_points=10, maximum_hit_points=10, character_build_id=None)`, deriving `timeline_id` from the campaign and `origin_id` from `initialized`. The legacy factory stays, for tests that prove legacy rows are ignored;
  - the staging guard: allow exactly the new module for G1, and add an assertion that no runtime module imports it yet;
  - new `tests/database/test_campaign_character_core_resolution.py`.
- **Acceptance:**
  - **F1. Local row only.** The module returns the campaign row. A `NULL` build is `none`, a world-shared build of the pinned version is `usable`, and the campaign's own `campaign` build is `usable`.
  - **F2. Nothing else is consulted.** With no campaign row, the result is `None` and `none`, even when the same timeline holds a legacy row with HP and a build, another campaign on that timeline holds a row, and a campaign on the parent timeline holds a row.
  - **F3. Defensive statuses.** An administrator-inserted row naming another campaign's `campaign` build is `out_of_scope`. A row whose build version differs from the pin (pin moved by an administrator statement, reusing the C14 two-version fixture) is `incompatible_ruleset_version`.
  - **F4. Staged.** The staging guard passes, and no command, query, route or script imports the module.
- **Probes:**
  1. fall back to the legacy row when no campaign row exists → F2 fails;
  2. filter by `timeline_id` instead of `campaign_id` → F2's other-campaign case fails;
  3. treat `out_of_scope` as `usable` → F3 fails.
- **Permitted adaptations:** the staging guard's allowance. No behavior change; every existing test passes unchanged.

### 6.2 S01-T02: switch the character-core row

- **Baseline:** the commit recording Luna's S01-T01 review.
- **Production changes:**
  - writers: `initialize_character_state`, `activate_character_build` (`_lock_state` and both updates), `_adjust_hit_points_impl` (`campaign_id` required) and its public wrapper, `_resolve_combat_turn_impl` and `_character_hit_points` (§3.5, with the new error class), and `resolve_combat_turn`'s docstring;
  - readers: `get_character_view`, `get_character_sheet_view` (`campaign_id` required), `get_character_builds`, `get_encounter_preparation` (join on the route campaign);
  - delete `queries/character_build_resolution.py` and its callers' imports;
  - the audit `schema_table` in `api/character_builds.py` and `api/character_state.py`, and the HP safe message;
  - `scripts/setup_phase13c_dev_data.py` (R10);
  - corrections: `commands/event_corrections._assess_effect` and `_compensate` read and write the origin campaign's row for `current_hit_points` and `character_build_id`. They keep **today's value comparison** as the interim rule (§3.7), and add no OD-C17-1 condition;
  - the activation guard stays.
  - ~~"corrections are untouched (they reach the legacy row only until S02-T01, and fail closed against campaign-only state)"~~ *(withdrawn 2026-12-05 for finding §10.1-1: a legacy-row correction could report success while the readers return the unchanged campaign row).*
- **Inventories:** the staging guard drops G1; the new legacy-unused guard (§3.10; ~~corrections allowed for now~~, a transitional allowance withdrawn at §10.2 and not implemented); the R01 manifest regenerated with only the table-name change; the documentation in §3.11.
- **Tests:** new `tests/database/test_character_core_campaign_isolation.py`, `tests/database/test_character_core_encounter_damage.py` and `tests/database/test_character_core_correction_coherence.py`; existing files switched from `make_character_state` to `make_campaign_character_state` where they test current behavior, including every correction test whose HP or build fixture uses the legacy row (`test_api_event_corrections.py`, `test_event_correction_concurrency.py` and the C16 correction-gate cases).
- **Acceptance:**
  - **S1. Same-timeline isolation (T1, T22 G1 part).** Campaigns A and B share timeline T and character K. Initialize K only in A: B's HP write is 409 `character_state_not_initialized`, B's activation 409 `character_state_missing`, B's view HP `null`, B's builds list `initialized: false`, B's sheet empty, B's encounter preparation HP `null`; A works. Initialize B with other values. An HP change in A leaves B's row byte-identical. A and B activate different world-shared builds, and each sheet and builds list shows its own.
  - **S2. Legacy rows are inert.** A legacy row for K on T, inserted by the test with HP and a build, is never read: every reader in S1 answers as if it were absent, and HP and activation refuse as uninitialized. After every S1 to S4 write, the legacy row is byte-identical.
  - **S3. Branch (T24).** Campaign C on a branch of T reads K as uninitialized on every surface, although A has state and an event-activated build. A later change in A never appears in C. C initializes and activates independently.
  - **S4. Encounter damage.** Damage in A's encounter writes A's row and sets its `last_event_id` to the damage event; B is unchanged. Damage to a target uninitialized in A records the turn with `null` HP and no event. Unscoped damage (`resolve_combat_turn` with `campaign_id=None`) is 409 `encounter_campaign_required` and writes nothing, not even the turn. A scoped Foundry combat sync with damage writes A's row only, and its replay returns the original receipt without a second write.
  - **S5. Non-disclosure.** A caller without access to K in the route campaign (no `canon.edit`, another campaign's member, a hidden player character) gets today's non-disclosing answer on initialize, activate, HP, view, sheet and builds list, never an "uninitialized" signal. B's answers are identical whether or not A initialized K.
  - **S6. Atomicity and concurrency.** An HP write forced to fail after its row update (for example by a missing attribution, rejected by A5 at commit) leaves the row, event and effect absent. Concurrent activations from one view in A give one success and one `stale_write`. Concurrent activations of K in A and B both succeed, neither waiting on the other's lock.
  - **S7. Keyed replay.** An HP request replayed with its key returns the original receipt and writes nothing.
  - **S8. Per-campaign version (T18).** With different pins on one timeline, activating A's version build in B is 400 `build_ruleset_mismatch` and writes nothing. The existing `test_character_build_version_guard.py` passes against campaign rows.
  - **S9. Inventories.** The staging and legacy-unused guards pass, the latter with no corrections allowance; the R01 manifest differs only by the table name; the audit change log of the three routes names `campaign_character_state`; the development-data script's tests pass; the transitional guard's existing 409 test still passes.
  - **S10. Corrections cannot report success while changing state the readers ignore (finding §10.1-1).** In `test_character_core_correction_coherence.py`, campaign A on timeline T, character K:
    - **Setup:** a legacy row for K on T, inserted by the test; A's campaign row for K; and an HP event E in A recorded through the HP route after the switch (A's row 20→15).
    - **a. Reversal is visible.** Set the legacy row's HP to 15, equal to E's `new_value`. Correct E: it succeeds, A's view and builds list return 20, and the legacy row is byte-identical.
    - **b. A legacy-only match refuses.** Change A's row to 12 by a second HP event, leaving the legacy row at 15. E's preview reports `state_changed`, and its void and correct refuse. Nothing is written: no correction event, effect, attribution or audit row; A's row and the legacy row are byte-identical.
    - **c. Builds, likewise.** An activation event in A whose new build equals the legacy row's build, while A's row names another build: not reversible, and nothing written.
    - **d. A pre-switch event refuses.** A C16-era HP event attributed to A changed only the legacy row (written by the test), and A has no campaign row: `state_changed`, nothing written.
    - **The invariant asserted in every case:** a correction that reports success changes the value `get_character_view` or `get_character_builds` returns for A, and one that refuses changes no row in either table.
- **Probes:**
  1. HP reads the legacy row → S1 and S2 fail;
  2. encounter preparation joins on the timeline → S1 fails;
  3. drop `last_event_id` from the damage update → S4's token assertion fails;
  4. remove the unscoped refusal → S4's refusal assertion fails on the error code (the A5 rollback alone must not satisfy it);
  5. restore ancestry resolution in the sheet → S3 fails;
  6. a new query naming `campaign.character_state` in `queries/character.py` → the legacy-unused guard fails;
  7. point `_compensate`'s HP update (or `_assess_effect`'s HP read) back at `campaign.character_state` → S10 a or b fails, and the legacy-unused guard fails.
- **Permitted adaptations:**
  - factory switches in existing tests, each listed;
  - the five branch-inheritance tests in `test_query_character_sheet.py` named in CHARACTER_SHEET, and any equivalents in `test_character_timeline_state.py` and `test_api_character_sheet.py`, are **replaced** by S3 and listed with a test-grading line each. This is not a coverage reduction: the superseded behavior is withdrawn by ADR §3.4, and S3 covers the claim that replaces it;
  - the R01 manifest table name; the audit table name in assertions; the HP safe-message text in assertions.
  - No other assertion is weakened or removed.

### 6.3 S02-T01: the decided correction rule and the legacy write block

*(Retitled 2026-12-05 for finding §10.1-1; was "corrections and the legacy write block". Campaign-row keying of corrections moved to S01-T02.)*

- **Baseline:** the commit recording Luna's S01-T02 review (which completes S01's review), and OD-C17-1 recorded.
- **First step, the write-block spike (record it before writing revision 161).** On a throwaway database at the baseline's head, a scratch trigger implementing §5's rule on `campaign.character_state` must show:
  - **E1.** Deleting an event cited by a legacy row's `last_event_id` fires the trigger, and the trigger's `NOT EXISTS` sees the event as gone. Also cover several rows citing one event, and one statement deleting several events.
  - **E2.** Deleting a build cited by `character_build_id`, and a character cited by `transformed_into_id`, behave the same. Deleting a character whose own legacy row cascades away also succeeds.
  - **E3.** A direct `UPDATE … SET last_event_id = NULL` (and of each other reference column) as `app_read_write` and as `migration_owner` is refused while the referenced row exists.
  - **E4.** Under `READ COMMITTED`, a direct NULL update racing an uncommitted event deletion waits, then is refused. Under `REPEATABLE READ` it raises a serialization failure. Observe the wait, as test-grading requires; no sleep.

  If E1 or E2 fails, stop and report: the fallback in §5 needs a plan change and re-review.
- **Files:** `commands/event_corrections.py` (only the OD-C17-1 condition added to the two G1 components); `database/migrations/versions/161_character_core_cutover.py`; new `tests/database/test_character_core_corrections.py` and `tests/database/test_character_core_cutover_migration.py`; the documentation in §3.11.
- **Acceptance (stated for option (a); adjusted to the recorded decision):**
  - **C1. Regression.** A's GM corrects an HP event in A: A's row is restored and its `last_event_id` is the correcting event, whose effect is attributed to A; B's row is unchanged. (S01-T02's S10 a is the first proof; C1 re-proves it under the decided rule.)
  - **C2. Regression.** Correcting an event activation restores the previous build in A only.
  - **C3. Reversibility.** After a later HP change in A, correcting the earlier activation reports `state_changed` and reverses nothing. The ABA case (HP 10→7, 7→10, 10→7; correct the first) reports `state_changed`.
  - **C4. Legacy references.** A pre-switch HP event attributed to A (written to the legacy row by the test, as a C16-era write would have been), with a campaign row re-initialized to the same value, reports `state_changed`. Neither table changes.
  - **C5. Other campaigns.** B's preview, void and correct of A's event are the single 404, as C16 requires, and A's row is never read on B's behalf.
  - ~~**W1. Write block.** On a throwaway database, as `app_read_write` and as `migration_owner`, `INSERT` and `UPDATE` of `campaign.character_state` are refused with the named error. Deleting an event that a legacy row cites as `last_event_id` succeeds and sets it NULL. `DELETE` of a legacy row is not refused (R8).~~ *(Replaced 2026-12-05 for finding §10.1-2 by W1a–W1g.)*
  - **Write block (W1a–W1g),** on a throwaway database, each case run as `app_read_write` and as `migration_owner` unless stated:
    - **W1a. Inserts.** `INSERT` is refused with the named error.
    - **W1b. Direct NULL assignment.** With legacy row R citing existing event E, `UPDATE … SET last_event_id = NULL` is refused, and R is byte-identical. The same for `character_build_id = NULL` and `transformed_into_id = NULL` while their targets exist, and for `last_event_id` set to another existing event.
    - **W1c. Other columns.** An update of `current_hit_points` alone, and an update of `current_hit_points` together with `last_event_id = NULL`, are both refused. So is a no-op `UPDATE … SET current_hit_points = current_hit_points`.
    - **W1d. Event deletion succeeds** (run by the role that deletes events in tests). Deleting E succeeds. R's `last_event_id` becomes NULL, and every other column of R (except `updated_at`) is byte-identical. A second legacy row citing E is nulled the same way, and a row citing another event is untouched.
    - **W1e. Build and transformation targets.** Deleting a build cited by R's `character_build_id`, and a character cited by R's `transformed_into_id`, succeed and null only that column.
    - **W1f. Cascades.** Deleting a timeline or character whose legacy rows cascade away succeeds. Direct `DELETE` of R is not refused (R8, stated and tested so the intent is explicit).
    - **W1g. After a deletion.** Once E is gone and R's token is NULL, a direct `UPDATE … SET last_event_id = NULL` on R is refused (no change; condition 2), and so is an update of any other column.
  - **W2. Migration.** Upgrade, downgrade to 160, upgrade; the downgrade restores the three comments exactly; `alembic check` is clean; the G1 comments no longer say "staged".
- **Probes:**
  1. compensation updates the legacy table → C1 fails (and the trigger refuses it);
  2. drop the decided condition (for option (a), the token clause) → C3 fails;
  3. remove the referential allowance (refuse every `UPDATE`) → W1d and W1e fail;
  4. drop condition 4 (the `NOT EXISTS`), keeping conditions 1–3 → W1b fails (direct NULL assignment accepted);
  5. Condition 1 protects against a combined change riding with a permitted FK transition. W1c's combined update with an existing target is also refused by condition 4 and does not isolate condition 1; W1d/W1e's byte comparisons verify the actual FK action changes only its reference and `updated_at`. The AFTER DELETE experiment is recorded at §10.9.
- **Permitted adaptations:** tests that relied on value-only reversibility across components are rewritten to the recorded rule and listed with a grading line. (Switching correction fixtures to campaign rows is S01-T02's adaptation.)

### 6.4 S02-T02: lift the transitional activation guard

- **Baseline:** the commit recording Luna's S02-T01 review.
- **Files:** `commands/character_builds.py` (remove the guard and its docstring text), `domain/character_builds.py` (delete the error class), `test_character_build_scope.py` (the refusal case becomes G1 below, listed), new `tests/database/test_campaign_build_activation.py`, the documentation in §3.11, and rules foundations §5.1 (a+C) → (b) for G1.
- **Acceptance:**
  - **G1.** A's GM activates A's `campaign` build in A: 200; A's sheet and builds list show it. B's builds list omits it, B's activation of it is the unknown-build 404, and B's row is unchanged.
  - **G2.** A `campaign` build of another version is still 400 `build_ruleset_mismatch` first, and writes nothing.
  - **G3.** No player, controller or Foundry device gains activation authority. The route's capability and the C13 gate are unchanged.
  - **G4.** A correction of that activation restores the previous build in A only (with S02-T01's rule).
- **Probes:**
  1. reinstate the guard → G1 fails;
  2. drop the origin-campaign filter from the activation lookup → G1's B case fails.
- **Permitted adaptations:** the replaced refusal test, listed. Its claim (no campaign build becomes timeline-wide) is now carried by S2, W1 and G1.

### 6.5 S02-T03: cross-surface isolation acceptance

- **Baseline:** the commit recording Luna's S02-T02 review.
- **Files:** new `tests/scenario/test_character_core_campaign_isolation_flow.py`. Test-only; a production change here is a stop condition.
- **Acceptance (through the API):**
  - **A1. T22 G1 journey.** Campaigns A and B share timeline T and character K, each with its own GM and player. Both initialize K. A activates a world-shared build, then its own campaign build; B activates another world-shared build. A adjusts HP, runs encounter damage and a Foundry combat sync, then corrects the damage. Throughout, B's view, sheet, builds list and encounter preparation are unchanged, and B's event surfaces omit A's mechanical events (C16). K's location, changed by travel in A, is shared (OD-20).
  - **A2. T57 indirect paths for G1.** Build activation, encounter damage and the Foundry sync never read or write B's row from A's route, proven by B's row being byte-identical after each step.
  - **A3. T54 restated, G1 part.** An uninitialized K reads the same for B's GM, player, controller and audience mode, and no answer includes a legacy or other-campaign value.
- **Also run once:** the affected portal tests (`CharacterBuildPages`, `NpcRuntimePanel`, the character sheet and encounter preparation views) and the Foundry module tests for `api-client.mjs`, unchanged, as the client-compatibility evidence.
- **Probe:** make the view read the timeline's first campaign row → A1 fails.

## 7. Testing policy (DEVELOPMENT §11.3)

- **Per task:** the task's new files; the existing files it adapts or names; the guards and inventories in §2.8 it touches; `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`; `alembic check` on a throwaway database for S02-T01; the documentation checker and `git diff --check`; the listed probes, each restored byte-identically with its hash recorded. Portal and Foundry tests where §6 names them (vitest from a PowerShell `C:\` working directory).
- **Not in a task:** no local full suite, no broad duplicate runs, no harness or timing work, no retained-data proof. Record any failure and its single permitted rerun separately.
- **Checkpoint.** One C17 PR after S02-T03's review. Complete passing CI on the exact final head, plus the checks CI omits (the documentation checker, the PR-range `git diff --check`, `uv lock --check`), recorded. Changed-module coverage is recorded for the owner; no threshold binds.
- **Separate events, not PR gates:** g1-live (§8.4), activation (§8.5), actor-s, deployment.

## 8. Register, prerequisites, recovery, activation and stop conditions

### 8.1 Reconciliation in this planning commit

- **Register:**
  - C17: Planned; prerequisites marked met; the "?" separator corrected to "·".
  - S01 retitled "Switch character-core readers and writers to campaign state" (was ~~"Read character core in compatibility mode"~~, IF-C15-3) and decomposed into T01–T02. S02 retitled "Correct, write-block and complete campaign build activation" (was ~~"Switch character core writers"~~) and decomposed into T01–T03. Criteria rows keep their struck history.
  - g1-live: the g4-live gate marked met; the recovery check and activation pointed to §8.4 and §8.5.
  - g4-live: its next action ("prepare and approve C17") now points to this plan, awaiting Luna's review. g2-live, g3-live and C20 mark their g4-live gate met.
- **Rules foundations:** §5.1 (a+C), X13 and the P03-S encounter-repair obligation gain C17 pointers. Originals stay.
- **Not changed here:** the topic documents (§3.11) describe implemented behavior and change only with the code. The C15 and C16 plans are history; their handoffs are carried by this plan.

### 8.2 g4-live: satisfied by the committed evidence, with its limits

**Status: satisfied.** The [g4-live register row](work-register.md#g4-live) records **PASS (2026-12-05)** from the synthetic recovery drill ([C16 §10.23](p15-c16-origin-aware-event-visibility-plan.md#1023-g4-live-synthetic-recovery-verification-codex-2026-12-05), [evidence](evidence/g4-live-2026-12-05/README.md)), with cleanup in [C16 §10.24](p15-c16-origin-aware-event-visibility-plan.md#1024-g4-live-disposable-resource-cleanup-codex-2026-12-05) and merge verification in §10.22. C17 relies on it, and carries these limits forward unchanged:

- **Reused, not rerun.** C16 §8.3 asked for the C16 acceptance files to run once at the merged head. The record reused the earlier 57 event-visibility and effect passes and 11 transaction-identity passes without rerunning them.
- **Build source.** The drill's images were built from `7c338989`. `src/` and `database/` are identical to the merged `f803e0a4`, so the runtime is the same.
- **Failed attempts stay recorded:** the unrecoverable original `session_narrative` request; its reproduction (400 `validation_failed`, an invalid drill setup, no production defect); the TLS and 401 client errors; an early B capture that returned 404 with no retained body (cause undetermined, not used as evidence); an unnecessary 409 role assignment; malformed read-only metadata queries; a mistaken scratch output path.
- **Not supplied by g4-live:** activation of any G1–G3 family, deployment, or owner acceptance.
- **Merge CI history** is kept as recorded in C16 §10.22: failed run `47438824408`, and attempt-1 and portal-job failures before the passes.

### 8.3 Fresh install and reset

- Fresh install, downgrade and reinstall of revision 161 are tested in S02-T01 on throwaway databases, and CI's migration job repeats them.
- **No C17 reset prerequisite.** Revision 161 changes no data. Existing legacy rows become inert, which A-1 accepts. The development database still carries revision 155's prerequisite, and its disposition at activation is OD-C17-2. Nothing in C17 inspects, migrates or resets it.

### 8.4 g1-live: post-merge recovery verification

- **When:** after the C17 PR merges and main push CI passes; before activation. Recorded as a dated §10 subsection and on the g1-live row. Not a PR gate.
- **Isolation:** a disposable Compose project with its own name, ports and volumes, following [DATABASE_RECOVERY](../operations/DATABASE_RECOVERY.md#isolated-restore-drill). Never the owner's stack, ports 8000/5173, port 5433's project or the development database.
- **Steps:**
  1. Install fresh at the merged head.
  2. Create synthetic data through the API: campaigns A and B on timeline T, campaign C on a branch of T, shared character K. In A: initialize (HP 20), activate a world-shared build then A's campaign build, an HP change, and encounter damage through the encounter `turns` route. In B: initialize (HP 12) and activate another world-shared build. In C: nothing. Then one legacy-shaped `campaign.character_state` row for K on T, inserted as the migration owner with triggers bypassed for that statement only (as a pre-C17 row would exist).
  3. Record the matrix through the API for A's GM, B's GM, A's player and C's GM: the character view's HP fields, the sheet's build id and label, the builds list's `state` and `active_build_id`, and encounter preparation HP.
  4. `database_recovery.py backup`; record the dump's SHA-256. `restore --mode fresh` into a second project, then `verify` with `--check` queries: revision 161; the write-block trigger present and enabled; two `campaign_character_state` rows; one legacy row, its contents unchanged.
  5. Repeat step 3 on the restored stack: identical. Then: a new HP change in A (attributed to A, the row's token = its event); A corrects it; B's correction attempt is the 404 with B's and A's rows unchanged; C's HP write is 409 `character_state_not_initialized`, then C initializes and changes HP independently; an `INSERT` into the legacy table, and a direct `UPDATE … SET last_event_id = NULL` on the legacy row, both as `app_read_write`, are refused.
  6. Tear both projects down with the supported tool.
- **Acceptance:** every comparison identical and every check true. A difference fails g1-live and is recorded as a failure. A later pass is recorded separately and never replaces it. Setup and client errors are recorded as such.

### 8.5 Activation criteria

*(Withdrawn as a pre-release development prerequisite by ADR 0021 A-2, 2026-12-08; not passed. Kept as history.)*

G1 is **activated** when the owner's environment runs the merged C17 code with revision 161 applied. Activation requires all of:

1. C17 merged to `main`, with exact-head PR CI and main push CI recorded;
2. g4-live satisfied (met, §8.2);
3. g1-live recovery verification PASS recorded (§8.4);
4. an explicit owner approval naming the environment, the commit and OD-C17-2's disposition, with revision 155's prerequisite satisfied;
5. an activation record: the commit, the revision, the time, and a post-activation smoke check (initialize and change HP in one campaign; another campaign on the timeline still reads uninitialized).

Activation is not acceptance. Owner acceptance of mechanical isolation is [actor-s](work-register.md#actor-s), after g1-, g2- and g3-live. G1 activation unblocks the C20 HP intents ([P15-C20](work-register.md#p15-c20)), not their merge.

### 8.6 Cross-family dependencies and handoffs

| Family or record | Dependency | Handling |
|---|---|---|
| G2 (C18) | The character view combines the G1 campaign row with legacy conditions and resources (IF-C17-6). `exhaustion_level` is a G1 column; conditions are G2. | Documented as the transitional state. C18 switches conditions and resources, and owns their legacy write block. C17 never touches the G2 tables or commands. *(2026-12-07: planned in the [C18 plan](p15-c18-conditions-resources-cutover-plan.md).)* |
| G3 (C19) | The sheet route's inventory and attunement sections, the attunement limit per (campaign, character) | Stay legacy until C19. Nothing in C17 depends on them. |
| C20 | HP controller intents need G1 activated; the ADR §2.8 anchor lock (IF-C17-3) | C20 builds on campaign rows and adds the controller scope. |
| C16 | RC10 build-effect filtering in the resolver | Lapses with the resolver's deletion. The disclosure predicate, attributions, A5 and correction gate are unchanged and still required. |
| transfer (OD-21) | Branch inheritance | Disabled. Branch campaigns start uninitialized (T24). |
| R19 P19-C04-S04-T02 | Approval activates into campaign state | Needs G1 activated. |
| Phase 17 (T62, T69) | Restore preserves campaign rows and the write-blocked legacy table | Whole-schema dumps; nothing to add to the tool. |
| belief-token | None | — |

### 8.7 Stop conditions (every task)

Stop and report, changing nothing further, if:
- HEAD is not the task baseline, or differs from `origin/phase15/completion`, or another writer is active in the checkout;
- the work would read or write a legacy `character_state` row from a switched path, add a fallback, dual-read, inference, conversion, backfill, copy, marker or manifest, or create state implicitly;
- the work would touch G2 or G3 tables, commands or routes, controller intents, lineage or copy;
- a route, method, request or response field, status code or Foundry contract would change beyond §3.9's listed changes; the R01 manifest would change beyond the table name; a new route or capability would appear;
- the guard would be lifted before S02-T02, or a lock order would change beyond R1;
- a merged migration would change, or another revision 161 appears (renumber only with owner consent);
- a C16 disclosure, attribution or correction-gate rule would change;
- any head would leave a correction path reading or writing the legacy row after S01-T02, or S01-T02 would implement any OD-C17-1 condition beyond the value comparison;
- the write block would rely on actor identity, a GUC or session marker, `pg_trigger_depth()` or a NULL value alone, or the S02-T01 spike (E1–E4) fails;
- harness work, a local full suite, or any non-test database, the owner's servers or the development database would be needed.

## 9. Prompts

### 9.1 Sonnet implementation prompt (run once per task)

> You are implementing **P15-C17-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md` and `docs/delivery/p15-c17-character-core-cutover-plan.md` (§1–§5, your §6 subsection, §7 and §8, and every §10 record so far). Also read ADR 0021 §3.2–§3.5, §3.7 and §4.9 (A-1), the C15 plan §3.3 and the C16 plan §3.3–§3.6.
>
> **Gate.**
> - **Baseline:** the commit named as your task's baseline in plan §6 (for S01-T01, the commit recording Luna's passing re-review of the plan's §10.2 corrections). HEAD must equal it and `origin/phase15/completion`, and the worktree must be clean apart from preserved untracked files such as `.g4-live-ids.json`; otherwise stop. For S02-T01, OD-C17-1 must be recorded in the plan; otherwise stop.
> - **S01-T02:** switch corrections of `current_hit_points` and `character_build_id` to the campaign row in the same commit, keeping only today's value comparison (§3.7), and prove S10.
> - **S02-T01:** run and record the write-block spike E1–E4 on a throwaway database before writing revision 161, and stop if E1 or E2 fails.
> - Check `git log` and running processes for another active writer before starting and before each commit. Never run `uv run --python X` in the main checkout.
>
> **Implement your §6 task exactly as planned.**
> - **Scope:** only the files and behavior your subsection names. No G2/G3, controller, lineage or copy work. No route, payload or capability change beyond §3.9. Keep each command's lock order (R1).
> - **Data:** A-1. No legacy-row read, fallback, conversion, backfill, inference or implicit initialization. Do not modify merged migrations. Tests run only on per-session or throwaway databases. Never touch the development database, the owner's servers (8000/5173), port 5433's project or any other database.
> - **Tests:** implement the acceptance cases and probes; restore each probed file byte-identically and record its hash. Make only the permitted adaptations, listing each with a test-grading line where §6 asks. Run §7's checks. No local full suite, broad reruns or harness work.
> - **Commits:** an implementation commit and a records commit, each pushed to `origin/phase15/completion`, ending with the co-author line. Never open a PR or merge. In the records commit, add a dated §10 subsection (baseline and implementation SHAs; every command with pass/fail counts; probes and hashes; failures and reruns kept separate; adaptations; deviations; open items) and set the register row to "⟨task⟩ ready for Luna".
>
> Stop on any §8.7 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items.

### 9.2 Luna review prompt (run once per task; S01-T02's review also covers S01 combined, S02-T03's covers S02 and the checkpoint scope)

> Review **P15-C17-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the records HEAD Sonnet reported. Read `docs/delivery/p15-c17-character-core-cutover-plan.md` (§1–§8 and the §10 records), ADR 0021 §3.2–§3.5, §3.7 and §4.9, and DEVELOPMENT §11.3.
>
> 1. **Ancestry.** Baseline → implementation → records; clean worktree; HEAD equals origin.
> 2. **Scope.** Only the planned files changed; no G2/G3, controller, lineage or copy change; routes, payloads and the R01 manifest change only as §3.9 and §3.10 allow; lock order as R1.
> 3. **Contract.** Campaign keying everywhere the task touches; no legacy or other-campaign read; uninitialized handling and non-disclosure per §3.2; the task's specific rules (§3.5 encounter damage, §3.6 guard preconditions, §3.7 corrections, §3.8 legacy tokens, §5 revision). For S01-T02, confirm that no correction path reaches the legacy row and that only the value comparison is implemented, and rerun S10. For S02-T01, confirm the spike record E1–E4, rerun W1b and W1d yourself, and check that the trigger uses no actor, GUC, trigger-depth or NULL-only test.
> 4. **A-1.** No conversion, fallback, marker, inference or implicit initialization.
> 5. **Tests.** Run the task's acceptance files and the existing files it names. Judge each adaptation and replaced test against the test-grading rubric. Rerun at least one probe yourself.
> 6. **Policy.** DEVELOPMENT §11.3 fit; broaden runs only for a named concern.
>
> Record a verdict (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED, with scored findings) as a dated §10 subsection, update the register row, and commit and push the record. Do not fix code, open a PR, merge, reset or touch any non-test database.

### 9.3 Luna plan-review prompt (run once, before S01-T01)

> Review the **P15-C17 plan** `docs/delivery/p15-c17-character-core-cutover-plan.md` in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the planning commit. Read ADR 0021 §3.1–§3.10 and §4.9, rules foundations §5.1 and T1, T18, T22, T24, T33, T54, T57, the C15 plan §2.1, §3.3 and §8.3, and the C16 plan §3.3–§3.6, §8.3 and §10.22–§10.24.
>
> 1. **Inventory.** Verify §2 against the source: every reader, writer, route, indirect caller and client of `campaign.character_state`. Name anything missing.
> 2. **Contracts.** Check §3 against the ADR and A-1: the switch, uninitialized semantics, authorization and boundaries, lock order, final checks, keyed replay, atomicity, encounter damage, the guard's preconditions, corrections, legacy tokens, compatibility, and revision 161.
> 3. **Decisions.** Are OD-C17-1 and OD-C17-2 the genuine owner decisions, and are the routine choices R1–R10 sound? Is anything decided here that the ADR leaves to the owner?
> 4. **Tasks.** Are the five tasks independently reviewable, coherent at each head, and are their acceptance cases and probes able to detect the regressions they name? Is any adaptation a hidden coverage reduction?
> 5. **Records.** g4-live's limits and failure history are carried accurately; the register and rules-foundations edits preserve history.
>
> Record a verdict (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED, with scored findings) as plan §10.1, update the C17 register row, and commit and push the record. Do not implement, open a PR, merge, reset or touch any database.

### 9.4 Luna bounded re-review prompt for the §10.1 findings (run once, before S01-T01)

> Re-review **the two §10.1 findings of the P15-C17 plan** (bounded) in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the plan-correction commit. Read plan §10.1 (your review), §10.2 (the proposed resolutions), and the corrected §2.2, §3.1, §3.7, §3.8, §4.2 clarification, §4.3 R8–R9, §5, §6.2 (S10, probe 7), §6.3 (spike, W1a–W1g, probes 3–5), §8.7 and §9.
>
> 1. **Ancestry.** Your review record `734bffd2` → the correction commit; clean worktree apart from `.g4-live-ids.json`; HEAD equals origin.
> 2. **Finding 1 (9/10).** Is every intermediate head coherent: no correction path reads or writes the legacy row after S01-T02, and corrections switch in the same commit as the readers and writers? Is the interim value rule genuinely common to every OD-C17-1 option, so that no option is silently chosen? Does S10 (a–d) fail against the pre-correction design and pass only when a successful correction is visible to the readers? Are the dependencies, tests and prompts reconciled?
> 3. **Finding 2 (8/10).** Does §5's rule refuse every direct `UPDATE`, including a direct NULL assignment of each reference column by `app_read_write` and `migration_owner`, while permitting only the outcome of a real referential `SET NULL`? Check its reliance on validated, non-deferrable foreign keys, statement-time visibility of the deleted row, concurrency, the `updated_at` exclusion, and the rejected alternatives. Do W1a–W1g and probes 3–5 detect the regressions they name? Is the S02-T01 spike E1–E4 the right narrow experimental check, with a stop if it fails?
> 4. **Unchanged.** OD-C17-1 and OD-C17-2 stay open at their gates; §10.1's verdict and scores are preserved; no other plan content changed in substance.
>
> Run only the documentation, link, table and whitespace checks, plus any narrowly scoped throwaway-database experiment you judge necessary for finding 2 (name it). Record a verdict per finding as plan §10.3, update the C17 register row, and commit and push the record. Do not implement, open a PR, merge, reset or touch any non-test database.

## 10. Records

### 10.1 <a id="p15-c17-plan-review"></a>Plan review — CHANGES REQUIRED (Codex, 2026-12-05)

**Reviewed head:** `5350d691776471fef61cdf5249ee3c85710fb30a` (expected HEAD and `origin/phase15/completion`); ancestor `523a998365ccffe074270abda2563228fe6c535c` confirmed. The only initial worktree item was untracked `.g4-live-ids.json`; preserved. No concurrent writer or Git lock was observed. The review did not change application code or access any database.

**Verdict: CHANGES REQUIRED before S01-T01 under the plan's stated gate.** Two plan defects make the proposed intermediate cutover and legacy write block unsafe. The scores below use test-grading's exposure + consequence + additional evidence rubric; these are defect severity scores, not test-priority scores.

1. **Blocking — corrections are not switched atomically with the G1 row (9/10: 3 + 2 + 4).** After S01-T02, `event_corrections._assess_effect` and `_compensate` remain supported writers of `campaign.character_state` until S02-T01. With a legacy row present, a correction can pass the current value check, commit its correction event/effect and update the legacy row while all G1 readers now use the separate campaign row. The user receives success while the visible state is unchanged; this is not “fail closed.” C16's visibility gate does not prevent it. The plan's C4 only covers corrections after the later campaign-row switch and therefore cannot prove the S01-T02 head coherent. **Required correction:** make the correction path campaign-row keyed in the same commit as the reader/writer switch, with its final reversibility rule gated on OD-C17-1; or make G1 corrections refuse without side effects from the S01-T02 commit until the campaign-row implementation lands. Add a direct intermediate-head acceptance case with a populated legacy row, a campaign row and a correctable event; assert no apparent successful correction against legacy state. Keep OD-C17-1 undecided by the plan reviewer.

2. **Blocking — revision 161's cascade exception is forgeable by normal SQL (8/10: 1 + 3 + 4).** R8 accepts an `UPDATE` whose only material change is `last_event_id` to NULL (plus `updated_at`) to permit `ON DELETE SET NULL`. The trigger predicate described in §5 observes row values only; it cannot distinguish that FK action from `app_read_write` issuing the same update directly. Thus W1's claimed refusal of `UPDATE` is not established for this supported writer role, and a caller can erase a historical legacy token despite the promise that legacy rows are write-blocked. **Required correction:** specify and verify an exception that is limited to the actual referential action (or choose a schema/FK design that makes the cascade unnecessary), and add W1 cases proving direct token clearing is refused while deleting the referenced event still succeeds and nulls the token. Test under `app_read_write` and the relevant migration role on a throwaway database.

**Other review points.** The source inventory covers the G1 readers and writers, including character/build queries, encounter preparation and damage, Foundry combat sync, correction preview/void/correct, AI context through `get_character_view`, audit table names, idempotent replay, and the development-data script. No omitted production G1 state reader/writer was found in the named source roots. Conditions/resources, inventory/attunement, and the shared location domain are correctly kept in C18/C19/OD-20 scope. The proposed campaign-keyed resolution semantics correctly avoid legacy fallback, other-campaign state and branch ancestry; uninitialized reads and writes, authorization-before-read, route campaign scope, ruleset checks, lock order, final authorization, atomicity and event attribution/disclosure are specified. Foundry and API shapes are held stable with named portal/Foundry compatibility checks. Timeline conditions/resources may temporarily coexist with campaign-keyed core values and that boundary is explicitly documented.

Campaign-build activation is sequenced after campaign-row resolution, correction isolation and the database write block; its per-campaign origin lookup and route ruleset guard are called out. Merge, g1-live, activation and actor-s acceptance remain distinct. OD-C17-2 remains an activation-time owner decision; this review neither chooses its option nor authorizes a reset. OD-C17-1's three alternatives and the cross-component tradeoff of the proposed last-event token are accurately exposed; no option is selected here. The acceptance matrix and named probes are targeted and do not require a broad suite or harness work, but they must gain the intermediate-correction and direct-token-clear cases above. The legacy-table inventory should also state explicitly that the trigger protects SQL writers such as the setup script and direct application-role statements, while DELETE remains intentionally permitted under R8.

**Verification limits.** Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md`, this plan, ADR 0021, C15/C16 contracts and g4-live records. Confirmed branch, expected HEAD, origin HEAD and ancestry; inspected worktree and running processes. Ran source searches for legacy table references and inspected the correction SQL, setup script, and the specified G1 paths. After recording the review, ran `uv run python scripts/check_documentation.py` and `git diff --check`; the documentation checker initially identified this review-record link, which was fixed, then both checks passed. No tests were run; the two findings are established by the proposed contracts and current SQL shape. No database, reset, deployment, activation, PR or merge was accessed or performed. `.g4-live-ids.json` remains untouched.

**Disposition:** S01-T01 may not start until the plan is corrected and reviewed again, because §1 says Luna must review the plan before any task starts. Preserve OD-C17-1 and OD-C17-2 as owner decisions. After correction, update the task baselines/acceptance and register without rewriting historical records.

### 10.2 Proposed resolutions of the §10.1 findings (Opus, 2026-12-05): pending Luna's bounded re-review

**Baseline:** `734bffd2ff981e6780400e9a4f62181f4af6bd40` (Luna's §10.1 record), equal to `origin/phase15/completion`. The worktree held only the untracked `.g4-live-ids.json`, preserved. No concurrent writer was observed. This is a plan correction only: no code, migration, database access, reset, PR or task start. §10.1's verdict (CHANGES REQUIRED), its scores (9/10 and 8/10) and its text are unchanged. **Neither finding is marked resolved;** each resolution below is a proposal for Luna's bounded re-review (§9.4).

#### 10.2.1 Finding 1 (9/10): correction cutover, proposed resolution

- **Chosen approach: switch, not refuse.** G1 corrections (`_assess_effect`, `_compensate` for `current_hit_points` and `character_build_id`) move to the origin campaign's row in S01-T02, the same commit as every other G1 reader and writer (§3.7, §6.2).
  - A refusal would remove the only reversible mechanical family that C16's correction tests use as their vehicle. Those tests would be rewritten for one task and then rewritten back.
  - Switching keeps reversal and readers on one row at every head.
- **OD-C17-1 stays open.** S01-T02 carries today's value comparison unchanged onto the campaign row. Every OD-C17-1 option keeps that comparison and adds a condition, so the interim rule presupposes none of them. S02-T01 adds the decided condition and is still gated on the decision. The interim heads keep the value rule's known gaps on campaign rows (ABA, an equal-valued pre-switch event). These are recorded in §3.7: they are coherent, attributed and visible to readers, and intermediate heads are never activation candidates.
- **A clarification only.** §4.2 notes that option (c), as written, would also need (b)'s provenance floor to exclude a pre-switch event. No option is chosen.
- **Targeted proof.** S10 (a–d) in S01-T02, with the invariant that a successful correction changes what `get_character_view` or `get_character_builds` returns, and a refusal changes no row in either table. It includes the populated-legacy-row case Luna required. Probe 7 points the correction back at the legacy table and must fail S10.
- **Reconciled.**
  - The legacy-unused guard loses its corrections allowance (§3.10).
  - S02-T01 is retitled "the decided correction rule and the legacy write block". C1 and C2 become regressions.
  - The §3.6 guard precondition 3 points to S01-T02.
  - §3.1, §3.4, §3.8, §3.11, R9, §8.7 and the §9.1 and §9.2 prompts are updated. The register's task titles and criteria are updated too.
  - Superseded text is struck, not deleted.

#### 10.2.2 Finding 2 (8/10): legacy write block, proposed resolution

- **Facts checked in the migrations.** `campaign.character_state` has three validated, non-deferrable `ON DELETE SET NULL` foreign keys, all created inline: `last_event_id` (revision 066), `character_build_id` (028) and `transformed_into_id` (021). It also has two `ON DELETE CASCADE` foreign keys (`timeline_id`, `character_id`; 021). The finding's value-only exception would also have missed the build and transformation actions.
- **Proposed mechanism (§5).** The trigger authorizes the state transition, not the actor:
  - every `INSERT` is refused;
  - an `UPDATE` passes only if it changes nothing but those three reference columns (and `updated_at`), each changed one goes from non-NULL to NULL, and **the row it named no longer exists** as the trigger sees it.
- **Why direct writes fail.** Because the foreign keys are validated, a non-NULL reference names an existing row except inside the referential action that follows that row's deletion. So a direct NULL assignment by `app_read_write` or `migration_owner` is refused.
- **What it does not rely on:** actor identity, GUCs, `pg_trigger_depth()` or a NULL value alone. A non-FK writer acting after the deletion can produce only the byte-identical outcome the foreign key is about to write.
- **Rejected alternatives,** with reasons in §5: a GUC marker, an owner check, a `SECURITY DEFINER` marker or cleanup role (kept as the fallback), and `RESTRICT` foreign keys.
- **Tests.** W1a–W1g cover inserts; direct NULL of each reference column and re-pointing; other columns alone and combined; event deletion (single and multiple rows); build and transformation deletion; cascades and the intentionally permitted `DELETE`; and updates after deletion. Each runs as `app_read_write` and `migration_owner`. Probes 3–5 remove the allowance, condition 4 and condition 1 respectively.
- **Still needs a narrowly scoped experimental check.** The design rests on PostgreSQL behavior that this correction did not execute, because no database was accessed:
  1. that the `ON DELETE SET NULL` action fires the referencing table's `BEFORE UPDATE` row trigger;
  2. that a query in that trigger does not see the just-deleted referenced row;
  3. the multi-row, multi-event and cascade combinations;
  4. the concurrent-writer outcomes under `READ COMMITTED` and `REPEATABLE READ`.

  S02-T01 must run and record these as spike E1–E4 on a throwaway database before writing revision 161, and stop for a plan change if E1 or E2 fails. Luna may run a narrower version during the re-review.

**Checks:** the documentation checker, link and anchor check, table check and `git diff --check` (results in the commit report). **Next:** Luna's bounded re-review (§9.4). S01-T01 does not start before it passes.

### 10.3 Bounded re-review of §10.2 corrections (Codex, 2026-12-05)

**Baseline:** `b1b8bdab236f6fc2030e88d951bd649d85b9fcd9`, equal to `origin/phase15/completion`; the prior review `734bffd2ff981e6780400e9a4f62181f4af6bd40` and expected ancestry were confirmed. Starting worktree contained only untracked `.g4-live-ids.json`, preserved. No concurrent writer or Git lock was observed.

**Finding 1 — PASS (historical score 9/10 preserved).** S01-T02 now moves `_assess_effect` and `_compensate` for HP and build effects in the same commit as the rest of the G1 reader/writer switch. The legacy-unused guard no longer exempts corrections. S10 a–d checks the value the campaign readers return after a successful correction, requires a refusal to leave both rows and correction side effects unchanged, covers a legacy-only value match and pre-switch event, and probe 7 redirects the correction read/update to the legacy table. These are discriminating acceptance cases for the original defect; they were reviewed as plan text, not run against implementation.

The interim value comparison is common to all three OD-C17-1 choices; each later choice adds a condition. The plan records that ABA and an equal-valued pre-switch event can still be reversed on interim heads, whose corrections remain campaign-visible and attributed. It explicitly excludes those heads from activation readiness. OD-C17-1 stays open and S02-T01 still requires the owner decision before adding its condition. OD-C17-2 also remains open at activation. No option was selected in this review.

**Finding 2 — PASS WITH VERIFICATION LIMITS (historical score 8/10 preserved).** Repository migration definitions support the stated premise: the three legacy `SET NULL` references (`last_event_id`, `character_build_id`, `transformed_into_id`) are validated and non-deferrable; the timeline and own-character references use `ON DELETE CASCADE`. The §5 predicate rejects inserts, non-reference changes, no-op updates, reference repointing, NULL transitions while the old target exists, and combined protected-state/reference changes. It permits only a changed non-NULL reference becoming NULL when that old target is absent; `updated_at` is excluded for the existing timestamp trigger. A separate direct update after FK cleanup sees `OLD` already NULL and is refused.

**Throwaway-database experiment (named check: FK trigger dispatch and statement visibility).** Ran a scratch schema in an isolated `postgres:18.4` container, with the proposed predicate, three validated non-deferrable `ON DELETE SET NULL` FKs, and an own-character `ON DELETE CASCADE` FK. Under `app_read_write` and `migration_owner`, direct NULL assignments while each parent existed, event repointing and a protected HP change combined with token clearing were refused. The `app_read_write` role's insert and protected-column no-op update were refused; after FK cleanup, a direct NULL no-op was refused. Deleting two events in one statement cleared tokens on multiple citing rows; deleting the referenced build and transformation character cleared their references; deleting a character with its own state row removed that row through the cascade. Those actual cleanup successes demonstrate that the referencing `BEFORE UPDATE` trigger fires and that its `NOT EXISTS` query sees the deleted parent as absent. Catalog inspection showed the write-block trigger sorts before the `updated_at` trigger; the three `SET NULL` constraints reported `convalidated = true` and `condeferrable = false`.

The first disposable setup attempt failed before assertions because I inserted fixture rows after enabling the write-block trigger. That setup failure is retained; a fresh container rerun disabled user triggers only while inserting pre-existing-row fixtures, re-enabled them before probes, and passed. The container was removed afterward. This scratch experiment did not use the project schema or its actual role definitions, did not test `migration_owner` insertion, and did not compare every non-reference value and timestamp byte-for-byte after each cascade. It is mechanism evidence, not migration acceptance or implementation verification.

**Conditional implementation gates.** The remaining E1–E4 checks are appropriate mandatory S02-T01 pre-migration gates. This re-review demonstrated representative E1/E2 cleanup and E3 direct-write behavior, but did not run the full per-role W1a–W1g matrix or E4's observed race. In particular, `READ COMMITTED` wait/re-evaluation and `REPEATABLE READ` serialization failure remain unverified and must be demonstrated before revision 161 is written. §8.7 already requires stopping if the E1–E4 spike fails; keep that gate. The spike record must report each result separately, and no migration implementation may proceed on a failed or incomplete E1–E4 result.

**Preserved record and limits.** §10.1's CHANGES REQUIRED verdict, finding descriptions and 9/10 and 8/10 scores remain unchanged. §10.2 is a proposal now reviewed as above; no production code or migration was changed, and no tests, full suites, development database, reset, PR, merge, deployment or activation were touched. S10/probe 7 and W1/probes 3–5 remain planned acceptance/probe work for their implementation tasks. The documentation checker and `git diff --check` are run after this record is added.

**Disposition:** both plan findings are resolved at the plan-design level, with the stated verification limits for finding 2. S01-T01 may start from this review record. This does not approve OD-C17-1, OD-C17-2, revision 161, implementation, activation or owner acceptance.

### 10.4 S01-T01 implementation: campaign character-core resolution, staged (Sonnet, 2026-12-05): ready for Luna's review

**Ancestry.**
- **Baseline:** `41eb85494d8befcdc533208750b53b43bbb169d0` (Luna's §10.3 re-review record), equal to `origin/phase15/completion`. Tracked files were clean; untracked `.g4-live-ids.json` was preserved and is untouched.
- **No concurrent writer.** Before starting: HEAD, `origin` and the recent log matched the baseline, and the worktree list showed only the two known side worktrees. Before each commit: `origin` was unchanged, there was no Git lock, and no other `git`, `python`, `pytest` or `uv` process referenced the checkout.
- **Implementation:** `316d0ad2da65c5f7c815fc4856b187f0fdf616de`, pushed.

**What changed (plan §6.1 only).**
- **New `src/dnd_ai/queries/campaign_character_core.py`** (§3.2):
  - `read_campaign_character_core(connection, *, campaign_id, character_id)` returns the campaign's `campaign_character_state` row as `CampaignCharacterCore`, or `None` (uninitialized). It runs one `SELECT` keyed `(campaign_id, character_id)` and reads nothing else.
  - `resolve_campaign_active_build(...)` returns `ActiveBuildResolution(status, character_build_id)`. The status is `none` (no row, or a NULL build), `usable`, `out_of_scope` or `incompatible_ruleset_version`. `character_build_id` is set only when `usable`.
  - Scope is checked before the version, as activation answers an unknown build before X4. That precedence is a routine choice; the plan does not order the two defensive statuses.
- **`tests/factories.make_campaign_character_state`**, with the planned signature. It derives `timeline_id` from the campaign (K1) and `origin_id` from `initialized`, and asserts that one row was inserted. `make_character_state` is unchanged.
- **The staging guard** (`tests/unit/test_campaign_state_staged_only.py`):
  - exactly the new module is exempt from the staged-table scan;
  - a new test requires that it names no G2 or G3 table;
  - a new test requires that no file under `src/dnd_ai` or `scripts/` names the module, which covers every import form;
  - the file walk is factored into `_runtime_files()`.
- **New `tests/database/test_campaign_character_core_resolution.py`** (F1–F4).
- **Not changed:** no runtime module imports the new module; no migration, correction, activation guard, condition, resource or item-state code; no route, payload or behavior.

**Acceptance.**

| Case | Test | What it shows |
|---|---|---|
| F1 | `test_f1_the_campaign_row_is_returned_and_resolves_null_shared_and_own_campaign_builds` | The exact row values. A NULL build is `none`; a world-shared build and the campaign's own `campaign` build are `usable`. |
| F2 | `test_f2_without_a_campaign_row_nothing_else_is_consulted` | Campaign A is on a branch timeline. A's own timeline holds a legacy row (HP and a build) and campaign B's row; the parent timeline holds a campaign row and a legacy row. A reads `None` and `none`. Controls: B and the parent campaign read their own rows. After A is initialized, A reads exactly its own values. |
| F3 | `test_f3_another_campaigns_campaign_build_is_out_of_scope` | An administrator-inserted row in A naming B's `campaign` build is `out_of_scope`. The same build is `usable` in B. |
| F3 | `test_f3_a_build_off_the_campaigns_pin_is_an_incompatible_ruleset_version` | On the C14 two-version fixture, a v1 build is `usable` in A. After an administrator moves A's pin to v2, it is `incompatible_ruleset_version`. B, on the same timeline, reads `none`. |
| F4 | `test_f4_no_runtime_module_loads_the_staged_reader` plus the guard's two new tests | Statically, no runtime file names the module and the module names only G1 tables. Dynamically, a fresh interpreter imports every other `dnd_ai` module (more than 300, all importing successfully), and the module is not loaded. |

**Probes.** Each mutated one file, ran the named tests, and restored the file byte-identically, comparing SHA-256.

| # | Mutation | Result | Restored file, SHA-256 |
|---|---|---|---|
| 1 (planned) | `read_campaign_character_core` falls back to the legacy row of the campaign's timeline when no campaign row exists | 1 failed, 4 passed: F2 | `src/dnd_ai/queries/campaign_character_core.py` `e74d5971fff86863c4f79e146388b7ccf5ebdbc51fa31c8ee36e175113199938` |
| 2 (planned) | The read filters by the campaign's `timeline_id` instead of `campaign_id` | 3 failed, 2 passed: F2 (B's row is returned), and both F3 tests (more than one row on the timeline) | Same file and hash |
| 3 (planned) | `out_of_scope` is returned as `usable` | 1 failed, 4 passed: F3 out-of-scope | Same file and hash |
| 4 (added) | `queries/character.py` imports the module | First run: 1 failed, 4 passed (only F4's dynamic test). After the fix below: 2 failed, 3 passed, F4 and the static import test | `src/dnd_ai/queries/character.py` `e87eab742573f84769b768dd63cbfd4905243b01ad79562768e9c96af66ebe75` |
| 5 (added) | The module names `campaign.campaign_character_conditions` (G2) | 1 failed, 3 passed: the G1-only test | `src/dnd_ai/queries/campaign_character_core.py`, the hash above |

**A failure found by probe 4 and fixed before committing.** The script I used to edit the guard wrote literal backspace characters (`\x08`) where `\b` was intended, in the new import pattern and the G2/G3 pattern. Both new static tests therefore passed vacuously. Probe 4's first run showed this: only F4's dynamic test failed. I replaced the four characters with `\b`. The guard and acceptance files then passed (9 passed), and probes 4 and 5 failed as intended. The first probe-4 result is kept as a failure, separate from the rerun.

**Runs** (per-session test databases on the local PostgreSQL 18 server only).

| Command | Result |
|---|---|
| `uv run pytest tests/database/test_campaign_character_core_resolution.py tests/unit/test_campaign_state_staged_only.py` (first run, before the backspace fix) | 9 passed. The two new static guard tests were vacuous; see above. |
| The same, after the fix | 9 passed (5 acceptance, 4 guard) |
| `ruff format --check .`, `ruff check .`, `mypy src` (322 files), `uv lock --check` (54 packages), `scripts/check_documentation.py`, `git diff --check` and `git diff --cached --check` | Clean |

**Adaptations:** the staging guard's allowance only, as §6.1 permits. No existing test changed behavior. **Deviations:** none from §6.1. The added probes 4–5 and F4's dynamic import check are additional evidence, not replacements.

**Not run:** no local full suite, broad rerun or harness work; no portal or Foundry tests (no client-facing change). No development database, owner server, port 5433 project, reset, PR, merge, deployment or G1 activation.

**Open items, carried unchanged.**
- §10.1's two findings keep their historical scores (9/10 and 8/10) and §10.3's verdicts.
- E4 concurrency and the full W1a–W1g matrix remain mandatory S02-T01 gates.
- OD-C17-1 (blocks S02-T01 only) and OD-C17-2 (at activation) remain open; neither blocks this task.
- S01-T02 does not start before Luna's review of this task.

### 10.5 <a id="p15-c17-s01-t01-review"></a>S01-T01 independent review (Codex, 2026-12-05)

**Verdict: PASS WITH VERIFICATION LIMITS. Scored assessment: 9/10** (exposure 3 + consequence 2 + additional evidence 4 under `test-grading.md`). The resolution module will supply all later G1 read surfaces; F2 uniquely distinguishes campaign-local state from legacy, sibling-campaign and parent-timeline fallback, and F3/F4 protect defensive build resolution and the staged boundary.

**Ancestry and checkout.** Baseline `41eb85494d8befcdc533208750b53b43bbb169d0` → implementation `316d0ad2da65c5f7c815fc4856b187f0fdf616de` → records HEAD `527901be605cf6a226d2c8067c5355e416ed373d`; all ancestry confirmed. HEAD and `origin/phase15/completion` matched the expected records SHA. The starting worktree contained only `.g4-live-ids.json`, preserved. No concurrent writer or Git lock was observed.

**Review findings.**
- `read_campaign_character_core` issues one query keyed by `(campaign_id, character_id)` against `campaign.campaign_character_state`; absence returns `None`. F2 exercises same-timeline legacy and sibling rows plus campaign/legacy rows on the parent timeline, and controls read each other campaign's own row. No fallback or implicit default appears in implementation.
- Build resolution yields `none` for absent state/NULL build; `usable` only for a world-shared or origin-campaign build at the campaign's pinned version; and `out_of_scope` / `incompatible_ruleset_version` for defensive rows. It returns a build ID only on `usable`. Scope precedes version: a private build from another campaign produces no active build and no ID, avoiding disclosure of its compatibility; this follows activation's unknown-build-before-X4 boundary. The plan does not require a different precedence for the defensive statuses.
- `make_campaign_character_state` matches the planned signature, takes `timeline_id` from the campaign and `origin_id` from `initialized`, and asserts one row inserted. The database tests exercise it against the staged schema.
- The staged-only guard allows the reader file as the sole G1 table reference exception, checks that it names no G2/G3 tables, and scans `src/dnd_ai` and `scripts` to forbid the module name in every other runtime file. F4 imports more than 300 application modules in a fresh interpreter and asserts the staged reader is not loaded.
- F1–F4 distinguish row mapping/usable builds, no fallback, each defensive status, and staging. Probe descriptions 1–3 and 5 target their corresponding regressions. Probe 4's first result and corrected result remain separately recorded in §10.4.

**Regex and probe restoration audit.** The corrected source contains `\b` regex boundaries, with zero literal backspace bytes in the guard and the two files named by the mutation receipts. A direct check confirmed the module-name pattern matches `campaign_character_core`, the G2/G3 pattern matches their table names but not a longer underscore-wrapped identifier, and the full staged-table pattern matches the G1 table name. Current SHA-256 values match the receipts for `src/dnd_ai/queries/campaign_character_core.py` (`e74d5971fff86863c4f79e146388b7ccf5ebdbc51fa31c8ee36e175113199938`) and the probe-4 target `src/dnd_ai/queries/character.py` (`e87eab742573f84769b768dd63cbfd4905243b01ad79562768e9c96af66ebe75`). I did not replay mutations: the first probe-4 failure, corrected two-test failure, restoration hashes, current regex inspection and focused guard tests together resolve the named vacuity concern.

**Independent targeted verification at records HEAD `527901be605cf6a226d2c8067c5355e416ed373d`.**

| Check | Result |
|---|---|
| `uv run pytest tests/database/test_campaign_character_core_resolution.py tests/unit/test_campaign_state_staged_only.py` | 9 passed; one Starlette deprecation warning |
| `uv run ruff format --check` on the four changed implementation/test files | Passed |
| `uv run ruff check` on the four changed implementation/test files | Passed |
| `uv run mypy src/dnd_ai/queries/campaign_character_core.py` | Passed; no issues |

An initial reviewer-only AST-print helper errored while trying to read a nonexistent `.name` property from an assignment node; it changed no files or test state. The direct regex-boundary check above then passed. This tooling error is separate from the implementation's probe-4 first failure, which remains preserved in §10.4.

**Limits and carried gates.** No mutation was replayed and no broad suite was run. The tests ran through the repository's configured focused database test path; this review did not inspect or access any non-test database. The scratch PostgreSQL experiment, its E4 concurrency limitation, the full W1a–W1g matrix, and both OD-C17-1 and OD-C17-2 remain as recorded in §10.3–§10.4. No migration, correction, activation, client or runtime integration behavior changed in S01-T01.

**Disposition:** S01-T01 passes with the limits above. S01-T02 may start from this review record after the normal task gate; this review does not approve either owner decision, S02-T01, a reset, merge, deployment or G1 activation.

### 10.6 S01-T02 implementation: switch the character-core row (Sonnet, 2026-12-05): ready for Luna's task and combined-S01 review

**Ancestry.**
- **Baseline:** `e8eb6724e0b32b6aab496b93c385445ab2fe9327` (Luna's §10.5 S01-T01 review), equal to `origin/phase15/completion`. Tracked files were clean; untracked `.g4-live-ids.json` was preserved and is untouched.
- **No concurrent writer:** before starting and before each commit, `origin` matched, there was no Git lock, and no other Git, Python or pytest process was running on the checkout.
- **Implementation:** `2922037fc2ad2b45c1e3e510d3f0b0cc52ce3cec`, pushed. One commit holds the whole runtime switch, corrections included.

**What switched (plan §6.2).** Every inventoried character-core reader and writer now uses the route campaign's `campaign.campaign_character_state` row, keyed `(campaign_id, character_id)`. Each command keeps its lock order; the campaign row lock replaces the legacy row lock at the same position (R1).

| Surface | Change |
|---|---|
| `initialize_character_state` | Inserts the route campaign's row (`origin_id` = `initialized`); `ON CONFLICT (campaign_id, character_id)`. |
| `activate_character_build` | `_lock_state` and both updates key on the route campaign. **The `campaign_build_activation_requires_isolation` guard stays** (its comment now points to S02-T02). |
| `_adjust_hit_points_impl`, `adjust_hit_points` | `campaign_id` is required (IF-C17-4); row keyed on it; safe message "…in this campaign" (R7); code unchanged. |
| `_resolve_combat_turn_impl`, `_character_hit_points` | Damage reads and writes the locked encounter's campaign row and sets `last_event_id` to the damage event (X13). New `EncounterCampaignRequiredError`, 409 `encounter_campaign_required`, refuses unscoped damage after the encounter lock and before any write, the turn included (§3.5, R5). `resolve_combat_turn`'s docstring updated. A target with no row is untracked (R4). |
| Foundry combat sync | Reaches the switched turn command; its replay is unchanged. |
| Corrections | `_assess_effect` and `_compensate` read and write the route campaign's row for `current_hit_points` and `character_build_id`; **only today's value comparison** (§3.7); no OD-C17-1 condition. |
| `get_character_view` (and AI context through it) | Core fields from `read_campaign_character_core`; conditions and resources stay legacy (IF-C17-6, documented). |
| `get_character_sheet_view`, `get_character_builds` | `resolve_campaign_active_build`; only `usable` is active. `campaign_id` is required on the sheet. |
| `get_encounter_preparation` | Participant HP joins on the route campaign. |
| `queries/character_build_resolution.py` | Deleted, with its imports. |
| Audit | The initialize, activate and HP routes log `campaign.campaign_character_state` (R6). |
| `scripts/setup_phase13c_dev_data.py` | Creates state only through `initialize_character_state` and activates only through `activate_character_build`; a drifted row is reported "left as is" (R10). |

**Inventories.**
- **Staging guard:** G1 removed; G2 and G3 stay staged. S01-T01's staged-reader allowance and its two no-import tests are removed with it (their contract ended with the switch); a test that G1 is no longer staged is added.
- **New `tests/unit/test_character_core_legacy_unused.py`:** no runtime file under `src/dnd_ai` or `scripts/` names `campaign.character_state` (also when wrapped across a line) or the SQLAlchemy table's columns, except the metadata package, data classification and entity-reference classification. **No corrections allowance** (§3.10 and S9).
- **Scripts guard:** a new test refuses any direct `INSERT`, `UPDATE` or `DELETE` of `campaign.campaign_character_state` in `scripts/`, with no marker exception (§3.10, R10).
- **R01 manifest:** regenerated; the only difference is `campaign.character_state` → `campaign.campaign_character_state` in `command_writes`. `r01_pending_routes.py` was regenerated unchanged.
- **Docs (§3.11):** CHARACTER_SHEET §2, §2.1 (campaign resolution, with the replaced tests named), §6–§8; DATABASE_MODEL §7.4 and §17; DATABASE_CONVENTIONS §13.6; ENTITY_LIFECYCLE §9 and §8.2 (corrections on the origin campaign's row); play and integrations (HP, encounter damage, `encounter_campaign_required`); ACCESS_CONTROL §3ac (state per route campaign).

**Acceptance.**

| Case | Test | What it shows |
|---|---|---|
| S1, S2 | `test_character_core_campaign_isolation.py::test_s1_s2_…` | A and B on one timeline, NPC K, a legacy row with HP and a build. Uninitialized everywhere; K initialized only in A → B's HP 409, activation 409, view HP `null`, builds `initialized: false`, empty sheet, preparation HP `null`; A works. B initializes; an A HP change leaves B's row byte-identical; different builds per campaign on the sheet and list. The legacy row is byte-identical after every write. |
| S3 | `…::test_s3_…` | C on a branch of T (branched at A's clock, after A's event activation) is uninitialized on every surface; A's later change never appears; C initializes and activates independently. |
| S4 | `test_character_core_encounter_damage.py` (3 tests) | A's damage writes A's row and its token; an uninitialized target gets the turn only; B and legacy rows untouched; unscoped damage raises `encounter_campaign_required` with no round, turn, interaction or row change, and an unscoped non-damaging turn works; a scoped Foundry sync writes A's row only (`{A: (13, event), B: (11, None)}`) and its replay writes nothing. |
| S5 | `…::test_s5_…` (2 tests) | A's player, B's GM on A's routes, another world's GM, and an A-only GM for a draft PC of B: identical non-disclosing answers on all six surfaces before and after any initialization (correlation ids ignored); never an "uninitialized" code. B's answers do not change when A initializes. |
| S6 | `…::test_s6_…` (2 tests, committed `build_race` fixture) | An HP write with its attribution skipped is refused at COMMIT by A5: no row change, event or effect. With A's activation holding its row lock uncommitted, B's activation on the same timeline succeeds under `lock_timeout = 2s`. The existing one-view race stays in `test_character_build_concurrency.py`. |
| S7 | `…::test_s7_…` | Keyed HP replay: same receipt, no row change, no new event. |
| S8 | `test_character_build_version_guard.py` (adapted, passing) | Per-campaign version check against campaign rows. No new test. |
| S9 | guards above; `…::test_s9_…` | Audit rows of the three routes name `campaign_character_state`; dev-data tests pass; `test_character_build_scope.py::test_b8_…` (the transitional 409) passes. |
| S10 | `test_character_core_correction_coherence.py` (4 tests) | a: correcting E (20→15) with the legacy row also at 15 succeeds, view and builds list return 20, legacy byte-identical, token = the correcting event. b: A at 12, legacy at 15 → preview `state_changed`, void and correct 409, nothing written. c: a build activation matching only the legacy row's build, likewise. d: a C16-era event attributed to A, legacy-only, no campaign row, likewise. "Nothing written" covers both rows, correction links, correcting events, effects, attributions and void/correct audit rows, and the readers' answers. |

**Probes.** Each mutated one file, ran the three new acceptance files and the legacy-unused guard (18 tests), and restored the file byte-identically, comparing SHA-256.

| # | Mutation | Failed | Restored file, SHA-256 |
|---|---|---|---|
| 1 | HP command reads the legacy row | 5: S1/S2, S3, S6 refused-commit, S10a, the guard | `src/dnd_ai/commands/character_state.py` `6e2f65429908913b69dd5f917cb32e7f010ea44511bfaa3c9151bf7759cd33ae` |
| 2 | Encounter preparation joins on the timeline | 1: S1/S2 | `src/dnd_ai/queries/encounter_preparation.py` `08ef6fbd6f7211ae024218a6c3c9aa99106a426c728a8481f63724133a0ffd59` |
| 3 | Damage update drops `last_event_id` | 2: S4 token, S4 Foundry sync | `src/dnd_ai/commands/encounters.py` `152a326ba3500bfc0f5b5eab64a7bc722a7920b45bc4e45b74e8581cb9635be1` |
| 4 | Unscoped refusal removed | 1: S4 unscoped (the error is no longer `EncounterCampaignRequiredError`) | Same file and hash |
| 5 | The sheet inherits from a campaign on the parent timeline | 1: S3 | `src/dnd_ai/queries/character_sheet.py` `c4fa69fbc0304ff8dd90490d54a1a1d26ad9c831fdf77e4762ab117f58ad5082` |
| 6 | `queries/character.py` names `campaign.character_state` | 1: the legacy-unused guard | `src/dnd_ai/queries/character.py` `7aa710ebb993de88b82d3f89169f5fce02d4ce25998404f8f81599a68c0130db` |
| 7 | `_compensate`'s HP update targets the legacy row | 2: S10a, the guard | `src/dnd_ai/commands/event_corrections.py` `31e8a86526618831b0931c73e216f3136cedb2a23b39c91ff14fade2dd79aea0` |

**Runs** (per-session test databases on the local PostgreSQL 18 server only). Failures and later passes are kept separate; no cause is assumed beyond what is stated.

| Run | Scope | Result |
|---|---|---|
| 1 | 46 affected test files, after the switch | **Interrupted at collection:** 2 errors (`test_api_character_builds.py` imported the deleted resolver; `test_effect_attribution_writers.py` imports from it). No test ran. |
| 2 | The same 46 files, after replacing the two resolver tests | **110 failed, 689 passed** (9 min 45 s): the expected pre-adaptation failures, in 21 files. |
| New files, first runs | isolation (8) | 3 failed, 5 passed: S3's branch point was not valid (`branch_point_invalid`, a second calendar's time); both S5 comparisons differed only in error `correlation_id`. After branching at the clock's time and ignoring correlation ids: 8 passed. |
| New files | damage (3), coherence (4), sheet query (21, adapted) | 3, 4 and 21 passed on first run. |
| 3 | The 21 files failing in run 2, after adaptations | **23 failed, 455 passed.** 20 were in files edited after run 3 collected (scenarios, W4, dev data). Three were new: the sheet fixture's campaign pinned to another version than its build; one `_adjust_hit_points_impl` call without `campaign_id`; version-guard A4 reading A's row for B's activation. |
| 4 | The 8 files failing in run 3 | **167 passed.** |
| Probes | §6.2 probes 1–7 | As above. |
| 5 | All 51 affected and new files (the run-2 set, the three acceptance files, the legacy-unused guard, and four R01/attribution structure units) | **833 passed**, none failed (8 min 41 s). |
| Units | 12 guard and structure files (staging, legacy-unused, scripts, attribution producers, R01 pending call sites, Foundry scope mapping, R01 manifest, authorization structure, E3 and S4b route shapes, public tier, persistence package) | 113 passed |
| Clients | Portal vitest (PowerShell, `C:\` cwd): `characterSheet`, `CharacterSheetBoundary`, `NpcRuntimePanel`, `useCharacterSheet`, `CharacterSheetPage`, `characterSheetPresentation`, `EncounterPages`, `App.characterBuilds`; Foundry `node --test` | Portal 8 files, 123 passed; Foundry 77 passed |
| Static | `ruff format --check .`, `ruff check .`, `mypy src` (321 files), `uv lock --check`, documentation checker, `git diff --check`, `git diff --cached --check` | Clean |

**Adaptations** (permitted factory and read switches, each to the route campaign's row):
- `test_api_character_state.py` (fixture row, three HP reads, the refusal snapshot, the purge);
- `test_api_characters.py`, `test_api_encounters.py`, `test_api_integration.py` (fixture rows, reads, purges);
- `test_api_character_sheet.py` (rows; the fixture campaign is now created after the ruleset lookup and pinned to the build's version, so the build is `usable`);
- `test_api_encounter_operations.py` `hp()`, `test_api_event_corrections.py` `hp_state()`, `test_api_character_builds.py` `state_row()`;
- `test_api_npc_authoring.py` (the "writes no state" list gains the campaign table; one direct `_adjust_hit_points_impl` call gains the now-required `campaign_id`);
- `test_character_build_concurrency.py` `active()`, `test_character_build_scope.py` (written-rows count), `test_character_build_version_guard.py` (`snapshot` takes a campaign; A4 asserts B's row and that A has none);
- `test_event_correction_concurrency.py` (race gate and reads), `test_r01_e3_combat_sync.py` (snapshot HP), `test_r01_s4b_routes.py`;
- `test_query_character_sheet.py` (each test reads through a campaign on its timeline pinned to its build's version; `timeline_id` dropped from calls);
- scenarios `test_encounter_commands.py`, `test_foundry_adapter_e2e.py`, `test_foundry_sync_commands.py` (fixture rows and reads; one fixture creates the row after its campaign);
- the audit table name, the R01 manifest and the HP message, as permitted.

**Committed-fixture purges.** Ten purges of committed fixtures run with triggers off and delete campaigns without cascading. They now also delete `campaign_character_state` rows: `test_authoring_concurrency._purge_user_worlds`, the fixtures of `test_api_characters`, `test_api_character_sheet`, `test_api_character_state`, `test_api_encounters`, `test_api_integration` and `test_effect_attribution_writers`, and the three scenario fixtures. This is test cleanup only.

**Replaced or retired tests** (test-grading: each superseded claim is withdrawn by the plan or ADR, and the replacing case is named):
- **Branch inheritance (ADR 0021 §3.4, T24; permitted):** the five tests named in CHARACTER_SHEET (`test_query_character_sheet.py`), replaced by S3. Exposure was low because the behavior is withdrawn, and S3 now fails on any inheritance (probe 5).
- **Branch inheritance outside the listed files (deviation):**
  - `test_api_character_builds.py::test_a_branch_made_before_a_later_activation_keeps_the_build_active_at_the_branch_point` asserted the same contract through the deleted resolver; replaced by S3.
  - C16's `test_event_origin_visibility.py::test_v9_…` tested RC10 inside that resolver, which lapses with it (§8.6); retired, and S3 covers it.
  - Both are left as pointer comments.
  - `test_character_timeline_state.py` tests only the legacy table's own schema rules and was unchanged. `test_api_character_sheet.py` had no branch test.
- **S01-T01's staged contract (plan design):** F4 (`test_f4_…`) and the guard's two staged-reader tests ended when the module went live; retired with pointers.
- **W4 unscoped damage (§3.5, §3.9 item 5):** `test_w4_an_unscoped_encounter_turn_cannot_commit_damage_and_leaves_nothing` now expects `EncounterCampaignRequiredError` (was A5 or E1 `IntegrityError` at COMMIT). "Leaves nothing" and the turn-row check are kept. A5 at a real COMMIT is now covered by S6.
- **Development-data script (deviation, R10 with IF-C17-1):**
  - No command writes temporary hit points, exhaustion or death saves, so Character A's documented 2, 1 and 1 cannot be produced through the commands. They read as defaults, and the test asserts 0.
  - `test_rerun_reconciles_character_a_state_condition_and_resource_after_drift` is replaced by `test_rerun_reconciles_condition_and_resource_and_leaves_drifted_character_core_as_is`. The condition and the resource are still reconciled. A drifted HP stays as is, reported "left as is", because resetting it would need an invented event.
  - The two sheet calls read Campaign A.

**Deviations.**
- §6.2's inventory line still says "corrections allowed for now", which §10.2 withdrew; S9 and §3.10 were followed (no allowance).
- The R01 manifest changed **7** `command_writes` entries, not the 6 §2.5 counts: activate, initialize, HP, the encounter turn, correct, void and the Foundry combat sync.
- S01-T01's reviewed `queries/campaign_character_core.py` changed in its docstring only (no longer staged; the legacy name reworded for the guard); code identical.
- Runtime docstrings no longer spell the legacy table's qualified name, so the guard can stay strict.
- Unused `timeline_id` parameters were removed from `get_character_builds`, `get_character_sheet_view` and two script helpers (Ruff ARG001); no route changed.
- S4's unscoped case calls `_resolve_combat_turn_impl`, the body of `resolve_combat_turn`, on the test transaction.
- S6 uses the committed build-race fixture with one monkeypatched attribution call.
- S8 relies on the adapted version-guard file.

**Not done:** no local full suite, broad duplicate run or harness work; no migration, revision 161, write block, guard lift, G2/G3, controller, lineage or copy change; no development database, owner server or port 5433 project; no PR, merge, reset, deployment or G1 activation.

**Open items.**
- The portal's `CharacterBuildPages` activation description still says "on this timeline". The plan makes no client change; this is wording only.
- On interim heads, the value rule's gaps stay as §3.7 records (ABA; an equal-valued pre-switch event against a re-initialized row).
- Both plan findings keep their historical scores (9/10, 8/10) and verdicts. E4 concurrency and the full W1a–W1g matrix remain mandatory S02-T01 gates.
- OD-C17-1 (blocks S02-T01) and OD-C17-2 (activation) remain open.
- S02 does not start before Luna's review of this task and of combined S01.

### 10.7 Independent review of S01-T02 and combined S01 (Codex, 2026-12-05)

**Scope and verdicts.** Reviewed baseline `e8eb6724e0b32b6aab496b93c385445ab2fe9327`, implementation `2922037fc2ad2b45c1e3e510d3f0b0cc52ce3cec`, and records head `8ba1d19a8aaca065a87933c4fe8ee99e6cdc18d9`. Baseline and implementation are ancestors; branch HEAD and `origin/phase15/completion` agreed at the expected records commit. The starting worktree contained only the preserved untracked `.g4-live-ids.json`; no concurrent test or Git writer was found.

- **S01-T02: PASS WITH VERIFICATION LIMITS — 8/10.** The full character-core reader/writer and correction switch is coherent on the reviewed implementation. All inventoried runtime paths use the route campaign's row; absent state remains uninitialized, and there is no legacy, sibling-campaign or ancestor fallback. Correction assessment and compensation moved with the other paths. S10 verifies populated legacy rows cannot make a correction succeed without changing campaign-visible state; successful correction updates the campaign row and event token, while refusal leaves both state families and durable correction/effect/audit records unchanged. Encounter damage uses the locked encounter campaign, records its damage event as `last_event_id`, and refuses unscoped damaging turns before turn or other writes. Foundry sync uses that scoped route and keyed replay writes nothing on replay. Authorization remains non-disclosing, with the documented lock sequence and final attribution checks intact. Atomic commit and effect attribution are covered by S6/W4 and the focused tests.
- **Combined S01: PASS WITH VERIFICATION LIMITS — 8/10.** T01's reviewed resolver contract remains intact: scope/version checks and four outcomes are unchanged, campaign id appears only for `usable`, and the staged-only module is now runtime-integrated with its staging allowance removed. S02 remains gated on this combined review; no activation readiness is implied.

**Findings and adaptation dispositions.**

1. **Correction coherence — PASS, 8/10.** S01-T02 switches corrections in the same implementation commit as all other readers/writers. S10's legacy-populated success and refusal cases distinguish the two state families and durable side effects. The implementation intentionally retains value matching at this intermediate head. OD-C17-1 remains open; S02-T01 must add the owner's selected condition. The interim rule's ABA and equal-value/reinitialized-row limitations remain as §3.7 records and do not constitute activation readiness.
2. **Branch tests and C16 V9 — PASS, 8/10.** Both replaced branch tests were inspected: the character-build API test and the five sheet query inheritance tests. S3 supplies the applicable branch-uninitialized/no-inheritance replacement. C16 V9 tested effect filtering inside the now-deleted branch resolver; that resolution mechanism is withdrawn, so S3 is its applicable replacement for current build visibility. The separate C16 authorization, event-origin and disclosure cases in `test_event_origin_visibility.py` remain and passed in the bounded run. This review does not claim the retired resolver-specific assertion still applies.
3. **Development-data fixture adaptation — ACCEPTED, 7/10.** The old script directly wrote temporary HP, exhaustion and death-save values; the supported initialization command cannot set them, and there is no supported command that can. Under R10/IF-C17-1, retaining those raw writes would violate the event-backed writer contract. The fixture now uses the supported defaults (0, 0, 0), still verifies condition/resource reconciliation, and verifies drifted HP is reported “left as is” rather than silently reset without an event. This narrows the development fixture scenario and is accurately stated in the test; it is not a runtime script-contract regression under the revised supported-command contract.
4. **W4 refusal and fixture cleanup — PASS, 8/10.** W4 still checks no turn row or other writes on refusal; moving the campaign-less damage rejection before writes preserves the atomic refusal claim. Cleanup changes delete campaign-state rows scoped to the fixture's owned world/timeline before fixture campaign removal, and do not include unrelated worlds or `.g4-live-ids.json`.
5. **Plan consistency — corrected in this review record.** §6.2's inventory had stale “corrections allowed for now” wording. It now strikes through that historical allowance and states it was withdrawn at §10.2 and not implemented. §10.6's implementation-time deviation and all earlier plan findings remain preserved. The portal's `CharacterBuildPages` “on this timeline” wording is stale after the campaign-keyed switch; it is wording-only and outside this task's client scope.

**Verification.** A bounded stable-tree selection covering S1–S10, build scope/version, branch isolation, correction concurrency/replay, encounter/Foundry attribution and the staging/legacy/scripts/attribution guards collected 390 tests. Result: **388 passed, 2 failed**. Failures were pre-existing global-count assumptions in `test_api_event_corrections.py::test_replay_returns_the_same_receipt_and_one_correction` (global correction count 2) and `test_api_encounter_operations.py::test_replay_of_a_turn_and_a_start_records_one` (global audit count 5). Both passed when rerun together in isolation (2 passed), consistent with shared test-database accumulated rows; failures are retained and not represented as a clean aggregate pass. The implementation record's historical 833-pass run, portal 123-pass run, Foundry 77-pass run and seven mutation probes remain separately recorded. Run 3's 23-failed/455-passed result is historical only: 20 files in that run had changed after collection, so it is not treated as a stable final-tree run. The initial review invocation with a mistaken test path collected zero tests; it is preserved as a collection error, not a test result. No files were changing during this review's successful test invocations.

No broad suite, client rerun, database other than the per-session test database, or mutation replay was needed. No migration, activation, reset, deployment, PR or merge occurred. Probe restoration hashes and all seven receipts were checked against §10.6; no implementation files were modified. Historical plan findings and scores 9/10 and 8/10 remain at §10.1; E4 and W1a–W1g remain later S02-T01 gates. OD-C17-1 and OD-C17-2 remain open and are not decided here. The next permitted implementation task is S02-T01 after OD-C17-1 is recorded; this review does not authorize an activation or database reset.

### 10.8 Owner decision OD-C17-1 recorded (2026-12-05)

The owner approved **option (a), campaign token**, on 2026-12-05. S02-T01 may proceed: HP and build effects are reversible only when the route/origin campaign row's `last_event_id` equals the corrected event and the component still equals the effect's `new_value`. The owner accepted the documented cross-component consequence: a later HP write makes an earlier build activation non-reversible. The decision does not authorize OD-C17-2, a database reset, activation, or deployment. The E1–E4 throwaway-database spike passed before revision 161 was written; its results and limits are recorded in §10.9.

### 10.9 P15-C17-S02-T01 implementation (2026-12-05)

**Baseline and implementation.** Started at `12daed0cfeacd86fd63ffd0dc16333aaf98bedaf`, which recorded the owner's OD-C17-1 option (a) decision. Implemented S02-T01 in commit `14fdb496307f08cb69c91f9ff86d65d292c1a675`. The correction assessment now requires both the route campaign row's `last_event_id` to equal the corrected event and the component to equal the effect's `new_value`; compensation writes the correcting event as the new token. Revision 161 refuses legacy inserts and direct updates, allowing only the three validated FK `ON DELETE SET NULL` transitions when the target is absent. Deletes remain available. The migration changes no rows, schema objects or grants. It changes the legacy and live character-core table comments; the origin-lookup comment remains unchanged. SQLAlchemy metadata matches the resulting comments.

**Spike E1-E4, before revision 161 was written.** A separate disposable PostgreSQL 18.4 container was used, with no volume and a loopback-only port. E1 passed: multiple legacy rows citing one draft event and one statement deleting multiple draft events cleared only the affected tokens. E2 passed: deleting a referenced build and transformation target cleared only those references; deleting a character whose own legacy row cascaded also succeeded. E3 passed under `app_read_write` and `migration_owner`: direct NULL assignments against extant targets were refused. E4 passed with observed blocking: under `READ COMMITTED`, the writer waited for the concurrent delete, then was refused after re-evaluation; under `REPEATABLE READ`, it received serialization failure. Final scratch result: **1 passed in 4.79s**. Earlier spike attempts are preserved as setup/test defects: an incorrect build-to-character fixture, an ordering assertion using the wrong scratch trigger name, and an attempt to delete a recorded event rejected by the existing lifecycle guard. The corrected run used draft events and the actual trigger name; these earlier results did not establish failures of E1-E4.

**Adaptations and implementation test failures.** The revision round-trip fixture uses a pending campaign because it does not seed an access-manager membership; the first run failed the repository's active-campaign invariant at commit. The next run found Alembic metadata drift for an unnecessary origin-lookup comment change; revision 161 now changes only the two cutover comments, and the origin comment is asserted unchanged. An initial combined run also exposed a W1d expected-row omission, the former value-only expectation that a prior HP event can be voided after voiding a later event, an unscoped global correction-count assertion, and teardown of the revision-021 schema tests while their expected constraint violation left the transaction aborted. The W1d assertion now includes every citing row and compares every non-reference column; the correction test reflects the accepted shared-token consequence; the replay count is scoped to its corrected event; and the schema tests roll back their savepoint before restoring the guard. The stable rerun passed.

**Bounded verification.** On the isolated per-session test database, the correction, migration, S10 coherence, correction concurrency, correction API, event-origin authorization, and legacy schema selection collected **81 tests: 81 passed**. This includes C1-C5, W1a-W1g and W2; W2 upgraded, downgraded to 160, upgraded again, restored all three captured comments on downgrade, and passed `alembic check`. A targeted legacy-unused/staged-only/development-data selection collected **55 tests: 55 passed**. `ruff format --check` and `ruff check` passed on all changed Python files; `mypy src` passed (321 source files); `uv lock --check` passed; `scripts/check_documentation.py` passed; `git diff --check` and the staged whitespace check passed. No broad suite or client suite was run.

**Mutation probes and restoration receipts.** Probe 1's initial table-name-only edit caused a SQL column error and is not counted as the meaningful result. The corrected compensation mutation targeted the legacy row; S10a failed rather than demonstrating campaign-visible success. Probe 2 (remove the campaign-token condition) made C3 fail. Probe 3 (refuse every UPDATE) made W1d and W1e fail. Probe 4 (remove the event `NOT EXISTS`) made W1b fail for both roles. For Probes 1-2, `event_corrections.py` was restored to SHA-256 `653F6B7F05666498D8C87F53FE0BB0EACED568C871EE8AA5B47C74B60DCBAB03`; for Probes 3-5, revision 161 was restored to SHA-256 `EAAA63B60600F188186CC7E417771024B6A1388972B73F945F441355E20171F1`. Each before/after hash matched. Probe 5's specified W1c mutation (remove the unchanged-columns comparison) did **not** fail: all six W1c role/case combinations passed because the target-exists check independently refused them. A temporary AFTER DELETE trigger experiment also did not raise: PostgreSQL's FK cleanup had already cleared the reference before the user AFTER DELETE trigger queried it. The probe list is corrected in §6.3; W1c is not evidence for condition 1. W1d/W1e still compare the actual FK outcome against all non-reference columns. This is an evidence limit for condition-1 mutation discrimination, not a migration or FK-cleanup failure.

**Limits and gates.** All database operations were against the separate throwaway container and its per-session test databases. No development/non-test database was accessed, and no reset, activation, deployment, PR or merge occurred. OD-C17-1 is recorded and implemented as option (a). OD-C17-2 remains open. The implementation is ready for independent S02-T01 review; S02-T02 remains gated on that review. This task record is not an independent review or activation approval.

### 10.10 <a id="p15-c17-s02-t01-review"></a>Independent review of S02-T01 (Opus, 2026-12-05)

**Verdict: PASS WITH VERIFICATION LIMITS, 8/10.** S02-T02 may start from this record. One test-coverage finding (S02-T01-F1, 7/10) stays open: it is a test-only addition, required before the C17 checkpoint PR, and does not block S02-T02. Production behaviour was verified correct for the case it concerns.

**Ancestry and state.**
- HEAD and `origin/phase15/completion` both equal the expected records HEAD `83eed5fdf5cf2151d49b82b617d7dab1d92d6150`.
- The chain from the prior review is linear: `68c21c939213dc2eeb20f38ebbe151a7046a3fb5` (S01-T02 review), then `12daed0cfeacd86fd63ffd0dc16333aaf98bedaf` (owner decision OD-C17-1, §10.8), then the implementation `14fdb496307f08cb69c91f9ff86d65d292c1a675`, then the records `83eed5fd`.
- The starting worktree held only the untracked `.g4-live-ids.json`, which is preserved. No concurrent git, Python, uv or node process was running.
- Hashes match the §10.9 receipts before and after this review: revision 161 `EAAA63B6…71F1` and `event_corrections.py` `653F6B7F…AB03`. No implementation file was modified.

**Correction policy (OD-C17-1 option (a)).**
- **Recorded faithfully.** §4.2 and §10.8 record option (a) with its cross-component consequence accepted. They also state that OD-C17-2 stays open and that no reset or activation is authorized.
- **Implemented under the lock.** `_assess_effect` requires `last_event_id = event_id` and the value check, for both `current_hit_points` and `character_build_id`. It reads the route/origin campaign row, adding `FOR UPDATE` when `lock` is set (void and correct). The unlocked read serves only the preview. `_compensate` writes the correcting event as the new token on the same campaign row. The legacy row is never touched.
- **Covered cases:**
  - ABA (C3b);
  - a later HP change making an earlier activation irreversible (C3a);
  - a pre-switch event against a re-initialized, equal-valued campaign row (C4);
  - token advance and attribution of the compensating effect to A (C1);
  - campaign-only build restoration (C2);
  - atomic refusal, which writes no correction, event, effect, attribution or audit row, and leaves the core row byte-identical (C3/C4 `_durable_counts`);
  - S10 coherence;
  - replay, scoped to its event (`test_api_event_corrections.py`, and C16's `test_a_replayed_void_returns_its_receipt_and_corrects_once`).
- **C5 has no new test.** It is carried by C16's `test_event_origin_corrections.py` X1/X5 on HP events: the visibility gate answers B with the 404 before any state read. I ran that file.

**Revision 161.**
- **Inserts and direct writes.** Every `INSERT` is refused. Every `UPDATE` that changes no reference column is refused, and so is any change that is not non-NULL→NULL with an absent target.
- **The exception.**
  - It covers all three `SET NULL` references (`last_event_id` → events, `character_build_id` → builds, `transformed_into_id` → characters). Each has its own existence check.
  - Condition 1 compares `to_jsonb(NEW)` and `to_jsonb(OLD)` with the three references and `updated_at` removed. Any future legacy column is therefore protected by default.
  - Re-pointing is refused, because NEW must be NULL (W1b re-point case). A NULL→value change is refused, because OLD must be non-NULL.
- **Downgrade.** It drops the trigger and function and restores the prior comments. W2 ran in my selection: up → down to 160 → up, with the comments restored and `alembic check` clean.
- **Bypass.** The fixture helper `legacy_character_state_fixture_write` disables only this trigger, inside a savepoint, for tests. Runtime and script guards still forbid any reference to the legacy table.

**E1–E4 and W1a–W1g.**
- **W1a–W1g** cover both roles for inserts, direct NULL of each reference while its target exists, re-pointing, protected and no-op updates, and updates after a deletion. They also cover multi-row and multi-event cleanup (W1d compares every non-reference column of all citing rows and an untouched row), build and transformation deletion (W1e), and timeline/character cascades plus the permitted `DELETE` (W1f).
- **E1–E4** are recorded in §10.9 from a scratch spike that is not in the repository. To have repository-independent PostgreSQL evidence for the concurrency orderings, I reproduced E4 myself (below).

**Reviewer checks (bounded).**
- **Selection 1: 71 passed.** On the per-session test database: `test_character_core_corrections.py`, `test_character_core_cutover_migration.py` (including W2), `test_character_core_correction_coherence.py`, `test_event_correction_concurrency.py`, `test_api_event_corrections.py`, `test_character_build_scope.py`, and the unit guards `test_character_core_legacy_unused.py`, `test_campaign_state_staged_only.py` and `test_scripts_no_authored_content_direct_inserts.py`.
- **Selection 2: 33 passed.** `test_event_origin_corrections.py` and `test_character_timeline_state.py`.
- **Temporary reviewer scratch file** (`tests/database/test_zz_c17_review_scratch.py`, deleted after the run, never committed). It used only per-session and throwaway databases on the local test server.
  - **First run, a setup defect of mine.** The condition-1 probe added 1 HP to a 10/10 row and hit `ck_character_state_current_within_max` under the mutated guard. That run's two E4 cases passed. The defect is recorded here and was not used as evidence.
  - **Second run: 3 passed.**
  - **E4, `READ COMMITTED`.** The deleting transaction removes a draft event cited by a committed legacy row. The `app_read_write` direct `SET last_event_id = NULL` was observed waiting on the row lock (`pg_stat_activity.wait_event_type = 'Lock'`, polled). After the delete committed, the write was refused with `55000`, and the token is NULL.
  - **E4, `REPEATABLE READ`.** The same ordering, with the snapshot taken first, raised `40001`, and the token is NULL.
  - **The opposite ordering** (the direct write first, while the event exists) is refused by W1b without waiting.

**Probe 5 and condition 1 (finding S02-T01-F1, 7/10: exposure 1 + consequence 2 + additional evidence 4).**
- **Preserved from §10.9.** Probe 5 (remove the unchanged-columns comparison) did not fail W1c, and W1c is not evidence for condition 1. Its combined case is refused by the existence check (the event still exists), and its HP-only and no-op cases by the "no referential change" rule.
- **No other committed assertion covers condition 1 independently** (by inspection, not inferred from any failure):
  - W1d and W1e observe only the foreign key's own outcome, which never changes another column;
  - W1g's updates either change no reference or find the target still present.
- **Condition 1 is reachable.** It is the only barrier when, inside the deleting statement, after the referenced row is gone but before PostgreSQL's FK cleanup, another actor updates the legacy row. PostgreSQL fires same-timing row triggers in name order. A trigger whose name sorts before `RI_ConstraintTrigger_a_…` (for example `A_…`) runs before the cleanup.
  - The §10.9 AFTER DELETE experiment observed the opposite order, consistent with a trigger name sorting after `RI_…`.
  - In my scratch check, a temporary `AFTER DELETE` trigger `"A_c17_review_probe"` on `narrative.events` updated the citing legacy row with `last_event_id = NULL, current_hit_points = current_hit_points - 1`.
  - **With the real guard,** the event deletion was refused with `55000`, and the row (10 HP, token) was unchanged.
  - **With condition 1 removed in-database** (`pg_get_functiondef` with the `to_jsonb` block cut; the migration file was untouched), the deletion succeeded and the row became (9 HP, NULL). A protected legacy column changed.
- **The production rule is correct.** The repository does not prove it.
- **Disposition: open, test-only.** Add a committed W1h that uses such a pre-FK trigger, with the real guard refusing and the row unchanged. Probe 5 should then be replayed against W1h. This is required before the C17 checkpoint PR. S02-T03 (test-only) or a separate bounded test-only correction may carry it. It does not block S02-T02, because the guard-lift precondition (§3.6 item 4: the database refuses legacy writes) is met by the verified production behaviour.

**Scope confirmations.**
- **Campaign-build activation remains blocked.** `commands/character_builds.py` still raises `CampaignBuildActivationRequiresIsolationError`, and `test_character_build_scope.py` passed.
- **G2/G3 are unchanged.** The implementation range touches no condition, resource, item, inventory or attunement code, and no portal or Foundry file.
- **OD-C17-2 is still open.** No reset, activation, deployment, PR or merge occurred.

**Verification limits.**
- No broad suite, client suite or mutation replay of probes 1–4. Their receipts and restoration hashes were checked against §10.9.
- E1–E3 were reused from §10.9 and from the committed W1 cases; only E4 and condition 1 were re-observed.
- The earlier implementation-time failures, reruns and setup defects in §10.9 remain separate history.
- Static checks (ruff, mypy, `uv lock --check`) were reused from §10.9; no code changed since.

### 10.11 S02-T02 implementation: lift the campaign-build activation guard (Sonnet, 2026-12-05): ready for Luna's review

**Ancestry.**
- **Baseline:** `91a59167dc73a965b0d47a98c3b7ad90730b8808` (the S02-T01 review record, §10.10), equal to `origin/phase15/completion`. Tracked files were clean; untracked `.g4-live-ids.json` was preserved and is untouched.
- **No concurrent writer** before starting or before either commit: `origin` matched, no Git lock, and no other Git or Python process was running.
- **Implementation:** `a14efd8ddf168f98aaf260e7b4a0cbd563e87da6`, pushed.

**The §3.6 preconditions, as this task relied on them** (Luna's review confirms each):
1. Activation writes only the route campaign's row: S01-T02 (§10.6, §10.7).
2. Every G1 reader resolves the build through `resolve_campaign_active_build`: S01-T02.
3. Corrections restore a build only in the origin campaign's row: S01-T02, with the token rule from S02-T01 (§10.9, §10.10).
4. Revision 161 refuses legacy writes at the database: S02-T01. §10.10 verified the production behavior, including condition 1, with a reviewer experiment. The repository does not yet prove condition 1 (finding S02-T01-F1, below).

**What changed (plan §6.4).**
- **`commands/character_builds.py`:**
  - The guard and its import are removed; the module docstring now states that a `campaign` build activates only in its origin campaign.
  - The activation lookup's scope filter (`s.code = :shared OR b.origin_campaign_id = :campaign`), the X4 version check before the state lock, the C13 visibility gate, the operation-scope and character locks, the campaign row lock, the token, the administrative first activation and the event, effect and attribution of later ones are all unchanged.
- **`domain/character_builds.py`:** `CampaignBuildActivationRequiresIsolationError` and its code `campaign_build_activation_requires_isolation` are deleted. No runtime path, script, portal or Foundry file referenced them.
- **Docs:**
  - ACCESS_CONTROL §3ac and play and integrations now describe origin-only activation and record that the 409 no longer exists;
  - DATABASE_MODEL §7.4 is updated;
  - rules foundations §5.1 (a+C) gains a dated note that G1 has moved to (b), while G2 and G3 stay in (a+C).
- **Portal:** the activation dialog in `CharacterBuildPages.tsx` says "…the character sheet uses in this campaign" instead of "on this timeline", closing the §10.6/§10.7 wording item for the page this task owns. No other client change.
- **Inventories:** the R01 manifest and `r01_pending_routes.py` were regenerated with no difference; the guard changed no route, capability or written table. No migration.

**Acceptance** (new `tests/database/test_campaign_build_activation.py`, on C14's build-scope scene: A and B on one timeline, one ruleset pin).

| Case | What it shows |
|---|---|
| G1 | A's GM activates A's `campaign` build in A: 200. A's builds list and sheet show it. B's list omits it. B's GM and the world steward get the unknown-build 404 activating it in B, the same as a random id. No build, state or audit row is written, and B's row is byte-identical. |
| G2 | A `campaign` build of another ruleset version (inserted as a fixture) is still 400 `build_ruleset_mismatch`, and writes nothing. |
| G3 | A player (`world_reviewer_player`), a player holding an ongoing `primary_controller` assignment for the character, and a Foundry device principal with `character_state_sync` each get 403. Nothing is written and A's row is unchanged. |
| G4 | After A's administrative baseline, a world-shared build, and an event activation of A's campaign build, voiding that activation restores the world-shared build in A, with the correcting event as A's token. B's row (its own baseline) is byte-identical. |

**Probes.** Each mutated `src/dnd_ai/commands/character_builds.py`, ran the new acceptance file, and restored the file byte-identically (SHA-256 `21cda792e112d525fe8557adee4505d464eb8209d7213472df1deaca76fcf26e` before and after both).
1. **Reinstate the guard:** 2 failed, 2 passed (G1, and G4, whose event activation is of the campaign build). The deleted error class no longer exists, so the probe reinstated the same campaign-scope refusal with an existing class (`BuildAlreadyActiveError`). The refusal condition is what is probed, not the code.
2. **Drop the origin-campaign filter from the activation lookup:** 1 failed, 3 passed. G1's B case got 200 instead of 404.

**Runs** (per-session test databases on the local PostgreSQL 18 server only). There were no failing runs in this task; every run below passed the first time.

| Command | Result |
|---|---|
| `test_campaign_build_activation.py` (first run) | 4 passed |
| Targeted selection, 19 files: the new file, build scope (including B10's keyed replay), version guard, the build API (including replay), `test_character_builds.py`, build concurrency, campaign isolation (S1–S7, S9), C1–C5 corrections, S10 coherence, resolution F1–F3, sheet query, sheet API; units: legacy-unused, staged-only, scripts, R01 manifest, R01 pending call sites, R01 authorization structure, attribution producers | **149 passed** |
| Portal `App.characterBuilds.test.tsx` (PowerShell, `C:\` cwd), `tsc --noEmit`, `eslint` on the page | 10 passed; clean |
| `ruff format --check .`, `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --check`, `git diff --cached --check` | Clean |

**Adaptations.** `test_character_build_scope.py::test_b8_a_campaign_build_activates_nowhere_and_the_version_guard_answers_first` is replaced and left as a pointer comment (permitted by §6.4).
- **Replacement rule:** its claim, "no campaign build becomes timeline-wide", is carried by G1 (B never sees it), S2 (the legacy row is inert) and W1 (revision 161 refuses legacy writes).
- **Version half:** its "the version guard answers first" half is G2.
- **Test grading:** exposure is low, because the refused behavior is now the intended one. Probe 1 shows G1 fails if a guard returns.
- Ruff removed the scope file's now-unused `make_ruleset_version_for_world` import. No other test changed.

**Deviations.**
- **Probe 1** uses a stand-in error class, as above.
- **G3** asserts the 403 for each caller rather than distinguishing why. The activation route's capability (`canon.edit`) and human-principal requirement are unchanged by this task.
- **The activation lookup still selects `build_scope`,** which is now unused. The lookup and its filter are left byte-for-byte as reviewed, so that probe 2 targets the filter that matters.

**Open items.**
- **S02-T01-F1, 7/10, stays open and visible.** A committed W1h regression (a trigger that runs before the foreign key's cleanup and tries to change a protected legacy column) and a discriminating replay of probe 5 against it must land before the C17 checkpoint PR. §10.10's temporary reviewer experiment is not repository coverage. This task does not resolve the finding.
- **OD-C17-2 remains open.** Enabling this code path is not G1 operational activation and not owner acceptance.
- **Next:** S02-T03 (cross-surface isolation acceptance) waits for Luna's review of this task.

**Not done:** no S02-T03, PR, merge, non-test database access, reset, deployment or G1 activation; no full suite, broad rerun or harness work.

### 10.12 Independent review of S02-T02 (Codex, 2026-12-05)

**Scope and ancestry.** Reviewed baseline `91a59167dc73a965b0d47a98c3b7ad90730b8808`, implementation `a14efd8ddf168f98aaf260e7b4a0cbd563e87da6`, and expected records HEAD `326c0800ecbd1eab78800e4b3c411dcc9d988cab`. Both commits are ancestors; HEAD and `origin/phase15/completion` agree. The starting tracked worktree was clean and `.g4-live-ids.json` was the only untracked file; it was preserved. No concurrent Git or test writer was present.

**Verdict: PASS WITH VERIFICATION LIMITS — 8/10.** S02-T02 meets its contract. A campaign-scoped build is listed and activated only in its origin campaign; another campaign receives the same 404 as an unknown build, with no writes and its state row unchanged. The resolver's origin-campaign filter remains in place. A ruleset mismatch is returned after authorization/character locking and build lookup, but before the campaign state-row lock; this is the contract's ordering and does not imply that no earlier locks occur. Controller, player and Foundry-device refusals remain 403 with no writes. Activation attribution and event recording remain in the unchanged route/command path; G4 confirms voiding restores the prior build only in the correcting campaign and sets the correcting event token under OD-C17-1's last-event/value rule. No stale executable reference to the removed guard/error remains, and the regenerated R01 manifest is byte-for-byte unchanged. The portal edit changes activation-dialog wording only. Documentation distinguishes code availability from operational G1 activation.

**Scored findings and adaptation.**

1. **Campaign isolation, precedence and correction — PASS, 8/10.** G1 covers same-origin activation, cross-campaign omission and nondisclosing 404 equivalence, byte-identical sibling state and no durable writes. G2 preserves `build_ruleset_mismatch` before the state-row lock; G3 retains the player, controller and Foundry refusals; G4 exercises campaign-local correction and event-token restoration. Review of `activate_character_build` confirms authorization and character locks precede the scoped lookup/version check, and the state-row lock follows them. The selected tests do not assert an activation-specific keyed replay. The route still passes its key and canonical request payload to the unchanged generic `_run` wrapper; this is a verification limit, not evidence of a changed replay path.
2. **B8 pointer replacement — PASS, 8/10.** The removed refusal half represented behavior that is now intentionally allowed in the origin campaign. G1 directly proves cross-campaign isolation, while S2 and W1 retain per-campaign state and legacy-write-block coverage; G2 retains the applicable version-precedence assertion. Both the former build-scope case and its version claim therefore have named replacement coverage. No additional authorization or disclosure assertion was withdrawn.
3. **Guard removal and operational boundary — PASS, 8/10.** Static inspection found no executable source/test reference to the removed error or guard (remaining mentions are explanatory test comments). The manifest diff is empty. The code change does not itself perform reset, deployment or operational activation; OD-C17-2 remains open.

**Bounded verification.** On a disposable local PostgreSQL 18.4 test instance, a bounded selection of 20 files covering G1–G4, S1–S10, build scope/version, campaign isolation, corrections/replay behavior, Foundry and API paths, W1/W2, and affected guards collected 174 tests: **174 passed, 1 deprecation warning**. Focused static review confirmed the lookup/lock ordering, removal of executable guard references, unchanged manifest, and that the portal diff is wording only. The current command file SHA-256 matches the recorded probe restoration receipt `21cda792e112d525fe8557adee4505d464eb8209d7213472df1deaca76fcf26e`; both probe receipts and their before/after hashes were reviewed, not replayed. Prior portal evidence (10 tests, TypeScript and ESLint clean) was reused. No broad suite or additional portal run was needed.

**Open gates and limits.** S02-T01-F1 remains open at 7/10: committed W1h coverage and a discriminating probe-5 replay are required before the C17 checkpoint PR. OD-C17-2 remains open. S02-T03 is the next permitted implementation task; this verdict does not claim combined S02 completion or authorize a reset, deployment or G1 activation. Historical failures and probe receipts remain as recorded in §10.11. The review did not access a non-test database, open a PR, merge, reset or activate G1.

### 10.13 S02-T03 implementation: cross-surface isolation acceptance and the S02-T01-F1 coverage (Sonnet, 2026-12-05): ready for Luna's task and combined-S02 review

**Ancestry.**
- **Baseline:** `f997f43ffbe5ba5d4dccd8a7129879b7ad92efd9` (the S02-T02 review, §10.12), equal to `origin/phase15/completion`. Tracked files were clean; untracked `.g4-live-ids.json` was preserved and is untouched.
- **No concurrent writer** before starting or before either commit: `origin` matched, no Git lock, and no other Git or Python process was running.
- **Test commit:** `ebb9e412d43070aa50bae5bdc9c4997a28f5b649`, pushed. It adds one new file and extends two existing ones, all under `tests/`.
- **Test-only, verified:** `git diff` over `src/`, `database/` and every migration is empty. Revision 161's SHA-256 is `EAAA63B60600F188186CC7E417771024B6A1388972B73F945F441355E20171F1`, the same as the §10.9 and §10.10 receipts. No production defect was found, so there was nothing to stop for.

**Acceptance A1–A3** (new `tests/scenario/test_character_core_campaign_isolation_flow.py`; campaigns A and B share a timeline and K, a published NPC; a legacy timeline row for K with HP and a build sits there throughout).

| Case | Test | What it shows |
|---|---|---|
| A1 (harness journey) | `test_a1_a2_the_t22_g1_journey_leaves_campaign_b_untouched_at_every_step` | Both initialize K. B activates a world-shared build and a pending encounter of B names K. A then activates a world-shared build, then its own `campaign` build (an event), adjusts HP, runs encounter damage, and **voids the damage**. After every step B's view, sheet, builds list and encounter-preparation HP, and B's row and the legacy row, are unchanged (compared whole). B's GM gets 404 for each of A's three mechanical events (campaign-build activation, HP change, damage) and none is in B's event search (C16). After a travel in A, B's view of K shows the same new location (OD-20), and B's row is still unchanged. |
| A1 / A2 (Foundry step) | `test_a1_a_scoped_foundry_sync_and_its_correction_leave_campaign_b_untouched` | On the committed integration fixture with a second campaign B on the timeline: the scoped sync writes A's row (HP 20→13, token = the sync event) and its replay writes nothing. B's row, B's character view and sheet (read through the query layer) and B's event count are identical after each step. |
| A2 | the two tests above, plus `test_a2_a_campaign_with_no_state_gains_none_…` | Activation, encounter damage and the sync never read or write B's row from A's route. The third test runs activation and damage in A against a campaign with no row, which still has none. |
| A3 | `test_a3_an_uninitialized_character_reads_alike_…` | With K initialized, built and hurt in A and a legacy row present, B's GM and B's player (also K's controller) read uninitialized: HP fields `null`, no build id (A's, the legacy row's or any other) appears in any answer, the builds list is `initialized: false` with no active build, the sheet is empty, and B's HP write is 409 `character_state_not_initialized`. B's row is absent. |

**Limits and deviations of A1–A3.**
- **The Foundry combat sync cannot run on the authoring harness's single rolled-back transaction:** the route opens its own lock connections and cannot see uncommitted data (its first run failed with a foreign-key error on the system registration, kept as a setup finding, not a defect). The sync is therefore a second test on the committed integration fixture, where B's surfaces are read through the query layer (view and sheet), not the HTTP routes, and the builds list and preparation are not compared. Combined with the harness journey, every surface the plan names is covered, but not in one run.
- **A correction of the sync is not exercised.** That fixture's campaign is `pending`, which the correction routes refuse ("campaign_archived"). The journey voids the damage event instead, and S10 and C1–C5 cover corrections of the same effect shape. The plan says "corrects the damage"; the sync correction is a limit.
- **"Audience mode" in A3** has no separate character-view parameter in this API. The two tiers, full for the GM and summary for the player and controller, are what A3 compares.

**S02-T01-F1 coverage (finding 7/10, historical score retained).** Tests added to `tests/database/test_character_core_cutover_migration.py`, all on the per-test transaction and the legacy fixture scene:
- **`test_w1h_the_probe_trigger_runs_before_the_foreign_key_cleanup` (ordering and execution path).** A test-only `AFTER DELETE` trigger `A_w1h_before_fk_cleanup` on `narrative.events` is installed in the test's transaction. The catalog shows it sorts, in C-collation name order, before every `RI_ConstraintTrigger_a_…` AFTER DELETE trigger on the table, and that such triggers exist. An observing variant (no refusal) records, at trigger time, that the deleted event is already gone and the legacy row still cites it. After the delete the foreign key's cleanup has nulled the reference. So the trigger acts after the event row is gone and before the cleanup.
- **`test_w1h_a_pre_cleanup_update_that_only_nulls_the_reference_is_the_permitted_outcome` (control).** The same trigger writing only `last_event_id = NULL`, exactly the foreign key's own outcome, is not refused and the delete succeeds. The refusal below is therefore caused by the protected-column change.
- **`test_w1h_a_pre_cleanup_trigger_cannot_change_a_protected_column_with_the_reference` (the regression).** The trigger nulls the reference and also decrements `current_hit_points`. With revision 161 intact the delete is refused with SQLSTATE `55000`; the message names `campaign.character_state` and P15-C17; and the error context names the probe trigger's function, so the refusal is raised by the guard inside the trigger's own `UPDATE`, not by anything unrelated. Atomic: the event still exists, the citing row (all columns, including `updated_at`) is byte-identical, and a full ordered read of every legacy row is unchanged.

**Probes** (each file restored byte-identically, SHA-256 compared).

| # | Mutation | Result | Restored file, SHA-256 |
|---|---|---|---|
| 5 replay (S02-T01 probe 5) | In revision 161's function, `IF (to_jsonb(NEW) - ARRAY[…` becomes `IF false AND (…`, i.e. the "no other column changes" condition removed. The per-session database is built from the mutated file. | **1 failed, 25 passed** in `test_character_core_cutover_migration.py`: only the W1h regression (the delete succeeds and the protected change commits). W1a–W1g, the control, the observer and W2 pass, as expected. | `database/migrations/versions/161_character_core_cutover.py` `eaaa63b60600f188186cc7e417771024b6a1388972b73f945f441355e20171f1`, equal to the §10.9 and §10.10 receipts |
| A (plan probe) | The character view reads a sibling campaign's row on the timeline first (`ORDER BY (campaign_id = :c) ASC LIMIT 1`; "first campaign row" is not deterministic when two rows are created in one transaction, so the probe takes another campaign's row) | **4 failed:** A1's journey, A2's no-state check, A3 and the Foundry step | `src/dnd_ai/queries/character.py` `7aa710ebb993de88b82d3f89169f5fce02d4ce25998404f8f81599a68c0130db`, equal to the §10.6 receipt |

The original probe 5 result (§10.9: W1c did not fail) is unchanged history and remains true; it is why W1h exists.

**Activation keyed replay.** New `test_g5_a_keyed_activation_replay_returns_the_receipt_and_writes_nothing` in `test_campaign_build_activation.py` (the absence noted in §10.12). An event activation is replayed with its key: it returns the stored 200 receipt (same body) and changes no state row, event, effect, attribution, activation audit row or idempotency row (compared as counts and the whole row). The same key with a changed payload is 409 and writes nothing. It was not mutation-probed; it passed on first run.

**Runs** (per-session test databases on the local PostgreSQL 18 server only).

| Command | Result |
|---|---|
| Scenario file (first run) | 1 failed (the Foundry step, see the harness limit above), 2 passed after the dependency fix |
| Scenario file, after restructuring | 2 failed, 2 passed: a leftover reference to a removed helper in A3, and the correction refusal ("campaign_archived") in the Foundry step |
| Scenario file, after both fixes | 4 passed |
| W1h | 3 passed on first run |
| `test_campaign_build_activation.py` with G5 | 5 passed |
| Targeted selection, 21 files: the full W1/W2 revision-161 file, corrections C1–C5, S10 coherence, S1–S9 isolation, encounter damage, activation and build scope, version guard, the build API, event-origin corrections, the new scenario file, the three Foundry and encounter scenarios, the legacy schema tests, and the unit guards | **199 passed** |
| Portal vitest, the 8 files named in §6.5 (`CharacterBuildPages` through `App.characterBuilds`, `NpcRuntimePanel`, the sheet and encounter views) | 123 passed |
| Foundry `node --test` (`api-client` included), unchanged | 77 passed |
| `ruff format --check .`, `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --check`, `git diff --cached --check` | Clean |

No full suite, broad rerun or harness change; the scenario file reuses the existing fixtures.

**Adaptations.** None to existing assertions. The new tests extend two existing files (W1h in the migration file; G5 in the activation file).

**Open items and status.**
- **S02-T01-F1:** coverage corrected, pending independent confirmation. Its historical score (7/10) and the original probe-5 result are retained. Luna should rerun probe 5 against W1h.
- **OD-C17-2** remains open. The C17 checkpoint PR needs Luna's task and combined-S02 review, complete CI on its exact head, and the checks CI omits, then the owner's merge. g1-live (a post-merge synthetic recovery drill) and the activation criteria (§8.4, §8.5) are separate and not done.
- **Not done:** no PR, merge, non-test database access, reset, deployment or G1 activation.

### 10.14 Independent review of S02-T03 and combined S02 (Codex, 2026-12-05)

**Scope and ancestry.** Reviewed baseline `f997f43ffbe5ba5d4dccd8a7129879b7ad92efd9`, test commit `ebb9e412d43070aa50bae5bdc9c4997a28f5b649`, and expected records HEAD `06f4cd0cd77d80218ccf7a63afeb10cfc207cbff`. Both commits are ancestors; HEAD and `origin/phase15/completion` agree. Tracked files were clean at the start; `.g4-live-ids.json` was the only untracked file and was preserved. No concurrent Git or test writer was present. The test commit changes only three files under `tests/`; the records commit changes only this plan and the work register. No source, portal, Foundry runtime, schema or migration change is part of S02-T03.

**S02-T03 verdict: PASS WITH VERIFICATION LIMITS — 8/10.** The committed tests add the required W1h evidence and meaningful cross-surface campaign isolation, and G5 closes the activation-specific keyed-replay gap noted in §10.12. **Combined S02 verdict: PASS WITH VERIFICATION LIMITS — 8/10.** S01's campaign-only state and correction switch, OD-C17-1's campaign-token rule, revision 161's legacy write block, and S02-T02's origin-campaign activation policy compose coherently. S02 is reviewed complete; the checkpoint PR may be prepared after this review, subject to the still-required exact-head CI and omitted checks. This is not PR authorization, merge, operational G1 activation, or OD-C17-2 disposition.

**Findings and dispositions.**

1. **S02-T01-F1 / W1h — RESOLVED, historical score 7/10 retained.** The trigger-name ordering check confirms `A_w1h_before_fk_cleanup` sorts before the event table's `RI_ConstraintTrigger_a_…` cleanup triggers. The observing trigger records that the event row is absent while the legacy row still selects its reference; after delete, FK cleanup nulls that reference. With revision 161 intact, the pre-cleanup trigger's combined reference-null and HP decrement is refused with SQLSTATE `55000`; the exception context identifies the trigger function's own attempted `UPDATE` and the protected legacy table guard. The test then verifies the event survives and both the citing row and all legacy rows are unchanged. The allowed-cleanup control succeeds when the trigger nulls only `last_event_id`. This resolves the evidence gap without changing the policy or migration.
2. **Independent probe-5 replay — DISCRIMINATING.** On a separate disposable PostgreSQL 18.4 test container, I changed only the protected-column condition in revision 161 (`IF` to `IF false AND`). The full migration test file produced **1 failed, 25 passed**. The sole failure was W1h's intended regression: `DID NOT RAISE DBAPIError`, because the protected HP change and event deletion committed. The observer, permitted-null control, W1a–W1g and W2 passed. The original §10.9 probe-5 result remains historical and unchanged: W1c did not fail because it did not reach this condition. Restored revision 161 SHA-256 is `eaaa63b60600f188186cc7e417771024b6a1388972b73f945f441355e20171f1`, matching the §10.9/§10.10 receipt. No migration or production file remains changed.
3. **A1–A3 cross-surface isolation — PASS WITH LIMITS, 8/10.** A1 snapshots B's campaign row, legacy row, view, sheet, builds list and encounter preparation after each harness journey step while A changes its own build, HP and encounter damage, then corrects the damage. B cannot retrieve A's mechanical events; travel location remains visible across the shared timeline. A2 confirms an uninitialized sibling remains without a row after A activation/damage. A3 checks B GM and player/controller character views do not expose A or legacy HP/build values, the GM's builds list and sheet remain uninitialized, and a GM HP write returns `character_state_not_initialized`. Existing S1 coverage supplies the uninitialized campaign-row, build-list, sheet and encounter-preparation reads and GM HP/activation refusals. The scenario does not attempt an uninitialized HP write by the player/controller; existing authorization coverage establishes refusal before state disclosure, but the specific player/controller-plus-uninitialized combination is not asserted here.
4. **Foundry sync journey adaptation — ACCEPTED WITH LIMITS, 7/10.** The separate committed-fixture test exercises the real scoped sync route and replay, proves A's HP/token update, and checks B's full row, character view and sheet through the query functions plus B's event count. These query-layer assertions directly test campaign selection but do not call B's HTTP view/sheet routes and do not compare B's builds list or encounter preparation after the sync. The correction routes refuse that fixture's pending campaign, so the Foundry-created sync event is not corrected in this test. The journey test does correct an encounter-damage HP event; C1 and S10 exercise the same `current_hit_points` campaign-row/token compensation rule, including legacy-row inertness. I judge that existing coverage adequate for the shared correction mechanism and campaign-state consequence, while retaining the direct Foundry-event correction as an explicit verification limit; no claim is made that this path ran.
5. **Activation replay G5 — PASS, 8/10.** The same key and payload return the stored 200 receipt with no change to the campaign row or counts of events, effects, attributions, activation audit rows or idempotency rows. Reusing the key with a changed expected-active payload returns 409 and leaves the snapshot unchanged.
6. **Combined S02 — PASS, 8/10.** S02-T01's option-(a) correction checks the campaign event token and value; revision 161 refuses unsupported legacy writes while permitting only validated non-NULL-to-NULL FK cleanup and timestamp handling; S02-T02 exposes campaign builds only to the origin campaign. Prior E4 evidence is carried forward: at READ COMMITTED the writer waits for the delete and is then refused with `55000`; at REPEATABLE READ it receives `40001`; the opposite ordering is refused immediately. This review did not rerun concurrency tests or the whole prior matrix.

**Bounded verification.** The stable-tree selection of the new journey, Foundry sync command path, activation/G5, W1h and migration controls, and correction paths collected **61 passed, 1 deprecation warning**. Three additional targeted S1 and uninitialized/authorization API cases passed. Probe 5 was run separately as described above. Prior portal evidence (123 passed) and Foundry client evidence (77 passed) were reused because those files and interfaces are unchanged. `git diff` confirms the task's implementation commit changes tests only; the restored migration matches its full SHA receipt. The disposable database container was removed. No broad suite or non-test database was used.

**Open decisions and limits.** OD-C17-2 remains open; no reset, deployment or G1 activation occurred. W1h resolves S02-T01-F1 for the C17 PR, while its historical score and nondiscriminating original probe remain visible. Foundry event correction and the specific uninitialized player/controller HP refusal combination were not directly exercised. S02 completion does not include g1-live, OD-C17-2 activation, actor-s acceptance or deployment. Checkpoint PR preparation may start; complete CI on its exact head and the plan's omitted checks remain required. No PR was opened, no merge was performed, and no production implementation was changed.

### 10.15 C15 schema-test correction for revision 161 (Sonnet, 2026-12-05): ready for Luna's review

**Why.** While preparing the C17 checkpoint PR, the changed-module coverage run on `13d59950b0fc6f823db526f944613a3a4fa28fa3` found a deterministic test failure on the head. PR preparation stopped before any readiness record, PR or CI run. This is a test-only correction; the checkpoint resumes on the resulting head after independent review.

**Failures preserved (separate from the corrected passes).**
- **Coverage run, grouped:** **871 passed, 1 failed** (55 test files, `coverage run --branch --source=src/dnd_ai`, 15 min 6 s) at `13d59950b0fc6f823db526f944613a3a4fa28fa3`. The one failure was `tests/database/test_campaign_character_state_schema.py::test_a2_two_campaigns_on_one_timeline_hold_their_own_state`. This is a failed run, not an entirely passing one.
- **Isolated rerun of that file:** **1 failed, 5 passed.** The failure reproduced alone, so it is deterministic, not an ordering effect. Error: `Writes to legacy timeline-keyed table campaign.character_state are disabled by P15-C17` (SQLSTATE `55000`, raised by `campaign.refuse_legacy_character_state_write()`), from the test's direct `INSERT INTO campaign.character_state`.
- **Cause:** C15's A2 test deliberately inserts a legacy row, and a duplicate, to show the legacy `(timeline, character)` key holds one row for both campaigns (X3). Revision 161 (S02-T01) refuses every ordinary legacy write, so the first insert is now refused.

**Missed test selection (a coverage gap in the evidence, not in production).** No S02 task selection included `test_campaign_character_state_schema.py`: S02-T01's recorded selections (§10.9, §10.10) named the correction, migration, S10, correction-concurrency, correction-API, event-origin and legacy-schema (`test_character_timeline_state.py`) files, and S02-T02 and S02-T03 reused those selections. The C15 schema file was in S01-T02's affected set, but that ran before revision 161 existed, so it passed then. Nothing between S02-T01 and the coverage run executed it. A search for every test file naming the legacy table found no other file affected: all but the item-state files, the staged-only guard and the factory helper ran in the coverage run, and those ran separately (10 passed).

**Correction** (`1e4a2c3ee6ac5a98a68193ee1fd6642c4b6f91c8`, baseline `13d59950b0fc6f823db526f944613a3a4fa28fa3`). One file, `tests/database/test_campaign_character_state_schema.py`; no production, migration or helper change.
- **Setup changed:** the two deliberate legacy inserts (the row, then the duplicate) now run inside `legacy_character_state_fixture_write(c)`, imported from `tests.factories`.
- **What the helper bypasses.** It runs `ALTER TABLE campaign.character_state DISABLE TRIGGER tr_character_state_legacy_write_block` inside a savepoint and re-enables that one trigger on exit. The primary key, every CHECK and foreign key, and the other row triggers stay active. The helper is unchanged.
- **Assertions kept:** the legacy key's primary-key refusal (`character_state_pkey`) and every campaign-isolation assertion in the test (two campaigns' own rows, conditions and resources, and the in-campaign duplicates).
- **Assertion added:** after the context exits, an ordinary legacy insert is refused again with the guard's message (`P15-C17`). The write block is therefore re-enabled and is not left bypassed.

**Probe.** Mutation: insert `ALTER TABLE campaign.character_state DROP CONSTRAINT character_state_pkey` before the helper block (the legacy uniqueness removed, in the test's own transaction). Result: **1 failed, 5 passed**, the intended assertion: `Failed: DID NOT RAISE DBAPIError`, because the duplicate legacy insert no longer violates the key. Restored byte-identically: `tests/database/test_campaign_character_state_schema.py` SHA-256 `e63f46121b66fb62c0631b08891a4706219599ab5a28046be6a2a7b3560ff5bf` before and after.

**Corrected passes** (per-session test databases only):

| Command | Result |
|---|---|
| `test_campaign_character_state_schema.py` (full file), after the first edit | 6 passed |
| The same file after the added assertion, with `test_character_core_cutover_migration.py` (W1a–W1h, W2: ordinary inserts, updates and direct NULL writes still refused outside the context) | 32 passed |
| `ruff format --check` and `ruff check` on the file, the documentation checker, `git diff --check` | Clean |

Revision 161's SHA-256 is unchanged (`EAAA63B6…71F1`). Nothing under `src/` or `database/` changed.

**The coverage measurement, preserved.**
- **Revision and tool:** run at `13d59950b0fc6f823db526f944613a3a4fa28fa3`, a transient `uv run --with coverage` overlay (`--branch --source=src/dnd_ai`), data kept outside the repository; no lockfile or environment change.
- **Scope:** 55 test files (the union of the C17 task selections, the new S02 files and the legacy-schema and structural guards), a targeted selection and not a full suite.
- **Exclusions:** revision 161 and other migrations run in `alembic` subprocesses outside the measured process; `scripts/` and the portal are outside `--source`; the metadata file `persistence/tables/campaign.py` changed only a comment.
- **Result:** the 14 changed live `src` modules at 95.2% of statements combined (1914 of 2011); 65 of 65 changed statements covered. Per module: `api/character_builds` 98.6, `api/character_state` 90.1, `api/characters` 83.2, `commands/character_builds` 99.1, `commands/character_state` 95.2, `commands/encounters` 98.9, `commands/event_corrections` 89.1, `domain/character_builds` 87.2, `persistence/tables/campaign` 100, `queries/campaign_character_core` 100, `queries/character` 97.4, `queries/character_builds` 100, `queries/character_sheet` 97.0, `queries/encounter_preparation` 97.0. No numeric threshold binds.
- **Reuse:** this correction changes one test file and no production code, so the production-coverage figures above stay applicable to the corrected head. The checkpoint record should cite them with the revision, scope and the one failed run recorded here; they are not described as an all-passing run.

**Not done.** No readiness record, PR, CI run, merge, non-test database access, reset, deployment or G1 activation. OD-C17-2, g1-live, activation and actor-s acceptance are unchanged and pending. After Luna's review, checkpoint preparation resumes on the resulting head.

### 10.16 Independent review of the C15 schema-test correction for revision 161 (Codex, 2026-12-05)

**Scope and ancestry.** Reviewed baseline `13d59950b0fc6f823db526f944613a3a4fa28fa3`, correction `1e4a2c3ee6ac5a98a68193ee1fd6642c4b6f91c8`, and expected records HEAD `32975dc205866a94454f76eae05fd79237408348`. Baseline and correction are ancestors; HEAD and `origin/phase15/completion` agree. The starting tracked worktree was clean; `.g4-live-ids.json` was the only untracked file and was preserved. No concurrent Git or test writer was found.

**Verdict: PASS WITH VERIFICATION LIMITS — 8/10.** The test-only correction properly adapts C15's legacy-row setup to revision 161 without weakening schema constraints or the production write block. Both deliberate legacy inserts use the existing `legacy_character_state_fixture_write` context. Inspection of the unchanged helper confirms it disables and re-enables only `tr_character_state_legacy_write_block`, inside a savepoint; the primary key, CHECKs, foreign keys and other triggers remain active. The duplicate insert still fails specifically on `character_state_pkey`. After the context exits, a regular legacy insert still fails with the revision-161 `P15-C17` refusal. The campaign isolation and remaining schema assertions are unchanged. No production, migration or helper code changed.

**Scored finding — fixture bypass boundary, PASS, 7/10 (exposure 1 + consequence 2 + additional evidence 4).** The test is a supported checkpoint/CI path whose fixture setup must represent historical legacy data without concealing active constraints. The helper permits only the intended historical seed; the duplicate-key control proves uniqueness remains enforced during that setup, and the post-context refusal proves the ordinary write block is restored. The omission probe receipt shows the primary-key assertion fails if `character_state_pkey` is removed. I reviewed the receipt and current file hash; no replay was needed.

**Historical failures and corrected verification remain separate.** Preserve the §10.15 coverage result at correction baseline `13d59950b0fc6f823db526f944613a3a4fa28fa3`: **871 passed, 1 failed** across the 55-file targeted coverage selection. Preserve its isolated rerun separately: **1 failed, 5 passed** for the C15 A2 schema file. Both failures were deterministic consequences of that test's direct legacy insert after revision 161, not production failures. On the correction head, my bounded throwaway-PostgreSQL-18 run of `test_campaign_character_state_schema.py` plus `test_character_core_cutover_migration.py` passed **32 tests, 1 deprecation warning**. The implementer's prior corrected runs (schema file 6 passed; paired selection 32 passed) remain separately recorded in §10.15; this review did not rerun the 55-file coverage selection.

**Coverage reuse and limits.** Reuse of the 95.2% combined changed-live-module statement coverage and 65/65 changed statements from §10.15 is justified because this correction changes only one test file; production modules, migrations, the fixture helper and metadata are unchanged. Preserve the original run's exclusions: migrations executed in Alembic subprocesses, scripts and portal outside `--source`, and the metadata file's comment-only change. The reused coverage is a targeted measurement, not a full-suite result, and its 871/1 run is not described as all passing. I reviewed the uniqueness omission-probe result and its before/after SHA-256 receipt `e63f46121b66fb62c0631b08891a4706219599ab5a28046be6a2a7b3560ff5bf`; current file SHA matches. Documentation and whitespace checks passed after this record. No broad suite, non-test database, CI, PR, merge, reset, deployment or activation was run or performed. OD-C17-2, g1-live and activation remain open.

Checkpoint preparation may resume on the reviewed head. This does not open a PR or start CI; those remain separate owner-authorized steps with exact-head CI required.

### 10.17 C17 checkpoint readiness and the checks CI omits (Sonnet, 2026-12-05)

**Ancestry.**
- **Start.** HEAD = `origin/phase15/completion` = `edf6d532c17d3acbd8d4a5992b188df18f0b4f6a` (Luna's §10.16 record). Tracked files were clean; untracked `.g4-live-ids.json` is preserved and was never staged. No Git lock and no other writer.
- **PR base.** `main` at `f803e0a450cf948c8b3bc70d269a7adfb04b456e` (the C16 merge), an ancestor of HEAD. At this point the range has 26 commits, 73 files and 16 changed files under `src/`, `scripts/` and `database/`; this record adds two documentation files.

**Readiness.** Nothing blocks opening the C17 checkpoint PR as a draft. Every task, slice and correction below passed independent review with its recorded limits; none is described as better than that.

| Record | Verdict (score) |
|---|---|
| Plan review ([§10.1](#p15-c17-plan-review)) | CHANGES REQUIRED, with two blocking findings: **9/10** (corrections not switched with the row) and **8/10** (a forgeable cascade exception). Verdict and scores unchanged. |
| Bounded re-review of the corrections (§10.3) | Finding 1 PASS; finding 2 PASS WITH VERIFICATION LIMITS. Historical scores 9/10 and 8/10 preserved. |
| S01-T01 ([§10.5](#p15-c17-s01-t01-review)) | PASS WITH VERIFICATION LIMITS, 9/10 |
| S01-T02 and combined S01 (§10.7) | PASS WITH VERIFICATION LIMITS, 8/10 each |
| S02-T01 ([§10.10](#p15-c17-s02-t01-review)) | PASS WITH VERIFICATION LIMITS, 8/10 |
| S02-T02 (§10.12) | PASS WITH VERIFICATION LIMITS, 8/10 |
| S02-T03 and combined S02 (§10.14) | PASS WITH VERIFICATION LIMITS, 8/10 each |
| C15 schema-test correction (§10.16) | PASS WITH VERIFICATION LIMITS, 8/10; fixture-bypass finding 7/10 |

**Findings and decisions, preserved.**
- **Both original plan findings** (9/10, 8/10) keep their text, scores and verdict at §10.1; §10.2 and §10.3 are their proposed resolution and re-review.
- **S02-T01-F1 (7/10)** is resolved by the committed W1h regression and an independent probe-5 replay (§10.14). Its original probe-5 result is kept as history: the specified mutation did not fail W1c (§10.9), which is why W1h exists. The W1h replay failed only W1h, 1 failed and 25 passed, and the migration was restored with SHA-256 `eaaa63b6…71f1`.
- **OD-C17-1, option (a)**, is recorded (§10.8) and implemented: a character-core effect is reversible only when the campaign row's `last_event_id` equals the corrected event and the component still equals the effect's value. The accepted consequence is that a later HP write makes an earlier build activation non-reversible.

**Failed and grouped runs, kept apart from later passes** (the causes are stated only where established):
- **S01-T01:** probe 4's first run caught a vacuous guard pattern, fixed before committing (§10.4).
- **S01-T02:** the first run was interrupted at collection (2 errors); the second had 110 failed, 689 passed; the third had 23 failed, 455 passed (20 in files edited after collection, 3 real adaptation misses); the review's bounded selection was 388 passed, 2 failed, both global-count failures that passed together in isolation, causes not established (§10.6, §10.7).
- **S02-T01:** probe 1's first edit caused a SQL column error and was not counted; probe 5 did not discriminate; earlier spike attempts were setup defects (§10.9).
- **S02-T03:** the combat sync failed on the harness's uncommitted data (a setup finding), and a leftover helper reference failed A3 once (§10.13).
- **C15 schema test:** the coverage run was **871 passed, 1 failed** (55 files, at `13d59950`) and the isolated rerun **1 failed, 5 passed**, both deterministic consequences of a direct legacy insert after revision 161; the correction then passed 6 and 32 tests (§10.15, §10.16). The test selection that missed the file is recorded there.

**Checks CI omits** (DEVELOPMENT §11.3; plan §7), at the head before this record (`edf6d532`):
- **Documentation checker:** clean.
- **`uv lock --check`:** clean (54 packages).
- **`git diff --check` over the PR range** (`origin/main..HEAD`): clean, plain and with `core.whitespace=cr-at-eol`.
- **Changed-module coverage: reused from §10.15, not rerun.**
  - **Revision and tool:** measured at `13d59950b0fc6f823db526f944613a3a4fa28fa3` with a transient `coverage` overlay (`--branch --source=src/dnd_ai`).
  - **Scope:** a targeted selection of 55 test files, not a full suite.
  - **Exclusions:** revision 161 and other migrations ran in `alembic` subprocesses outside the measured process; `scripts/` and the portal are outside `--source`; the metadata file `persistence/tables/campaign.py` changed only a comment.
  - **Result:** the 14 changed live modules reached **95.2%** of statements combined (1914 of 2011), and **65 of 65** changed statements were covered. That run produced **871 passed, 1 failed**; it is not described as an all-passing run.
  - **Reuse:** the only change since is one test file (§10.15, 32 passed after the correction), and no production module, migration, helper or metadata changed, so the figures stay applicable. The broad selection was not rerun to obtain a clean label. No numeric threshold binds this merge; the values are recorded for the owner.
- Reviewed implementation evidence is reused unchanged. No local full suite, duplicate broad run, harness work or additional review was done.

**Still pending, not claimed.**
- **OD-C17-2** (the development database's disposition at activation: reset first, or upgrade in place; revision 155's prerequisite stands) remains open. **No development-database reset was performed.**
- **g1-live** (§8.4): a post-merge synthetic backup/restore and visibility drill, required before activation and not a PR gate. Not done.
- **Operational activation** (§8.5) and **owner acceptance** (actor-s, after g1-, g2- and g3-live): not done.
- Conditions and resources (P15-C18), item state (P15-C19), controller intents (P15-C20), lineage seeding and copy are outside C17.

**PR.** One draft PR from `phase15/completion` into `main`. Merging needs complete passing CI on its exact head and the owner's merge. The final CI result is reported with the PR, not recorded by a further commit.

### 10.18 Post-merge g1-live recovery verification (Codex, 2026-12-06)

**Verdict: INCOMPLETE — g1-live acceptance is not met.** The isolated backup/restore and the exercised campaign-core cases passed, but the full §8.4 matrix is incomplete. This record does not authorize operational activation. OD-C17-2 remains open.

**Merge and served build.** PR #87 was merged by `96968be38e761616e885deb400f1432c801b6c72`, with parents `f803e0a450cf948c8b3bc70d269a7adfb04b456e` and reviewed head `10875a26836bb31ba9c42119a6b9f793d1f91438`. Its tree equals tested synthetic merge `32c1eaa2c17d4348238226bc4103beae1ec01477`. Exact-head PR CI run `47609470145` and successful main push CI run `47655869414` passed. `phase15/completion` was fast-forwarded and pushed to the actual merge; no history was rewritten. The source and restored API images were built from merged checkout `96968be38e761616e885deb400f1432c801b6c72`; API image IDs were `sha256:7ee10d553fc76e353391316238cea0a85a66d38e50d43013e54af9e5e85319e9` and `sha256:0b865f16802c36a77ae878a6b4c4971330ea78bbe11dc5d4660a2c7126ab751d`, respectively. `/healthz` returned `ok` in both projects. The API has no served-SHA endpoint, so the served SHA is established by the exact checkout used to build those images, not by an API response.

**Disposable topology and backup.** The drill used projects `c17g1src7fa1ecdb85` (API loopback port 18129) and `c17g1dst7fa1ecdb85` (port 18130), each with its own Compose network, volume and generated credentials. Both database services were PostgreSQL 18.4; neither database port was published. The existing `dnd_ai` project on port 5433 was left alone. Source and restore schema revision: `161_character_core_cutover`. Source cluster identifier: `7716192043549274155`; restored cluster identifier: `7716194554893668395`. Supported `database_recovery.py backup` wrote a custom-format archive with SHA-256 `F9CAF9A2D3F0A83C222B8071FF17E7206152EB7D1841FE546C142211DBC21A01`. Supported `restore --mode fresh --confirm-drop --confirm-restore` restored it to the second project; `verify` returned `OVERALL: PASS`, including repository head 161, the enabled revision-161 trigger, exactly two campaign state rows, and one legacy row with HP 77/80.

**Synthetic source data and matrix.** Through the served API, the drill created campaigns A and B on timeline T, branch campaign C, and shared character K. A and B independently initialized K at HP 20 and HP 12. A activated a world-shared build then an A-origin campaign build; B activated a separate world-shared build. A's HP change and encounter turn reduced its HP to 15 and set `last_event_id` to the damage event. C stayed uninitialized before backup. A legacy-shaped timeline row was inserted as `migration_owner`; only `tr_character_state_legacy_write_block` was disabled around that insert and re-enabled in the same transaction.

| Caller/read | Expected before backup | Actual before | Actual after restore | Comparison |
|---|---|---|---|---|
| A GM character view | A HP 15/20 | 15/20 | 15/20 | Exact successful response |
| A GM sheet/builds | A campaign build active | `A Campaign Build` active | Same | Exact successful response |
| A GM encounter detail | Encounter damage retained | HP-changing turn present | Same | Exact successful response; this is encounter detail, not preparation HP |
| B GM character view | B HP 12/12 | 12/12 | 12/12 | Exact successful response |
| B GM sheet/builds | B's world-shared build active | `Shared Two` active | Same | Exact successful response |
| C GM view/sheet/builds | Uninitialized; no active build or ancestor/legacy HP fallback | Null HP/build; no active build | Same | Exact successful response |
| B/C encounter lookup for A's encounter | Not visible | 404 | 404 | Same status/code/message; correlation IDs excluded |

The legacy row remained 77/80 across restore. B's correction attempt against A's event returned the same non-disclosing 404 as an inaccessible event. C's pre-initialization HP write returned 409 `character_state_not_initialized`.

**Post-restore operations.** A's new HP write returned 200; same-key/same-payload replay returned the byte-identical response and did not create another operation. The authorized void/correction returned 200 and restored HP 14 to 15 under OD-C17-1's last-event/value rule. The new HP effect was attributed to A, with transaction `5172`, destination cluster identifier `7716194554893668395`, and `pg_xact_status` `committed`; the correcting effect was also attributed to A, committed as transaction `5174` in that destination cluster. C then initialized independently (201) and changed its HP (200). A B-campaign attempt to correct A's new event returned 404; before/after snapshots of A and B state and the relevant correction count were identical. On the restored database, both a legacy INSERT and a protected HP UPDATE executed as `app_read_write` were refused by the trigger with SQLSTATE `55000`.

**Commands and receipts.** The supported recovery commands were `uv run python scripts/operations/database_recovery.py backup --project c17g1src7fa1ecdb85 --env-file .env.c17g1src7fa1ecdb85 --compose-file compose.yaml --db-user postgres --db-name dnd_ai --output .tmp/g1-backup.dump`; `restore` with destination project/env, the same compose file, the same dump, `--mode fresh --confirm-drop --confirm-restore`; `verify` with the four checks recorded above; and `set-role-password --role app_read_write --password-file` for the restored API. The API/read and refusal receipts, comparison summary, backup checksum and cleanup commands are retained in [g1-live evidence](evidence/g1-live-2026-12-06/README.md). Credentials and the dump are excluded.

**Failures and corrected attempts, preserved separately.** The initial scratch-override PowerShell expression failed before any container started; corrected file creation then rendered both projects successfully. The first migration connection failed because `migration_runner` did not yet exist; no schema was applied by that attempt. The fresh source migration was rerun through the cluster bootstrap `postgres` connection and reached revision 161. An HTTP client did not send the secure session cookie; the same session was then sent explicitly with `curl`, and `/auth/session` returned 200. A campaign-build activation was first refused because the character was draft and then because A's clock was unset; API submit/approve/publish and clock setup corrected those prerequisites. A repeated B activation with stale expected build was refused and was not used as evidence. An initial world-time request lacking a calendar/date was validation-refused; a supported calendar/date setup succeeded. A `pg_xact_status(xid)` inspection query failed without mutation because the column is `xid8`; the corrected direct `pg_xact_status(created_transaction_id)` query confirmed both transactions committed. No production defect was demonstrated.

**Verification limits.** The required A-player read matrix was not exercised. The drill queried encounter detail, but did not create a session or capture encounter-preparation HP. It demonstrated shared character identity in B and C, but did not exercise a shared location. These are acceptance gaps; therefore the drill is not a g1-live PASS and no activation readiness is inferred. The A-player and encounter-preparation cases, plus shared-location behavior, must be completed in a subsequent separately recorded run. No development database access, reset, deployment, activation, or actor-s acceptance occurred. OD-C17-2 remains open.

**Cleanup.** Evidence was committed and pushed before cleanup. The supported teardown tool then removed only the two named drill projects, their containers, networks and volumes; generated env files, passwords, overrides and dump were removed. The unrelated Compose project and `.g4-live-ids.json` were preserved. No branch history rewrite or CI trigger occurred.


### 10.19 Supplemental completion of post-merge g1-live verification (Codex, 2026-12-06)

**Verdict: SUPPLEMENTAL PASS; combined g1-live PASS with verification limits.** The original Section 10.18 INCOMPLETE verdict and its historical limits remain unchanged. This separately recorded attempt completes only its three omissions: A-player reads, encounter-preparation HP, and actual shared-location behavior. Together with Section 10.18's still-valid evidence, every planned Section 8.4 criterion is satisfied. This does not authorize operational activation; OD-C17-2 remains open.

**Starting state and implementation identity.** Baseline HEAD and origin agreed at `6b5ff97423077afb2d3f43ce91b055186d219b76`. The starting worktree contained only the pre-existing untracked `.g4-live-ids.json`, which was preserved. The actual merged implementation is `96968be38e761616e885deb400f1432c801b6c72`; current checkout descends from that merge, and the `src`, `database`, `scripts` and `tests` trees are byte-for-byte unchanged from it. Source and destination API images were built from that code-equivalent tree. No served-SHA API exists. Both source and restored DBs report `161_character_core_cutover`.

**Isolated supplemental exercise.** Source `g1suppsrcaa9be6eb` served on loopback port 19281; fresh restore destination `g1suppdstaa9be6eb` served on 19282. Each had a separate Compose network/volume and generated credentials; PostgreSQL ports were unpublished. Only synthetic data was used. The unrelated `dnd_ai` project/port 5433, `.g4-live-ids.json` and all unrelated files were preserved.

A player account joined A through invitation and was linked to K. K was initialized in A at 17/24 HP. A session and pending encounter were created; the encounter-preparation response reported K at 17/24. A shared-world settlement was created and published, then the supported travel route moved K there in A. B shares A's timeline. A and B both read the same location details, and both character views returned the same `current_location_id`; B's campaign HP stayed `null/null`.

| Check | Expected and actual before backup | After fresh restore | Disposition |
|---|---|---|---|
| A-player character view | 200; HP 17/24 and shared location ID | Byte-identical response | Pass |
| A-player sheet | 200; build fields null in this fixture | Byte-identical response | Pass |
| A-player builds list | 403 `forbidden`; no `canon.edit`, so no build state disclosure | Same status/code/message | Pass; expected authorization refusal |
| A-GM encounter preparation | 200; participant HP 17/24 | Byte-identical response | Pass |
| A-player encounter-preparation request | 403 `forbidden`; GM authoring surface | Same status/code/message | Pass; expected authorization refusal |
| Location detail in A and B | 200, same shared location and canon/lifecycle values | A and B remain equal; each matches source | Pass |
| Character location in A and B after travel | Same location ID; A HP 17/24, B HP uninitialized | Both responses byte-identical to source | Pass |

Exact response-body hashes and comparison results are in [supplemental matrix](evidence/g1-live-2026-12-06/supplemental-2026-12-06/matrix.json). Successful bodies matched byte-for-byte. For 403 refusals, status and safe code/message matched; request correlation IDs were excluded.

**Backup and restore.** The supported `database_recovery.py backup` command ran after the travel event. The final custom-format archive SHA-256 is `428ABB14B2F9245B0E063C3B9C397F2AFB3D3A82017F8F3A7D8CAF434CC06D40`. Supported `restore --mode fresh --confirm-drop --confirm-restore` restored it to the separate destination. The supported verifier returned `OVERALL: PASS` at revision 161 and confirmed the 17/24 campaign row and open location-history row. Destination `/healthz` returned `ok` and the API matrix was repeated.

A first supplemental archive (`E7E41341BC8D0E84EF8FC5625CEA35F6A6A748B4083396460ABB1BE6FB03F6B9`) was made and restored before the actual travel check was added. It is retained as an intermediate attempt only; the final backup and restore were repeated after travel and the final matrix uses the later archive.

**Failures and corrections, kept distinct.** The earlier drill's ruleset UUID did not exist in this clean seed; its world-creation request was refused before writing, and the correct current canon UUID was then used. A downstream campaign request with null timeline and a session request missing its title were validation-refused; corrected requests succeeded. Encounter preparation first returned `clock_required`; setting campaign time through supported calendar/world-time/clock routes corrected it. The first restored API start used a source password rather than the independently generated destination role password and failed readiness; the role password was reset from the destination's own generated URL, after which health checks passed. The initial pre-travel backup is not treated as final evidence. No production defect was demonstrated.

**Combined disposition and limits.** Section 10.18's campaign-local state, legacy blocking, correction/replay, attribution, write refusal and post-restore operation evidence is reused; this supplemental attempt does not repeat that full matrix or broad suites. Its scope is only the three prior gaps. With these results, combined g1-live is PASS. This is synthetic recovery evidence only. It does not perform development-database access/reset, deployment, operational G1 activation or actor-s acceptance. OD-C17-2 remains an owner decision. Activation still requires the separate explicit owner approval and record under Section 8.5.

**Cleanup.** After the sanitized evidence push, the supported teardown tool removed only `g1suppsrcaa9be6eb` and `g1suppdstaa9be6eb`, including their containers, networks and volumes. The four supplemental API/migrate images, the two generated env files, and `.tmp/g1supp-aa9be6eb` (credentials, temporary requests/receipts and archive) were removed. `dnd_ai` remains running. `.g4-live-ids.json` is unchanged at SHA-256 `5C5E6B53C7CD45D0EEC528412E0B2B2198F1D121ABE595588B43714C2069C6C2`; unrelated files were preserved.
