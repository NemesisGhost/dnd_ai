# P15-C16 plan: enforce origin-aware event visibility

**Owner decisions 2026-12-04 (OD-C16-2, OD-C16-3):** two bounded disclosure exceptions approved after Luna's S02-T02 review: the `latest` branch point's chronology bound, and the knowledge audience's raw belief-token event id ([§4.5](#45-owner-decisions-od-c16-2-and-od-c16-3-bounded-disclosure-exceptions-2026-12-04)).

**Amended 2026-12-04 (Opus, Amendment K):** the owner approved OD-C16-1 option (a). Knowledge effects need an origin-campaign attribution and are visible only within that campaign ([§4.4](#44-amendment-k-od-c16-1-decided-option-a-owner-2026-12-04)). A new task, S01-T01-K, reconciles revision 159 before S01-T02 ([§6.1a](#61a-s01-t01-k-reconcile-revision-159-with-od-c16-1)). Superseded text below is struck, not deleted.

**Status:** Opus plan, 2026-12-04. Planning only. No code, schema or data change, database access or reset, PR, cutover, deployment or acceptance.

**Baseline:** `phase15/completion` at `b562b548e8a1d1f81af173f5523ddc9965c6c0a1`: the C15 merge `a8e3911ef461c23a879be57affa293f3ea96aadc` plus the C15 merge bookkeeping, equal to `origin`. Migration head: `158_campaign_item_state`.

**Register rows:** [P15-C16](work-register.md#p15-c16), [S01](work-register.md#p15-c16-s01), [S01-T01](work-register.md#p15-c16-s01-t01), [S01-T02](work-register.md#p15-c16-s01-t02), [S02](work-register.md#p15-c16-s02), [S02-T01](work-register.md#p15-c16-s02-t01), [S02-T02](work-register.md#p15-c16-s02-t02), [S02-T03](work-register.md#p15-c16-s02-t03); operational record [g4-live](work-register.md#g4-live). Withdrawn and kept withdrawn: [g4-report](work-register.md#g4-report), [family-manifest](work-register.md#family-manifest). Downstream: [P15-C17](work-register.md#p15-c17) to [P15-C19](work-register.md#p15-c19), [g1-live](work-register.md#g1-live) to [g3-live](work-register.md#g3-live).

**Governing sources:** [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) §3.1 (what stays shared), §3.3 (classification, the disclosure rule items 1–7, event shape, authoring rule, visibility, corrections), §3.9 (affected items), amendment A-1 and its Phase 15-wide application (§4.9); [rules foundations](rules-foundations.md) T46–T48, T64, T65, T70–T75, T77 and ED-16; the [C15 plan](p15-c15-campaign-state-staging-plan.md) §1.3, §2.4 and §8.3; [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification); [test grading](test-grading.md); [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md) (foreign keys, triggers, lookups, grants, comments, migrations, §34 anti-patterns, §37).

## 1. Entry, policy and boundaries

### 1.1 Entry

- **Checkpoint entry:** "[P15-C15](work-register.md#p15-c15) merged". Met: PR #85 merged as `a8e3911ef461c23a879be57affa293f3ea96aadc` (2026-12-04T14:33:21Z), main push CI `47355196671` success ([C15 plan §10.9](p15-c15-campaign-state-staging-plan.md#109-exact-head-ci-and-merge-bookkeeping-opus-2026-12-04)). No other C16 entry gate exists.
- **S01** has no slice gate beyond checkpoint entry. **S02** is gated on S01's independent review (register criteria), and is decomposed here from the complete inventory (§2) so that it is ready when that review lands.

### 1.2 Disposable-data policy (A-1) carried through C16

| Withdrawn under A-1 | What C16 does instead |
|---|---|
| `migration_reviewed` attribution, the restricted offline migration-review workflow, raw inspection of withheld rows (ADR §3.3 item 6, §3.8 step 2a; T74) | Nothing. The only attribution basis is `authorized_at_write`. |
| The G4 attribution readiness report and its operator approval ([g4-report](work-register.md#g4-report), T76) | Stays withdrawn. |
| [family-manifest](work-register.md#family-manifest), stopped-writer windows, per-window backups | Stay withdrawn. [g4-live](work-register.md#g4-live) keeps a recovery check on synthetic disposable data (§8.3). |
| Backfill, conversion or inferred attribution of pre-existing effects | None. Every effect that exists before the S02 writers land has no attribution and **stays withheld** from every application audience, including its own campaign's GM (T48, T70–T75 after the switch). |

Kept: fresh-schema install and upgrade, authorization, isolation, refusal, atomicity, idempotency, concurrency and the recovery check. Historical rows (events, effects, causes, corrections, audit) are never rewritten or deleted. Withholding is a read rule only (ADR §3.3 item 7).

### 1.3 What C16 does and what it leaves to C17–C19

- **C16 switches G4.** It adds the effect registry and its foreign key, the attribution table, the authoring rule (mechanical effects need a campaign and an `authorized_at_write` attribution), and the disclosure rule on every event reader and correction. Readers and writers switch together in one checkpoint PR (A-1).
- **C16 does not switch G1–G3.** No `campaign_*` state table from C15 is read or written; C15's staging guard stays as it is. Legacy state rows and their tokens (`last_event_id`) are unchanged (finding IF-C16-5). Campaign-build activation stays refused until the G1 writer cutover in C17.
- **Ordering.** G4 must be live before or with the first G1–G3 switch: [g1-live](work-register.md#g1-live), [g2-live](work-register.md#g2-live) and [g3-live](work-register.md#g3-live) already require g4-live.

## 2. Producer and consumer inventory

Verified at the baseline by source search over `src/dnd_ai`, `scripts`, `portal/src`, `foundry-module/scripts` and `tests` for `narrative.event_effects`, `narrative.events`, `campaign.effective_events`, `target_component`, event-id references and the routes that reach them.

### 2.1 Effect writers

Every write goes through raw SQL `INSERT INTO narrative.event_effects`: **25 sites in 17 command modules**. Every one runs inside a command transaction that also inserts the event row with `_insert_event_row` (`commands/events.py`).

| Module (sites) | Codes | Class | Event `campaign_id` source |
|---|---|---|---|
| `character_state` (4) | `current_hit_points`, `condition_id` (apply, remove), `current_amount` | mechanical | route campaign |
| `character_builds` (1) | `character_build_id` (`BUILD_COMPONENT`) | mechanical | route campaign |
| `encounters` (1) | `current_hit_points` (combat damage; also reached by Foundry `combat-sync`) | mechanical | the locked encounter's `campaign_id`, which equals the route campaign on every route (`_lock_encounter(expected_campaign_id=route)`; a campaign-less encounter is the same 404). Only the unscoped mode (`expected_campaign_id=None`, administrative or test callers) can produce a campaign-less event |
| `item_operations` (1, shared helper) | `item_state`, `inventory_entries.location`, `item_attuned`, `item_attunement_ended` (mechanical); `item_ownership` (narrative) | mixed | route campaign (`ctx.campaign_id`) |
| `event_corrections` (1) | the corrected effect's own code (every reversible code) | as corrected | route campaign |
| `movement`, `travel` (1 each) | `current_location_id` | narrative | route campaign |
| `campaign_clock` (1) | `current_world_time_id` (`CLOCK_COMPONENT`) | narrative | route campaign |
| `party_members` (1) | `party_membership` | narrative | route campaign |
| `quests`, `quest_runtime` (1 each) | `objective_status_id`, `quest_status_id` | narrative | route campaign |
| `relationships` (2) | `relationship_status_id`, `organization_status_id` | narrative | route campaign |
| `dungeon_state` (1, field spec) | `location_is_searched`, `location_is_destroyed`, `location_alarm_level`, `location_condition_notes`, `feature_is_destroyed`, `feature_condition_notes` | narrative | route campaign |
| `interactions` (4) | `connection_status_id`, `hazard_status_id`, `interactable_status_id` (narrative); `discovered` (knowledge) | mixed by event | route campaign |
| `knowledge` (2), `knowledge_runtime` (1) | `party_discovered`, `awareness_level`; `knowledge_learned`, `knowledge_public`, `belief_awareness_level`, `belief_confidence`, `belief_interpretation`, `belief_willing_to_share` | knowledge | route campaign |
| `items` (1) | `identification_level` | knowledge | route campaign |

- **Emitted codes: 35**, exactly the ADR §3.3 seed table (re-verified): 8 `campaign_mechanical`, 17 `shared_narrative`, 10 `shared_knowledge`. Dynamic codes resolve through `domain/campaign_clock.CLOCK_COMPONENT`, `domain/character_builds.BUILD_COMPONENT`, `domain/party_authoring.PARTY_MEMBERSHIP_COMPONENT`, `domain/knowledge_runtime` (`COMPONENT_LEARNED`, `COMPONENT_PUBLIC`, `BELIEF_COMPONENTS`), the `commands/dungeon_state._Field` specs, and `component=` keyword literals in `item_operations` and `quest_runtime`.
- **No effects:** the generic `POST /campaigns/{id}/events` (`commands/events.record_event`), `session_play`, `encounter_operations` and the encounter completion event write events without effects.
- **Not an event effect:** `interaction.targets.target_component` is a different column with its own meaning; it is not in scope.
- **Scripts:** `scripts/setup_phase13c_dev_data.py` writes `narrative.events` fixtures and no effects. No script writes effects.
- **Tests that insert effects directly:** `tests/factories.make_event_effect` (callers use `character_build_id`); `tests/database/test_narrative_events.py` (codes `hazard_status_id` and the placeholder `'x'`); `test_event_state_atomicity.py` (`hazard_status_id`); `test_phase8_populated_upgrade.py` (`objective_status_id`, at an old revision).

### 2.2 Disclosure surfaces

| Surface (route) | Reader | Scope today | Client |
|---|---|---|---|
| Campaign summary recent events (`GET /campaigns/{id}/summary`) | `queries/summary.get_campaign_summary_view` (`LIMIT` in SQL) + `explain_for_caller` | `events.campaign_id = route` | `RecentEventsSection`, `CampaignHomePage` |
| Session activity (`GET /campaigns/{id}/sessions/{session_id}`) | `queries/session.get_session_view` + `queries/session_travel` + `explain_for_caller` | the session's events | `SessionActivity`, `SessionReview`, `SessionRunPage` |
| World Explorer search and counts (`GET …/world/search`, `…/world/search/counts`) | `queries/world_explorer._VISIBLE_ENTITIES_SQL` (events are `core.entities` of type `event`) | **timeline**: every campaign on the timeline sees every event | `WorldRecordWorkspace`, `CampaignWorldDetailPage`, `api/world.ts` |
| World Explorer event detail (`GET …/world/events/{event_id}`) | `get_event_view` + `explain_for_caller` | timeline | `WorldEventDetailPage` |
| Discoverability used by other pages | `discoverable_entity_ids`, `discoverable_entity_names`, `all_participants_discoverable_sql` (relationship participants can be events) | timeline | relationship list and detail, explanation references |
| Explanations (shared by the four surfaces above and the GM event view) | `queries/event_explanations.explain_events`: effects by event, family from effect codes, build labels, clock times, travel, relations (cause, clock chain, correction) through `_event_refs`, `_advance_details` | timeline | `EventExplanation`, `explanationSentence.ts` |
| GM event view (`GET /campaigns/{id}/events/{event_id}`, `canon.edit`) | `queries/event_authoring.get_event_authoring_view`: **every effect row raw** (component, target, previous and new values) | timeline | `EventPages`, `api/eventAuthoring.ts` |
| Correction preview, void, correct (`…/correction-preview`, `…/void`, `…/correct`) | `commands/event_corrections.assess_event`, `void_event`, `correct_event` | timeline; status, type and per-effect reversibility returned before any campaign check | `EventPages` |
| Clock cause picker and eligibility | `queries/campaign_clock` (`ELIGIBLE_CAUSE_FROM_SQL`), `commands/campaign_clock._check_gameplay_cause` | own campaign's recorded events | `CampaignClockCard` |
| Branch points (world level, no campaign) | `queries/timelines.list_branch_points`; validation `commands/timelines._effective_history_bounds`, `_resolve_existing_branch_point` | world times of every event in the parent's effective history | timeline authoring |
| Resource-grant event targets | `commands/access_grants` (~L1242), `commands/access_grant_plans` (~L1575) | a same-world event of another campaign is refused like a missing one; a campaign-less event is accepted | `AccessPage`, `CampaignAccessPage`, `EffectiveAccessPanel` |

### 2.3 Indirect reads and calculation inputs

| Reader | What it reads | Disposition |
|---|---|---|
| `queries/character_build_resolution.resolve_effective_character_build_id` (callers `queries/character_sheet`, `queries/character_builds`) | `character_build_id` effects through `campaign.effective_events()` on branch timelines (step 2) and the earliest effect's `previous_value` (step 3) | A calculation input. Filter to effects attributed to the route campaign (ADR §3.3 visibility table, `effective_events()` row). Transitional: C17 replaces this resolver |
| `queries/session_travel` | `current_location_id` effects | Narrative; filter through the registry like every reader |
| `commands/integration` (~L863) | the `current_hit_points` effect of the event the same call just wrote | The caller's own event, same transaction, attributed to the route campaign by construction. Unchanged |
| `commands/knowledge_definitions`, `commands/quest_definitions` | existence of effects targeting a knowledge item or objective (delete guards) | Integrity guards over shared codes; return a boolean refusal, no effect content. Unchanged |
| `commands/timelines`, `queries/timelines` | `campaign.effective_events()` world times | World-level; see §3.4 |
| `queries/campaign_clock` | clock events by type | Narrative-only by type; unchanged except the cause picker (§2.2) |
| `commands/entity_lifecycle` | reference classification | Gains the new table's references (§2.6) |
| Event ids returned as references: `last_event_id` / `resulting_event_id` / `discovered_via_event_id` / `joined_event_id` in `queries/inventory`, `item_authoring`, `encounter`, `knowledge_browse`, `dungeon_authoring`, `api/characters` | an event id, no effect content | G1–G3 state tokens stay legacy until C17–C19 (IF-C16-5). Following such an id to a withheld event returns the existing 404 |

### 2.4 Corrections, replay, audit

- **Corrections** (`commands/event_corrections`): lock order is operation scope (world, membership rows, account, campaign `FOR SHARE`) → event row `FOR UPDATE` → state rows the reversals touch. `_locked_event` returns status, type and name; `_apply` raises `EventAlreadyCorrectedError` (409) and `EventNotCorrectableError` (409) before `CorrectionNotReversibleError`. The correcting event and the replacement are stamped with the route campaign. Compensating effects copy the corrected code.
- **Replay:** idempotent writes return the stored receipt from `security.idempotent_requests` / `actor_idempotent_requests` without re-running the command, so a replay writes no effect and no attribution.
- **Audit:** corrections write the existing correction audit rows with the reason redacted. Attribution rows are not audit rows and add no audit.

### 2.5 Clients

- **Portal:** no request or response shape changes. Event pages already render omitted fields and handle the 404s. No portal code change is planned; existing component tests are the compatibility check.
- **Foundry:** no event reads. `combat-sync` writes encounter damage through `_resolve_combat_turn_impl` and is covered by the writer switch.

### 2.6 Shared inventories every task checks

- `tests/database/test_role_grants.py` (`MANAGED_TABLES`);
- `tests/database/test_schema_documentation.py` (comments; indexed foreign keys);
- `tests/database/test_data_classification_schema.py` and `domain/data_classification.COLUMN_CLASSES`;
- `tests/database/test_entity_reference_classification.py` and `commands/entity_lifecycle.py`;
- `tests/unit/test_persistence_tables_package.py`;
- `docs/reference/tables.md`, [DATABASE_MODEL](../architecture/DATABASE_MODEL.md);
- `alembic check`.

**Unchanged by C16 (a change is a stop condition):** routes, request and response models, status codes and error codes; the R01 route manifests and count pins; `test_world_gate_registry.py`; the scenario route manifest; the generated API references; C15's staging guard `tests/unit/test_campaign_state_staged_only.py`.

### 2.7 Findings

- **IF-C16-1. World Explorer exposes every campaign's events across a shared timeline.** Search, counts, detail and discoverability admit any event on the timeline, so B's members see A's mechanical-only events (title, summary, participants). This is the main cross-campaign leak C16 closes.
- **IF-C16-2. Corrections disclose before they authorize.** Preview returns status, type and per-effect reversibility, and void/correct answer 409 `event_already_corrected` / `event_not_correctable`, for any event on the timeline, before any campaign check (ADR §3.3 corrections item 1).
- **IF-C16-3. The GM event view returns raw effect rows of every event on the timeline**, including other campaigns' mechanical values.
- **IF-C16-4. Grant targets confirm a withheld event's existence.** A campaign-less event is accepted as a resource-grant target where a missing one is refused.
- **IF-C16-5. Legacy state tokens.** G1–G3 legacy rows carry `last_event_id` (and item reads `expected_last_event_id`) shared across campaigns on a timeline. That is an event id with no effect content; C17–C19 make the tokens campaign-local. Not changed in C16.
- **IF-C16-6. Raw-insert tests use the placeholder code `'x'`** to exercise other constraints; the registry foreign key refuses it first. Permitted adaptation (§6.1).
- **IF-C16-8. Belief tokens (Amendment K; accepted within bounds as OD-C16-3, [§4.5](#45-owner-decisions-od-c16-2-and-od-c16-3-bounded-disclosure-exceptions-2026-12-04)).** `queries/knowledge_audience` returns a belief's `last_event_id`, the concurrency token for the next belief change on shared knowledge state. After Amendment K that id can name another campaign's knowledge event. It is an id with no effect content, and that event is the 404 for other campaigns. It stays as is: knowledge content is shared, so every campaign needs the token, and an opaque token is out of C16's scope.
- **IF-C16-9. Revision 159 accepts mechanical attributions only** (§10.1 D-4). Amendment K needs knowledge attributions too; S01-T01-K corrects unmerged revision 159 in place before S01-T02 ([§6.1a](#61a-s01-t01-k-reconcile-revision-159-with-od-c16-1)).
- **IF-C16-7. Stale `migration_reviewed` wording** in rules foundations T48, T71, T74, T77, ED-16 and the attribution policy rows. Reconciled in this planning commit (§8.1), originals kept visible.

## 3. Contracts

### 3.1 Schema

**Revision 159 `159_effect_classification`** (S01-T01). All tables are in schema `campaign`.

| Table | Columns and keys | Seed |
|---|---|---|
| `effect_classes` (lookup) | `effect_class_id` UUID PK, `code` TEXT UNIQUE, `name`, `description` (the project's lookup shape) | `campaign_mechanical`, `shared_narrative`, `shared_knowledge` |
| `effect_component_classes` (registry) | `effect_component_class_id` UUID PK; `target_component` TEXT NOT NULL UNIQUE; `effect_class_id` → `effect_classes` RESTRICT | the 35 codes of §2.1 |
| `effect_attribution_bases` (lookup) | lookup shape | `authorized_at_write` only (A-1) |
| `event_effect_attributions` | `event_effect_attribution_id` UUID PK; `event_effect_id` UNIQUE; `event_id`; (`event_effect_id`, `event_id`) → `narrative.event_effects` (`event_effect_id`, `event_id`) RESTRICT; `campaign_id` → `campaigns` RESTRICT; `effect_attribution_basis_id` → lookup RESTRICT; `authorized_by_user_id` → `security.users` SET NULL; `recorded_at` TIMESTAMPTZ NOT NULL default `now()` | none |

- **Registry foreign key:** `narrative.event_effects.target_component` → `effect_component_classes.target_component`, **`NOT VALID`** (new rows only, ADR §3.3), RESTRICT on update and delete. Pre-existing rows are not validated, so a retained unregistered code survives the upgrade and is withheld.
- **The composite key** needs `UNIQUE (event_effect_id, event_id)` on `narrative.event_effects`; add it in 159.
- **`unclassified` is not a row.** A code absent from the registry is unclassified by definition; the foreign key refuses writing one, and readers treat its absence as withheld (RC2).

**Revision 160 `160_mechanical_effect_attribution`** (S02-T01): the deferred authoring trigger (§3.2 A5). It lands with the writers so that no commit between the two can refuse a correct command.

### 3.2 Integrity

| Rule | Mechanism |
|---|---|
| **A1** Closed registry | Registry rows change only by migration: the application role has `SELECT` only; a `BEFORE UPDATE OR DELETE` trigger refuses changes to a seeded code's class (adding a code is an `INSERT` in a migration). |
| **A2** Attribution consistency | `BEFORE INSERT` trigger on `event_effect_attributions`: the effect's class is one that needs an attribution: ~~(`campaign_mechanical`; knowledge only under OD-C16-1 option (a))~~ an **attributed class**, `campaign_mechanical` or `shared_knowledge` (Amendment K; implemented by S01-T01-K); the attribution's `campaign_id` equals the event's `campaign_id`, which is not NULL; the basis is `authorized_at_write`. |
| **A3** Written in the same transaction | The same trigger requires the effect row to be created in the current transaction (`event_effects.created_at = now()`; both default to the transaction timestamp). No application path can attribute a historical effect, which enforces A-1 in the database. The implementer confirms no writer sets `created_at` explicitly (stop condition otherwise). *(Superseded by the C16-T01-F1 correction, §10.3–§10.4: A3 now compares the effect's database-stamped `created_transaction_id` (`xid8`) and `created_system_identifier` with the current transaction's; `recorded_at = now()` stays as a separate timestamp rule.)* |
| **A4** Immutable | No `UPDATE` or `DELETE` grant; a `BEFORE UPDATE OR DELETE` trigger refuses both for every role. Corrections, voids, edits and replays never touch an attribution (ADR §3.3 item 7). |
| **A5** Authoring rule (revision 160) | `AFTER INSERT` **deferred constraint trigger** on `narrative.event_effects`: a new effect of an attributed class (`campaign_mechanical` or `shared_knowledge`, Amendment K) commits only with an event `campaign_id` and exactly one attribution for that effect with the same campaign. Unregistered codes never get here (A1's foreign key refuses them at once). |
| **A6** History kept | `event_effect_attributions` → `event_effects` is RESTRICT, so an attributed effect, and its event, cannot be physically deleted. Events are archived history; `entity_lifecycle` classifies the references as `BLOCKING`. |
| **A7** Downgrade | 159's downgrade refuses while `event_effect_attributions` has rows (RC5) and drops the foreign key, the unique key, the tables and the functions it added. 160's downgrade drops its trigger only. |

### 3.3 The disclosure predicate (S01-T02)

One module, `src/dnd_ai/queries/effect_disclosure.py`, owns the rule as SQL fragments embedded in each reader's own statement (filtering happens in SQL, before `LIMIT`, keyset paging and counts; no withheld row is loaded into the process). For a **route campaign C**:

- **Effect visible to C:** its code is in the registry and either
  - its class is `shared_narrative`; or
  - ~~its class is `shared_knowledge` (released on classification under the recommended OD-C16-1 default; see §4.2); or~~
  - ~~its class is `campaign_mechanical` and it has an attribution whose `campaign_id` is C.~~
  - its class is an **attributed class** (`campaign_mechanical` or `shared_knowledge`, Amendment K) and it has an attribution whose `campaign_id` is C.
- **Withheld** means visible to nobody: unregistered, or an attributed class without attribution (every mechanical or knowledge effect written before S02-T01).
- **Event visible to C:** it has no effects (a narrative event, RC6), or at least one effect visible to C.
- **Event fully visible to C:** every effect is visible to C. This is the correction gate.
- **World-level visibility** (no campaign, used only for branch points): the event has no effects or at least one `shared_narrative` ~~/ `shared_knowledge`~~ effect (Amendment K).
- **Campaign-scoped-only event** (Amendment K): every effect is of an attributed class. It is visible only to its origin campaign.
- **Shape** (computed over visible effects only): ~~mechanical, narrative/knowledge, mixed~~ campaign-scoped (mechanical and/or knowledge), narrative, mixed.

These fragments compose with the existing rules; they never widen them. Every reader keeps its own timeline, world, draft/voided, deny, player-character gate, tier and `may_read_build` checks, and adds the event and effect predicates.

### 3.4 Surface rules (S02-T02 and S02-T03)

| Surface | After C16 |
|---|---|
| Lists and counts (summary recent events, session activity, World Explorer search and counts, relationship participants) | An event not visible to C is excluded inside the SQL statement, before `LIMIT`/paging/counting. Counts equal the visible rows. |
| Direct reads (World Explorer event detail, GM event view) | An event not visible to C is the existing single 404, the same as a missing one. |
| Effect rows (GM event view) | Only effects visible to C. A mixed event shows other campaigns its narrative/knowledge effects only. |
| Explanations | Family, subject, party, build labels, clock times and travel are computed over visible effects only. Relations: a cause, clock-chain or correction link to an event not visible to C is **omitted** (not `unavailable`, RC9); existing `unavailable` handling for other reasons is unchanged. `advance_origin` follows RC8. |
| Event-level fields of a visible mixed event (name, type, summary, details, participants, locations, time, session) | Unchanged audience rules: they are the narrative part (RC7). |
| Calculation inputs | Build resolution's step 2 and step 3 read only `character_build_id` effects attributed to C (RC10). |
| Branch points and branch validation (world level) | Only world-visible events contribute a world time; listing and validation use the same predicate, so validation is not an oracle (RC11). **Exception OD-C16-2 (owner, 2026-12-04, [§4.5](#45-owner-decisions-od-c16-2-and-od-c16-3-bounded-disclosure-exceptions-2026-12-04)):** a `latest` branch point's `sort_key` follows the whole effective history, hidden events included, and may expose that chronology bound; never a hidden event's id, name, time id, effects or content. |
| Resource-grant event targets | An event not visible to the route campaign is refused with the existing `TargetNotInCampaignWorldError`, like a missing one (RC14). |
| Clock causes | The picker lists, and eligibility accepts, only events visible to C that are not ~~mechanical-only~~ campaign-scoped-only (RC8, Amendment K). |
| Knowledge readers (`queries/knowledge*`, knowledge API) | Unchanged: knowledge content stays shared timeline state under the knowledge-domain rules. A list's `source_event_id` is redacted to `null` when that event is not visible to C, through `discoverable_entity_ids` (Amendment K). Belief tokens stay (IF-C16-8), approved within bounds as OD-C16-3 ([§4.5](#45-owner-decisions-od-c16-2-and-od-c16-3-bounded-disclosure-exceptions-2026-12-04)). |

### 3.5 Writes, transactions and lock order (S02-T01)

- A new helper, `commands/_effect_attribution.record_effect_attributions(connection, *, event_id, campaign_id, actor_user_id)`, inserts one `authorized_at_write` attribution for each effect of `event_id` of an attributed class (mechanical or knowledge, Amendment K) that has none yet, in one `INSERT … SELECT`. Every effect-writing command calls it once per event it creates, after its effects and before returning, with the **route campaign whose authorization it has just checked** (never the event's `campaign_id` read back).
- **Lock order unchanged.** The helper takes no locks: it inserts after the effect rows in the same transaction. The deferred trigger (A5) and the attribution trigger (A2/A3) read only rows the same transaction wrote. No new lock is added before or between existing ones.
- **Atomic.** A command whose effect lacks an attribution fails at commit and rolls back its event, effects and state writes together. A concurrent reader never sees a mechanical effect without its attribution.
- **Campaign-less mechanical writes** fail at commit through A5; only the unscoped encounter mode can reach that, and the explicit refusal of campaign-less encounter damage stays C17's (C15 §8.3).

### 3.6 Corrections (S02-T03)

1. **Authorization before diagnostics.** In `assess_event`, `void_event` and `correct_event`: after locating (and, for writes, locking) the event row on the route timeline, and **before** reading status, type, name or effects, require the event to be fully visible to C. Otherwise raise `EventNotFoundError` (the existing single 404), which carries no status, type, count or component. This precedes the 409s.
2. **Diagnostics** read only C's event and its own state tokens (unchanged logic, now behind the gate).
3. **Atomic.** Nothing is reversed unless every effect is reversible (unchanged). The correcting event's compensating mechanical effects get `authorized_at_write` attributions to C in the same transaction through the helper; correction never moves an effect to another campaign.
4. **Lock order:** operation scope → event row `FOR UPDATE` → visibility check (no locks; attributions are immutable and the registry changes only by migration) → existing state-row locks.

### 3.7 Privileges, classification and documentation

- **Grants:** the application role gets `SELECT` on the three lookups and the registry, and `SELECT, INSERT` on `event_effect_attributions`. The reporting role follows the project's reporting rules for the `campaign` schema (the implementer applies the existing pattern). No `UPDATE`/`DELETE` anywhere.
- **Classification:** register every TEXT column and the new audit-free table in `COLUMN_CLASSES` as structural; the entity-reference map gains the `event_id` reference (`BLOCKING`).
- **Documentation:** S01-T01 updates `docs/reference/tables.md` and DATABASE_MODEL (events section). S02-T02/T03 update [ACCESS_CONTROL](../api/ACCESS_CONTROL.md), [play and integrations](../api/play-and-integrations.md), [ENTITY_LIFECYCLE](../ENTITY_LIFECYCLE.md) (corrections), [CHARACTER_SHEET](../api/CHARACTER_SHEET.md) (branch build resolution) and [portal behavior](../reference/portal-behavior.md) (omitted events), describing the rule without changing any contract.

### 3.8 Staging guard for S01

`tests/unit/test_effect_disclosure_staged_only.py` (S01-T01, extended in S01-T02): no runtime file names `event_effect_attributions` or imports `effect_disclosure` except the metadata package, the classification files, `queries/effect_disclosure.py` and (from S02-T01) `commands/_effect_attribution.py`. S02-T01 removes the write half and S02-T02 the read half, in the same commits that switch them; the guard is deleted when empty.

## 4. Decisions

### 4.1 Already decided (reused, not reopened)

- OD-1 and the universal disclosure rule and attribution policy (owner-approved 2026-11-03), as amended by A-1 (2026-12-03): `authorized_at_write` only; pre-existing effects stay withheld; no readiness report.
- The ADR §3.3 seed classes and the §3.1 split (knowledge, location, ownership and party membership are shared timeline narrative).
- The ordering G4 before or with the first G1–G3 switch.

### 4.2 Genuine owner decisions

**OD-C16-1. How `shared_knowledge` effects are released** (needed before S01-T02; S01-T01 does not depend on it).

ADR §3.3 says a knowledge effect is disclosed "under the knowledge-domain audience rules, once the knower or audience … is recorded", but not what record that is. Knowledge state is shared timeline narrative (§3.1). Every knowledge command already writes its knower (`entity_knowledge`, `party_knowledge`, `party_discoveries`, `public_knowledge`, `item_identification`) in the same transaction as the effect. Effect *values* are shown today only on `canon.edit` surfaces: the GM event view, the preview and correction.

| Option | Effect | Trade-off |
|---|---|---|
| **(b) Recommended: release on classification** | The knowledge domain's own knower row is the recorded knower; no attribution row. Knowledge effects behave like narrative ones on every C16 surface; their values stay on the `canon.edit` surfaces as today. Pre-existing knowledge effects stay visible. | Keeps today's cross-campaign visibility of party-belief effect values to another campaign's GM on a shared timeline (consistent with §3.1, where knowledge is shared narrative). |
| (a) Campaign attribution, like mechanical | Knowledge effects get `authorized_at_write` attributions to the route campaign and follow the origin campaign. Pre-existing knowledge effects become withheld (A-1). | Hides knowledge events from other campaigns on a shared timeline, against §3.1, and widens S02 to knowledge provenance references. |
| (c) Per-knower filtering | Each knowledge effect is disclosed only where the knowledge readers would show that knower's row. | Most precise; largest scope (a per-code audience model across every surface). |

Without a recorded decision, S01-T02 does not start. If the owner accepts (b), A2 and A5 apply to `campaign_mechanical` only.

**Decided 2026-12-04: option (a)** (owner). The recommendation (b) was not taken. Consequences: [§4.4](#44-amendment-k-od-c16-1-decided-option-a-owner-2026-12-04).

### 4.3 Routine choices (made here; the owner may override)

- **RC1. Per-effect attribution**, keyed by `event_effect_id`, not per event: effects are mutable rows (revision 065 deliberately leaves them out of recorded-event immutability), so per effect keeps a later insert from inheriting a release.
- **RC2. `unclassified` is absence from the registry**, not a row; the class lookup has three codes.
- **RC3. Only `authorized_at_write` is seeded** (A-1).
- **RC4. Same-transaction attribution** via the transaction timestamp (A3).
- **RC5. 159's downgrade refuses** while attributions exist, as C15's revisions do.
- **RC6. An event with no effects is narrative**, never withheld (the vacuous "every effect withheld" does not apply). This keeps the generic events, sessions and encounter completions.
- **RC7. Event-level fields of a visible mixed event are its narrative part.** Item event names are fixed generic strings (`domain/item_runtime.OPERATION_EVENTS`); `details` is the GM's note under existing rules.
- **RC8. Clock causes.** A ~~mechanical-only~~ campaign-scoped-only event (Amendment K) cannot be a clock cause; the picker and eligibility use "visible to C and not ~~mechanical-only~~ campaign-scoped-only". `advance_origin` is computed only from causes that every campaign on the timeline could see; when a legacy advance's only causes are withheld, it is `null` (the existing "no marker" value), never `manual` or `event_cause`.
- **RC9. Effect-invisible link targets are omitted**, not shown as `unavailable`, because `unavailable` would disclose existence.
- **RC10. Build resolution filters to the route campaign** now (ADR §3.3 visibility table), transitionally until C17 replaces the resolver. On branch timelines, retained build effects no longer count (acceptable under A-1).
- **RC11. World-level readers** see only events with a ~~shared~~ `shared_narrative` effect or none (§3.3, Amendment K).
- **RC12. The Foundry integration HP read-back** of its own just-written effect is unchanged.
- **RC13. Legacy state tokens** stay until C17–C19 (IF-C16-5).
- **RC14. Grant targets:** an event not visible to the route campaign is a missing one.

### 4.4 Amendment K: OD-C16-1 decided, option (a) (owner, 2026-12-04)

> Approve OD-C16-1(a): knowledge effects require origin-campaign attribution and are visible only within that campaign, subject to existing audience, knower and entity restrictions. This does not make underlying shared knowledge content campaign-owned.

**Codes that need attribution.** All 10 `shared_knowledge` codes, in addition to the 8 `campaign_mechanical` codes, so **18 attributed codes**. The 17 `shared_narrative` codes are unchanged.

| Knowledge code | Writer (route campaign stamped on the event) |
|---|---|
| `party_discovered`, `awareness_level` | `commands/knowledge.reveal_knowledge_to_party` |
| `knowledge_learned` | `commands/knowledge_runtime.reveal_knowledge_to_party`, `record_character_knowledge`, `record_knowledge_transfer` |
| `belief_awareness_level`, `belief_confidence`, `belief_interpretation`, `belief_willing_to_share` | `commands/knowledge_runtime.change_belief` |
| `knowledge_public` | `commands/knowledge_runtime.make_knowledge_public` |
| `discovered` | `commands/interactions` check resolution (`_maybe_discover_target`), in events that can also carry narrative status effects |
| `identification_level` | `commands/items.identify_item` |

Every one of these events is stamped with the route campaign (`campaign_id=campaign_id` or the interaction context's campaign, which equals the route campaign on every route; a campaign-less interaction is the same 404). Only unscoped administrative or test calls can produce a campaign-less knowledge event, and A5 refuses it at commit.

**Rules, extended consistently.**
- **Schema (A2, revision 159).** The attribution trigger accepts an attributed class: `campaign_mechanical` or `shared_knowledge`. `shared_narrative` and unregistered codes are still refused. Campaign equality, the `authorized_at_write` basis, the A3 transaction identity and append-only rules are unchanged. Revision 159 is not merged, so S01-T01-K corrects it in place ([§6.1a](#61a-s01-t01-k-reconcile-revision-159-with-od-c16-1)). Deviation D-4 (mechanical only) is thereby superseded, not rewritten.
- **Authoring (A5, revision 160).** A new effect of an attributed class commits only with an event `campaign_id` and one attribution to that campaign.
- **Writers (S02-T01).** The helper attributes both classes. Every knowledge command in the table calls it, as the mechanical commands do. Corrections attribute their compensating knowledge effects to the same campaign.
- **Visibility (§3.3).** A knowledge effect is visible to C only when it is attributed to C. That gate is **in addition to** every existing restriction (audience, knower, entity deny, player-character gate, tier, draft/voided, discoverability) and never widens them. Knowledge *values* stay on the `canon.edit` surfaces (GM event view, preview, correction); member surfaces gain none (explanations have no knowledge adapter).
- **Content stays shared.** Knowledge state (`knowledge.*`, `campaign.party_knowledge`) and its readers are unchanged; every campaign on the timeline still reads shared knowledge through the knowledge-domain rules. Only event-effect rows, event existence, counts and links are origin-gated. A knowledge list's `source_event_id` becomes `null` where the event is invisible (through discoverability); belief tokens stay (IF-C16-8).
- **Events.** A knowledge-only event of A is visible to A only. A narrative-plus-knowledge event (an interaction discovering a target while changing a status) shows B its narrative part only. World-level readers and clock causes treat knowledge like mechanical effects (§3.3, RC8, RC11).
- **Corrections.** A knowledge or mixed event is correctable only by its origin campaign; for B it is the single 404. A's correction reverses the shared knowledge rows as today, under A's authority, and attributes its compensating knowledge effects to A.
- **History (A-1).** Every knowledge effect written before S02-T01 has no attribution and no transaction stamp, so it can never be attributed and stays withheld from every audience, including its own campaign. Knowledge-only historical events disappear from every surface; mixed historical events keep their narrative part. No backfill, review or inference.
- **Narrative unchanged.** Narrative effects are released by classification, as before.

**Tests added by this amendment:** S01-T01-K (KA1–KA7), P4/P8/P9 in S01-T02, W1/W2/W3 knowledge cases in S02-T01, V11–V15 in S02-T02, X7 in S02-T03.

### 4.5 Owner decisions OD-C16-2 and OD-C16-3: bounded disclosure exceptions (2026-12-04)

Luna's S02-T02 review (§10.14) found two exposures and returned **CHANGES REQUIRED** because neither had an explicit owner disposition. The owner approved both as bounded exceptions:

> 1. Latest branching uses the entire shared timeline, including hidden history. Its synthetic sort key may expose a chronology bound derived from that history. This does not authorize hidden event identifiers, names, time IDs, effects or content.
>
> 2. The GM-authorized knowledge-audience endpoint may return the raw cross-campaign event UUID solely as knowers[].last_event_id for belief concurrency. This grants no event access and authorizes no additional metadata. Record an opaque-token replacement as a separate follow-up, not a Phase 15 prerequisite.

**OD-C16-2. `latest` branching may expose a chronology bound.**
- **What is exposed.** `commands/timelines._effective_history_bounds` takes the maximum `sort_key` over the parent's whole effective history, including events no campaign of the caller can see, and the new `latest` world time gets the next key. The returned branch point's `sort_key` can therefore show that hidden history reaches at least that far (§10.14: a visible event at 100, a hidden one at 900, a `latest` point at 901).
- **What stays forbidden.** The hidden event's id, name, world-time id, effects and content; any listing of the hidden world time as a branch point (listing and existing-point validation stay world-visible only, RC11).
- **No other surface is covered.** Every other reader keeps the full disclosure rule.

**OD-C16-3. The knowledge audience may return one raw cross-campaign event id.**
- **What is exposed.** `GET /campaigns/{campaign_id}/knowledge/{knowledge_item_id}/audience` (GM/`canon.edit` authority, unchanged) returns each knower's belief token `knowers[].last_event_id`, which can be another campaign's knowledge event id (IF-C16-8). It is the concurrency value the next belief change must name.
- **What stays forbidden.** The id grants no event access: every event reader still answers that campaign with the 404. The endpoint returns no other field or metadata of that event, and the id appears in no other field or endpoint. Endpoint authority is not broadened.
- **Follow-up, not a prerequisite.** Replacing the raw id with an opaque concurrency token is recorded as [belief-token](work-register.md#belief-token), open and nonblocking. It is not a Phase 15 exit requirement.

**History kept.** §10.14's findings and its CHANGES REQUIRED verdict stand as written: both exposures were observed and are real. These decisions accept them within the stated bounds; they do not say nothing was disclosed. The decision record is §10.15.

## 5. Revisions

### 5.1 `159_effect_classification` (S01-T01)

Creates the three lookups, the registry (35 rows), the attribution table, the composite unique key on `narrative.event_effects`, the `NOT VALID` registry foreign key, the A1, A2/A3 and A4 trigger functions, comments, grants and indexes. Downgrade per A7. No runtime path uses any of it until S02 (guard §3.8).

### 5.2 `160_mechanical_effect_attribution` (S02-T01)

Creates the A5 deferred constraint trigger function and trigger. Downgrade drops both.

## 6. Tasks

Order: **S01-T01 → S01-T01-K (Amendment K) → S01-T02 → (S01 review) → S02-T01 → S02-T02 → S02-T03 → checkpoint PR.** Each task is one implementation commit and one records commit, then Luna's review. The S01 slice review is Luna's combined review at S01-T02, as in C15.

### 6.1 S01-T01: registry, attribution table and coverage checks

- **Baseline:** this planning commit.
- **Files:** `database/migrations/versions/159_effect_classification.py`; `persistence/tables/campaign.py` (metadata) and the `narrative.event_effects` metadata (foreign key, unique key); `domain/effect_classes.py` (`EFFECT_COMPONENT_CLASSES`, the 35-code mirror); the §2.6 inventories; `tests/unit/test_effect_registry_coverage.py`; `tests/database/test_effect_classification_schema.py`, `test_effect_classification_migration.py`; `tests/unit/test_effect_disclosure_staged_only.py`; `docs/reference/tables.md`, DATABASE_MODEL.
- **Acceptance:**
  - **E1** Fresh install to head, downgrade to 158 and reinstall on a throwaway database; `alembic check` clean.
  - **E2** The registry holds exactly the 35 codes, 8/17/10 by class, equal to `EFFECT_COMPONENT_CLASSES`.
  - **E3** Source coverage (T64 unit part): a scan of `src/dnd_ai/commands` for every emitted code (SQL literals in effect inserts, the named constants, `component=` literals, the dungeon field specs, the knowledge constants) equals `EFFECT_COMPONENT_CLASSES` in both directions.
  - **E4** The foreign key refuses an unregistered code on insert (T64 database part); a row with an unregistered code inserted at 158 survives the upgrade to 159 unchanged (`NOT VALID`).
  - **E5** A2: an attribution for a narrative effect, or with a campaign other than the event's, or on a campaign-less event, is refused.
  - **E6** A3: an attribution in a later transaction than its effect is refused.
  - **E7** A1 and A4: updating or deleting an attribution or a seeded class is refused for the application and migration roles; grants match §3.7.
  - **E8** A7: downgrade refuses with an attribution present and succeeds when empty.
  - **E9** The staging guard passes, and no command, query, route, portal, Foundry or script behavior changes (existing event, correction and effect tests named in §7 pass).
- **Permitted adaptations:** additions to §2.6 inventories; in `test_narrative_events.py`, replace the placeholder `'x'` with a registered narrative code where the test exercises another constraint, keeping its assertion. List each.
- **Probes:** (1) drop one code from the seed → E2 fails; (2) change one emitted literal in a command → E3 fails; (3) make the foreign key validated → E4's upgrade fails; (4) remove the A3 check → E6 fails; (5) grant `UPDATE` on attributions → E7 fails. Restore each byte-identically and record its SHA-256.

### 6.1a S01-T01-K: reconcile revision 159 with OD-C16-1

- **Baseline:** the Amendment K planning commit.
- **Scope:** revision 159's A2 only, corrected in place (revision 159 is on `phase15/completion`, not on `main`; the F1 correction set the precedent). No new revision, no runtime path, no writer or reader, no T02 work.
- **Files:** `database/migrations/versions/159_effect_classification.py` (the A2 function `campaign.enforce_event_effect_attribution()`, its error text and comment, and the docstring's step 4); `src/dnd_ai/domain/effect_classes.py` (`ATTRIBUTED_CLASSES = (CAMPAIGN_MECHANICAL, SHARED_KNOWLEDGE)`); `tests/database/test_effect_classification_schema.py` (E5); a new `tests/database/test_effect_knowledge_attribution.py`; DATABASE_MODEL's attribution paragraph.
- **Acceptance:**
  - **KA1** For each of the 10 `shared_knowledge` codes (read from the registry, not a literal list), an effect on an event of A, attributed to A in the same transaction, is accepted.
  - **KA2** A knowledge attribution to B for A's event, on a campaign-less event, in a later transaction, or under a stamped-elsewhere effect is refused, with the same errors as for a mechanical effect.
  - **KA3** A `shared_narrative` effect's attribution is still refused ("takes no origin attribution"); an unregistered code still cannot be written.
  - **KA4** Mechanical attribution is unchanged (E5's remaining cases and the transaction-identity tests pass).
  - **KA5** A pre-159-shaped knowledge effect (NULL transaction stamp) cannot be attributed.
  - **KA6** The trigger's accepted classes equal `ATTRIBUTED_CLASSES`: one attempt per class proves exactly those two are accepted.
  - **KA7** E1 round trip (fresh install, downgrade to 158, reinstall, `alembic check`), the registry coverage test and the staging guard pass unchanged.
- **Permitted adaptations:** E5's knowledge case changes from refused to accepted (forced by the decision; record it). Nothing else.
- **Probes:** (1) restore the mechanical-only class test → KA1 fails; (2) accept every class → KA3 fails; (3) skip the campaign comparison for knowledge only → KA2 fails. Restore byte-identically and record SHA-256.
- **Checks:** the task's files and `test_effect_classification_migration.py`, `test_effect_attribution_transaction_identity.py`, `test_effect_registry_coverage.py`, `test_effect_disclosure_staged_only.py`; ruff, mypy, `uv lock --check`, `alembic check` on a throwaway database, `git diff --check`, documentation checker.
- **Stop** if the change needs a new revision, touches another contract, or revision 159 has reached `main`.

### 6.2 S01-T02: the disclosure predicate

- **Baseline:** ~~the commit recording Luna's S01-T01 review, with OD-C16-1 recorded~~ the commit recording Luna's S01-T01-K review (Amendment K).
- **Files:** `src/dnd_ai/queries/effect_disclosure.py`; `tests/database/test_effect_disclosure.py`; the staging guard.
- **Scope:** §3.3 only, as SQL fragments and their parameter builder; no surface imports it yet.
- **Acceptance** on synthetic rows (direct inserts plus attributions in the same transaction), campaigns A and B on one timeline, a third campaign on a branch:
  - **P1** Effect visibility for every class × attribution (none, A, B) × caller (A, B); narrative needs no attribution, mechanical and knowledge need A's to be visible to A.
  - **P2** An unregistered retained code is withheld from A and B (T70 at predicate level).
  - **P3** A mechanical effect without attribution, on an event with A's `campaign_id` and on a campaign-less event, is withheld from both (T71, T75).
  - **P4** Event visibility: no effects (visible to all), mechanical-only of A (A only), knowledge-only of A (A only), narrative-plus-knowledge of A (both; B through the narrative part), mixed (both), all withheld (none).
  - **P5** Full visibility: true only for A on A's mixed event; false for B; false for everyone when any effect is withheld (T72).
  - **P6** World-level visibility (§3.3).
  - **P7** The fragments embed in a statement with `LIMIT` and `count(*)` and filter before both.
  - **P8** ~~Knowledge effects follow the recorded OD-C16-1 option.~~ Knowledge effects follow option (a): an unattributed knowledge effect is withheld from A and B; one attributed to A is visible to A only; world-level visibility ignores knowledge effects.
  - **P9** The predicate only narrows: embedded in a statement that already excludes a row (deny, draft), it never brings that row back.
- **Probes:** (1) drop the attribution campaign comparison → P1 fails; (2) treat unregistered as narrative → P2 fails; (3) make "no effects" withheld → P4 fails; (4) compute full visibility with "any" → P5 fails.

### 6.3 S02-T01: writers and the authoring rule

- **Baseline:** the commit recording Luna's combined S01 review.
- **Files:** `160_mechanical_effect_attribution.py`; `commands/_effect_attribution.py`; the 17 command modules of §2.1 (one helper call per created event); `event_corrections` for compensating effects; `tests/factories.make_event_effect` (optional `attribute_to_campaign_id`); new `tests/database/test_effect_attribution_writers.py`; the staging guard (write half removed).
- **Acceptance:**
  - **W1** Each mechanical command path writes exactly one `authorized_at_write` attribution per mechanical effect, to the route campaign, with the acting user: HP adjust, condition apply and remove, resource adjust, build activation, encounter damage through the route and through Foundry `combat-sync`, item award (mixed), transfer, equip, unequip, consume, damage, repair, destroy, attune and end attunement.
  - ~~**W2** Narrative and knowledge commands write none (under OD-C16-1 (b)).~~
  - **W1a** (Amendment K) Each knowledge command path writes one attribution per knowledge effect to the route campaign: party reveal (both `knowledge` and `knowledge_runtime`), character knowledge, knowledge transfer, belief change, make public, item identification, and interaction discovery (whose narrative status effects in the same event get none).
  - **W2** Narrative commands write none.
  - **W3** Corrections of an HP, build, item and knowledge event write attributions to the same campaign for the compensating mechanical effects (T77 write half).
  - **W4** A5: a mechanical effect without attribution, or on a campaign-less event (unscoped encounter mode), fails at commit and nothing from the transaction remains.
  - **W5** Idempotent replay of a mechanical command returns the stored receipt and writes no attribution (T77).
  - **W6** Existing command, concurrency and atomicity tests of these modules pass unchanged apart from listed adaptations.
- **Permitted adaptations:** tests that seed mechanical effects with `make_event_effect` and then read them pass `attribute_to_campaign_id`; nothing else.
- **Probes:** (1) skip the helper in one command → W4's commit refusal reproduces in that command's test; (2) attribute to the event's `campaign_id` read back instead of the route campaign in a test-only double → the mismatch case is caught by A2; (3) remove A5 → W4 fails.

### 6.4 S02-T02: readers

- **Baseline:** the commit recording Luna's S02-T01 review.
- **Files:** `queries/summary.py`, `session.py`, `session_travel.py`, `world_explorer.py` (both event predicates, `get_event_view`, discoverability), `event_explanations.py`, `event_authoring.py`, `campaign_clock.py` and `commands/campaign_clock.py` (causes), `queries/timelines.py` and `commands/timelines.py` (branch points), `commands/access_grants.py` and `access_grant_plans.py` (event targets), `queries/character_build_resolution.py` and its two callers (pass the route campaign); `api/*` only to pass the route campaign through; the staging guard (removed); new `tests/database/test_event_origin_visibility.py`; the docs of §3.7.
- **Acceptance** (campaigns A and B on one timeline unless stated; each case checks lists, counts, detail, links, explanations and the GM view as applicable):
  - **V1** A mechanical-only event of A is absent from B's summary, session, World Explorer search and counts, relationship participants and links; B's detail and GM view are 404; A sees it (T46).
  - **V2** A mixed award in A: B sees the narrative part only, its GM view lists only `item_ownership`, and its explanation family and counts exclude the mechanical effects (T47 read half).
  - **V3** Retained-shape rows (direct inserts without attribution): a seeded mechanical code on an event with and without A's `campaign_id`, and an unregistered code, alone and in mixed events: no audience, including A's GM, world roles, the recorder and a controller, receives any part (T48 after-switch half, T70–T75).
  - **V4** Filtering before limits: with more withheld events than the summary limit, newer than the visible ones, the summary still returns the visible events up to the limit; World Explorer counts equal visible rows; keyset paging skips nothing visible.
  - **V5** Relations to effect-invisible events are omitted; `advance_origin` follows RC8.
  - **V6** Clock causes: B's picker never lists A's events (unchanged), A's picker omits A's mechanical-only and withheld events; eligibility refuses them with the existing error.
  - **V7** Branch points and branch validation exclude world times contributed only by mechanical or withheld events; validation accepts exactly the listed times.
  - **V8** Grant targets: a withheld event and B's mechanical-only event are refused like a missing id.
  - **V9** Build resolution on a branch: a build effect attributed to A counts for A and not for B; a retained unattributed one counts for neither.
  - **V11** (Amendment K) A's knowledge-only event (a party reveal): absent from B's lists, counts, links, World Explorer and GM view (404); visible to A's GM. B's members and GM still read the revealed knowledge itself through the knowledge readers exactly as before.
  - **V12** A knowledge list item whose source is A's knowledge event shows `source_event_id` to A (when otherwise discoverable) and `null` to B.
  - **V13** A narrative-plus-knowledge interaction event of A: B sees the narrative part only; its GM view lists only the narrative effects.
  - **V14** Within A, the origin gate never widens: a member without the knowledge-domain or entity access sees no more than before (no knowledge values on member surfaces; denied entities stay unavailable).
  - **V15** Historical knowledge effects (no attribution) are withheld from A's GM too; a historical knowledge-only event is absent everywhere. Belief tokens are unchanged (IF-C16-8).
  - **V10** Compatibility: response shapes, status codes and error codes unchanged; existing API tests of these surfaces pass; portal event-page component tests pass.
- **Permitted adaptations:** existing tests whose fixtures seed mechanical effects directly and assert their visibility add an attribution to the campaign that should see them. List each.
- **Probes:** (1) remove the event predicate from World Explorer counts only → V1/V4 count assertion fails; (2) apply the summary filter after `LIMIT` → V4 fails; (3) render an omitted relation as `unavailable` → V5 fails; (4) drop the campaign argument in build resolution → V9 fails.

### 6.5 S02-T03: corrections

- **Baseline:** the commit recording Luna's S02-T02 review.
- **Files:** `commands/event_corrections.py`, `api/event_corrections.py` (no shape change), `tests/database/test_event_origin_corrections.py`; ENTITY_LIFECYCLE corrections section.
- **Acceptance:**
  - **X1** B's preview, void and correct of A's mechanical-only and mixed events return the single 404 with no body detail, before any 409, and write nothing (T46, T47, T65).
  - **X2** Any event with a withheld effect returns the 404 to every caller, including A's GM; nothing is reversed (T48, T72, T73).
  - **X3** A corrects its mixed award atomically: narrative and mechanical reversals in one correcting event, mechanical compensations attributed to A, attribution of the original unchanged (T47, T77).
  - **X4** One irreversible part means nothing is reversed (unchanged rule).
  - **X5** An already-corrected event of A still returns 409 to A; the same event returns 404 to B.
  - **X7** (Amendment K) B's preview, void and correct of A's knowledge-only and narrative-plus-knowledge events return the 404; A corrects its knowledge reveal, the shared knowledge rows are reversed as today, and the compensating knowledge effects are attributed to A.
  - **X6** Lock order: existing correction concurrency tests pass; a void racing a new write of the same state behaves as before.
- **Probes:** (1) check visibility after status → X1's 409-before-404 case fails; (2) gate on "event visible" instead of "fully visible" → X2 fails.

## 7. Testing policy (DEVELOPMENT §11.3)

- **Per task:** the task's new files; the §2.6 inventories; the existing files named in its acceptance (at least `test_api_events.py`, `test_api_event_explanations.py`, `test_api_event_corrections.py`, `test_api_item_corrections.py`, `test_event_correction_concurrency.py`, `test_api_summary.py`, `test_api_world_explorer.py`, `test_world_explorer_canon_visibility.py`, `test_api_campaign_clock.py`, `test_api_clock_cause.py`, `test_timeline_branch_commands.py`, `test_resource_grant_target_column.py`, `test_query_character_sheet.py`, `test_narrative_events.py`, `test_event_state_atomicity.py`, as the task touches them); `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`; `alembic check` on a throwaway database; `git diff --check` and the documentation checker; only the listed probes.
- **Not in a task:** no local full suite, broad duplicate runs, harness or timing work, or retained-data proof. A failure and its single permitted rerun are recorded separately.
- **Checkpoint:** one C16 PR after S02-T03's review. Complete passing CI on the exact final head is the broad check. The checks CI omits (documentation checker, PR-range `git diff --check`, `uv lock --check`) and changed-module coverage over targeted evidence are recorded; no coverage threshold binds.

## 8. Register, prerequisites, g4-live and stop conditions

### 8.1 Reconciliation in this planning commit

- **Register:** C16 Planned; S01 and S02 decomposed into T01–T02 and T01–T03 with criteria rows; S01-T02 retitled "Bind permitted reads to classification and origin attribution" (was ~~"… reviewed classification …"~~); g4-live points to §8.3. g4-report and family-manifest stay withdrawn.
- **Rules foundations:** the `migration_reviewed` clauses of T48, T71, T74 (whole row), T77, ED-16, the P03-S obligation list and the two attribution-policy rows are marked withdrawn under A-1, originals visible.

### 8.2 Fresh install and reset prerequisites

- Fresh install, downgrade and reinstall are tested in S01-T01 and S02-T01 on throwaway databases; CI's migration job repeats them.
- **No C16 reset prerequisite.** 159 is additive with a `NOT VALID` key; 160 adds a trigger for new rows only. After the upgrade, retained mechanical events are withheld, which A-1 accepts. The development database still carries revision 155's prerequisite (reset before upgrading past 154 if it holds builds). Nothing here inspects, migrates or resets it.

### 8.3 g4-live: operational evidence, separate from the PR

- **What:** the record that G4 is live: the merged C16 commit on `main` and its push CI; the effect-reader and correction checks; and a **recovery check**. It is not a PR requirement and adds no merge gate.
- **When:** after the C16 PR merges and before any G1–G3 switch merges (g1/g2/g3-live require g4-live). Recorded as a dated §10 subsection and on the g4-live register row.
- **Reader and correction checks:** at the merged `main` head, run the C16 acceptance files (V1–V10, X1–X6, W1–W5) once and record the counts.
- **Recovery check on synthetic disposable data.** Backup-tool inspection does not satisfy it; nor does CI.
  1. A disposable Compose project with its own name, ports and volumes, following [DATABASE_RECOVERY](../operations/DATABASE_RECOVERY.md#isolated-restore-drill) ("Isolated restore drill"). Never the owner's stack, ports 8000/5173 or the development database.
  2. Install fresh at the merged head. Create synthetic data through the application API: campaigns A and B on one timeline; in A an HP change, a condition, a mixed item award, a knowledge reveal to a party (Amendment K) and a narrative event; in B a narrative event; then one retained-shape row (a mechanical effect without attribution) inserted by the migration owner in that disposable database, with triggers bypassed for that one statement (`SET LOCAL session_replication_role = replica`), as a pre-C16 row would exist.
  3. Record the disclosure matrix through the API for A's GM, B's GM and A's player: visible event ids, counts, the GM view's effect components and the correction answers.
  4. `database_recovery.py backup`; record the dump's SHA-256. Restore into a fresh cluster in a second disposable project (`restore --mode fresh`), then `verify` with `--check` queries: 35 registry rows (8/17/10), the attribution count from step 2, the registry foreign key present and not validated, the A5 trigger present and deferred.
  5. Repeat step 3 against the restored stack: the matrix must be identical. Then a new HP change in A gets its attribution, A corrects it, and B's correction attempt is the 404.
  6. Tear both projects down.
- **Acceptance:** every comparison identical, every check true. A difference fails g4-live and is recorded as a failure; a later pass is recorded separately and does not replace it.

### 8.4 Handoffs

- **C17–C19:** each family switch reads and writes campaign rows and keeps writing effects through the helper; C17 replaces `resolve_effective_character_build_id` (RC10 lapses), refuses campaign-less encounter damage explicitly and makes the G1 tokens campaign-local; C19 the item tokens (IF-C16-5).
- ~~**OD-C16-1 (a) or (c), if chosen,** extends A2/A5 and S02-T02 accordingly before S01-T02 starts.~~ Done: option (a) decided; Amendment K (§4.4) and S01-T01-K.
- **Phase 17:** T62/T69 restore preservation of the registry and attributions joins the existing backup scope (whole-schema dump; nothing to add to the tool).

### 8.5 Stop conditions (every task)

Stop and report, changing nothing further, if:
- HEAD is not the task baseline, or differs from `origin/phase15/completion`;
- a route, request or response shape, status or error code, R01 manifest or count pin, scenario manifest or API reference would change;
- any C15 `campaign_*` state table would be read or written, or campaign-build activation would change;
- the work would attribute, review, convert, backfill or infer an origin for any pre-existing effect, or rewrite or delete history rows;
- a writer sets `created_at` explicitly, or the same-transaction rule (A3) cannot be enforced as specified;
- a reader would need to filter in Python after loading withheld rows, or apply a limit before the predicate;
- a merged migration would change, or another revision 159 or 160 appears (renumber only with owner consent);
- S01-T02 would start ~~without a recorded OD-C16-1~~ before Luna's S01-T01-K review is recorded;
- the work would make knowledge content campaign-owned, or change a knowledge reader beyond `source_event_id` redaction (Amendment K);
- harness work would be needed;
- the work would touch the development database, the owner's servers or any non-test database.

## 9. Prompts

### 9.1 Sonnet implementation prompt (run once per task)

> You are implementing **P15-C16-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md` and `docs/delivery/p15-c16-origin-aware-event-visibility-plan.md` (§1–§5, your §6 subsection, §7 and §8). Also read ADR 0021 §3.1, §3.3, §3.9 and §4.9 (A-1), and the DATABASE_CONVENTIONS sections on foreign keys, triggers, lookups, grants, comments and migrations, with the §34 anti-patterns.
>
> **Gate.**
> - **Baseline:** ⟨the baseline named in your §6 subsection⟩. The worktree must be clean, and HEAD must equal the baseline and `origin/phase15/completion`, or stop.
> - Preserve untracked files. Never run `uv run --python X` in the main checkout. Check `git log` before committing, since another session may share the checkout.
>
> **Implement your §6 task exactly as planned.**
> - **Data.** All pre-release data is disposable (ADR 0021 A-1): never attribute, review, convert, backfill or infer an origin for an existing effect; never rewrite or delete history rows. Do not modify merged migrations. Tests run only on per-session or throwaway databases. Never touch the development database, the owner's servers or any other database.
> - **Scope.** Do not read or write C15's `campaign_*` state tables, and do not change campaign-build activation. Routes, payloads, status and error codes stay as they are. Filter in SQL before limits and counts.
> - **Tests.** Implement the acceptance cases and probes, restoring each probed file byte-identically and recording its SHA-256. Make only the permitted adaptations, listing each. Run §7's checks. No local full suite, broad reruns or harness work.
> - **Commits.** One implementation commit and one records commit, each pushed to `origin/phase15/completion`. Never open a PR or merge. In the records commit, add a dated subsection to plan §10 with: baseline and implementation SHAs; every command with pass/fail counts; each probe and its hash; every failure and rerun, kept separate; adaptations; deviations; open items. Set the task's register row to "⟨task⟩ ready for Luna".
>
> Stop on any §8.5 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items.

### 9.2 Luna review prompt (run once per task; S01-T02's review also covers S01 combined)

> Review **P15-C16-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the records HEAD Sonnet reported. Read the plan `docs/delivery/p15-c16-origin-aware-event-visibility-plan.md` (§1–§8 and its §10 record), ADR 0021 §3.3 and §4.9, and DEVELOPMENT §11.3.
>
> 1. **Ancestry.** Baseline → implementation → records; clean worktree; HEAD equals origin.
> 2. **Scope.** No route, payload, status, manifest or API-reference change; no C15 state table touched; no attribution or inference for pre-existing effects; filtering in SQL before limits and counts.
> 3. **Rule.** Check the task's part of §3 against the code: the registry and its `NOT VALID` key, A1–A7, the predicate, the writer helper's campaign source, the surfaces' 404s and omissions, and the correction gate's position before any 409.
> 4. **Tests.** Run the task's acceptance files and the existing files it names; judge each adaptation; rerun at least one probe yourself.
> 5. **Policy.** Fit with DEVELOPMENT §11.3; broaden runs only for a named concern.
>
> Record a verdict (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED, with scored findings) as a dated §10 subsection; update the register row; commit and push the record. Do not fix code, open a PR, merge, reset or touch any non-test database.

## 10. Records

### 10.1 S01-T01 implementation (Sonnet, 2026-12-04): ready for Luna

**Ancestry.**
- Baseline: the planning commit `e98e7470e23e6f22b0215af47a2979a5859e15d8`. HEAD and origin agreed.
- Implementation: `e8736f2e88fbc714d870625e15e265e535d03ad6`, pushed.
- **Starting worktree, not clean.** It held an uncommitted partial T01, which an Opus session had started minutes after the planning commit and then stopped:
  - the untracked revision 159 and `domain/effect_classes.py`;
  - edits to `data_classification.py`, the metadata `__init__.py`, `campaign.py` and `narrative.py`, `test_role_grants.py` and `test_persistence_tables_package.py`.

  I stopped on finding it. The owner directed: "Another agent (Opus) started the work, but was stopped. Use what it started."
- **What I kept and what I added.** I reviewed the partial work against §3.1–§3.2 and kept it unchanged apart from formatting. I added the tests, the adaptations, the documentation and this record.
- One active writer from then on.

**What revision 159 does** (§3.1, §3.2, §5.1)

| Item | Implementation |
|---|---|
| Lookups | `campaign.effect_classes` (3 codes) and `campaign.effect_attribution_bases` (`authorized_at_write` only), in the project's lookup shape, seeded idempotently. `unclassified` is not a row (RC2). |
| Registry | `campaign.effect_component_classes`: 35 rows, 8/17/10, unique `target_component`, class FK RESTRICT. Mirrored by `domain/effect_classes.EFFECT_COMPONENT_CLASSES`. |
| Registry key | `fk_event_effects_target_component`, `NOT VALID`, ON UPDATE/DELETE RESTRICT, with supporting index `ix_event_effects_target_component`. Plus `ux_event_effects_effect_event (event_effect_id, event_id)`. |
| Attributions | `campaign.event_effect_attributions`: unique `event_effect_id`; composite FK to `event_effects` RESTRICT; campaign and basis RESTRICT; authorizing user SET NULL; `recorded_at` defaults to `now()`; every FK indexed. |
| A1 / A4 | One function, `campaign.enforce_effect_history_append_only()`, on the registry and the attributions, BEFORE UPDATE/DELETE per row and BEFORE TRUNCATE per statement, for every role. The only UPDATE it permits is the authorizing user's ON DELETE SET NULL with every other column unchanged. |
| A2 / A3 | `campaign.enforce_event_effect_attribution()`, BEFORE INSERT. The effect's class must be `campaign_mechanical`. The event's `campaign_id` must be non-NULL and equal the attribution's. The basis must be `authorized_at_write`. The effect's `created_at` and the attribution's `recorded_at` must both equal `now()`. No writer sets `event_effects.created_at` explicitly (source search; §8.5). |
| Grants (§3.7) | Lookups and registry: `app_read_write` SELECT only. Attributions: SELECT, INSERT. `integration_worker` and `app_read_only` hold nothing. |
| A7 | The downgrade refuses while attributions exist, naming the table. Otherwise it drops the attribution table, the key, the unique constraint, the index, the registry, the functions and the lookups. |
| Staged | No command, query, route or script names the attribution table or imports `effect_disclosure` (guard: `tests/unit/test_effect_disclosure_staged_only.py`). No C15 `campaign_*` table, route, payload or activation change. |

**Acceptance** (throwaway and per-session databases only)

| Case | Test | Result |
|---|---|---|
| E1 | `test_effect_classification_migration.py`: install 158 → 159, downgrade to 158, reinstall, `alembic check` at head | pass |
| E2 | `test_effect_classification_schema.py::test_e2…`: registry = mirror, 35 rows, 8/17/10; 3 classes; 1 basis | pass |
| E3 | `tests/unit/test_effect_registry_coverage.py`: the AST scan of `src/dnd_ai/commands` (SQL literals in effect inserts, `component=` literals, `_Field` specs, imported `*COMPONENT*` domain constants) equals the mirror both ways. A non-vacuity check requires every source kind plus 25 insert sites in 17 modules. A writer that binds its code outside the eight known modules fails | 3 passed |
| E4 | Schema: unregistered codes refused on insert and on re-key; a registered code accepted. Migration: a code inserted at 158 survives the upgrade unchanged; the key is `convalidated = false`; an update that keeps the code is not re-validated; re-keying it is refused; nothing attributes or changes it | pass |
| E5 | Narrative and knowledge effects, another campaign, a campaign-less event, an (effect, event) mismatch, a non-transaction `recorded_at` and a second attribution are all refused; a same-campaign mechanical attribution is accepted | pass |
| E6 | Migration: an effect committed in one transaction cannot be attributed in a later one | pass |
| E7 | Schema: as the migration owner, UPDATE, DELETE and TRUNCATE of attributions and registry are refused by the trigger. As `app_read_write`, UPDATE and DELETE of both, INSERT into the registry and changes to the lookups are permission-denied. An attributed effect cannot be deleted (A6). Deleting the authorizing user nulls only that column. Migration: exact grants | pass |
| E8 | The downgrade succeeds with no attribution and restores `narrative.event_effects`' constraints, indexes and triggers exactly; with one attribution it refuses, naming the table, and stays at 159 | pass |
| E9 | Staging guard (2 passed) and the §7 files below | see runs |

**Runs** (on the implementation tree, after formatting)

| Command scope | Result |
|---|---|
| New files plus the inventories: the four T01 files, `test_role_grants`, `test_schema_documentation`, `test_data_classification_schema`, `test_entity_reference_classification`, `test_persistence_tables_package`, `test_reporting_role_boundary`, `test_app_read_write_role`, `test_scripts_no_authored_content_direct_inserts`, C15's `test_campaign_state_staged_only` | 104 passed |
| §7 files plus the adapted files: `test_api_events`, `test_api_event_explanations`, `test_api_event_corrections`, `test_api_item_corrections`, `test_event_correction_concurrency`, `test_api_summary`, `test_api_world_explorer`, `test_world_explorer_canon_visibility`, `test_api_campaign_clock`, `test_api_clock_cause`, `test_timeline_branch_commands`, `test_resource_grant_target_column`, `test_query_character_sheet`, `test_narrative_events`, `test_event_state_atomicity`, `test_quest_domain`, `test_relationships_and_organizations`, `test_phase8_populated_upgrade` | **1 failed, 383 passed** (see failure F-1) |
| Rerun of `test_api_clock_cause.py` alone (the single permitted rerun) | 20 passed |
| Migration compatibility: C15's 157/158 migration and schema files, `test_seed_idempotency`, `test_portrayal_character_key_migration` | 65 passed |
| `ruff format --check`, `ruff check`, `mypy src` (319 files), `uv lock --check`, documentation checker, `git diff --check` | clean |
| `alembic check` on a throwaway database at head | clean (in E1; also a separate install, downgrade to 158, reinstall and check before the tests) |

**Failures and reruns, kept separate**
- **F-1.** `test_api_clock_cause.py::test_an_identical_retry_replays_and_a_changed_input_conflicts` failed in the combined §7 run with `assert 4 == 2` at line 365. The assertion is `counts(s)["details"] == 2`, and `counts()` counts `narrative.clock_advance_details` across the whole per-session database rather than the test's own campaign. Run alone, the file passed (20). T01 writes no clock advance. The failure fits rows committed by files earlier in the same run inflating that unscoped count. I didn't identify the committing file or check the same combination at the baseline, so the cause is not established.
- **Before the final runs:**
  - my migration test failed twice on its own setup: committing an active campaign needs an access manager, so the seed now uses a `pending` campaign as C15's tests do; and a constraint/index union double-counted the unique key, so it now uses `UNION`;
  - three existing tests failed on the registry key (see the adaptations).

  Each was corrected before the runs above.

**Probes** (each restored byte-identically; SHA-256 equal before and after)

| # | Mutation | Caught by | File SHA-256 |
|---|---|---|---|
| 1 | `hazard_status_id` dropped from the 159 seed | E2: registry ≠ mirror | `0457c8f1bb65b4b47626a59b18b5f14e0ea5b855d8ad9e30f95e5c971b1a06a7` (revision 159) |
| 2 | `interactions.py`'s literal `'hazard_status_id'` changed to `'hazard_status'` | E3: unclassified emitted code | `46d06d54db11bd893cfa8fcf1f3fa441a4f9390e7b6a7f65ebd8821ad926c3f8` (`commands/interactions.py`) |
| 3 | `NOT VALID` removed from the registry key | E4: the upgrade over the retained code fails (`alembic upgrade` error) | revision 159, as above |
| 4 | The A3 condition replaced by `IF false` | E6: `DID NOT RAISE` at line 266 | revision 159, as above |
| 5 | `UPDATE` left granted on attributions | E7: grants differ (`…SELECT,UPDATE`), and `app_read_write`'s UPDATE reaches the trigger instead of a permission refusal | revision 159, as above |

Probe 4 was run a second time with fuller output, only to show where it failed; its result was the same.

**Adaptations**
1. **Permitted (§6.1).** In `test_narrative_events.py`, the placeholder `'x'` became a registered narrative code in three refusal tests (`hazard_status_id` twice, `location_is_searched` once). Each assertion is unchanged. They had still passed with `'x'`, because CHECK constraints and BEFORE triggers fire before the key; the replacement removes that ordering dependence.
2. **Inventory additions (§2.6):**
   - `test_role_grants.EXCLUDED_TABLES` gains the four tables, with grants asserted in the migration test;
   - `test_persistence_tables_package` gains the four tables;
   - `COLUMN_CLASSES` gains the lookups' and registry's TEXT columns as structural (the attribution table has none);
   - `tables.md` now lists 244 tables at head 159;
   - DATABASE_MODEL §12 gains the paragraph.

**Deviations**
- **D-1. Three unlisted test adaptations.** At head, three positive inserts used `make_event_effect`'s placeholder default `"status"`, which the registry key now refuses:
  - `test_quest_domain.py::test_an_event_effect_can_target_a_quest_objective`;
  - `test_relationships_and_organizations.py::test_an_event_effect_can_target_a_relationship`;
  - `test_phase8_populated_upgrade.py::_assert_new_relationship_columns_are_usable`.

  Each now passes the code the real command writes for that target (`objective_status_id`, `relationship_status_id`). This is the same class as the permitted IF-C16-6 adaptation, in files §2.1 did not list. The factory's default is unchanged. Each test's own assertion is unchanged.
- **D-2. No entity-reference entry.** §3.7 says the entity-reference map gains the attribution's `event_id` reference. `test_entity_reference_classification` requires the map to equal exactly the foreign keys that reference `core.entities` or an eligible subtype table, and it fails on any extra entry. The attribution table's keys reference `narrative.event_effects`, `campaign.campaigns`, `security.users` and the basis lookup, none of which qualifies. Adding the entry would fail that check, so it was not added. A6 (RESTRICT from the attribution to the effect) blocks physical deletion of an attributed effect directly.
- **D-3. A stricter A1.** §3.2 asks A1 to refuse changes to a seeded code's class. The implementation refuses every UPDATE, DELETE and TRUNCATE of registry rows for every role, so adding a code is a migration INSERT. The lookups are SELECT-only to the application but carry no trigger, like `mechanical_state_origins`.
- **D-4. A2 attributes mechanical effects only.** A knowledge effect's attribution is refused today. This matches OD-C16-1's recommended option (b) and the handoff in §8.4. If the owner chooses (a), A2 must be extended before S01-T02, and this deviation names that dependency rather than deciding the policy. No disclosure or knowledge-release logic is implemented.

**Open items**
- OD-C16-1 must be recorded before S01-T02.
- F-1's cause, an unscoped count in `test_api_clock_cause`, is not established.
- The C16 PR, CI, g4-live and its recovery check remain.
- No local full suite, development-database access or reset, PR, cutover, recovery drill, deployment or acceptance.


### 10.2 S01-T01 independent review (Codex, 2026-12-04)

**Verdict: CHANGES REQUIRED.** Reviewed baseline `e98e7470e23e6f22b0215af47a2979a5859e15d8`, implementation `e8736f2e88fbc714d870625e15e265e535d03ad6`, and expected records HEAD `a66cdf10a7a03f6276a908b0d47e259f2cc1ad50`. The implementation directly follows the baseline; implementation and baseline are ancestors of records HEAD. `HEAD` matched `origin/phase15/completion`; the starting worktree was clean.

**Finding C16-T01-F1: transaction timestamp is not a transaction identity (score 6/10, Medium; blocks this task's A3 acceptance).** The attribution trigger accepts A3 when `event_effects.created_at = now()` and `event_effect_attributions.recorded_at = now()`. PostgreSQL documents `now()` as the start timestamp of the current transaction; timestamp values have microsecond precision ([date/time functions](https://www.postgresql.org/docs/18/functions-datetime.html), [date/time types](https://www.postgresql.org/docs/18/datatype-datetime.html)). Equal timestamps therefore do not prove equal transaction identity: distinct transactions can receive the same timestamp. If a later attribution transaction collides with the effect's timestamp, A3 accepts it. The E6 test demonstrates rejection for its ordinary sequential transactions, whose timestamps differ; it does not cover timestamp aliasing. Probe 4 disables the check and confirms E6 detects a missing check, but does not validate that the timestamp comparison identifies a transaction. A-1 and E6 require historical effects to remain unattributed, so the mechanism does not establish the stated invariant. Existing application code has no attribution writer yet, and S01 remains staged; this is a contract gap in the foundation that must be addressed before T02, not a claim of a currently reachable disclosure path.

Rubric score: exposure 1 (requires a later attribution path plus a rare timestamp collision); impact 3 (a retained mechanical effect could be released contrary to A-1); triggerability 1 (special timing); detection/recovery 1 (a false attribution persists and changes disclosure); blast radius 0 (bounded to the affected effect/campaign). Total 6/10. Readiness: CHANGES REQUIRED because explicit A3/E6 acceptance is not guaranteed, despite low trigger frequency and no current runtime integration.

**Other contract review.** The 35 registry codes match the 8/17/10 class split and the command-source coverage test. The `NOT VALID` FK leaves prior unregistered codes intact, permits updates to other columns, and rejects re-keying or new unregistered codes. A2 checks mechanical class, non-NULL event campaign, same campaign, and `authorized_at_write`; the append-only guard, application grants, exact live metadata and downgrade refusal/restoration are otherwise supported by the targeted tests. The attribution metadata's event reference is correctly omitted from the entity-only reference inventory: that inventory classifies references to `core.entities` and eligible subtype tables. The composite `(event_effect_id, event_id)` FK is RESTRICT to `narrative.event_effects`; event deletion cascades to effects, where this RESTRICT prevents deleting an attributed effect. E7 directly verifies refusal to delete an attributed effect. D3's immutable registry rows fit the add-by-migration-INSERT lifecycle. D4 is accepted only as T01's mechanical-attribution scope; it does not decide whether shared-knowledge effects are released, approve option (b), or settle OD-C16-1.

**Deviations adjudicated.** D-1 accepted: adapted tests now use the real emitted codes `objective_status_id` and `relationship_status_id`, and preserve their original assertions. The permitted placeholder replacements likewise preserve their assertions. D-2 accepted for the entity-reference inventory reason above, with the actual FK and delete protections retained. D-3 accepted: immutability for every role is consistent with adding codes through migration INSERTs. D-4 accepted as scoped staging only; any knowledge attribution/release choice remains pending OD-C16-1 before T02.

**Verification in this review.** The corrected targeted command (the initial invocation used the wrong directory for one unit-test path and exited before collecting tests) was `uv run pytest tests/database/test_effect_classification_schema.py tests/database/test_effect_classification_migration.py tests/unit/test_effect_registry_coverage.py tests/unit/test_effect_disclosure_staged_only.py tests/database/test_role_grants.py tests/database/test_schema_documentation.py tests/database/test_data_classification_schema.py tests/database/test_entity_reference_classification.py tests/unit/test_persistence_tables_package.py tests/database/test_reporting_role_boundary.py tests/database/test_app_read_write_role.py tests/unit/test_scripts_no_authored_content_direct_inserts.py tests/unit/test_campaign_state_staged_only.py -q`: 104 passed. The recorded five probes were reviewed; current SHA-256 values match restoration receipts for `159_effect_classification.py` (`0457c8f1bb65b4b47626a59b18b5f14e0ea5b855d8ad9e30f95e5c971b1a06a7`) and `commands/interactions.py` (`46d06d54db11bd893cfa8fcf1f3fa441a4f9390e7b6a7f65ebd8821ad926c3f8`). Probe receipts show each mutation reached its stated assertion; they were not replayed in this review. Unchanged C15 157/158 compatibility evidence is reused from ?10.1, not claimed as a new run.

**Failure and limits, kept separate.** The implementation's combined compatibility selection remains **1 failed, 383 passed**. Its `test_api_clock_cause` whole-database count is a suspected isolation issue, but the contaminating source was not established. The separate isolated `test_api_clock_cause.py` run remains **20 passed**; it does not erase or resolve the combined failure. I did not rerun either selection. No full suite, broad rerun, harness work, development-database access/reset, S01-T02, OD-C16-1 decision, PR, cutover, drill, deployment or acceptance occurred. The reused Opus draft is part of the implementation record, not independent evidence. Review edits remain uncommitted.


### 10.3 Correction of S01-T01 finding C16-T01-F1 (Sonnet, 2026-12-04), confirmed below

**Status.** The correction is implemented. Its bounded re-review and disposition are recorded in §10.4; the original finding and score remain in §10.2.
- §10.2's finding stands as recorded: C16-T01-F1, "transaction timestamp is not a transaction identity", scored 6/10, Medium.
- The deviations D-1 to D-4 and the earlier runs keep their recorded dispositions and results, including §10.1's combined 1-failed/383-passed run and the isolated clock-cause run (20 passed).

**Ancestry.**
- Start: HEAD = origin = `a66cdf10a7a03f6276a908b0d47e259f2cc1ad50`, with Luna's §10.2 and register edits pending.
- Those edits passed the documentation checker and `git diff --check`, and were committed unchanged as `2f9a0111b26c44147bc87dbe53db92049b1aea7a`. That commit is the **correction baseline**.
- Correction: `6ff7d9f9d52d9d28f268dbee851d9e169b66ff1b`.

**Where the change lives.** Revision 159 is unmerged, so it is corrected in place. §8.5 forbids changing only merged migrations, and no database outside tests holds 159.

**Mechanism**
1. **The stamp.** `narrative.event_effects` gains two nullable columns with no default, so existing rows are neither rewritten nor stamped:
   - `created_transaction_id xid8`;
   - `created_system_identifier bigint`.
2. **The stamping trigger.** `tr_event_effects_stamp_transaction` (BEFORE INSERT OR UPDATE) runs `narrative.stamp_event_effect_transaction()`.
   - **On INSERT** it sets the two columns to `pg_current_xact_id()` and `pg_control_system().system_identifier`, overwriting anything the writer supplied.
   - **On UPDATE** it refuses any change to either column, including NULL to a value. The generic `core.enforce_immutable_columns()` permits that transition (revision 033), which would let a later transaction stamp a historical effect and then attribute it, so it is not reused.
3. **A3.** In `campaign.enforce_event_effect_attribution()` the effect's stamp must equal `(pg_current_xact_id(), this cluster's system_identifier)`. A NULL stamp never matches.
4. **Timestamps stay timestamps.** A separate rule still requires `recorded_at = now()`, with its own message. Timestamps play no part in identity.
5. **Unchanged:** the class, campaign and basis checks (A2); append-only history (A1/A4); exact privileges; the composite key; and no attribution, stamping or other change to historical rows.
6. **Precedent.** `api/idempotency.py` already identifies a transaction by `pg_current_xact_id()`.

**Supported boundaries.** The facts below were established on PostgreSQL 18.4 with a throwaway database before the change, and the tests confirm them.
- **Savepoints.** `pg_current_xact_id()` returns the top-level ID inside a savepoint: 3605851 both outside and inside one. A row inserted in a savepoint has the subtransaction's `xmin` (3605852), which is why `xmin` is not used.
  - An effect written in a released savepoint and attributed outside it, or written outside and attributed inside one, is the same transaction.
  - An effect in a rolled-back savepoint no longer exists.
- **Mutable row metadata avoided.** `xmin` also changes when a later transaction updates the row, and effects are updatable. The stamp is written once and is immutable.
- **Transaction-ID lifetime.**
  - `xid8` is the 64-bit epoch-extended ID and does not wrap. Freezing rewrites `xmin`, not a stored value.
  - The counter is per cluster: a dump restored into a newly initialized cluster (the g4-live `restore --mode fresh` case) restarts it, so a stored ID can recur. The stamp therefore carries the cluster's `system_identifier`, and a restored row from another cluster no longer matches. That keeps it withheld, as A-1 intends.
  - Restoring into another database of the same cluster cannot collide, because that cluster's counter is already past every stored ID.
  - Rewinding a cluster's counter (`pg_resetwal`) is outside the guarantee.
- **Triggers disabled.** Rows written with triggers disabled (`session_replication_role = replica`, superuser only) get no stamp and are never attributable.
- **Privileges.** `app_read_write` can execute `pg_current_xact_id()` and `pg_control_system()`. No grant changed.
- **Drift-check limit.** `alembic check` cannot reflect `xid8`, so it does not detect a wrong metadata type for that column. Shown by a probe: the metadata type was changed to `BIGINT`, `alembic check` stayed clean, and `narrative.py` was restored, SHA-256 `baed6876c3a63445d3626801d363c7a82334b11c7b6ebb9264ab20f0cd76b251`. The migration test therefore asserts the database types (`xid8`, `bigint`) directly.

**E6, strengthened.** The new file `tests/database/test_effect_attribution_transaction_identity.py` has 11 cases on one throwaway database; accepted attributions are rolled back.

| Case | Expectation |
|---|---|
| Same transaction | Accepted; the stored stamp equals this transaction's |
| Later transaction | Refused |
| **Controlled equal timestamps:** the later transaction sets the effect's `created_at` to its own `now()`, records the attribution at `now()`, and asserts the timestamps are equal | Refused |
| Unequal timestamps in one transaction (`created_at` set a day earlier) | Accepted |
| Effect in a released savepoint, attributed outside it; the stamp equals the top-level ID and differs from the row's `xmin` | Accepted |
| Attribution inside a savepoint of the effect's transaction | Accepted |
| Effect in a rolled-back savepoint | Refused (composite key) |
| A supplied stamp (`'1'::xid8`, `1`) | Overwritten by the real stamp |
| UPDATE setting a committed effect's stamp to the current ID | Refused |
| Unstamped effect (triggers disabled): stamping it later | Refused; attributing it also refused |
| **Controlled cross-cluster collision:** stamped ID equal to the current transaction's, but another cluster's identity | Refused; the control with this cluster's identity is accepted |

`test_effect_classification_migration.py` adds:
- a `current_hit_points` effect written at 158, whose stamp is NULL after the upgrade, cannot be stamped, and cannot be attributed;
- the stamp columns' types;
- the downgrade's restoration of `event_effects`' columns, alongside its constraints, indexes and triggers.

`test_effect_classification_schema.py`'s `recorded_at` case now expects the timestamp rule's own message.

**Discrimination evidence.** Each probe edited revision 159 and was restored byte-identically; SHA-256 `b46bd42c18f32f85cdfb3df6dbca0b3a168b23320138e78c3a55cd8d3f19a156` before and after each.

| Probe | Mutation | Result |
|---|---|---|
| O | The old timestamp-equality A3 from `e8736f2e` | 3 failed: equal timestamps accepted; unequal timestamps in one transaction refused; cross-cluster collision accepted |
| M | Identity check omitted (`IF false`) | 5 failed: later transaction, equal timestamps, unstamped effect, cross-cluster collision, and the migration test's pre-159 effect |
| C | Cluster identity omitted (transaction ID only) | 1 failed: cross-cluster collision |
| S | Supplied stamp trusted (`COALESCE`) | 1 failed: supplied stamp |
| N | NULL-to-value stamping allowed (the generic immutability rule) | 2 failed: unstamped effect, and the migration test |

**Failures and reruns, kept separate.**
- The first runs of O and M also failed three or four cases that the mutations did not target. Once a refused case was wrongly accepted, it committed an attribution, and later cases' absolute count of 1 then failed.
- I changed the accepted-case helper to count relative to its own transaction's start, then reran O and M (the results above) and reran C, S and N on the final test file (unchanged results: 1, 1 and 2 failed).
- No other failure.

**Targeted runs** (throwaway and per-session databases only, on the correction tree)

| Scope | Result |
|---|---|
| Identity, schema, migration, coverage and staging files; the inventories (`test_role_grants`, `test_schema_documentation`, `test_data_classification_schema`, `test_entity_reference_classification`, `test_persistence_tables_package`, `test_reporting_role_boundary`, `test_app_read_write_role`, the scripts guard, C15's staging guard); and the effect-insert files `test_narrative_events` and `test_event_state_atomicity` | 163 passed |
| Migration test, after adding the type assertion | 2 passed |
| Throwaway install to head, `alembic check`, downgrade to 158, reinstall, `alembic check` | all clean |
| `ruff format --check`, `ruff check`, `mypy src` (319 files), `uv lock --check`, documentation checker, `git diff --check` | clean |

No broad compatibility rerun, full suite, harness work or clock-test repair.

**Deviations**
- **DC-1.** The correction adds two columns and a trigger to the existing `narrative.event_effects`, which plan §3.1–§3.2 did not name. A3 needs a stored, immutable identity, and the plan's own A3 mechanism (timestamps) was the defect.
  - Metadata and documentation are updated: `narrative.py`, with an `XID8` user-defined type, and the DATABASE_MODEL §12 paragraph.
  - Classification is unaffected, because the new columns are not TEXT or JSONB.
  - `tables.md` is unchanged, because no table was added.
- **DC-2.** The `recorded_at = now()` rule is kept as a separate timestamp rule, so no existing protection is weakened.

**Open items at implementation time**
- Luna's bounded re-review of this correction (resolved in §10.4).
- OD-C16-1 before S01-T02.
- The §10.1 combined clock-cause failure stays unexplained and was not rerun.
- No T02, knowledge-policy decision, PR, cutover, development-database access or reset, deployment or acceptance.

### 10.4 Bounded re-review of C16-T01-F1 (Codex, 2026-12-04)

**Verdict: PASS WITH VERIFICATION LIMITS.** Finding C16-T01-F1 is resolved: the replacement proves the creating transaction using a database-stamped `xid8` plus cluster `system_identifier`; timestamps remain a separate `recorded_at` check. The original Medium 6/10 score, finding history, and D-1–D-4 dispositions remain unchanged. This updates T01's prior CHANGES REQUIRED verdict; it does not approve OD-C16-1 or S01-T02.

**Ancestry and starting state.** Baseline `2f9a0111b26c44147bc87dbe53db92049b1aea7a` is the parent of correction `6ff7d9f9d52d9d28f268dbee851d9e169b66ff1b`; both are ancestors of records HEAD `dfe61cf0bddffaeaa0814a24ba36e5877846ba29`. HEAD and `origin/phase15/completion` agreed at that expected commit. The starting worktree was clean.

**Review.** On INSERT, the BEFORE INSERT/UPDATE trigger overwrites caller-provided stamps with `pg_current_xact_id()` and `pg_control_system().system_identifier`. On UPDATE it rejects any change, including NULL-to-value, so pre-159 effects remain unstamped and cannot be backfilled. Attribution compares both stamp values to the current transaction and cluster. The test cases cover same transaction, later transaction despite controlled equal timestamps, unequal timestamps within the creating transaction, released/active/rolled-back savepoints, supplied values, attempts to mutate stamps, unstamped history, and a controlled same-xid/different-cluster collision with same-cluster control. The stamp is the top-level xid, so savepoint rollback removes its effect row while surviving work within savepoints retains the same top-level identity. The independent `recorded_at = now()` rule remains tested separately.

**Role, metadata, lifecycle and recovery boundaries.** A disposable test using the actual `app_read_write` credentials inserted an effect, observed its exact stamp, and inserted its attribution successfully. The trigger functions are invoker-security; no elevated execution or SECURITY DEFINER/search_path trust boundary is involved. The migration test directly reads `pg_attribute.format_type` and asserts nullable `xid8` and `bigint` columns; this is necessary because `alembic check` does not reflect the `xid8` mapping. Downgrade coverage compares the event_effects catalog shape, including columns, constraints, indexes and triggers, and checks safe refusal with attribution rows. `XID8` and `BIGINT` metadata match those asserted catalog types.

PostgreSQL 18 documents `xid8` as the epoch-extended transaction ID that does not wrap during an installation's lifetime. The supported recovery procedure uses logical dump/restore; a fresh restore initializes a new cluster, where a recurring xid is paired with a different system identifier and cannot match. Restoring another database in the same cluster cannot reuse an earlier xid because the cluster counter is shared and already advanced. A physical recovery retaining cluster identity is continuity of that cluster's WAL/XID history and does not create a second independent counter in the supported operation. No physical recovery drill was run. Rewinding transaction state with `pg_resetwal`, administrator corruption, and independent writable clones with duplicated system identity are outside the stated guarantee.

**Verification.** `uv run pytest tests/database/test_effect_attribution_transaction_identity.py tests/database/test_effect_classification_migration.py tests/database/test_effect_classification_schema.py tests/database/test_app_read_write_role.py -q`: 31 passed. A temporary, focused actual-app-role stamping-and-attribution probe: 1 passed; its temporary test change was removed. `ruff format --check` and `ruff check` on the migration, metadata and three affected test files passed; `mypy src/dnd_ai/persistence/tables/narrative.py` passed. The migration test's direct catalog assertions and downgrade checks ran within the 31-pass result. The recorded old-mechanism and omission/substitution probes remain as in §10.3; their first contaminated counts remain separate from final relative-count reruns. Source restoration receipts and SHA-256 are preserved there; probes were not replayed in this review.

**Limits retained.** The §10.1 combined compatibility selection remains 383 passed/1 failed, with the whole-database clock-count cause unestablished; the separate isolated 20-pass result remains historical evidence. Neither was rerun. This review does not establish the original hosted failure's cause, perform a recovery drill, resolve OD-C16-1, or cover S01-T02. No development-database access/reset, full suite, broad rerun, PR, cutover, deployment or acceptance occurred. Review edits remain uncommitted.


### 10.5 S01-T01-K implementation (Opus, 2026-12-04): ready for Luna

**Status.** Implemented, **not passed**; awaiting Luna's bounded review. S01-T02 stays stopped until that review is recorded.

**Ancestry.** Baseline `320fef58e106e8c3539c017d795633640c663ddc` (Amendment K), equal to `origin/phase15/completion`, clean worktree. Revision 159 is on `phase15/completion` only, not on `main`, so it was corrected in place (§6.1a). Implementation `2788bd9d09dfc7571611a3c005943e9a3cc4caa6`; this record follows it.

**Contract change, deliberately.** Amendment K (§4.4; owner-approved OD-C16-1 option (a)) changes A2: an origin attribution is now accepted for an effect of an **attributed class**, `campaign_mechanical` or `shared_knowledge`. T01's mechanical-only rule (§10.1 deviation D-4) was correct for the contract then in force; its disposition and T01's reviews (§10.2–§10.4) stand unchanged as history. Everything else about attribution applies to knowledge identically and was not touched: campaign equality with the event's non-NULL `campaign_id`, the `authorized_at_write` basis, A3's top-level transaction and cluster identity, the `recorded_at` timestamp rule, append-only for every role, RESTRICT on the attributed effect, and the grants.

**Changes** (no new revision, runtime path, reader, writer or knowledge-content change):
- `159_effect_classification.py`: `campaign.enforce_event_effect_attribution()` refuses a class outside `('campaign_mechanical', 'shared_knowledge')` (so `shared_narrative` and an unclassified code stay refused); the error text names both classes; the campaign-less error names the effect's class; the function comment and docstring step 4 cite Amendment K. Final SHA-256 `8d8610d468717a115aec94417f6bdde5e94d0d4a97571f381a5bbefdb0553070`.
- `domain/effect_classes.py`: `ATTRIBUTED_CLASSES = (CAMPAIGN_MECHANICAL, SHARED_KNOWLEDGE)`.
- `tests/database/test_effect_knowledge_attribution.py` (new): KA1–KA6, append-only and application-role parity.
- `tests/database/test_effect_classification_schema.py`: the permitted E5 adaptation.
- DATABASE_MODEL: the attribution paragraph.

**Acceptance.**
- **KA1** each of the 10 `shared_knowledge` codes, read from the registry and checked against the mirror, is attributable to its event's campaign with basis `authorized_at_write`.
- **KA2** a knowledge attribution to another campaign, on a campaign-less event, under another event, at a non-transaction `recorded_at`, twice for one effect, in a later committed transaction, or under another cluster's stamp is refused, with the same errors the mechanical cases raise (both are asserted in the same test); same-transaction and same-cluster controls are accepted and rolled back.
- **KA3** every `shared_narrative` code's attribution is refused ("takes no origin attribution"); an unregistered code cannot be written.
- **KA4** mechanical attribution is unchanged: E5's remaining cases and all transaction-identity cases pass.
- **KA5** an unstamped knowledge effect (the pre-159 shape, written with triggers bypassed on a throwaway database) cannot be attributed.
- **KA6** one attempt per class: the accepted set equals `ATTRIBUTED_CLASSES`.
- **KA7** the migration round trip (fresh install, downgrade to 158, reinstall, `alembic check`), the registry coverage test and the staging guard pass unchanged.
- **Parity:** a knowledge attribution's UPDATE and DELETE are refused by the trigger for the migration owner and by privilege for `app_read_write`; TRUNCATE is refused; its effect cannot be deleted (A6). Through the real `app_read_write` login, a knowledge effect is stamped with the current transaction and cluster and its attribution is recorded, and DELETE is refused.

**Adaptation (the only one).** E5's knowledge case changes from refused to accepted, in its own savepoint so the rest of the case is unchanged; the docstring records that T01 refused it under D-4.

**Commands and results** (per-session and throwaway databases only)

| Run | Result |
|---|---|
| `uv run pytest tests/database/test_effect_knowledge_attribution.py tests/database/test_effect_classification_schema.py tests/database/test_effect_attribution_transaction_identity.py tests/database/test_effect_classification_migration.py tests/database/test_app_read_write_role.py tests/unit/test_effect_registry_coverage.py tests/unit/test_effect_disclosure_staged_only.py -q` | 45 passed |
| `ruff format --check` (the four changed Python files), first run | **failed**: 1 file would be reformatted (`test_effect_knowledge_attribution.py`, one signature line wrap) |
| `ruff format` on that file, then `ruff format --check` (four files) and `ruff check` | 4 files formatted; all checks passed |
| Rerun of `test_effect_knowledge_attribution.py` after the formatting-only change | 9 passed |
| `ruff check` (four files) | all checks passed |
| `mypy src` | no issues, 319 source files |
| `uv lock --check` | 54 packages resolved |
| documentation checker; `git diff --check` | clean |

**Probes** (each mutates revision 159, runs the named case on a fresh per-session database, then restores the file; SHA-256 before and after `8d8610d468717a115aec94417f6bdde5e94d0d4a97571f381a5bbefdb0553070`, equal every time)

| Probe | Case | Result |
|---|---|---|
| 1 restore the mechanical-only class test | KA1 | failed: the knowledge attribution raised "takes no origin attribution" |
| 2 accept every class (`IF v_class IS NULL`) | KA3 | failed: DID NOT RAISE (a narrative attribution was accepted) |
| 3 skip the campaign comparison for knowledge only | KA2 | failed: DID NOT RAISE (a knowledge attribution to campaign B was accepted) |

**Deviations.** None from §6.1a. Note: the campaign-less error text now names the effect's class instead of the literal `campaign_mechanical`; the existing E5 assertion matches on "campaign-less event" and is unchanged.

**Open items**
- Luna's bounded review of S01-T01-K; S01-T02 starts only from the commit recording it.
- §10.1's combined clock-cause failure (1 failed, 383 passed) stays unexplained and was not rerun.
- No T02, runtime integration, knowledge-content change, new migration, full suite, development-database access or reset, PR, cutover or acceptance.

### 10.6 Bounded independent review of S01-T01-K (Codex, 2026-12-04)

**Verdict: PASS WITH VERIFICATION LIMITS.** T01-K satisfies its scoped KA1–KA7 criteria and introduces no concrete regression to T01; T01's §10.4 pass carries forward. This does not constitute the combined S01 review, approve S01-T02, or resolve the documented cross-campaign belief-token exposure, which remains for the reader review.

**Ancestry and starting state.** Amendment K `320fef58e106e8c3539c017d795633640c663ddc` is the parent of implementation `2788bd9d09dfc7571611a3c005943e9a3cc4caa6`; both are ancestors of records HEAD `78a2e54f6f75492efdf3a50111f881bca94f487d`. HEAD matched `origin/phase15/completion`; the starting worktree was clean.

**Review findings.** The only production-policy change is A2's attributed-class membership: the trigger accepts `campaign_mechanical` and `shared_knowledge`; `shared_narrative` and unregistered effects remain refused. It retains the event's non-NULL campaign and campaign equality checks, `authorized_at_write`, A3's transaction/cluster identity, the separate transaction-timestamp rule, append-only guards and effect-delete RESTRICT. `ATTRIBUTED_CLASSES` exactly names the two policy classes; KA6 checks accepted database classes against it, while KA1 checks all ten database knowledge codes against the Python registry mirror. KA2 covers campaign mismatch, campaign-less event, event mismatch, non-transaction timestamp, duplicate attribution, later transaction and other-cluster stamp, with same-transaction/cluster controls. KA5 keeps unstamped historical knowledge unattributable. Application-role tests use the actual `app_read_write` role for a stamped knowledge insert, attribution and delete refusal; owner trigger checks and role privilege checks cover append-only behavior. The permitted E5 adaptation accepts the same-campaign knowledge attribution in a savepoint and rolls it back, preserving the other assertions. No new migration, runtime reader/writer integration, or knowledge-content change is present.

**Probes and evidence provenance.** The implementation record in §10.5 attributes the implementation to Opus and preserves its three discrimination probes: restoring mechanical-only policy breaks KA1; accepting every class breaks KA3; skipping the knowledge campaign comparison breaks KA2. Each probe's revision-159 restoration is recorded byte-identical at SHA-256 `8d8610d468717a115aec94417f6bdde5e94d0d4a97571f381a5bbefdb0553070`. The first two recorded runs had unrelated downstream count failures after a wrongly accepted case committed; §10.5 preserves those outcomes separately from the final per-case-count reruns. The §10.5 command results are the separately recorded Sonnet verification: the 45-pass selection, formatting-only failure and successful format/rerun, lint/type/lock/documentation checks. Those results remain implementation-time evidence, not my independent run. I did not replay the probes.

**Independent verification.** I ran the bounded §6.1a selection: `uv run pytest tests/database/test_effect_knowledge_attribution.py tests/database/test_effect_classification_schema.py tests/database/test_effect_attribution_transaction_identity.py tests/database/test_effect_classification_migration.py tests/database/test_app_read_write_role.py tests/unit/test_effect_registry_coverage.py tests/unit/test_effect_disclosure_staged_only.py -q` — **45 passed**. Focused Ruff format/check on the four changed Python files and mypy on `effect_classes.py` passed. This independently confirms the current source; it does not repeat the implementation record's full `mypy src`, lock, throwaway Alembic round-trip or probes. T01 transaction-identity evidence is reused unchanged as permitted.

**Limits and preserved failures.** The §10.1 combined clock-cause result remains **383 passed/1 failed** with cause unestablished; the separate isolated 20-pass result remains distinct. Neither was rerun. The formatting failure/rerun and contaminated first probe outcomes remain historical implementation evidence, not failures in this independent selection. No full suite, broad rerun, harness work, development-database access/reset, T02, PR, cutover, recovery drill, deployment or acceptance occurred. Review edits remain uncommitted.


### 10.7 S01-T02 implementation (Sonnet, 2026-12-04): T02 and combined S01 ready for Luna

**Status.** T02 is implemented, **not passed**, and awaits Luna's T02 and combined-S01 review.

**Ancestry.**
- Start: HEAD = origin = `78a2e54f6f75492efdf3a50111f881bca94f487d`, with Luna's §10.6 T01-K review and register edits pending.
- Those edits passed the documentation checker and `git diff --check`, and were committed unchanged as `4fe0fb27d0c21ee83f8d2ebe03451d258ba14a77`. That commit is **T02's actual baseline**.
- Implementation: `3597871bc1e6122e2ff7441b4f17759bd7d70d67`. One active writer.

**What it implements** (§3.3 as amended by Amendment K, option (a))

`src/dnd_ai/queries/effect_disclosure.py` provides SQL fragments, each one parenthesized expression over the caller's own row alias. The campaign is bound as `:effect_disclosure_campaign_id` by `disclosure_params(campaign_id)`.

| Fragment | Rule |
|---|---|
| `effect_visible_sql(e)` | The code is registered and its class is `shared_narrative`, or its class is in `ATTRIBUTED_CLASSES` (`campaign_mechanical`, `shared_knowledge`) and it has an attribution to the bound campaign for the same (effect, event). Unregistered or unattributed effects are withheld from everyone, a GM included. |
| `event_visible_sql(ev)` | No effects (RC6), or at least one visible effect |
| `event_fully_visible_sql(ev)` | No effect that is not visible (the correction gate; vacuously true with no effects) |
| `event_world_visible_sql(ev)` | No effects, or a registered `shared_narrative` effect. Mechanical and knowledge effects never count (Amendment K). |
| `event_shape_sql(ev)` | Over the effects visible to the campaign: `campaign_scoped`, `narrative` (including no effects) or `mixed`. Meaningful only for a visible event. |

- **Filtering happens inside the reader's statement.** A reader ANDs a fragment into its own WHERE clause, so filtering happens before `LIMIT`, keyset paging and `count(*)`, and no withheld row is loaded. No earlier authorization result is computed for later queries to trust.
- **The fragments only narrow.** They don't replace the reader's timeline, world, status, deny, knower, audience, player-character, tier or build checks.
- **Aliases** are validated as plain lower-case identifiers before interpolation.
- **Not wired, as staged:** no reader, writer, route, correction or payload uses the module.
  - The staging guard `tests/unit/test_effect_disclosure_staged_only.py` gains a check that the scan reads the module and that no other `src` or `scripts` file names `effect_disclosure`.
  - No C15 state table and no campaign-build activation are involved.
  - Knowledge content (`knowledge.*`, `campaign.party_knowledge`) is outside the rule.
- **The belief-token exposure (IF-C16-8) is not changed or claimed resolved.** It stays assigned to the reader review (S02-T02).

**Acceptance.** `tests/database/test_effect_disclosure.py` runs in the rolled-back per-session transaction. It uses campaigns A and B on one timeline and C on a branch. Attributions are recorded in the same transaction. Retained unregistered rows are inserted with triggers bypassed.

| Case | Covered |
|---|---|
| P1 | For mechanical, knowledge and narrative codes: unattributed, attributed to A on A's event, attributed to B on B's event, each seen by A, B and C. Narrative is visible to all three without attribution; mechanical and knowledge only to the attributed campaign; the branch campaign C sees neither A's nor B's. |
| P2 | An unregistered code is withheld from A, B and C; its event is visible to no one and not world-visible |
| P3 | An unattributed mechanical effect is withheld from everyone, on A's event and on a campaign-less event |
| P4 | No effects: all three see it, shape `narrative`. Mechanical-only and knowledge-only: A only, shape `campaign_scoped`. Narrative plus knowledge: all three, shape `mixed` for A and `narrative` for B. Mixed mechanical plus narrative: the same. All withheld (unattributed mechanical, unattributed knowledge, unregistered): no one. |
| P5 | Full visibility is true only for A on A's mixed event and false for B and C. With one unattributed mechanical effect, or an unregistered one, it is false even for A, though the event is visible to A. An empty event is true for all. |
| P6 | World-level: empty and narrative-bearing events are visible; mechanical-only is not |
| P7 | Six events, the first two (by name) withheld from B. The fragment inside an `ORDER BY … LIMIT 2` statement returns `e3, e5`; filtering after `LIMIT` would return nothing. `count(*)` returns 3. A sees all six. |
| P8 | Option (a): unattributed knowledge is withheld from A and B; knowledge attributed to A is visible to A only (not B or C); a knowledge-only event is not world-visible |
| P9 | Inside a statement that already excludes a draft event and a denied event, neither comes back under any event fragment, although both carry A-visible effects. `WHERE false AND <fragment>` counts zero for every fragment, so each one is a single expression and AND-ing it cannot change the statement's precedence. |
| Alias validation | Five malformed aliases raise `ValueError` |

**Runs** (per-session and throwaway databases only)

| Command | Result |
|---|---|
| `uv run pytest tests/database/test_effect_disclosure.py`, first run | **Failed.** The truncated output showed P7's `UndefinedColumn: ce.name`; P9 selected the same column. The entity column is `canonical_name` (a test-authoring error), fixed in the test. The run's pass/fail count was not captured. |
| The same file, rerun after the fix | 12 passed |
| `uv run pytest tests/unit/test_effect_disclosure_staged_only.py` (extended) | 3 passed |
| Targeted set: `test_effect_disclosure`, both staging guards, `test_effect_knowledge_attribution`, `test_effect_classification_schema`, `test_effect_attribution_transaction_identity`, `test_effect_classification_migration`, `test_effect_registry_coverage`, `test_app_read_write_role` | 60 passed |
| `ruff format` (2 files reformatted before commit), `ruff format --check`, `ruff check`, `mypy src` (320 files), `uv lock --check`, documentation checker, `git diff --check` | clean |

There is no schema change, so no `alembic` check applies beyond the migration test in the targeted set, which includes the round trip.

**Probes** (each mutates `queries/effect_disclosure.py`, runs the named case, and restores the file; SHA-256 `0f174aef91c34f9d7529f716d5ccf829b3354e7997e79db51a82d007df05c828` before and after, equal every time)

| # | Mutation | Caught by |
|---|---|---|
| 1 | The attribution campaign comparison dropped | P1 (mechanical and knowledge): `{'A','B','C'} == {'A'}` |
| 2 | An unregistered code treated as narrative (`COALESCE(..., true)`) | P2: `{'A','B','C'} == set()` |
| 3 | An event with no effects withheld | P4: `set() == {'A','B','C'}` |
| 4 | Full visibility computed with "any" | P5: `assert not True` |

**Adaptations.** None to existing tests. The staging-guard extension is planned (§3.8).

**Deviations**
- **DT-1. An added shape fragment.** §6.2 lists files and the P cases but no shape-specific case. §3.3 defines shape, so `event_shape_sql` is included and asserted inside P4. No reader uses it yet.
- **DT-2. The branch campaign is a caller, not a reader.** It tests the predicate only, not which events a branch reader includes. Effective-history inclusion stays each reader's own rule.

**Combined S01**
- **T01:** revision 159, with the F1 correction and Amendment K's knowledge attributions. Reviewed: §10.2, CHANGES REQUIRED; §10.4, PASS WITH VERIFICATION LIMITS after the correction; §10.6, T01-K PASS WITH VERIFICATION LIMITS.
- **T02:** this predicate over that schema.
- **What S01 changes:** together they stage the registry, attributions and the disclosure rule. The only runtime behavior S01 changes is that a new effect must carry a registered code and gets a transaction stamp.

**Limits and open items**
- Luna's T02 and combined-S01 review.
- S02 (writers, readers, corrections) is not started.
- The belief-token exposure (IF-C16-8) is open for S02-T02.
- §10.1's combined clock-cause failure stays unexplained and was not rerun.
- No full suite, broad rerun, harness work, development-database access or reset, PR, cutover, recovery drill, deployment or acceptance.

### 10.8 Bounded independent review of S01-T02 and combined S01 (Codex, 2026-12-04)

**T02 verdict: CHANGES REQUIRED. Combined S01 verdict: CHANGES REQUIRED.** T01 and T01-K remain **PASS WITH VERIFICATION LIMITS** (§10.4 and §10.6). The concrete T02 blocker is C16-T02-F1: alias validation checks only identifier syntax, while the fragments use fixed internal aliases. A valid caller alias can collide with an internal alias and break correlation, causing an unattributed protected effect to be reported visible. The fragments otherwise implement the requested normal-alias P1–P9 semantics. The module offers the per-effect predicate and distinguishes event-visible (at least one visible effect) from fully-visible (every effect visible), but does not explicitly instruct future consumers that event visibility alone does not authorize serializing every effect of a mixed event; the plan's surface contract supplies that rule. Clarify that obligation in the interface before readers integrate it.

**Ancestry and starting state.** T02 baseline `4fe0fb27d0c21ee83f8d2ebe03451d258ba14a77` is the parent of implementation `3597871bc1e6122e2ff7441b4f17759bd7d70d67`; both are ancestors of records HEAD `db9e711fd277d0ffa0f4ff9f3171664ce15f192f`. HEAD matched `origin/phase15/completion`; the starting worktree was clean.

**C16-T02-F1 (Medium, 6/10): caller aliases can shadow internal aliases.** `_alias` accepts `attr` as a valid lower-case SQL identifier, but `effect_visible_sql()` also names its `EXISTS` subquery's attribution table alias `attr`. I ran a temporary diagnostic on a disposable test transaction: with an unattributed mechanical effect and a sibling mechanical effect attributed to campaign A, selecting `effect_visible_sql('attr')` from `event_effects attr` returned **true** for the unattributed row. The diagnostic failed its expected-false assertion and was removed; the checked-in implementation was not changed. SQL binds and ordinary aliases are safe, but the published alias contract does not reserve the internal names or generate collision-free ones. This violates the fail-closed per-effect rule for a valid caller input. Severity factors: exposure 1 (a later reader must choose a colliding alias; there is no current runtime caller), impact 3 (protected effect disclosure), triggerability 1 (ordinary query construction but a constrained alias choice), detection/recovery 1 (silent over-selection), blast radius 0 (a caller query/result set). Total 6/10, Medium. Resolve alias correlation/collision before T02 passes; no implementation fix was made in this review.

**Mixed-event interface requirement.** P4 correctly shows B may see a mixed event through its narrative effect while `event_shape_sql()` reports `narrative`; `effect_visible_sql()` separately evaluates a single effect, and P1 checks effect visibility. The interface documentation does not directly say that `event_visible_sql()` only controls event inclusion and must never be used to serialize all associated effects. The plan's §3.3 surface contract says effect rows are filtered individually. Keep that requirement explicit in the query interface for later consumers. This is a staged interface/documentation gap, not a current runtime disclosure, because the staging guard confirms no consumer imports it.

**Other contract and deviations.** For normal, non-colliding aliases, `ATTRIBUTED_CLASSES` feeds the SQL class set, unknown classes become false through `COALESCE`, and campaign comparisons are bound parameters and correlated to both effect and event IDs. Event visibility is no-effects OR any visible effect; full visibility is no hidden effect (including an unregistered one); world visibility ignores attributed classes; shape returns only `campaign_scoped`/`narrative`/`mixed` computed over visible effects. The SQL fragments are parenthesized and P7 checks filtering before both `LIMIT` and `count(*)`. P9 confirms AND composition only narrows. The prior-audience, knower, entity, lifecycle and branch-lineage checks remain consumers' obligations; no runtime switch occurred. **DT-1 accepted:** shape is in the plan's §3.3 contract and P4 tests it. **DT-2 accepted as a scope limit:** campaign C is a predicate caller, not a branch reader; P1/P4 do not prove parent-event lineage selection, which remains a reader obligation.

**Independent verification.** The bounded P1–P9 and staging selection `uv run pytest tests/database/test_effect_disclosure.py tests/unit/test_effect_disclosure_staged_only.py -q` passed **15 tests**. The temporary collision diagnostic is a separate, deliberate failing reproduction and is not included in that count. Focused Ruff format/check on the three T02 Python files and mypy on `effect_disclosure.py` passed. T01/T01-K schema and transaction identity evidence was reused unchanged; no compatibility or full-suite rerun was done.

**Implementation evidence and retained failures.** §10.7's first `test_effect_disclosure.py` run failed; the captured output was truncated but showed P7's `UndefinedColumn: ce.name` and P9 selected the same column. The run's pass/fail count was not captured and is not inferred here. The recorded fix changed the test to `canonical_name`; §10.7 keeps the 12-pass rerun, 60-pass targeted set, and four probe outcomes separately. Probe restoration is recorded byte-identically with SHA-256 `0f174aef91c34f9d7529f716d5ccf829b3354e7997e79db51a82d007df05c828`; probes were reviewed, not replayed. The §10.1 combined clock-cause result (383 passed/1 failed) and isolated 20-pass result remain separate and unexplained; neither was rerun. The cross-campaign belief-token exposure remains assigned to S02-T02. No full suite, broad rerun, harness work, development-database access/reset, S02 implementation, PR, cutover, drill, deployment or acceptance occurred. Review edits remain uncommitted.


### 10.9 Correction of S01-T02 finding C16-T02-F1 (Sonnet, 2026-12-04): pending Luna's confirmation

**Status.** The correction is implemented and awaits Luna's bounded re-review. **T02 and combined S01 remain CHANGES REQUIRED** until then.
- §10.8's verdicts and finding stand as recorded: C16-T02-F1, alias collision, Medium 6/10, plus the mixed-event interface requirement.
- T01 and T01-K keep PASS WITH VERIFICATION LIMITS.

**Ancestry.**
- Start: HEAD = origin = `db9e711fd277d0ffa0f4ff9f3171664ce15f192f`, with Luna's §10.8 and register edits pending.
- Those edits passed the documentation checker and `git diff --check`, and were committed unchanged as `6e63bb67c6a66aa7bf4417ed358034c2410ff024`. That commit is the **correction baseline**.
- Correction: `b24b5c549f91e587b3b3c29104162085355c9271`.

**Audit.** At the baseline every alias the fragments introduced was a fixed name:
- `r` and `k` in the class lookup, used by every fragment;
- `attr` in the attribution lookup;
- `dvx_e`, `dvx_v` (event visibility), `dfx_w` (full visibility), `dwx_e`, `dwx_n` (world) and `dsx_s`, `dsx_n` (shape).

Each correlates with the alias of the scope that encloses it: the caller's alias at the top level, or another internal alias in nested compositions. Any valid caller alias equal to one of them shadowed the reference and turned the correlation into a self-comparison. The tests below show this for all ten names, not only `attr`.

**Strategy: collision-safe derived names.** A fixed internal alias is never used.
- Every internal alias is derived from the alias it correlates with, as `<alias>__<role>` (for example `ev__vis`, then `ev__vis__attr` and `ev__vis__class__r` inside it).
- A derived name is strictly longer than the alias it extends, so it can never equal the name it references, at any nesting depth, for any valid caller alias.
- Every subquery references only its own alias and the alias it was derived from.
- Caller aliases must still be plain lower-case identifiers (unchanged), and are now capped at `MAX_ALIAS_LENGTH = 40` (`ValueError` beyond). The deepest derived suffix, `__scoped__class__k`, adds 18 characters, so derived names stay at most 58, below PostgreSQL's 63-character limit, and identifier truncation cannot make two names equal.
- Policy semantics are unchanged.

**Interface contract documented** (module docstring, plus `effect_visible_sql`, `event_visible_sql` and `event_shape_sql`)
- `event_visible_sql` permits returning the event only: its id and its event-level fields, which are the narrative part (RC7).
- Every effect row a reader returns, counts, summarizes or derives anything from must pass `effect_visible_sql` independently.
- "Any effect visible" is never permission to return a hidden sibling. Only `event_fully_visible_sql` says every effect is visible.
- The shape describes visible effects and permits returning none.

**Tests.** The new file `tests/database/test_effect_disclosure_aliases.py` runs in the per-session rolled-back transaction.
- **Luna's exact regression.** An effect aliased `attr` with no attribution, beside a sibling attributed to campaign A, is invisible to A; the sibling is visible (positive control).
- **Reference answers.** The ordinary-alias results for the six events used below are pinned to the policy:
  - one withheld-only event;
  - Luna's event, with one attributed and one unattributed effect;
  - narrative-only, mixed (narrative plus attributed knowledge), attributed-mechanical-only and empty events.

  For each, as visible, fully visible, world-visible and shape, for A and for B.
- **Equivalence across 16 aliases.** These are the 10 former internal aliases plus 6 derived-shaped names: `e__attr`, `e__class`, `ev__vis`, `ev__vis__attr`, `ev__any` and `x__`. Each gives exactly the ordinary alias's answers for the per-effect fragment over seven effects, and for the event, full, world and shape fragments over the six events, for A and B.
- **Length.** A 41-character alias is rejected with a message naming the alias; a 40-character one is accepted.

**Discrimination evidence**

| Run | Result |
|---|---|
| The new alias file against the **baseline** module (before the correction) | **12 failed, 7 passed**: Luna's regression; the equivalence case for each of the 10 former internal aliases; the length rejection. The reference answers and the 6 derived-shaped names passed. |
| The same file after the correction | 19 passed |

Restoration probes each mutate the corrected `queries/effect_disclosure.py`, run the alias file, and restore it. SHA-256 `b759a82851e54a80095c99154b98f37622ba4be682a6bf31a0122a04a1eaadfc` before and after, equal every time.

| # | Mutation | Result |
|---|---|---|
| 1 | The attribution alias fixed to `attr` again (the reviewed defect) | 2 failed: Luna's regression and the `attr` equivalence |
| 2 | The class-lookup alias fixed to `r` again | 1 failed: the `r` equivalence |
| 3 | The event-level effect aliases fixed to the former names again | 5 failed: `dvx_e`, `dvx_v`, `dfx_w`, `dwx_n`, `dsx_s` |

T02's original probes 1–4 (§10.7) were not replayed against the corrected text. P1–P9 pass unchanged.

**Runs** (per-session databases only)

| Command | Result |
|---|---|
| `uv run pytest tests/database/test_effect_disclosure.py tests/database/test_effect_disclosure_aliases.py tests/unit/test_effect_disclosure_staged_only.py tests/unit/test_campaign_state_staged_only.py -q` | 36 passed |
| `ruff format` (2 files reformatted before commit), `ruff format --check`, `ruff check`, `mypy src` (320 files), `uv lock --check`, documentation checker, `git diff --check` | clean |

**Deviations.** None. Choosing derived names over a reserved-name list is the strategy choice the correction prompt allowed. The length cap is the one new refusal, and it is for valid identifiers only.

**Limits and open items**
- Luna's bounded re-review of this correction.
- The belief-token exposure (IF-C16-8) remains assigned to S02-T02.
- DT-2's branch-lineage limit stands.
- §10.1's combined clock-cause failure stays unexplained and was not rerun.
- No S02 work, runtime integration, full suite, broad rerun, development-database access or reset, PR, cutover, recovery drill, deployment or acceptance.

### 10.10 Bounded re-review of C16-T02-F1 (Codex, 2026-12-04)

**F1 disposition: RESOLVED. T02 verdict: PASS WITH VERIFICATION LIMITS. Combined S01 verdict: PASS WITH VERIFICATION LIMITS.** The alias-correlation defect is corrected and the per-effect consumer contract is explicit. T01 and T01-K passes carry forward unchanged. Preserve C16-T02-F1's original Medium 6/10 score and §10.8 history; it is resolved by the reviewed correction, not rescored. This is not an S02 review or runtime integration.

**Ancestry and starting state.** Baseline `6e63bb67c6a66aa7bf4417ed358034c2410ff024` is the parent of correction `b24b5c549f91e587b3b3c29104162085355c9271`; both are ancestors of records HEAD `1055e9c648e0544b935df956270cab9a229617bb`. HEAD matched `origin/phase15/completion`; the starting worktree was clean.

**Alias correction.** All fragment-created SQL aliases are derived from the alias they correlate with (`<parent>__<role>`), including class and attribution subqueries nested inside event predicates. Generated names therefore remain distinct from their parent at every level, and sibling roles within each fragment are distinct. The 16 caller-alias cases cover all ten former names (`attr`, `r`, `k`, and seven event aliases) plus six generated-looking names. The exact attr regression is checked with an unattributed effect and an attributed sibling; the expected false/true answers are pinned. The six event reference cases are separately asserted against policy (withheld-only, mixed attribution, narrative-only, mixed narrative/knowledge, scoped-only, and empty), rather than relying only on equivalence to an ordinary alias. The corrected aliases match those answers for campaigns A and B across effect-visible, event-visible, fully-visible, world-visible and shape fragments.

**Length and identifier safety.** `_alias` retains its lower-case ASCII identifier allowlist and caps caller aliases at 40 characters; because accepted characters are ASCII, character and byte lengths are identical. The deepest derived suffix is `__scoped__class__k`, 18 bytes, giving a maximum generated identifier of 58 bytes. A temporary disposable-database check executed every public fragment with a 40-character alias for A and B and matched ordinary-alias answers; it directly read PostgreSQL's `max_identifier_length` as 63 and measured the longest generated identifier at 58 bytes. A 41-character caller alias is rejected; 40 is accepted. The cap is accepted as a documented API limit: it bounds generated identifiers with five bytes of headroom under the server limit and does not restrict a meaningful SQL alias use. No runtime caller exists yet.

**Per-effect contract.** The module documentation now says `event_visible_sql` authorizes the event and its event-level narrative fields only. It explicitly requires every effect row returned, counted, summarized, or used to derive values, codes, targets, families, labels or links to pass `effect_visible_sql` independently. “Any effect visible” is not permission to return a hidden sibling; only `event_fully_visible_sql` certifies every effect. Shape is computed over visible effects and permits returning none. This closes the mixed-event interface requirement from §10.8.

**Old-name mutations and restoration.** §10.9 records the pre-correction alias file against the baseline as 12 failed/7 passed: the exact regression, all ten former-name equivalence cases, and the 41-character rejection. On the correction it records 19 passed. The three correction probes recorded: restoring `attr` caused two failures; restoring class alias `r` caused one; restoring selected former event aliases (`dvx_e`, `dvx_v`, `dfx_w`, `dwx_n`, `dsx_s`) caused five. These are recorded outcomes, not an exhaustive mutant for every former name; the full baseline comparison covers every former-name test case. The recorded byte-identical restoration SHA-256 is `b759a82851e54a80095c99154b98f37622ba4be682a6bf31a0122a04a1eaadfc`. I verified the current production module has that hash and did not replay mutations.

**Independent verification.** The §10.9 bounded selection passed unchanged: `uv run pytest tests/database/test_effect_disclosure.py tests/database/test_effect_disclosure_aliases.py tests/unit/test_effect_disclosure_staged_only.py tests/unit/test_campaign_state_staged_only.py -q` — **36 passed**. Focused Ruff format/check on the module and alias test, and mypy on the module, passed. A separate temporary max-alias SQL execution across all five public fragments passed. Its first combined byte-limit diagnostic failed only because my temporary assertion compared PostgreSQL's string result `'63'` to integer `63`; after correcting that assertion, the diagnostic passed, confirming 58-byte maximum generated names and successful A/B fragment execution. The temporary test was removed. The original P1–P9/schema evidence is reused unchanged; the implementation record's first setup/test failure and unknown count, later rerun, and prior probe outcomes remain separately recorded.

**Limits retained.** Branch campaign C was tested as a predicate caller, not as a branch reader; parent-event lineage remains the responsibility of later readers (DT-2). IF-C16-8 belief-token exposure remains assigned to S02-T02. The unexplained §10.1 clock-cause failure remains separate and was not rerun. No runtime integration, S02 work, full suite, broad rerun, harness work, development-database access/reset, PR, cutover, drill, deployment or acceptance occurred. Review edits remain uncommitted.

### 10.11 S02-T01 implementation (Sonnet, 2026-12-04): ready for Luna

**Status.** Implemented and ready for Luna's review; not passed.

**Ancestry**

| Step | Commit |
|---|---|
| Start | HEAD = origin = `1055e9c648e0544b935df956270cab9a229617bb`, with Luna's §10.10 and register edits pending |
| **Baseline** | Those edits passed the documentation checker and `git diff --check` and were committed unchanged as `596c8540b246f96e3599104209fb7b1414cc9367` |
| Implementation | `374cc19cad5dd6b9717f9d1bf2ca73ef88ec7025` |

**What changed**

- **Writer helper.** `commands/_effect_attribution.record_effect_attributions(connection, *, event_id, campaign_id, actor_user_id)`, as §3.5 specifies:
  - one `INSERT … SELECT` of an `authorized_at_write` attribution for each not-yet-attributed effect of the event whose registered class is in `ATTRIBUTED_CLASSES`;
  - the campaign is the route campaign the caller passes, never the event's campaign read back;
  - `campaign_id=None` (an unscoped call) writes nothing, so A5 refuses the commit;
  - no locks; it reads only rows the transaction wrote plus the migration-owned registry.
- **Revision 160, `160_effect_authoring_rule`.** It adds the function `narrative.enforce_effect_origin_attribution()` and the constraint trigger `tr_event_effects_require_origin_attribution`.
  - The trigger is `AFTER INSERT`, `DEFERRABLE INITIALLY DEFERRED`, `FOR EACH ROW`.
  - At commit it re-reads the effect as it stands. A `campaign_mechanical` or `shared_knowledge` effect needs an event `campaign_id` and an attribution to that campaign; otherwise it raises `integrity_constraint_violation`.
  - It skips narrative effects, and skips an effect deleted later in its own transaction.
  - Comments are added; the downgrade drops the trigger and the function.
- **Acting user.** `actor_user_id` is threaded from the API (`access.user_id`) through the commands that lacked it: `character_state` (4), `encounters`, `items` (transfer, identify), `item_operations` (the `_Context`), `knowledge`, `interactions` and `ai_proposals._apply_proposal`. Foundry combat-sync passes its existing `actor_user_id`.
- **Staging guard.** The write half is lifted for `commands/_effect_attribution.py` only; the read half and the `effect_disclosure` import ban stay until S02-T02.
- **Documentation.** DATABASE_MODEL (attributions written at write, the A5 paragraph, read side still staged), `tables.md` (the head), and the `domain/effect_classes` docstring.

**Producer coverage.** These are the 25 insert sites in the 17 modules of §2.1, re-verified at the baseline; the unit guard pins this inventory.

| Module (sites) | Where the helper is called | Route campaign and user |
|---|---|---|
| `character_state` (4) | after each effect | `campaign_id`, `actor_user_id` (new kwarg; API passes `access.user_id`) |
| `character_builds` (1) | after the activation effect | `campaign_id`, `actor_user_id` |
| `encounters` (1) | after the damage effect | `campaign_id` (= `expected_campaign_id`), `actor_user_id` |
| `item_operations` (1, `_effect`) | after every effect | `ctx.campaign_id`, `ctx.actor_user_id` (set in `_begin`) |
| `items` (1 identify; transfer via `item_operations`) | after the effect | `campaign_id`, `actor_user_id` |
| `event_corrections` (1) | once for the correcting event, after the compensation loop | `campaign_id`, `actor_user_id` |
| `knowledge` (2) | once, after both effects | `campaign_id`, `actor_user_id` |
| `knowledge_runtime` (1, `_effect`) | after every effect | `campaign_id`, `actor_user_id` (required kwargs) |
| `interactions` (4) | after the discovery effect; once after the narrative check event | `expected_campaign_id`, `actor_user_id` |
| `party_members`, `quest_runtime` (1 each, `_effect`) | after every effect | `campaign_id`, `actor_user_id` |
| `travel`, `dungeon_state` (1 each, loops) | once after the loop | `campaign_id`, `actor_user_id` |
| `movement`, `quests`, `relationships` (1, 1, 2) | after each effect | `campaign_id`, user `None` (narrative only; the user is not in scope) |
| `campaign_clock` (1) | after the effect | `scope.campaign_id`, user `None` (narrative only) |

Indirect paths reach these sites:
- Foundry `combat-sync` reaches `encounters` (campaign and user required);
- the AI proposal review reaches `knowledge` (reviewer) and so does AI auto-approval (`ai_npc`, with the requesting user, and an assignment bound to the route campaign); **neither is in the §2.1 table**;
- `knowledge_runtime.reveal_knowledge_to_party` reaches `knowledge`;
- `items._transfer_item_possession_impl` reaches `item_operations`.

Narrative modules call the helper as §6.3 plans (one call per created event). It writes nothing for them.

**Acceptance tests.** All of these are new.

`tests/database/test_effect_attribution_writers.py`, 16 tests:
- **Setup.** The API cases run in the per-test rolled-back transaction. Every protected effect is checked for exactly one `authorized_at_write` attribution to the route campaign, with the acting user and its own event; every narrative effect is checked for none.
- **Commit-time check.** The fixture's teardown runs `SET CONSTRAINTS ALL IMMEDIATE`, which is the commit-time A5 check over everything the test wrote. It runs at teardown rather than between requests because the R01 statement guard refuses a session `SET` between requests (an `AuthorizationPlanViolationError` was observed).
- **W1.** Hit points, condition apply and remove, build activation, encounter damage through the route, and the item path: award (mixed: `item_ownership` unattributed), equip, unequip, damage, repair, attune, end attunement, transfer (mixed), consume and destroy.
- **W1a.**
  - `knowledge_runtime` learn, transfer, belief change (two codes), make public and reveal-to-party;
  - the AI proposal reveal through `_apply_proposal`, attributed to its reviewer;
  - item identification through the route;
  - interaction discovery through the route.
- **W2.** The clock event writes none, and the attribution count is unchanged. The ownership effects in W1 cover the mixed case.
- **W3.** Voiding a hit-point event, a build activation, an item award and a knowledge reveal: the correcting event's protected effects are attributed to the correcting campaign and user, narrative ones are not, and the original attributions are byte-for-byte unchanged.
- **W4.** These commit for real on per-session rows, with cleanup.
  - A protected effect without attribution (mechanical and knowledge) is refused at commit, and neither the event nor the effect remains.
  - A protected effect on a campaign-less event is refused.
  - An unscoped `resolve_combat_turn` with damage is refused at commit for a campaign-less **and** a campaign-owned encounter: hit points are unchanged and no turn remains.
  - A valid attributed write commits whole, and an unattributed narrative effect beside it commits.
  - A rolled-back transaction leaves no effect or attribution.
- **W5.** A replayed hit-point request returns the identical receipt and writes no effect and no attribution.

`tests/database/test_effect_authoring_rule_migration.py`, 2 tests, on a throwaway database:
- install to 159 and commit an unattributed protected effect;
- upgrade to 160: the trigger is deferrable and initially deferred; the retained effect is untouched and unattributed; a later narrative write to the same event commits;
- downgrade to 159 drops exactly the trigger and the function and keeps the effect;
- reinstall to head, and `alembic check` is clean;
- the revision is unique, follows 159, and its ID fits 32 characters.

`tests/unit/test_effect_attribution_producers.py`, 2 tests: the producer inventory equals §2.1 (17 modules, 25 sites), and every producer module calls the helper.

**Adaptations.** Each keeps its test's purpose.

1. **`tests/scenario/test_encounter_commands.py`, five tests.**
   - `test_a_damaging_combat_turn_updates_persistent_character_state`: the encounter and turn name the fixture campaign.
   - The campaign-less reparent race, the omitted-campaign provenance test, the campaign-less unscoped test and the omitted-campaign session test: the turn is a non-damaging hit. Provenance is asserted on the interaction rows, and assertions on the damage event are removed (the two `end_encounter` tests still check unscoped event provenance).
   - **Reason:** A5 refuses unscoped and campaign-less hit-point damage.
2. **`tests/scenario/test_item_commands.py`.** The fixture gains a pending campaign that every `transfer_item_possession`/`identify_item` call names (9 calls). Cleanup deletes that campaign's attributions and the campaign.
3. **`tests/scenario/test_dungeon_mechanics.py`.**
   - The fixture gains a pending campaign: hazard checks and the converse interaction belong to it, and the six resolutions with a `party_id` pass it as `expected_campaign_id`.
   - Cleanup deletes the campaign's attributions and the campaign.
4. **S01 later-transaction tests.**
   - `test_effect_attribution_transaction_identity._committed_effect`, used by three tests, and `test_effect_knowledge_attribution`'s KA2 later-transaction test now commit their earlier stamped effect with triggers bypassed and the stamp written explicitly. This matches the existing `_restored_shape_effect` precedent. Each asserts the stamp equals that transaction's identity before committing.
   - **Reason:** A5 now refuses to commit an unattributed protected effect.
5. **`test_effect_classification_schema` E7.**
   - `TRUNCATE effect_component_classes CASCADE` moves to its own test, in a clean transaction that is rolled back, with the same assertion ("is append-only").
   - **Reason:** inside a transaction that has written effects, PostgreSQL now refuses the cascade into `event_effects` itself, because of pending deferred trigger events, before any trigger runs.
6. **`tests/factories.make_event_effect`.** It gains `attribute_to_campaign_id`, which calls the same helper. This is the planned permitted adaptation; no existing caller needed it, because the factory callers' effects roll back or are narrative.

**Probes.** Run with `s02t01_probes.py` (scratchpad). Each mutates one file, runs `test_effect_attribution_writers.py` and restores the file; the SHA-256 was equal before and after every time.

| # | Mutation | Result | Restored file SHA-256 |
|---|---|---|---|
| 1 | Skip the helper in `_adjust_hit_points_impl` | 3 failed: the W1 hit-point test, W3 and W5 | `character_state.py` `91e31935237901f842ab65e789f2ea36b415a3c39d41258b352160a8ecac12ca` |
| 2 | The helper attributes to the event's campaign read back (no early return) instead of the route campaign | 1 failed: W4 unscoped encounter (the campaign-owned case committed) | `_effect_attribution.py` `31e84cee28764501958e93524fec189468465d1d797feb5c96264047419379bc` |
| 3 | A5 returns at once (rule removed, in the migration the session database is built from) | 4 failed: W4 × 2 codes, the campaign-less case, the unscoped encounter | `160_effect_authoring_rule.py` `7494f8fe8e232789d20ea49a2e6c996d07c2425d51fc11137bd541b4a0d1804a` |

Probe 2 differs from §6.3's wording ("a test-only double … caught by A2"). It mutates the production helper instead, which is the "never read back" rule this task actually relies on. A2's campaign-mismatch refusal is already covered by S01's E5 and KA2.

**Runs** (per-session or throwaway databases only)

| # | Command | Result |
|---|---|---|
| 1 | `uv run pytest` on the committing producer files (`tests/scenario/test_encounter_commands.py`, `test_foundry_sync_commands.py`, `test_item_commands.py`, `test_dungeon_mechanics.py`, `test_resolve_conditional_route_check.py`, `tests/database/test_api_character_state.py`, `test_api_encounters.py`, `test_api_items.py`, `test_api_interactions.py`, `test_knowledge_runtime_concurrency.py`, `test_character_build_concurrency.py`) before adaptation | **13 failed, 131 passed**: 5 encounter, 5 item, 3 discovery, all A5 refusals of unscoped or campaign-less protected writes (adaptations 1–3) |
| 2 | The three adapted scenario files | 47 passed |
| 3 | Targeted compatibility selection, 39 files: the §7 files the writers touch (events, explanations, corrections, item corrections, correction concurrency, summary, clock, clock cause, character sheet, narrative events, atomicity), the producers' API, concurrency and idempotency files, Foundry and conditional-route scenarios, AI objective proposals, quests, relationships, all S01 effect files, and the §2.6 inventories (`test_role_grants`, `test_schema_documentation`, `test_data_classification_schema`, `test_entity_reference_classification`, `test_persistence_tables_package`) | **6 failed, 598 passed** (247 s): E7 TRUNCATE (adaptation 5); 4 S01 later-transaction tests (adaptation 4); `test_api_clock_cause::test_an_identical_retry_replays_and_a_changed_input_conflicts` (`clock_advance_details` count 4, expected 2) |
| 4 | The three S01 files after adaptations 4–5 | 25 passed |
| 5 | `tests/database/test_api_clock_cause.py` alone (its single rerun) | 20 passed. The failure counts `narrative.clock_advance_details` globally, so other files' committed rows in the same session database change it. It is the same unexplained combined-run clock-cause class as §10.1; it was not repaired (out of scope). |
| 6 | New `test_effect_attribution_writers.py`, first run | **8 failed, 8 passed**, all test-construction errors: runtime routes addressed under `/authoring/`, a `UUID` passed to `uuid.UUID()`, the R01 guard refusing a mid-test `SET CONSTRAINTS` (moved to teardown), and the transfer response's token field. Then 15 passed and 1 failed (the token field); then 16 passed |
| 7 | New `test_effect_authoring_rule_migration.py`, first run | 1 failed, 1 passed: the test updated a recorded event, which is immutable; the later write became a narrative effect. Then 2 passed |
| 8 | Final targeted run: the two new database files, the 6 S01 effect and disclosure files, the 3 adapted scenario files, and 4 unit guards (producers, disclosure staging, registry coverage, C15 staging) | **134 passed** |
| 9 | The unit guards after the guard edit | 11 passed |
| 10 | `ruff format --check .`, `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --check` | clean |

`alembic check` on a throwaway database at head passed inside run 8 (the migration test and S01's E1).

**Deviations**

- **D-1. Revision name.** It is `160_effect_authoring_rule`, not `160_mechanical_effect_attribution`: that name is 33 characters, and `core.alembic_version.version_num` holds 32 (existing IDs top out at 32). Same number; no renumbering.
- **D-2. Indirect producers missing from §2.1.** `ai_proposals._apply_proposal` and `ai_npc`'s auto-approval reach `knowledge._reveal_knowledge_to_party_impl`. They are covered: the reviewer, or the requesting user with an assignment bound to the route campaign, is recorded.
- **D-3. Unscoped encounter turns on a campaign-owned encounter are refused too.**
  - §3.5 anticipated only campaign-less encounter damage. Because the helper never reads the event's campaign back, as §3.5 requires, an unscoped damaging turn on a campaign-owned encounter is refused at commit as well.
  - No route uses unscoped mode: the encounter route and Foundry combat-sync pass the route campaign. Only direct administrative or test calls are affected (adaptation 1).
- **D-4. Narrative modules without the user in scope** (`movement`, `quests`, `relationships`, `campaign_clock`) pass `actor_user_id=None`. They write no attribution.

**Limits and open items**

- **Resource adjustment (`current_amount`) and Foundry combat-sync have no dedicated W1 attribution assertion.** Their existing committing tests pass under A5 (`test_api_character_state` resource cases, `test_foundry_sync_commands`, `test_r01_s5d_foundry_routes`), which proves an attribution to the event's campaign exists; the acting user is not asserted there.
- **A5 fires on `INSERT` only, as planned.** An `UPDATE` that re-keys an existing effect to a protected code is not checked. No application path updates effects, and such a row has no attribution and stays withheld by the S02-T02 readers.
- **Stale comments.** Revision 159's table and function comments still say "staged … until P15-C16-S02"; correcting them needs a later revision (for example with S02-T02's reader switch).
- **Orphan attributions.** Existing committing API fixtures that clean up with `session_replication_role = replica` (for example `test_api_encounters`, `test_api_interactions`) now leave orphan attribution rows in the throwaway per-session database. No persistent store is affected.
- §10.1's unexplained clock-cause failure recurred in the combined run (run 3) and passed alone (run 5).
- IF-C16-8 remains assigned to S02-T02. DT-2's branch-lineage limit stands.
- Not done: S02-T02 or T03 work, reader or correction integration, a C15 state-table switch, campaign-build activation, full suite, broad rerun, harness work, development-database access or reset, PR, cutover, recovery drill, deployment or acceptance.

### 10.12 Bounded independent review of S02-T01 (Codex, 2026-12-04)

**Verdict: PASS WITH VERIFICATION LIMITS.** No implementation defect was found in the reviewed writer paths or revision 160 authoring trigger. The starting HEAD and `origin/phase15/completion` both equaled `3c7b310577e36f0cfc6d54b8b4fcf2bd84319504`; the worktree was clean. Baseline `596c8540b246f96e3599104209fb7b1414cc9367` is the parent of implementation `374cc19cad5dd6b9717f9d1bf2ca73ef88ec7025`, which is an ancestor of the records HEAD. No implementation file was changed.

**Writer and commit review.** The 25 inventory sites call the helper after creating effects in the same transaction, passing their checked route campaign and actor. The helper binds those caller values and does not infer campaign from the event. The API threads `access.user_id`; item-operation context preserves the route actor; corrections attribute only the compensation event, leaving the original attribution unchanged. Narrative-only producers pass no actor and receive no attribution. The two producer paths absent from the inventory were traced: AI proposal review passes `reviewer_user_id`, AI auto-approval passes the requesting user and assignment campaign, and Foundry `combat-sync` passes its authenticated actor and route campaign. The exact actor/campaign control added to the auto-approval and review tests passes. The resource-adjustment and Foundry committing tests previously relied only on revision 160's successful commit to establish attribution presence; review added exact checks for the `current_amount`/`current_hit_points` effects, route campaign, `authorized_at_write`, and expected user. The new controls are test-only review edits.

Revision 160 checks every inserted effect at transaction commit in its final state; narrative classes pass, protected effects require a non-NULL event campaign and attribution to that campaign, and an effect removed in the same transaction is skipped. The migration is insert-only and leaves historical effects untouched. The W4 cases use actual transaction commit/rollback; the W1 fixture's teardown executes `SET CONSTRAINTS ALL IMMEDIATE` after its last request, so the deferred checks execute and any failure propagates as a pytest teardown error. It supplements rather than replaces W4 real-commit evidence. Writer and migration tests, route actor controls, replay, and the producer/staging guards passed in the bounded runs below. Existing T01/T01-K schema, privilege, metadata, transaction-identity, and compatibility evidence was reused unchanged.

**Deviations and adaptations.** D-1 is accepted: the migration ID is `160_effect_authoring_rule` because the proposed name exceeds Alembic's 32-character version column. D-2 is accepted as a missing inventory entry, with the indirect AI paths traced and the actual auto-approval/review actor attribution asserted in the added controls. D-3 is accepted: direct unscoped damage on a campaign-owned encounter is refused because the helper must not infer the route campaign; routed encounter and Foundry calls are scoped. D-4 is accepted: narrative producers have no actor in scope and create no protected effect. The six recorded test/factory adaptations preserve their scope: non-damaging encounter replacements continue to assert interaction provenance while campaign-scoped damaging behavior is covered by the dedicated encounter/Foundry cases; fixture campaigns allow adapted item/dungeon writes to satisfy the real route contract; trigger-bypassed stamped fixtures are explicitly historical-shape evidence, not supported-writer evidence; the clean-transaction registry test still checks append-only refusal; and the permitted factory option uses the production helper. No adaptation weakens the tested authoring rule.

The probe restoration evidence is intact: current SHA-256 values for `character_state.py`, `_effect_attribution.py`, and `160_effect_authoring_rule.py` match the three recorded restored hashes. The event-campaign mismatch probe's implementation mutation differs from the planned test-double probe, but directly tests the requirement not to read campaign from the event; the independent S01 E5/KA2 checks cover A2 mismatch refusal.

**Orphan cleanup assessment.** The noted API fixture cleanups use `session_replication_role = replica`, which disables FK cleanup and can leave attribution rows after deleting their fixture effects/campaigns in the disposable session database. The attribution rows have UUID-keyed effects; reviewed assertions target a specific event/effect, while W2/W5 count comparisons take before/after snapshots, so stable orphan rows cannot satisfy those assertions or alter their deltas. Migration probes use separate throwaway databases. This is repeatable fixture residue but did not invalidate this evidence or create observed cross-test interference; no general cleanup change was made.

**Independent verification.** On PowerShell from the repository root:

| Selection | Result |
|---|---|
| Writer, revision-160 migration, resource API and Foundry files | `uv run pytest tests/database/test_effect_attribution_writers.py tests/database/test_effect_authoring_rule_migration.py tests/database/test_api_character_state.py tests/scenario/test_foundry_sync_commands.py` — **58 passed** |
| Adapted encounter, item and dungeon scenarios plus AI auto-approval/review | `uv run pytest tests/scenario/test_encounter_commands.py tests/scenario/test_item_commands.py tests/scenario/test_dungeon_mechanics.py tests/database/test_ai_npc.py::test_public_reveal_is_auto_approved_and_applied tests/database/test_ai_npc.py::test_secret_reveal_requires_approval_and_review_applies_it` — **49 passed** |
| Attribution producer inventory and disclosure staging guards | **6 passed** |
| AI actor/campaign controls after addition | the two focused AI cases — **2 passed** |
| Ruff format/check on the three edited test files and diff whitespace check | clean (the AI test file is tracked CRLF; `core.whitespace=cr-at-eol` was used for `git diff --check`) |

The earlier implementation run's **134-pass** result and historical failures remain separate. The combined compatibility run's unexplained clock-cause failure and isolated 20-pass run are preserved; this review neither repeats nor attributes that failure. Probe mutations were not replayed. Orphan residue, absence of a dedicated independent application-role privilege rerun, and reuse of prior S01 schema/privilege checks are verification limits. No full suite, broad rerun, harness work, development-database access/reset, S02-T02/T03, PR, cutover, recovery drill, deployment or acceptance occurred. Review edits remain uncommitted.

### 10.13 S02-T02 implementation (Sonnet, 2026-12-04): ready for Luna

**Status.** Implemented and ready for Luna's review; not passed.

**Ancestry**

| Step | Commit |
|---|---|
| Start | HEAD = origin = `3c7b310577e36f0cfc6d54b8b4fcf2bd84319504`, with Luna's §10.12, the register row and her three test additions pending |
| **Baseline** | Committed unchanged as `bf89100f185ff32aad94e43d5d7a288a4cf5de5b` after checks (below) |
| Implementation | `bc328bbdfba5acd26dfeab5ee5678a99b8759018` |

**Baseline check.** The pending diff matched the reported review scope:
- plan §10.12 and the S02-T01 register row;
- exact attribution assertions added to `test_api_character_state.py` (resource adjustment), `test_foundry_sync_commands.py` (combat sync) and `test_ai_npc.py` (auto-approval and review).

The checks were:
- those three files' focused cases: **42 passed**;
- Ruff format and check on them;
- the documentation checker;
- `git diff --check` with `core.whitespace=cr-at-eol`.

Luna's register row contains literal `?` characters where `§` and `–` were expected ("plan ?10.12"); it was preserved unchanged.

**Per-consumer coverage.** Each reader embeds the S01-T02 fragments for its route campaign inside its own statement, before `LIMIT`, keyset paging and `count(*)`. Each row below names the test that covers it.

| Consumer (§2.2–§2.3) | Change | Covered by |
|---|---|---|
| Summary recent events (`queries/summary`) | `event_visible_sql` in the WHERE before `LIMIT` | V1, V3, V4 (probe 2) |
| Session activity (`queries/session`) | `event_visible_sql` | V14 |
| Session travel (`queries/session_travel`) | `effect_visible_sql` on every `current_location_id` effect; campaign from the visibility bundle | the explanation travel path; existing session-travel tests |
| World Explorer search and counts (`_VISIBLE_ENTITIES_SQL`, `_search_params`) | `event_visible_sql` in the event branch; the campaign comes from `CharacterVisibility.campaign_id`, which the API sets to `access.campaign_id` | V1, V3, V4, V11 (probe 1) |
| World Explorer event detail (`get_event_view`) | `event_visible_sql`: the existing 404 | V1, V3, V11 |
| Discoverability (`_entity_discoverable_expr`, `discoverable_entity_ids` and `_names`, `all_participants_discoverable_sql`) | `event_visible_sql` in the event branch | V12 (probe 6) |
| Relationship participants (`list_world_relationships`, `queries/character_relationships`), knowledge `source_event_id` redaction (`api/knowledge`), explanation names | No code change; all go through discoverability and its parameter builder | V12 (`source_event_id`); relationships by the shared builder (no dedicated relationship case) |
| Explanations (`queries/event_explanations`) | Events filtered by `event_visible_sql`; effects by `effect_visible_sql` (family, subject, party, build, time); relation targets the campaign can't see are omitted (RC9); `_event_refs` is filtered; `advance_origin` counts only world-visible causes, and is `None` when the only causes are hidden (RC8) | V5 ×2 (probe 3), the V2 subject test |
| GM event view (`queries/event_authoring`) | Takes the route campaign: `event_visible_sql` (404); effects through `effect_visible_sql`; correction, correcting and replacement links to invisible events become `null` | V1, V2, V3, V11, V13 (probe 5) |
| Clock causes (`ELIGIBLE_CAUSE_FROM_SQL`: picker and command eligibility) | `event_visible_sql` AND `event_world_visible_sql`, so "visible to C and not campaign-scoped-only" | V6 |
| Branch points (`queries/timelines.list_branch_points`, `commands/timelines._resolve_existing_branch_point`) | `event_world_visible_sql` on `effective_events` | V7 |
| Grant event targets (`access_grants._validate_resource_grant_target`, `access_grant_plans._validate_grant_target`) | An invisible event raises `TargetNotInCampaignWorldError`; a visible campaign-less event stays a valid target | V8 |
| Build resolution (`queries/character_build_resolution`, callers `character_sheet` and `character_builds`, the sheet API) | Required `campaign_id`; steps 2 and 3 use `effect_visible_sql` (RC10) | V9 (probe 4) |
| Knowledge readers | Unchanged, apart from redaction through discoverability (V12) | V11 (shared content still readable by B) |

**Branch lineage preserved.**
- `effective_events()` still bounds ancestry for build resolution and branch points. The origin filter is added on top of it, never in place of it. V9 runs on a real branch; the adapted lineage tests in `test_query_character_sheet` and `test_api_character_builds` pass.
- `_effective_history_bounds`, which places a "latest" branch point, is deliberately not filtered. It discloses no event, and filtering it would cut hidden later history out of a "latest" branch.

**Hidden history.** Retained-shape effects (no attribution, NULL stamp, including an unregistered code) are withheld from every audience, A's GM included: V3 and V15 for mechanical, knowledge and unregistered codes, alone, campaign-less and mixed.

**IF-C16-8 (belief tokens).** The exact surface is `GET /campaigns/{campaign_id}/knowledge/{knowledge_item_id}/audience`: a `canon.edit` read whose `knowers[].last_event_id` is the concurrency token for `POST …/knowledge/knowers/{entity_knowledge_id}/belief`.
- **Remaining exposure.** It can name another campaign's knowledge event id. It carries no content.
- **Every other surface answers that id as a missing event.** V11 asserts both: B's audience row still carries the token, and the same event is absent and 404 everywhere else for B.
- **No widening.** The exception is documented in ACCESS_CONTROL §3ae and the `effect_disclosure` docstring as not permitting any other event content or metadata.
- **Other ids.** The G1–G3 state tokens (IF-C16-5) are unchanged, as planned.

**API shapes.** No route, payload, status or error code changed. The GM view's `correction` (already nullable) is `null` when its correcting event is invisible, so that response stays valid.

**Docs.** ACCESS_CONTROL §3ae (new), the CHARACTER_SHEET §2.1 RC10 paragraph, a portal-behavior §5.4 note, play-and-integrations notes (event view, summary), DATABASE_MODEL (readers switched, guard retired), and the `effect_disclosure` module docstring. ENTITY_LIFECYCLE corrections belong to S02-T03.

**Staging guard.** `tests/unit/test_effect_disclosure_staged_only.py` was deleted: its write half was lifted in S02-T01 and its read half now (plan §3.8).

**Regressions written before integration.** `tests/database/test_event_origin_visibility.py`, 17 tests:
- V1, V2, V13;
- V3/V15 × 3 codes;
- V4;
- V5 × 2;
- V6, V7, V8, V9, V11, V12, V14;
- the V2 explanation-subject test.

Setup and pre-integration results:
- **Setup.** Campaigns A and B share one timeline (B has its own GM), and V9 adds a branch campaign. Attributed effects use the production helper. Retained-shape effects are written with triggers bypassed for the one statement, the real shape of a pre-159 row; this was needed because the authoring harness flushes deferred constraints after every request.
- **First run before integration: 15 failed, 1 passed.** Each failure was a disclosure (B saw A's events and effects, history was visible, or links leaked) or V9's missing `campaign_id` parameter.
- **Test-side problems in that run:** an `event_causes` UPDATE refused as append-only, and post-response 500s. The 500s were the harness's per-request `SET CONSTRAINTS … IMMEDIATE` refusing my unattributed seeds, diagnosed with a temporary, uncommitted traceback spy.
- **After fixing both, 16 failed, 1 passed.** The pass was a family check that could not discriminate; I replaced it with the subject-leak test, which also failed before integration (17 failed in total).
- **After integration, 16 passed and V12 failed for both campaigns.** That was test construction: the GM's `known` view returns the canonical projection. V12 now uses `character_private`. Then 17 passed.

**Adaptations.** Each keeps its test's purpose.
1. **`tests/database/test_query_character_sheet.py`.** All 24 calls pass the new required `campaign_id`: `None` where no event matters. The two event-lineage tests (the parent change after the branch, and multi-level cutoffs) record their activations for a pending campaign, attribute them, and read as that campaign. The plan permits attributing seeded effects.
2. **`tests/database/test_api_character_builds.py::test_a_branch_made_before_a_later_activation…`.** Both resolutions read as the campaign that recorded the activations.
3. **`tests/database/test_setup_phase13c_dev_data.py`.** Two calls pass `campaign_id=None` (local state row, step 1).

**Probes.** Run with `s02t02_probes.py` (scratchpad). Each mutates one reader, runs the regression file and restores the file; the SHA-256 was equal every time.

| # | Mutation | Result | Restored file SHA-256 |
|---|---|---|---|
| 1 | Remove the event predicate from World Explorer counts only | 1 failed: V4 (counts ≠ rows) | `world_explorer.py` `9d7c866d3e0cef1c175ed02bb073c292328c71905c949473d7f7dbcad97ceeb6` |
| 2 | Summary filter applied after `LIMIT` | 1 failed: V4 | `summary.py` `b4b2968dca08b12cd867a5c387e54895b7b0460a745c72a3675593878876ac6b` |
| 3 | Hidden relation rendered `unavailable` | 1 failed: V5 relations | `event_explanations.py` `db0f57f6797dfbac1e99d1ae066e77da8f6f8a47b5b6e8de4c85440c3d3e74fd` |
| 4 | Campaign filter dropped from branch build resolution | 1 failed: V9 | `character_build_resolution.py` `23d3926a8cecc80a98876497cb57217eefad1e8de8e4709782723b4537d53194` |
| 5 | GM view lists every effect of a visible event | 5 failed: V2, V13, V3/V15 × 3 | `event_authoring.py` `18bdce1713169d77b9aedd90099ae9bd95cdf47bbb56d7c4a91736c961cdd94d` |
| 6 | Event predicate removed from discoverability | 1 failed: V12 | `world_explorer.py` (same hash as probe 1) |

Probes 1–4 are §6.4's; 5–6 are added for this task's per-effect and link rules. Probe 1 is narrower than §6.4 expects: V1's count assertion did not fail, because V1 compares B's count before and after A's event and both read the same mutated query. V4's counts-equal-rows check caught it.

**Runs** (per-session databases only)

| # | Command | Result |
|---|---|---|
| 1 | Baseline checks (above) | 42 passed; clean |
| 2–5 | `test_event_origin_visibility.py`, pre- and post-integration iterations (above) | 15/1 → 16/1 → 17 failed → 16/1 → **17 passed** |
| 6 | `test_query_character_sheet.py` after adaptation | 26 passed |
| 7 | Targeted compatibility selection: 41 `tests/database` files covering every reader and §7 file (`test_api_access_grants`, `test_api_campaign_clock`, `test_api_character_builds`, `test_api_character_sheet`, `test_api_characters`, `test_api_clock_cause`, `test_api_event_corrections`, `test_api_event_explanations`, `test_api_events`, `test_api_item_corrections`, `test_api_knowledge*` ×5, `test_api_relationships`, `test_api_relationships_query`, `test_api_routes_travel`, `test_api_session*` ×7, `test_api_summary`, `test_api_timelines`, `test_api_world_explorer`, `test_effect_attribution_writers`, `test_effect_disclosure`, `test_effect_disclosure_aliases`, `test_event_correction_concurrency`, `test_event_origin_visibility`, `test_event_state_atomicity`, `test_narrative_events`, `test_query_character_sheet`, `test_resource_grant_concurrency`, `test_resource_grant_target_column`, `test_setup_phase13c_dev_data`, `test_timeline_branch_commands`, `test_timeline_branch_event`, `test_world_explorer_canon_visibility`), plus `test_r01_s5d_foundry_routes.py` and the `tests/unit` layer (route manifests, count pins, the C15 staging guard, producer inventory) | **2978 passed, 1 failed** (600 s). The failure is `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`. |
| 8 | That unit test alone (its single rerun) | Failed identically. Cause: the local `.env` adds a `trycloudflare.com` origin that the test does not expect. Environmental and unrelated: C16 touches no configuration. Not repaired; `.env` untouched. |
| 9 | Probes 1–6 | All discriminate; all restored (above) |
| 10 | `test_event_origin_visibility.py` after a Ruff reformat of the V12 line | 17 passed |
| 11 | `ruff format --check .`, `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --cached --check` (`cr-at-eol`) | clean |

**Deviations**

- **D-1. GM-view correction links.** When the correcting event is invisible, the whole `correction` is `null`, because its `correcting_event_id` field is non-null in the response shape. `corrects_event_id` and `replacement_event_id` are nulled individually. This is RC9 applied without a shape change.
- **D-2. `_effective_history_bounds` is unfiltered.** The reasons are above (no disclosure; lineage preserved).
- **D-3. Two consumer tests added beyond §6.4.** The explanation-subject leak test (the subject came from the first targeted effect, which could be hidden) and probes 5–6.
- **D-4. The route campaign travels in `CharacterVisibility.campaign_id`** for World Explorer, discoverability and session travel; no new field was added. A world-level reader without a campaign (`api/world_canon`) binds NULL, so its events are world-visible only.

**Limits and open items**

- **RC10 consequence.** A branch campaign no longer inherits a build that another campaign activated by event on the parent timeline: it falls back to an administrative baseline or reads no active build. This is planned and transitional (P15-C17), and documented in CHARACTER_SHEET §2.1.
- **No dedicated relationship-list case.** Relationship participants are covered by the shared discoverability expression and parameter builder, which probe 6 shows V12 discriminates; there is no relationship-list event case.
- **Portal component tests were not run.** No portal code changed, and API shapes are unchanged.
- **V10** rests on the 41-file compatibility run.
- Revision 159's "staged" comments still need a later revision.
- §10.1's clock-cause class did not recur in this run.
- Not done: S02-T03 correction-route changes, a C15 state-family switch, campaign-build activation, full suite, broad rerun, harness work, development-database access or reset, PR, cutover, recovery drill, deployment or acceptance.

### 10.14 Bounded independent review of S02-T02 (Codex, 2026-12-04)

**Verdict: CHANGES REQUIRED.** Most inventoried disclosure readers and targeted regressions passed review, but two contract questions remain unresolved: `latest` branch creation leaks a sort-key boundary derived from hidden campaign history, and the documented IF-C16-8 exception has no separate owner acceptance of cross-campaign event-ID exposure. The S02-T01 and T01-K passes carry forward; no concrete writer/schema regression was found.

**Starting state and ancestry.** The review began at `1fb34f4e035eefa40d1bd1ba353c0b19f81217a0`, equal to `origin/phase15/completion`, with a clean worktree. Baseline `bf89100f185ff32aad94e43d5d7a288a4cf5de5b` is the parent of implementation `bc328bbdfba5acd26dfeab5ee5678a99b8759018`, which is an ancestor of records HEAD. Review-only additions are limited to two database test files and this plan/register; production paths were not modified.

**Consumer review.** The inventoried summary, session/travel, World Explorer, explanations, event detail/GM view, clock-cause, branch-point, grant-target, build-resolution, relationship, and knowledge surfaces were traced. Campaign-scoped event/effect predicates are composed into SQL before pagination and counts. Existing audience, knower, entity, lifecycle, and effective-branch-lineage conditions remain in force. Mixed-event disclosure separates event visibility from per-effect serialization; hidden siblings and their derived names, subjects, values, counts, explanations, and links are filtered. Unknown/unattributed protected effects remain withheld, including for GMs. Event grant targets map hidden and missing events to the same error. Cause/branch-point selection requires world-visible events. Relationship-list source tracing found the shared discoverability gate and route campaign; a focused endpoint control confirms a relationship with a campaign-invisible event participant is suppressed for that campaign.

**Build and branch behavior.** RC10 resolution is bound to the requesting campaign and filters effect-derived builds; NULL campaign does not resolve attributed effects. The approved administrative baseline fallback remains available, and an event in another campaign does not supply the requesting campaign's build. Effective-event ancestry/cutoffs remain applied. V9 and the targeted real-branch/build compatibility cases passed.

**`latest` derived-boundary finding.** `_effective_history_bounds` chooses the maximum sort key from all effective events, then creates a caller-labelled world time at the next key. The endpoint does not return the hidden event UUID, time UUID, or name, and branch-point listing correctly omits the hidden event. However, a focused API control seeded a visible narrative event at sort key 100 and a different-campaign, campaign-only mechanical event at 900. The list returned only the visible point, while `latest` branch detail returned the new point with sort key 901. This reveals an ordering/chronology bound derived from hidden history. It does not reveal the event's content or exact identity, but it fails to establish that unfiltered latest selection cannot disclose hidden event metadata. The reason for preserving an unfiltered bound (continuing beyond all parent history) is documented; whether this derived key is permitted under the visibility contract needs explicit resolution. The added reproduction is review evidence, not a production change.

**IF-C16-8 disposition.** The only cross-campaign belief token occurrence found is `knowers[].last_event_id` in `GET /campaigns/{campaign_id}/knowledge/{knowledge_item_id}/audience`. This endpoint requires GM/canon-edit authority and returns the UUID as the optimistic concurrency value for belief updates; the field is narrow and does not include event content, name, time, or other event metadata. Follow-up event readers in the other campaign withhold the event (including GM view). A concurrency token is needed to reject stale updates, but the raw event UUID is not demonstrated to be necessary; an opaque version token could serve that purpose. Amendment K approves campaign-local knowledge attribution, while plan/access-control documentation labels this token an exception. I found no separate owner decision accepting residual cross-campaign identifier exposure. Therefore the mechanism is narrowly contained, but policy acceptance of the exposed identifier remains unresolved; documentation alone is not treated as owner acceptance.

**Other response shapes and limits.** Hidden correction event references become `null`; the existing nullable response property remains present and agrees with `EventCorrectionInfo | null` in the portal type and its non-null UI check. The focused API correction file passed. No portal code changed, so portal component tests were not run. Source and endpoint evidence cover relationship lists. Existing branch-lineage behavior is preserved. Earlier S01 identity/schema/writer checks were reused.

**Verification.** On PowerShell at repository root, the V1–V15 and compatibility selection recorded in the review passed **49 tests**; the added relationship endpoint control passed **1 test**; the final focused event-origin, correction API, and latest-boundary selection passed **33 tests**. Ruff check and format checks on the two edited tests and `git diff --check` passed. The latest-boundary test establishes the 901/900/100 behavior above. The five reader-file SHA-256 restoration values recorded with the six implementation probes were independently checked and match. Probe mutations were not replayed. These checks are targeted and do not replace the implementation's broader recorded run.

The implementation's historical broad selection remains **2978 passed, 1 failed** at `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`; the recorded single rerun also failed due the local `.env` adding a `trycloudflare.com` origin. Earlier setup failures remain historical and were not rerun. No cause is assigned to unrelated failures beyond the recorded environment evidence. No full suite, broad rerun, harness work, development-database access/reset, S02-T03, PR, cutover, recovery drill, deployment, or acceptance occurred. Review edits are uncommitted.

### 10.15 Owner decisions on the §10.14 findings (Opus, 2026-12-04)

**Starting state.** HEAD `0888629cf5602190f8b548be563db217caf09929`, equal to `origin/phase15/completion`, clean. That commit preserves Luna's §10.14 review, her two review-only tests and her register punctuation fix exactly as she left them.

**Decisions recorded** (owner, 2026-12-04; full text and bounds in [§4.5](#45-owner-decisions-od-c16-2-and-od-c16-3-bounded-disclosure-exceptions-2026-12-04)):
- **OD-C16-2.** `latest` branching may use the entire shared timeline, hidden history included; its synthetic `sort_key` may expose a chronology bound derived from that history. No hidden event id, name, time id, effect or content is authorized.
- **OD-C16-3.** The GM-authorized knowledge-audience endpoint may return a raw cross-campaign event UUID solely as `knowers[].last_event_id`, for belief concurrency. It grants no event access and authorizes no other metadata. The opaque-token replacement is the separate follow-up [belief-token](work-register.md#belief-token), not a Phase 15 prerequisite.

**History kept.** §10.14 stays as written, with its CHANGES REQUIRED verdict and both observed exposures (the 901 key derived from a hidden event at 900; the raw id in `knowers[].last_event_id`). These decisions bound and accept those exposures; they do not reclassify them as non-disclosures. S02-T02 is not passed by this record: it awaits Luna's bounded contract-conformance re-review.

**Tests reconciled with the approved boundaries** (test-only; no production code, endpoint authority or response shape changed):
- `tests/database/test_api_timelines.py`: Luna's latest-boundary control is renamed `test_latest_branch_exposes_only_the_approved_chronology_bound` and cites OD-C16-2. It keeps every original assertion (listing shows only the visible point; the new point's key is 901) and adds the forbidden side: the response and detail carry no hidden subject name or effect component, besides the hidden event id, time id and event name it already checked.
- `tests/database/test_event_origin_visibility.py` (V11): the belief-token assertion cites OD-C16-3 and now also proves containment: A's event id occurs exactly once in B's audience response, as that knower's `last_event_id`, and B's GM view of the event stays the 404. Luna's relationship-participant control is unchanged.

**Documentation:** [ACCESS_CONTROL](../api/ACCESS_CONTROL.md) (branch points; the knowledge exception), [ENTITY_LIFECYCLE](../ENTITY_LIFECYCLE.md) (`latest`), the register (S02-T02, C16, the new `belief-token` record).

**Verification.** Only the two reconciled tests were run, as the owner directed (no broad run): `uv run pytest tests/database/test_api_timelines.py::test_latest_branch_exposes_only_the_approved_chronology_bound tests/database/test_event_origin_visibility.py::test_v11_a_knowledge_only_event_of_a_is_absent_for_b_while_the_knowledge_stays_shared -q`: **2 passed** on the first run (one existing Starlette/httpx deprecation warning). `ruff check` and `ruff format --check` on both files, `git diff --check` and the documentation checker: clean.

**Next.** Luna's bounded contract-conformance re-review of S02-T02 against §4.5. S02-T03 stays stopped until that review is recorded. No database access or reset, PR, cutover or acceptance.

### 10.16 Bounded contract-conformance re-review of S02-T02 (Codex, 2026-12-04)

**Verdict: PASS.** The two disclosures recorded as findings in §10.14 conform to the explicit limits now approved by OD-C16-2 and OD-C16-3 in §4.5. No additional disclosure or production change was found. The historical §10.14 **CHANGES REQUIRED** verdict and its observations remain unchanged; this re-review records that the owner decisions resolve those contract questions within their stated bounds.

**Starting state and record integrity.** HEAD and `origin/phase15/completion` were both `501994a5770602277fae9be2577375b8904beda5`; the starting worktree was clean. Review commit `0888629cf5602190f8b548be563db217caf09929` is an ancestor, and the owner decision commit `501994a5770602277fae9be2577375b8904beda5` directly follows it. §10.14 and the two recorded disclosures remain intact. Commit `501994a5` changes the C16 plan, API/lifecycle documentation, register, and reconciled tests only; no production path changed.

**OD-C16-2: latest chronology bound.** The `latest` endpoint returns a synthetic branch point whose `sort_key` follows the parent's whole effective history; that is the only approved disclosure. The reconciled test `test_latest_branch_exposes_only_the_approved_chronology_bound` asserts the visible event at 100, hidden campaign-only event at 900, and returned point at 901. It also asserts that branch listing contains only the visible world time and that neither response nor timeline detail includes the hidden event UUID, its world-time UUID, event name, subject name, or effect component. Source tracing confirms the timeline response projects branch-point fields (world-time id, label, sort key) and does not serialize event/effect rows. The hidden boundary is therefore the one intentional chronology inference, not a hidden event or time reference.

Branch-point listing applies `event_world_visible_sql` inside the effective-event query. `_resolve_existing_branch_point` applies the same predicate and refuses a hidden time with the existing generic invalid-point error. The V7 test proves visible narrative times are listed/accepted and campaign-only or retained-shape times are neither listed nor accepted. OD-C16-2 explicitly preserves these world-visible-only rules.

**OD-C16-3: belief concurrency token.** The API's knowledge-audience route remains guarded by its existing `_Edit` (`canon.edit`) dependency. The query returns the shared knower row's `last_event_id`; API serialization puts it only in `knowers[].last_event_id`. The belief-change route consumes it as the expected concurrency value. The reconciled V11 test asserts the cross-campaign event UUID occurs exactly once in the full audience response, in that field, and that the other campaign's knowledge-only event is absent from search/summary and returns 404 from direct detail and GM event reads. The knowledge content remains shared as intended. V12 separately covers `source_event_id` redaction. Source tracing found no other API field or endpoint that returns this hidden campaign-only event UUID. This conclusion is scoped to readers of a hidden campaign-only event: a mixed event may be visible through its narrative portion, with protected sibling effects filtered, as V13 asserts.

The raw UUID does not grant event access and no other event metadata is returned by the audience route. The opaque `belief-token` remains an open, nonblocking follow-up and is not a Phase 15 prerequisite, as specified by OD-C16-3 and the work register.

**Scores and dispositions.** The two §10.14 observations remain real approved exposures, not “no disclosure” findings. On the issue rubric, the chronology-bound exposure scores **3/10 (Low):** supported-path exposure 1 (a world timeline manager choosing `latest`), impact 1 (a bounded ordering threshold only), triggerability 1 (a deliberate branch operation), detection/recovery 0, blast radius 0; **accepted within OD-C16-2's exact boundary**, with no further correction required. The raw UUID token scores **3/10 (Low):** supported-path exposure 1 (the GM-authorized shared-knowledge audience read), impact 1 (an identifier without event access/content), triggerability 1 (a deliberate audience read), detection/recovery 0, blast radius 0; **accepted within OD-C16-3's exact boundary**. Replacing it with an opaque token remains a separate nonblocking follow-up. No new finding is open from this bounded review.

**Verification.** In PowerShell from the repository root, the two reconciled tests (`test_latest_branch_exposes_only_the_approved_chronology_bound` and V11) plus V7 branch-point validation and V13 mixed-event filtering passed: **4 passed**, with one existing Starlette/httpx deprecation warning. The reconciled test assertions were reviewed directly. No broad suite or database reset was run; test fixtures use the existing disposable per-test database setup. This review does not reopen the historical 2,978-pass/1-config-failure result or probe outcomes in §10.14. S02-T01 and T01-K passes carry forward. No S02-T03, PR, merge, cutover, deployment, or acceptance occurred. The dated review record and register update are committed and pushed; no production files are part of the review change.

### 10.17 S02-T03 implementation (Sonnet, 2026-12-04): T03 and combined S02 ready for Luna

**Status.** S02-T03 is implemented, and T03 plus combined S02 are ready for Luna's review; neither is passed.

**Ancestry**

| Step | Commit |
|---|---|
| Baseline | `e2922698a32bfacceedf430dc3077681cb14725d`. HEAD equalled `origin/phase15/completion` and the worktree was clean. It records §10.14 (S02-T02 CHANGES REQUIRED), §4.5 and §10.15 (OD-C16-2, OD-C16-3) and §10.16 (S02-T02 PASS). |
| Implementation | `135f778fd6ba7fbac6ed10353aab22de61f91861` |

One active writer throughout.

**The gate** (`commands/event_corrections._locked_event`, used by `assess_event` for the preview and by `_apply` for void and correct)
1. The event row is located on the route timeline. For void and correct it is locked `FOR UPDATE OF e`, the unchanged lock order after the operation scope.
2. Then `event_fully_visible_sql` is evaluated for the route campaign, which is now a required `campaign_id` on `assess_event`. The preview route passes `access.campaign_id`; `_apply` passes the authorized `campaign_id`.
3. Only a fully visible event goes on to the status, type, name and effect reads, the reversibility assessment and the 409s.
4. Otherwise the existing `EventNotFoundError` is raised. That is the API's `NotFoundError`, the same response as a missing id, and nothing is written.

**Rules that follow from the gate**
- **Full visibility.** Every effect must be visible to the route campaign, so every mechanical or knowledge effect needs that campaign's attribution. A mixed event seen through its narrative sibling alone is refused (probe 2).
- **Knowledge.** A knowledge event is correctable only by the campaign its knowledge effects are attributed to: X7, Amendment K.
- **Withheld effects.** An event with any withheld effect (unattributed history or an unregistered code) is refused to everyone, the origin campaign's GM included: X2.
- **Narrative-only events.** These remain fully visible and stay correctable by any campaign on the timeline, as before. This is the authorized control.

**Unchanged by the gate**
- **Post-wait judgement.** The gate runs after the row lock, so a void that waited judges the state it acts on. Attributions are immutable (A4) and the registry changes only by migration, so nothing the gate reads can change before commit. Status re-reads after the wait are unchanged.
- **Ordering, replay and audit.** Authorization, lock order and the R01 final check are untouched. Idempotent replay still returns the stored receipt before the command runs. Audit rows are still written in the request transaction, and only on success.
- **Attribution.** Compensating mechanical and knowledge effects are still attributed by S02-T01's helper to the correcting campaign and acting user, and the originals are untouched: X3, X7.

**OD-C16-2/3 unchanged.** No branch or knowledge-audience code was touched. The two bounded exceptions stay exactly as approved.

**X cases.** The new file `tests/database/test_event_origin_corrections.py` has 10 tests. It reuses the A/B fixture of `test_event_origin_visibility`, and retained-shape effects are seeded with triggers bypassed, as in T02.

| Case | What it checks |
|---|---|
| X1 | B's preview, void and correct of A's mechanical-only and mixed events give exactly the missing-event answers (status and body, correlation id aside) and change nothing durable: status, corrections, events, effects, attributions and audit counts. A still reaches the preview. |
| X1/X5 | A's voided HP event answers A's second void with 409 `event_already_corrected` and B with the 404, never the 409. |
| X2 × 3 codes | Mechanical, knowledge and unregistered retained effects, alone and beside a narrative effect: 404 to A's GM and to B, with nothing durable. |
| X3 | B is refused first; then A voids its real item award. The correcting event's mechanical compensations are attributed to A and A's GM, `item_ownership` gets none, and the original attributions are unchanged. |
| X4 | A's award after an equip is still 409 `correction_not_reversible`, with nothing durable. |
| X7 | B is refused on A's knowledge-only learning and on a narrative-plus-knowledge event. A voids its learning: the shared `entity_knowledge` row is removed, and the compensating `knowledge_learned` effect is attributed to A. |
| Controls | A previews B's narrative-only event (200). A replayed void returns the identical receipt, and nothing more is written. |

X6 (lock order) is carried by the existing `test_event_correction_concurrency.py` in the compatibility run.

**Written before the gate.** The implementation edits were made first, then stashed so the tests were written and run against the baseline; they were restored only after that run. **Baseline run: 7 failed, 3 passed.**
- The failures were X1, X1/X5, X2 × 3, X3 and X7: each got the 200 diagnostics or the 409 instead of the 404.
- The passes were X4, the narrative-only control and replay, as expected.
- Gate restored: **10 passed**.

**Probes.** Run with `s02t03_probes.py` (scratchpad), on `commands/event_corrections.py`. The restored SHA-256 was `bebd477129eba9ca61ddad9379efd0fca263422131687a58f70e239dd3f55a98`, equal before and after both probes.

| # | Mutation | Result |
|---|---|---|
| 1 | A 409 status check placed ahead of the gate | 1 failed: X1/X5 (B got the 409) |
| 2 | Gate on `event_visible_sql` instead of full visibility | 6 failed: X1, X2 × 3, X3 (B reached the void), X7 |

**Runs** (per-session databases only)

| # | Command | Result |
|---|---|---|
| 1 | `test_event_origin_corrections.py` at the baseline (implementation stashed) | 7 failed, 3 passed; then a Ruff F811 fix (the shared fixture name) |
| 2 | The same with the gate | 10 passed |
| 3 | Targeted run: the new file; `test_event_origin_visibility`, `test_api_event_corrections`, `test_api_item_corrections`, `test_event_correction_concurrency`, `test_api_knowledge_runtime`, `test_knowledge_runtime_concurrency`, `test_api_event_explanations`, `test_api_campaign_clock`, `test_api_clock_cause`, `test_api_dungeon_authoring`, `test_api_organization_members`, `test_api_quest_runtime`, `test_api_sessions_query`, `test_api_world_explorer`, `test_control_assignment_clock_routes`, `test_r01_s4_operation_routes`, `test_r01_s4b_routes`, `test_effect_attribution_writers`, `test_effect_disclosure`, `test_effect_disclosure_aliases`, `test_api_timelines`; `tests/scenario/test_phase15_completion_flow.py`; unit `test_r01_authorization_structure`, `test_r01_pending_call_sites`, `test_effect_attribution_producers`, `test_effect_registry_coverage`, `test_campaign_state_staged_only` | **467 passed, 1 failed** (601 s): `test_api_clock_cause::test_an_identical_retry_replays_and_a_changed_input_conflicts` (`details` count 8, expected 2) |
| 4 | `test_api_clock_cause.py` alone (its single rerun) | 20 passed. The combined-run failure's cause is not established. Although this test counts `narrative.clock_advance_details` over the session database, that alone does not identify why the combined result differed. Not repaired (out of scope). |
| 5 | Probes 1–2 | Both discriminate; restored |
| 6 | `ruff format --check .`, `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --cached --check` (`cr-at-eol`) | clean |

**Adaptations.** None. No existing test needed a change; every correction route caller is a test of the routes.

**Deviations**
- **D-1. The gate is a separate statement after the row lock**, not a predicate inside the locking `SELECT`. This keeps §3.6's order (lock, then visibility check, then diagnostics). A hidden event's row is therefore locked briefly before the refusal rolls the transaction back. That is the same as a refused missing-status check today, and is invisible to the caller.
- **D-2. The X cases have no separate concurrency test of a void racing a new write.** X6 relies on the existing concurrency file passing unchanged, as §6.5 states. The gate itself reads only immutable inputs after the lock.

**Docs.** ENTITY_LIFECYCLE §8.2 (the origin-aware corrections paragraph), ACCESS_CONTROL §3ae (corrections and tests), the play-and-integrations event-corrections note, and the `effect_disclosure` module docstring.

**Combined S02** (T01 §10.11/§10.12 PASS WITH VERIFICATION LIMITS; T02 §10.13/§10.14/§10.16 PASS; T03 here)
- **Writers.** Every producer attributes its protected effects to the route campaign, and revision 160 refuses unattributed protected effects at commit.
- **Readers.** Every inventoried reader applies the disclosure rule in SQL. The only exceptions are OD-C16-2 (the `latest` chronology bound) and OD-C16-3 (`knowers[].last_event_id`).
- **Corrections.** These are now gated by full visibility before any diagnostic.
- **Still open for the checkpoint:** g4-live (§8.3) and the single C16 PR with exact-head CI. The opaque belief token stays the nonblocking `belief-token` follow-up.

**Limits**
- The clock-cause combined-run failure remains unexplained; its assertion counts the whole session database, but the failure source was not established. It is recorded, not fixed.
- Revision 159's "staged" comments still need a later revision.
- RC10's branch-build consequence stands (transitional, until C17).
- Portal component tests were not run, as no portal code changed.
- Not done: a C15 state-family switch, campaign-build activation, full suite, broad rerun, harness work, development-database access or reset, PR, live cutover, recovery drill, deployment or acceptance.

### 10.18 Bounded independent review of S02-T03 and combined S02 (Codex, 2026-12-04)

**T03 verdict: PASS WITH VERIFICATION LIMITS. Combined S02 verdict: PASS WITH VERIFICATION LIMITS.** The post-lock full-visibility gate, correction outcomes, compensating attributions, replay and atomicity pass the targeted review. No concrete implementation defect was found. Earlier T01 and T02 passes carry forward. The current grouped selection had one whole-table count failure that passed when its API test file was run alone; its cause is not established. The historical 467-pass/1-failure selection and isolated clock-file result remain separate.

**Starting state and ancestry.** HEAD and `origin/phase15/completion` both equaled `a103ada175c73deeea776c79aa08850f51451213`; the worktree was clean. Baseline `e2922698a32bfacceedf430dc3077681cb14725d` is the parent of implementation `135f778fd6ba7fbac6ed10353aab22de61f91861`, which is an ancestor of records HEAD. The implementation changes the two correction paths, disclosure documentation and the X test file; no database revision, C15 state family, branch/latest code or knowledge-audience code changed.

**Gate and response behavior.** Preview, void and correct resolve the target on the route timeline and require full visibility for the route campaign before returning status, type, name, effect details, reversibility, or any state-specific 409. Void/correct take the event row `FOR UPDATE` before the separate visibility statement; preview passes `lock=False` and remains an unlocked, read-only advisory. Hidden targets raise the existing `EventNotFoundError`, mapped to the same 404 body as missing targets. The X1/X2/X5/X7 comparisons cover mechanical, mixed, knowledge-only, withheld, unregistered, already-voided and already-corrected cases, ignoring only the per-request correlation ID. A narrative sibling does not authorize a correction when any protected sibling is hidden. Fully visible narrative-only events remain correctable across campaigns.

**Lock and fact stability.** For void/correct, the locked event row serializes status changes and protects the immutable recorded-event fields used by correction. The recorded-event trigger permits only the supported status transition; correction rows have a unique corrected-event link, an UPDATE-refusal trigger, and a deferred status/link constraint, with no supported runtime delete path. The effect-class registry is append-only/migration-managed and attributions are append-only (apart from the authorizing-user `ON DELETE SET NULL` rule). The A3 stamp trigger also prevents changing effect transaction/cluster stamps.

`narrative.event_effects` is not fully append-only at the database level: its original schema allows updates for the `application_status` lifecycle, and revision 159 freezes the transaction stamps but not every effect column. I found no supported runtime update/delete path for event effects; current producers insert effects in the same transaction as the event and attribution. `application_status` does not participate in the visibility predicate. Thus the gate facts (effect classification and attribution) remain stable across supported application paths, but this review does not claim protection against direct privileged SQL or unsupported future effect mutation. A future supported path that changes `target_component`, `event_id` or attribution-relevant fields must re-establish this guarantee.

**Hidden-row locking observation.** A hidden existing target passed to void/correct reaches the row-lock statement before the gate. It may wait behind a concurrent same-event operation; if it obtains the lock first, it holds it through the visibility query, then raises 404 and the request transaction rolls back. That can briefly serialize a same-event authorized operation and can affect response latency under contention. It does not change the hidden/missing status or body, does not return status/effect diagnostics, and creates no durable write. The endpoint transaction dependency rolls back on the refusal and releases the lock before sending the response. Existing correction concurrency tests exercise the same row-lock serialization for real corrections. No separate timing probe was added: the lock ordering is explicit in §3.6, and this review does not claim that timing is identical to a nonexistent target. This is a bounded, nonblocking concurrency observation (issue rubric: **3/10 Low**: constrained authenticated path 1, short single-event delay 1, requires same-row contention 1, recovery 0, blast radius 0); it does not violate the specified status/body equivalence.

**Correction integrity and combined S02.** Authorization is checked in the existing campaign operation scope. Successful corrections use the same transaction for the correction event, compensating effects, append-only correction link, status transition and audit rows. The attribution helper stamps new protected compensating effects to the authorized route campaign/actor; original effect attributions remain unchanged. Idempotency replay returns the stored receipt before re-entering the command; no second correction is written. X3/X7 exercise mechanical/item and shared-knowledge correction, including reversal of shared knowledge state. T02 readers still hide campaign-only events, with mixed events retaining only their visible narrative effects. OD-C16-2's `latest` chronology bound and OD-C16-3's `knowers[].last_event_id` audience token remain unchanged and within their approved bounds; the opaque belief token stays a nonblocking follow-up.

**Test chronology and verification.** The implementation record accurately states that code was drafted first, stashed, then the X tests were run on the baseline: **7 failed, 3 passed** (the three controls passed); after the fixture-name Ruff F811 correction and gate restoration, the new file passed **10 tests**. The two probes distinguish the early-409 path (X1/X5 fail) and event-visible-vs-fully-visible gate (six X failures). The current `commands/event_corrections.py` SHA-256 is `bebd477129eba9ca61ddad9379efd0fca263422131687a58f70e239dd3f55a98`, matching the recorded before/after restoration hash. Probes were not replayed.

On PowerShell, the targeted selection of X corrections, correction concurrency, event correction and item correction APIs, origin visibility, disclosure predicates, attribution writers, and knowledge concurrency produced **81 passed, 1 failed**. The failure was `test_replay_returns_the_same_receipt_and_one_correction`, whose whole-table `narrative.event_corrections` count was 2 rather than 1. The affected `test_api_event_corrections.py` file then passed alone: **14 passed**. This does not establish the cause of the grouped failure. Ruff check/format, the documentation checker and `git diff --check` passed.

The implementation's separately recorded compatibility selection remains **467 passed, 1 failed** at `test_api_clock_cause::test_an_identical_retry_replays_and_a_changed_input_conflicts`; its separately recorded isolated `test_api_clock_cause.py` run remains **20 passed**. The assertion counts details over the session database, but that fact alone does not establish the combined failure's cause. Neither historical run was repeated or replaced by this review. No full suite, broad rerun, harness work, development-database access/reset, PR, live cutover, recovery drill, deployment or acceptance occurred.

**g4-live timing.** The operational g4-live record and synthetic recovery check remain pending after the C16 PR merges and before any G1–G3 activation/switch merges. This is not an additional pre-PR gate. The review does not claim the recovery check has occurred.

### 10.19 C16 checkpoint readiness and the checks CI omits (Sonnet, 2026-12-04)

**Ancestry.**
- **Start.** HEAD = origin = `a103ada175c73deeea776c79aa08850f51451213`, with Luna's §10.18 review and register edits pending. They were confirmed to be review records only: §10.18, her rewording of two §10.17 lines (the clock-cause cause is not established), and the C16, S02 and S02-T03 register rows. They were checked with the documentation checker and `git diff --check`, and committed unchanged as `5837889196edc3c74ebb06650273886b6ffaa907`.
- **PR base.** `main` at `a8e3911ef461c23a879be57affa293f3ea96aadc` (the C15 merge), which is also the merge base. The range has 29 commits and 90 files before this record.

**Readiness.** No current requirement blocks opening the C16 checkpoint PR.

Slice verdicts:
- **S01-T01: PASS WITH VERIFICATION LIMITS** ([§10.2](#102-s01-t01-independent-review-codex-2026-12-04), [§10.4](#104-bounded-re-review-of-c16-t01-f1-codex-2026-12-04)). C16-T01-F1 (Medium 6/10, timestamp identity) was resolved by the xid8 plus cluster-identifier stamp. Its score and history are preserved.
- **S01-T01-K: PASS WITH VERIFICATION LIMITS** ([§10.6](#106-bounded-independent-review-of-s01-t01-k-codex-2026-12-04)).
- **S01-T02 and combined S01: PASS WITH VERIFICATION LIMITS** ([§10.10](#1010-bounded-re-review-of-c16-t02-f1-codex-2026-12-04)). C16-T02-F1 (Medium 6/10, alias collision) was resolved by derived, length-capped aliases. Its score and history are preserved.
- **S02-T01: PASS WITH VERIFICATION LIMITS** ([§10.12](#1012-bounded-independent-review-of-s02-t01-codex-2026-12-04)). D-1 to D-4 were accepted, including the revision name `160_effect_authoring_rule`, chosen because the planned name exceeds Alembic's 32 characters.
- **S02-T02: CHANGES REQUIRED, then PASS** ([§10.14](#1014-bounded-independent-review-of-s02-t02-codex-2026-12-04), [§10.16](#1016-bounded-contract-conformance-re-review-of-s02-t02-codex-2026-12-04)). The §10.14 verdict and its two observed exposures remain as written. They are resolved by owner decisions, not reclassified.
- **S02-T03 and combined S02: PASS WITH VERIFICATION LIMITS** ([§10.18](#1018-bounded-independent-review-of-s02-t03-and-combined-s02-codex-2026-12-04)).

Owner decisions, all recorded:
- **OD-C16-1 option (a)** (Amendment K, [§4.4](#44-amendment-k-od-c16-1-decided-option-a-owner-2026-12-04)). Knowledge effects need origin attribution; knowledge content stays shared.
- **OD-C16-2** ([§4.5](#45-owner-decisions-od-c16-2-and-od-c16-3-bounded-disclosure-exceptions-2026-12-04)). A `latest` branch point's `sort_key` follows the whole effective history, hidden events included, and may expose that chronology bound. It never exposes a hidden event's id, name, world-time id, effects or content. Listing and existing-point validation stay world-visible only. Accepted at 3/10 Low.
- **OD-C16-3** (§4.5). The GM-authorized knowledge audience may return a raw cross-campaign event id solely as `knowers[].last_event_id`, for belief concurrency. It grants no event access and no other metadata. The opaque-token replacement is the open, nonblocking [belief-token](work-register.md#belief-token) follow-up, not a Phase 15 prerequisite. Accepted at 3/10 Low.

Preserved observation:
- **Hidden-row contention latency, 3/10 Low** (§10.18). A void or correct of a hidden existing event takes the row lock before the visibility gate. It can briefly serialize a concurrent same-event operation and affect response latency under contention.
- It does not change the hidden-versus-missing status or body, returns no diagnostics, and writes nothing.
- Timing equivalence with a nonexistent target is **not** claimed.

**Separate failed grouped runs and isolated passes.** Each failed grouped run is kept separately from its isolated pass, and in none is the cause established:

| Record | Grouped run | Isolated run |
|---|---|---|
| §10.1 | 383 passed / 1 failed (clock cause) | 20 passed |
| §10.11 | 598 passed / 6 failed: 5 adaptations, plus the clock-cause test | Clock-cause file 20 passed |
| §10.13 | 2978 passed / 1 failed: `test_config`, failed identically on rerun. The local `.env` holds an extra origin, but the cause is otherwise not established. | — |
| §10.17 | 467 passed / 1 failed (clock cause) | 20 passed |
| §10.18 | 81 passed / 1 failed (`test_replay_returns_the_same_receipt_and_one_correction`) | `test_api_event_corrections.py` 14 passed |

**What C16 does and does not do.**
- **It does:**
  - revisions 159 (registry, `NOT VALID` foreign key, attribution table, A1–A4, the transaction stamp) and 160 (the deferred authoring rule);
  - `authorized_at_write` attribution of mechanical and knowledge effects by every producer;
  - disclosure filtering on every inventoried reader;
  - the full-visibility correction gate.
- **It does not:**
  - backfill, attribute or infer any historical effect: they stay withheld (A-1);
  - switch any C15 state family (the staging guard is unchanged);
  - lift the block on campaign-build activation.
- **g4-live and its synthetic recovery check (§8.3)** are post-merge obligations. They are required before any G1–G3 activation or switch merges, and are not pre-PR gates. Neither has occurred.

**Checks CI omits** ([DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification); §7), at `58378891`. Its code is identical to the reviewed `a103ada1`/`135f778f` code:
- **Documentation checker:** clean.
- **`uv lock --check`:** clean (54 packages).
- **`git diff --check` over the PR range** (`a8e3911e..HEAD`):
  - Without `cr-at-eol`, it flags 33 added lines of `tests/database/test_ai_npc.py`, Luna's review-only assertions in `bf89100f`. The flagged "trailing whitespace" is only the CR of CRLF line endings: that blob was already all-CRLF at the base (425 of 425 lines) and remains so (458 of 458), with no other trailing whitespace.
  - With `core.whitespace=cr-at-eol` (as §10.12 used): clean.
- **Coverage of changed modules**, measured over targeted evidence only, with no unit-suite or full-suite run:
  - **Method.** A transient `uv run --with coverage` overlay (`--branch --source=src/dnd_ai`), with no lockfile or environment change, and coverage data kept outside the repository.
  - **The run.** 45 files, the union of the reviewed targeted sets:
    - every C16 database file (schema, migrations, identity, knowledge attribution, the disclosure predicate and aliases, writers, the authoring rule, reader and correction regressions);
    - the producer and reader API files they rely on (character state, AI, knowledge runtime, travel, quests and quest runtime, dungeon authoring, organization members, party members, movement, relationship authoring, AI objective proposals, the character sheet and builds, timelines, the clock, interactions, encounters, items, access grants and grant targets, World Explorer, summary, sessions, session travel, explanations, relationships);
    - four scenario files (Foundry sync, encounters, items, dungeon);
    - two unit guards.
    - **Result: 763 passed**, none failed, one existing Starlette/httpx deprecation warning.
  - **Changed `src` modules (47): 93.4% of statements combined** (5534 of 5924). The lowest is `commands/access_grants` at 49.3%, from functions C16 did not change.
  - **Changed-statement coverage: 188 of 191.** The three uncovered changed statements are:
    1. **`commands/access_grant_plans.py:1590`:** the hidden-event refusal in the R01 plan path's grant-target validator. V8 drives the `access_grants` twin, not this path.
    2. **`persistence/tables/narrative.py:40`:** the `XID8` type's `get_col_spec`, which runs only when DDL is compiled. The migration tests and `alembic check` cover the column.
    3. **`queries/event_authoring.py:199`:** the GM view's `correction = null` when the correcting event is invisible. No test seeds that case.

    These are recorded as gaps; no test was added at checkpoint time.
  - **Not measured.** Revisions 159 and 160 run in `alembic` subprocesses outside the coverage process; their evidence is the reviewed migration tests. No portal code changed.
  - **No numeric threshold binds this merge.** The values are recorded for the owner, not claimed as a pass.
- Reviewed implementation evidence is reused unchanged. No local full suite, broad duplicate run, harness work or additional review was done.

**Not done:** development-database access or reset, cutover, recovery drill, deployment, owner acceptance. The PR is opened as a draft. Merging needs complete passing CI on its exact head and the owner's merge. The final CI result is reported with the PR, not recorded by a further commit.

### 10.20 PR #86 CI failure and the R01 deferred-trigger correction (Sonnet, 2026-12-04)

**The failed run (preserved).**
- **PR:** draft [#86](https://github.com/NemesisGhost/dnd_ai/pull/86), head `54440143ab900919f83fd5d2939405b73f3bcad3`, base `main` at `a8e3911ef461c23a879be57affa293f3ea96aadc`.
- **CI run `47438824408`** (`pull_request`, attempt 1) **failed**. The shard 4/8 checkout log shows the synthetic merge it tested: `39a3da6268feb65e258b873aef47f9cb4905edf9` ("Merge 54440143… into a8e3911e…").
- **Jobs:** 14 of 15 passed (lint and type check, migrations, portal, Foundry, image and compose smoke, named volume, shards 1–3 and 5–8). **Shard 4/8 failed: 1 failed, 1499 passed.** The failing test was `tests/database/test_r01_s0_probes.py::test_the_only_deferrable_constraint_is_the_reservation_campaign_fk_and_the_deferred_triggers_are_pinned`.
- **No rerun.** The failure is deterministic and was reproduced locally: the only difference was the extra pinned element `("narrative.event_effects", "tr_event_effects_require_origin_attribution")`.
- **Evidence gap.** No C16 implementation or review run included `test_r01_s0_probes.py`.

**Inspection of revision 160 against the R01 contract.** The contract is ACCESS_CONTROL "The authorization instant" (R-D1): the final check is the last statement before COMMIT, and deferred constraint triggers run at COMMIT after it, as an accepted residual. The function `narrative.enforce_effect_origin_attribution()` was inspected in the migration source and as installed (`pg_get_functiondef`). Its body:
- **Writes nothing.** It has no INSERT, UPDATE, DELETE, TRUNCATE or MERGE. It only `RAISE`s, which aborts the commit.
- **Takes no row or advisory lock.** It has no `FOR UPDATE`/`SHARE`/`KEY SHARE`, no `LOCK TABLE` and no `pg_advisory*`. Its four plain SELECTs take only the `AccessShareLock` relation lock every SELECT takes. That is not a row lock, and it conflicts only with `ACCESS EXCLUSIVE`, which is DDL.
- **Calls no function and runs no dynamic SQL** (`EXECUTE`, `PERFORM`).
- **Reads exactly five relations, none an authority source.** None is among the 34 `AUTHORITY_READER_TABLES`.

| Relation | What the trigger reads | Why it is stable |
|---|---|---|
| `narrative.event_effects` | The row being checked | The transaction's own insert; its stamp is frozen |
| `campaign.effect_component_classes`, `campaign.effect_classes` | The effect's class | Append-only, changed only by migration |
| `narrative.events` | `campaign_id` | Immutable (`tr_events_enforce_immutable`, revision 080; recorded-event content is frozen by revision 065) |
| `campaign.event_effect_attributions` | The effect's attribution | Append-only |

- **It cannot invalidate the final-check ordering.** It changes no input of the final check and waits on no row the final check did not account for. It only refuses an invalid effect, and a refusal rolls back the whole transaction, as any other constraint does.
- **Precedent.** It is the same class as the existing non-locking `ctr_events_status_has_correction` (revision 124), not the eight `FOR UPDATE` retention triggers.

**No R01 contract conflict; test-only correction** (`a28f09f4339c7077ece4dd8ab40baafb66d64b4a`, from baseline `54440143`; no production or schema change). In `tests/database/test_r01_s0_probes.py`:
1. **`EXPECTED_DEFERRED_CONSTRAINT_TRIGGERS`** gains the exact trigger (eleven entries). Exact-set equality, the single deferrable-FK assertion and the no-deferrable-but-immediate assertion are unchanged. The docstring now says eleven: eight retention triggers and three non-locking integrity checks.
2. **New `DEFERRED_INTEGRITY_CHECK_TRIGGERS`.** It holds `ctr_events_status_has_correction`, `tr_character_player_profiles_has_version` and the new trigger, and is a strict subset of the deferred pin.
3. **The dependent post-write-family test** is renamed from `test_the_post_write_families_write_no_deferred_trigger_table_but_events` to `test_the_post_write_families_write_only_the_deferred_integrity_check_tables`. From the current route manifest:
   - it expects `{narrative.event_effects, narrative.events}` for `operation_scope` (31 routes write effects) and `route_capability_only` (12);
   - every deferred trigger those tables carry must be in `DEFERRED_INTEGRITY_CHECK_TRIGGERS`;
   - that set must be disjoint from the lock-taking pin;
   - the retention-trigger assertion for `access_management` is unchanged.

   Its "DOES NOT ESTABLISH" now names the static trace's blind spot: the attribution helper's insert into `campaign.event_effect_attributions` is not traced, and that table has no deferred trigger.
4. **`EXPECTED_LOCK_TAKING_TRIGGERS` is unchanged.** The textual lock scan finds no lock construct in the new function, so the inventory did not change; the pin's CI pass and probes 1–2 below confirm it.

**Focused evidence.** The new file `tests/database/test_effect_authoring_rule_r01.py` has 4 tests.
- **Structural** (catalog and function text, nothing executed):
  - The trigger is a constraint trigger: `AFTER INSERT`, `FOR EACH ROW`, `DEFERRABLE INITIALLY DEFERRED`, on that function.
  - The function body, with comments and string literals stripped, has no write, lock construct, `EXECUTE` or `PERFORM`.
  - It names exactly the five relations, none an authority source.
- **Behavioral** (the trigger fired with `SET CONSTRAINTS … IMMEDIATE` in a disposable transaction, then rolled back):
  - A valid attributed effect passes, and firing it adds no advisory lock, comparing keyed `pg_locks` entries before and after. The seeding statements' subtype guards already hold some advisory locks.
  - After firing, a second session can still lock, `NOWAIT`, the pre-existing rows the trigger read: the `campaign_mechanical` class row `FOR UPDATE`, and the registry row `FOR NO KEY UPDATE`, because the insert's own FK check already holds `KEY SHARE` there. The other rows it reads are the transaction's own new rows, invisible to other sessions.
  - A missing attribution is refused.
  - Atomic refusal at a real COMMIT stays the W4 evidence in `test_effect_attribution_writers.py`, which was run.
- **A first draft of the lock check was vacuous.** It looked for new relation-lock modes after firing, but the seeding statements already held every mode, so nothing could appear. It was replaced before committing and is not claimed as evidence.

**Probes.** Each mutated one file, ran both test files, and restored the file with its SHA-256 equal.

| # | Mutation | Result | Restored file SHA-256 |
|---|---|---|---|
| 1 | Revision 160 locks the class row it reads (`FOR SHARE OF c`) | 3 failed: the structural and behavioral tests here, and R01's `test_lock_taking_triggers_are_exactly_the_pinned_set` | `160_effect_authoring_rule.py` `7494f8fe8e232789d20ea49a2e6c996d07c2425d51fc11137bd541b4a0d1804a`, the same as recorded in S02-T01 |
| 2 | Revision 160 takes `pg_advisory_xact_lock` | The same 3 tests failed | Same file and hash |
| 3 | The pin omits the new trigger | 2 failed: the deferred-pin test (the CI failure) and the post-write-family test | `test_r01_s0_probes.py` `a2bf0fb0c66d16cdbcab6c5fbd53217c283d94a25f6b5665d0dc6a6b2068f4f5` |

**Runs** (per-session databases only)

| Command | Result |
|---|---|
| `test_r01_s0_probes.py` (complete) plus `test_effect_authoring_rule_r01.py` | 22 passed |
| The above, plus `test_effect_attribution_writers.py` (W1–W5, W4 real commits) and `test_effect_authoring_rule_migration.py`, plus unit `test_r01_route_manifest`, `test_r01_authorization_structure`, `test_r01_o2_structure`, `test_r01_pending_call_sites`, `test_effect_attribution_producers` | **82 passed** |
| `ruff format --check .`, `ruff check .`, `mypy src` (321 files), `uv lock --check`, the documentation checker, `git diff --cached --check` (plain and `cr-at-eol`) | clean |

**Limits.**
- The lock evidence covers row and advisory locks at firing. Relation-lock modes rest on the structural scan.
- No contention-timing evidence.
- The route manifest's static trace does not see the attribution helper's write.
- The old run `47438824408` stays failed and was not rerun. The push of `a28f09f4` triggers a new PR run, whose result is reported with this correction, not recorded by a further commit.

**Not done:** merge, development-database access or reset, cutover, recovery drill, deployment, acceptance.

### 10.21 Bounded review of PR #86's R01 deferred-trigger compatibility correction (Codex, 2026-12-04)

**Review scope and ancestry.** The starting worktree was clean. `HEAD` and `origin/phase15/completion` both equaled `e0098bb5d8642428db62fda593cd80ac9bb28511`. Correction `a28f09f4339c7077ece4dd8ab40baafb66d64b4a` directly follows baseline `54440143ab900919f83fd5d2939405b73f3bcad3` and is an ancestor of the records HEAD. It changes only `tests/database/test_r01_s0_probes.py` and adds `tests/database/test_effect_authoring_rule_r01.py`; production and schema files are unchanged.

**Findings and verdict.** **PASS WITH VERIFICATION LIMITS.** No actionable rubric finding. The exact deferred-trigger set is pinned at eleven, and exact-set catalog equality means an unlisted future trigger cannot be silently exempted by the integrity-check classification. The sole deferrable FK and the initially-immediate-trigger prohibition remain asserted. The manifest-based post-write assertion pins the actual reached trigger tables (`narrative.events` and `narrative.event_effects`) for the two families that reach them, restricts their triggers to the explicit three-member integrity set, and keeps that set disjoint from the independent lock-taking inventory. The access-management retention assertion remains intact.

Revision 160's function checks only the effect, its class registry, its immutable event campaign and append-only attribution. The source and installed-function-text assertions exclude writes, row/advisory lock constructs, dynamic SQL and calls; no authority source is read. Plain SELECTs do acquire PostgreSQL relation-level `AccessShareLock`; this review makes no claim that they acquire no locks whatsoever. The structural scan is textual and does not prove arbitrary indirect calls or dynamic SQL, but the function has no such call path in the inspected body.

The valid attributed-effect path explicitly fires the deferred trigger and confirms no advisory-lock delta. Its second connection issues `NOWAIT` row-lock probes against the static `campaign_mechanical` class and `current_hit_points` registry rows: the valid fixture's effect creation uses that registry code, and the 159 seed defines both rows. Thus the probes target existing rows and would conflict with a new trigger-added lock (the registry probe accounts for the insert's existing `KEY SHARE`). The missing-attribution path is refused. Actual COMMIT-time refusal and rollback remain independently covered by W4; two W4 commit cases plus the migration round-trip tests were run here.

The three recorded mutations discriminate the new protections: class-row `FOR SHARE` and advisory-lock mutations fail the structural/behavioral and lock-inventory checks; omitting the trigger from the deferred pin fails both the exact pin and family check. The discarded relation-lock-delta probe remains explicitly vacuous history, not evidence. Restoration hashes recorded for the mutation targets match the current files: migration `160_effect_authoring_rule.py` `7494f8fe…1804a`; probe file `test_r01_s0_probes.py` `a2bf0fb0…8f4f5`.

**Independent verification.** `uv run pytest tests/database/test_r01_s0_probes.py tests/database/test_effect_authoring_rule_r01.py`, the two W4 commit-refusal cases, and `tests/database/test_effect_authoring_rule_migration.py`: **27 passed** (one existing Starlette deprecation warning). The initial selector attempt used a nonexistent W4 test name and collected no tests; it was corrected before the successful run. No broad suite or CI run was started. Run `47438824408` remains failed as recorded in §10.20; this review does not establish the cause of that original CI environment beyond the recorded deterministic pin mismatch. No contention-timing test was run, and the three mutations were reviewed from their recorded outcomes/restoration evidence rather than replayed.

**Not done:** production changes, CI rerun, broad suite, harness work, development-database access/reset, merge, cutover, recovery drill, deployment or acceptance. Review edits are uncommitted.

### 10.22 PR #86 merge verification (Codex, 2026-12-05)

**Merge identity.** PR #86 merged to `main` as `f803e0a450cf948c8b3bc70d269a7adfb04b456e`, with parents `a8e3911ef461c23a879be57affa293f3ea96aadc` and reviewed PR head `10aae59a33d8f818ed22a2faa9a0610871ce5fb6`. The reviewed head is also the recorded synthetic tested merge input `38a51263a6c01ef7c001a12052d1b637e88e8ea7`; the actual merge tree is the PR head integrated on the recorded base. Local `phase15/completion` was advanced by fast-forward from that verified main merge; no merge commit was created locally.

**CI.** Exact-head PR run `47477459218` attempt 2 succeeded (14 jobs); its attempt 1 had a portal focus assertion failure. Main push run `47481077263` initially failed one portal UI assertion (6,063 passed, one failed); the failed portal job was rerun once and the run completed successfully. Earlier failed run `47438824408` remains part of the review history and is not erased by these later passes.

**Limits.** This verifies merge identity and successful main push CI after the recorded rerun. It does not establish the required g4-live recovery exercise, campaign-family activation, deployment, or owner acceptance. Those remain outstanding; G1–G3 must not activate before g4-live passes.

### 10.23 g4-live synthetic recovery verification (Codex, 2026-12-05)

**Verdict: PASS.** The required synthetic recovery drill was completed after merge and before any G1–G3 work. Full sanitized API snapshots, request receipts and recovery results are retained in [the evidence package](evidence/g4-live-2026-12-05/README.md). The previously run 57 event-visibility/effect passes and 11 revision-159 transaction-identity passes were reused without reruns.

**Baseline, code and isolation.** Starting `HEAD` and `origin/phase15/completion` both equalled `7c338989ea311ca282b7444c84fdd9a8a6827e97`; `.g4-live-ids.json` was the only pre-existing untracked path. Runtime source SHA: merged commit `f803e0a450cf948c8b3bc70d269a7adfb04b456e`; `src/` and `database/` are identical at the requested baseline. The source project was `g4live-api-20261205084630-47cedd3c` (API `127.0.0.1:18117`, private DB port, isolated volume). The fresh destination was `g4live-restore-20261205-c74c2d91` (API `127.0.0.1:18118`, private DB port, separate volume and generated credentials). An earlier empty setup project `g4live-20261205084049-d6357afb` was also identified as drill-owned. The concurrently running `dnd_ai` project and port 5433 were not used. Both databases ran PostgreSQL 18.4 and were at revision `160_effect_authoring_rule`.

**Request recovery and disposition.** No retained script or log contained the original refused `session_narrative` request. Its exact payload, response body and correlation ID are unrecoverable; the earlier 400 remains historical. A separate reproduction of the described `POST /campaigns/{A}/events` request (session_narrative, valid world time, synthetic name/details/cause fields, no `session_id`) returned HTTP 400, `validation_failed`, message `The request could not be processed.` Its complete payload and response are in [the reproduction receipt](evidence/g4-live-2026-12-05/refused-session-narrative-reproduction.json). The API contract and `test_api_session_play.py` show that a narrative log entry requires creating and starting a campaign session, then writing through `/sessions/{session_id}/log`. This was invalid drill setup; no production defect was demonstrated. A and B narrative events were created through that supported sequence.

Client/setup failures remain separate: HTTPS against the plain HTTP API port failed TLS before reaching the app; using HTTP with a secure `__Host-` cookie initially omitted the cookie and returned 401. The corrected request used HTTP with the configured HTTPS Origin and the synthetic cookie header. An early B-actor matrix attempt returned 404, but retained no body; `/auth/session` and a clean matrix capture then confirmed B GM search, counts and summary all return 200. The cause of the first capture is undetermined. An unnecessary attempt to add a second GM role to B's campaign-owner membership returned 409 without changing state. Read-only metadata query mistakes and a scratch matrix output-path mistake are listed in the evidence README. No failure was used as acceptance evidence or erased.

**Synthetic contents and visibility.** A and B share a timeline. A has API-created attributed HP, condition, mixed item-award and party-knowledge effects; session narratives were created for A and B. A's GM sees item-award components `inventory_entries.location`, `item_ownership` and `item_state`; B's GM sees only `item_ownership`. One retained-shape `current_hit_points` effect was inserted on a synthetic A `other` event without attribution or transaction/cluster stamp. The INSERT ran under `SET ROLE migration_owner`; a superuser set `session_replication_role=replica` for that statement only and restored `origin` before commit. The row represents historical data and was neither attributed nor converted.

Before backup, A GM saw 7 events, B GM saw 4, and A player saw 7. A's HP, condition and knowledge-only events were absent from B. The retained-shape event was absent from search/counts; A and B GM reads and correction previews returned 404. Player world detail returned 404 and player GM/correction routes returned 403. The complete pre-backup matrix includes IDs, counts, summaries, event details/links, GM effect components and correction answers: [before backup](evidence/g4-live-2026-12-05/visibility-before-backup.json).

**Backup, restore and verification.** The supported recovery tool completed `backup` and fresh `restore --mode fresh --confirm-drop --confirm-restore`. Source dump SHA-256: `3F3257D833B2AD6A3430EFC190DAFD7871F24970DBCE122A078865613CB5BF55`. Restore preflight verified the named destination, unpublished DB port, readable archive, migration image and migration URL target. A destination-only `app_read_write` password was set using `set-role-password`; no credential is retained in the evidence. The tool's remaining missing-password warnings concern unused login roles; `app_read_write` passed.

`database_recovery.py verify` returned **OVERALL: PASS**, including roles/ownership, extensions, 245 domain tables and current head 160. Custom read-only checks all passed: registry 35 rows (8 mechanical, 17 narrative, 10 knowledge), six restored attributions, the registry FK present `NOT VALID`, and the revision-160 authoring trigger present, deferrable and initially deferred.

**Exact comparison.** After restore, the same three actor matrices were captured. Visible IDs/counts, summaries, event/link fields, GM effect components, hidden-event responses and correction answers deep-compared equal. Only request-specific `correlation_id`, `csrf_token` and `browser_session_id` fields were normalized; all other response fields were compared. Result: `EXACT_MATRIX_EQUAL True`. The retained event remained unstamped and hidden. See [after restore](evidence/g4-live-2026-12-05/visibility-after-restore.json).

**Post-restore write, correction and xid8/cluster identity.** The supported A HP route returned 200 and changed HP 17→15. Its `current_hit_points` effect was attributed to A, had transaction ID `5229`, and `pg_xact_status` reported `committed`. Its cluster identifier `7715843263112433707` matched the destination cluster and differed from source identifier `7715831400815063083`; restored effects retained source identity and the retained-shape effect stayed NULL-stamped. This exercises the live revision-159 transaction/cluster boundary in addition to the reused 11-test identity result.

A's correction preview returned 200 with `can_correct: true`; the correction returned 200, restored HP to 17 and created an A-attributed compensation stamped to the destination cluster. Before this authorized correction, B's cross-campaign correction attempt returned 404. Database state before and after B's request was identical: original status `recorded`, zero correction rows, one original effect, HP 15 and unchanged last-event ID. The sanitized write and correction receipts are in the evidence package.

**Checks and cleanup.** No test suites were rerun. `scripts/operations/database_recovery.py` backup, restore, set-role-password and verify were used. The documentation checker and `git diff --check` are run for this records-only change. Cleanup outcome: after the evidence commit was pushed, the three identified disposable g4live projects were torn down with the supported tool; their containers, networks and volumes were removed. Generated per-project environment/override files, scratch files, dump and project-specific images were removed. `.g4-live-ids.json` contains synthetic IDs/receipts only; it is preserved locally and excluded from the commit. No development database reset, G1–G3 implementation or activation, deployment, PR merge or owner acceptance occurred.

### 10.24 g4-live disposable-resource cleanup (Codex, 2026-12-05)

After recovery evidence commit `4ae09f8b8bd5bf05789ae5e84ed449b529df9ddc` was pushed, the supported `database_recovery.py teardown --confirm-teardown` command was run separately for `g4live-20261205084049-d6357afb`, `g4live-api-20261205084630-47cedd3c`, and `g4live-restore-20261205-c74c2d91`, each with its explicit env and Compose override files. All three commands completed and removed their project containers, networks and volumes. Generated g4live env files, temporary overrides, the synthetic dump, task scratch files and project-tagged API/migrate images were removed. Post-cleanup Compose listing, Docker containers and volumes showed no g4live projects or g4live volumes/images; the pre-existing `dnd_ai` project remained healthy on its existing port 5433 and volume. `.g4-live-ids.json` remains the only untracked workspace file; it was inspected and retained because it contains synthetic IDs and receipts but no credentials.
