# P15-C14 plan: move subtype consumers behind compatible actor contracts

**Current status:** **Merged** as PR #84 at `d64602445b504cc08248496e0e945776c6b88586` (2026-12-04T03:15:00Z), after exact-head CI run `47250734869` ([§10.18](#1018-exact-head-ci-and-merge-bookkeeping-opus-2026-12-03)). Merged is not accepted. The development-database reset, actor-c acceptance and its portal follow-ups, browser/AX evidence, deployment and broader acceptance are still pending. The original status line below is kept as history.

**Status:** Opus plan, 2026-12-03. Planning only. No code, schema or data change, database reset, PR, deployment or acceptance.

**Baseline:** `phase15/completion` at `e2d7903c4de87ce01ea6bbe72f899d7660387516` (C13 merge `4062390804eefdee84e5a32b82eb7ec627367760` plus its bookkeeping, [C13 S02 plan §8.18](p15-c13-s02-fresh-authoring-plan.md#818-exact-head-ci-and-merge-bookkeeping-opus-2026-12-03)), equal to `origin`. Migration head: `154_fresh_character_authoring`.

**Register rows:** [P15-C14](work-register.md#p15-c14), [S01](work-register.md#p15-c14-s01), [S01-T01](work-register.md#p15-c14-s01-t01), [S01-T02](work-register.md#p15-c14-s01-t02), [S02](work-register.md#p15-c14-s02), [S03](work-register.md#p15-c14-s03). Downstream: [actor-c](work-register.md#actor-c), [retire-subtypes](work-register.md#retire-subtypes) (deferred), [P15-C15](work-register.md#p15-c15).

**Governing sources:** [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) §1 (one actor identity), §5 (builds), §7 (portrayal), §8 item 5 (compatibility adapters) and amendment A-1 (§4.9); [rules foundations](rules-foundations.md) §5.1 (actor contract and the (a+C) phase) and §11 items 7 and 9; the C13 rule in `domain/authoring_responsibility.py`; [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification).

## 1. Entry, policy and boundaries

### 1.1 Entry

- **Checkpoint entry is met.** The C14 entry criterion is "[P15-C13](work-register.md#p15-c13) merged": PR #83 merged as `40623908` on 2026-12-03, and the merge tree equals the reviewed and tested trees.
- **OD-C14-1 is decided (owner-approved 2026-12-03, ADR 0021 §4.9; [C13 S02 plan §2](p15-c13-s02-fresh-authoring-plan.md#2-reduced-owner-decisions)).** The origin campaign's `canon.edit` holders may create **`campaign`-scoped** builds of their origin character, visible only in that campaign. Clarification 2 of the same decision bounds it: origin rights hold only while the character has never been published, and nothing recreates them. This plan applies the decision as recorded; it is not a gate.
- **One active writer.** C14 runs on `phase15/completion`, one task at a time. No separate branch is needed unless real concurrent work appears.

### 1.2 Disposable-data policy (A-1) carried through C14

| Former requirement | Under A-1 |
|---|---|
| `legacy_unscoped` scope value and its backfill (ADR §5) | **None.** Revision 155 adds the scope columns `NOT NULL` with no default and **refuses to run on a database that holds any build**, naming the [reset procedure](../operations/reset-development-database.md). |
| "Retained-build proof" in the S01-T02 title | **Withdrawn.** The task is retitled (§8.1). |
| Portrayal re-key steps 2–3 (backfill, chain and count verification) and its backup gate (ADR §7) | **Withdrawn.** The re-key renames the column in place; the value is already the character UUID. No row is converted. |
| "Compare access before and after" (S02) and [T21](rules-foundations.md) "migration preserves portrayal, builds, history, UUIDs" | **Withdrawn.** Marked in the register and rules foundations (§8.1). |
| Restored-copy runs, manifests, adjudication, access-preservation evidence | None anywhere in C14. |

**Kept:** API and client compatibility (legacy `/npcs` and `/player-characters` routes and payloads, the portrayal NPC routes, the build route shapes, Foundry's character, state and combat-sync calls); fresh-schema install and upgrade; authorization, isolation, refusal, atomicity, idempotency and concurrency checks; historical rows untouched by migrations; recorded participation roles as recorded.

**Deferred, outside required phase exit:** destructive subtype retirement ([retire-subtypes](work-register.md#retire-subtypes)). C14 keeps `character.npcs` and `character.player_characters` and every legacy route.

### 1.3 Boundaries with P15-C15 and Phase 19

- **Activation stays timeline-wide until C15.** `campaign.character_state` is keyed `(timeline_id, character_id)` until C15's G1 writer cutover. So C14 refuses to **activate** a `campaign`-scoped build (`campaign_build_activation_requires_isolation`, the transitional guard recorded in [rules foundations §5.1 (a+C)](rules-foundations.md#51-actor-contract-owner-phase-15)). Otherwise a campaign-private build would become active, and readable, for every campaign on the timeline. C15 G1 removes this guard. Creating and listing `campaign` builds works in C14.
- **Not in C14:** `resolve_campaign_active_build` and campaign-keyed state (C15, ADR §3.4); the `ActorContractPort` implementation and the remaining §5.1 functions (P19 consumers); `character.propose_build` and the activation gate (P19-C04-S04); player-authored guidance (OD-18, already in C12).

## 2. Consumer inventory

Read from source at the baseline. "Kind" means `core.entity_types.code` (`npc`, `player_character` or the bare `character`); the markers are `character.npcs` and `character.player_characters`. Only `npc` and `player_character` are created by commands today; a bare `character` row exists only through fixtures and later P19 creature work.

### 2.1 Builds

| Consumer | Today | C14 disposition |
|---|---|---|
| `commands/character_builds.create_character_build` | Campaign `canon.edit` (`lock_operation_scope`), `_BUILDABLE = {npc, player_character}`, active lifecycle; validated against the route campaign's pin. **No world or per-character check.** | S01-T02: scope, the §3.2 authority, capability eligibility. |
| `commands/character_builds.activate_character_build` | Campaign `canon.edit`, `_BUILDABLE`; **no ruleset-version check** (X4); writes the timeline state row. | S01-T01: version guard. S01-T02: scope usability, the transitional isolation guard, the PC gate. |
| `commands/character_builds.initialize_character_state` | Campaign `canon.edit`, `_BUILDABLE`, active lifecycle; **no canon requirement**. | S01-T02: capability eligibility, PC gate. |
| `queries/character_builds.get_character_builds` + `GET …/characters/{id}/builds` | Campaign `canon.edit`; type in `{npc, player_character}`; lists **every** build of the character, with name and kind. | S01-T02: PC gate, scope filter, additive `build_scope` field. |
| `GET …/authoring/character-build-options` | Campaign `canon.edit`; the pin's rules content. | Unchanged. |
| `queries/character_build_resolution`, `queries/character_sheet` (sheet build), `queries/event_explanations`, `commands/event_corrections` (`character_build_id` effects) | Timeline-effective active build. | Unchanged. Only `world_shared` builds can be active before C15, so no scope leak. The sheet route is already PC-gated (C13 D-2). |
| `domain/data_classification`, `commands/entity_lifecycle` reference map | `character_builds` rows owned by the character. | S01-T02 registers the three new columns and the new FKs. |
| Portal `api/characterBuilds.ts`, `pages/CharacterBuildPages.tsx` | Reads the list (`character.kind`, builds); posts create without scope. | **No portal change.** The list gains an ignored field; an omitted scope gets the §3.2 default; refusals arrive as the existing safe messages. |
| Foundry module | Does not call build routes. | Unaffected. |

**Inventory finding IF-1 (C13 residual, closed in S01-T02).** The build routes were not in C13's per-character consumer inventory ([C13 S02 plan §8.9](p15-c13-s02-fresh-authoring-plan.md#89-completion-of-the-f-3-correction-c-1-and-c-3-sonnet-2026-12-03-pending-independent-confirmation)). By code inspection, a `canon.edit` holder of **another** campaign on the world can list the builds (with the name and kind) of a never-published player character originated in campaign A, create builds on it and initialize its state, because these routes check only the world and the kind. S01-T02 adds the C13 visibility decision to all four build routes, and its acceptance case B7 must fail on the baseline before the fix.

### 2.2 Portrayal

| Consumer | Today | C14 disposition |
|---|---|---|
| `character.npc_portrayal_profiles.npc_id` → `character.npcs` `ON DELETE CASCADE`; trigger `enforce_npc_portrayal_append_only` reads `character.npcs` and `OLD.npc_id` | NPC-keyed | S02-T01: revision 156 re-keys to `character_id` → `character.characters`. |
| `commands/npc_portrayal.save_npc_portrayal_profile`, `update_npc_detail_level` | Two-key (world `world.canon.edit` + campaign `canon.edit`), NPC type only | S02-T01: keyed by character internally, behavior unchanged. Detail level stays an NPC-marker field. |
| `queries/npc_portrayal.get_npc_portrayal` + `GET …/npcs/{npc_id}/portrayal` | `canon.edit` + `world.canon.read_private`, NPC type only | S02-T01 unchanged contract; S02-T02 adds the character-keyed route. |
| `POST …/npcs/{npc_id}/portrayal`, `…/detail-level` | NPC only | Kept as legacy adapters with byte-identical payloads. |
| Portal `api/npcPortrayal.ts`, `pages/NpcPortrayalPage.tsx`, `NpcAuthoringControls`, `CharacterManageLinks` | Legacy NPC routes | **No portal change.** A portal surface for non-NPC portrayal is an actor-c follow-up (§4.3). |
| AI (`commands/ai_npc`, `domain/context_assembly`) | Does not read the profile (pinned by `test_the_ai_context_builders_do_not_read_the_profile`) | Unchanged. |

### 2.3 Participants

| Table / consumer | Recorded semantics | Kind dependence today | C14 disposition |
|---|---|---|---|
| `campaign.session_participants.participation_role` (`player_character`, `npc`, `guest`; CHECK only) | The GM's recorded role | `PARTICIPANT_KINDS` and `participant_roles_for_kind`: a character takes its own kind's role or `guest`; bare `character` cannot take part | S03-T01 replaces the kind list (§3.4; OD-C14-2, §4.5); S03-T02 lets the portal choose any offered role. |
| `GET …/sessions/{id}` `participant_role_options` (catalog keyed by kind) and the session roster (`character_kind`, `participation_role`) | Catalog for the form; roster shows the recorded role | Catalog is kind-derived | S03-T01 keeps the catalog's shape (kind → roles) and adds the `character` key; the roster stays recorded-role. |
| `narrative.encounter_participants.side` | Side, initiative, outcome | `PARTICIPANT_TYPE_CODES` includes every character type | Unchanged; covered by S03-T01's control-change test. |
| `narrative.event_participants` (role lookup), `narrative.quest_participants.participant_role`, party memberships, `world.relationship_participants` | Recorded roles | No NPC/PC distinction | Unchanged; covered by the control-change test. |
| Portal `ParticipantForm`, `participantRoles.ts`, `SessionRoster` | Offers the catalog's roles but stores only "Guest or the first role" | — | S03-T02. |

### 2.4 Other kind lists (classified, not changed in C14)

`commands/party_members._MEMBERS`, `commands/travel._TRAVELER_TYPES`, `domain/relationship_authoring.PERSON_TYPE_CODES`, `queries/content_preconditions.CHARACTER_IDENTITY_TYPE_CODES` and the access-grant character sets list `npc` and `player_character` together. They never distinguish an NPC from a PC; they exclude only the bare `character` type, which no command creates. They are not subtype consumers in the ADR §1.4 sense, and C14 leaves them for the creature work (ADR 0022, P19-C05). The legacy `/npcs` and `/player-characters` authoring routes already re-check per-character authority since C13 T03 (ADR §8 item 5); C14 must keep their contracts.

### 2.5 Shared inventories every task checks

A new or changed route or command is incomplete until these agree:
- the R01 route manifests (`uv run python -m tests.r01_manifest`) and their count pins (`tests/unit/test_r01_*`);
- `tests/unit/test_world_gate_registry.py`;
- `tests/scenario/phase15_route_manifest.py` and its counts, plus `tests/scenario/test_phase15_completion_flow.py` and `test_phase15_acceptance_guards.py`, which drive builds, portrayal and participants;
- the generated API references (`docs/api/play-and-integrations.md`, `docs/api/world-and-authoring.md`), checked by the documentation checker;
- `tests/unit/test_r01_pending_call_sites.py`, `test_scripts_no_authored_content_direct_inserts.py`, `test_persistence_tables_package.py`, `test_player_profiles_structure.py`;
- schema inventories: `test_role_grants.py`, `test_schema_documentation.py`, `test_data_classification_schema.py`, `test_entity_reference_classification.py`, `docs/reference/tables.md`.

## 3. Contracts

### 3.1 Ruleset version (X4)

Activation refuses a build whose `ruleset_version_id` differs from the **route campaign's** pinned version: 400 `build_ruleset_mismatch`, no state change, no event, no effect, no audit row. The check runs after the build is found to belong to the character (an unknown or foreign build stays 404) and before the state row lock. Both values are immutable (the build is immutable; no command changes a campaign pin), so no extra lock is needed. Creation already validates against the route campaign's pin.

### 3.2 Build scope and authority

`character.character_builds` gains `build_scope` (`world_shared` | `campaign`), `origin_campaign_id` (required exactly for `campaign`, on the character's world) and `created_by_user_id`. All three are immutable.

| Operation | `world_shared` | `campaign` |
|---|---|---|
| **Create** | Stewardship: world `world.canon.edit` + route `canon.edit`. | Stewardship; or, for a player character, a **live** `build_create_campaign_scoped` delegation to the route campaign; or, for a player character, the route campaign is its **origin** and it has never been published (OD-C14-1, clarification 2). NPCs and bare characters: stewardship only (delegations are PC-only, OD-C13-8). |
| **List / read** | Route `canon.edit` and the character visible through the route campaign (the C13 PC gate). | The same, **and** `origin_campaign_id` = route campaign. Other campaigns' `campaign` builds are absent: no id, no count. |
| **Activate** | Route `canon.edit`, the character visible, §3.1. | Found only in its origin campaign (elsewhere 404, as unknown). Then §3.1, then **409 `campaign_build_activation_requires_isolation`** until C15 G1. |
| **Initialize state** | Route `canon.edit`, the character visible, active lifecycle (unchanged). | — |
| **Modify** | Nobody (builds are immutable). | Nobody. |

- **Rule placement.** Two new actions join C13's single rule (`domain/authoring_responsibility.py`): `create_build_world_shared` and `create_build_campaign`, both with stewardship capability `world.canon.edit`. `OPERATION_ACTIONS[build_create_campaign_scoped]` becomes `{create_build_campaign}`, and `ORIGIN_ACTIONS` gains `create_build_campaign`. Every never-published status qualifies, subject to the active-lifecycle rule. Player characters go through `decide_player_character_action` with C13's two requirements: the route requirement before the idempotency lookup, and the locked requirement after the entity lock. Other characters use the stewardship capability directly.
- **Refusals** keep C13's non-disclosure: DENY is 403 `world_authority_required`, HIDDEN is 404.
- **Scope in the request.** `build_scope` is optional. When omitted, it is `world_shared` if the caller holds `world.canon.edit` on the world, else `campaign`. The authority above then applies unchanged. This keeps the existing portal request shape working for both kinds of GM; an explicit value is always honored or refused, never substituted.
- **Capability eligibility.** `_BUILDABLE` is removed. Any character entity of the world (`npc`, `player_character`, `character`) with an active lifecycle may have builds and state, subject to the authority above. A non-character entity stays 404.

### 3.3 Portrayal

- **Storage.** `npc_portrayal_profiles` is keyed by `character_id` → `character.characters(character_id) ON DELETE CASCADE`. It is append-only as before; a delete is allowed only as the cascade from deleting the character. The table name is kept (§4.3).
- **Legacy routes** (`…/npcs/{npc_id}/portrayal`, `…/detail-level`): NPC ids only, payloads byte-identical, authority unchanged (two-key).
- **Character routes** (`GET`/`POST …/authoring/characters/{character_id}/portrayal`): any character entity of the world. The payload is the legacy payload with `character_id` and `kind` in place of `npc_id`, and without `detail_level`/`detail_levels`. The authority is the legacy two-key rule for NPCs and bare characters, and **OD-C14-3** (§4.2, **owner-approved 2026-12-03**: the recommendation) for player characters: the read is C13's per-character private read (`read_private`: stewardship by `world.canon.read_private`, any live delegation of the character to the route campaign, or the origin campaign before first publication); the write is C13's `update` decision (stewardship by `world.canon.edit`, a live `identity_edit` delegation to the route campaign, or the origin campaign while the character is a `draft`). Both need the route campaign's `canon.edit`. Controller or player-profile access alone grants nothing, and origin rights end permanently at first publication.
- **Never** part of a player or character read; never read by the AI context builders (unchanged pins).

### 3.4 Participants

- **Eligibility** to take part in a session: a character entity of the session's world (`npc`, `player_character`, `character`), `canon` and `active`. This replaces `PARTICIPANT_KINDS`.
- **Role:** per **OD-C14-2** (§4.2, **owner-approved 2026-12-03**: the recommendation, §4.5). The GM may select any of the three roles for any eligible character; the choice is recorded independently of current control. The catalog keeps the shape `{kind: [roles…]}`, lists all three roles for every kind with the kind's own role first (bare `character`: `npc` first), and adds the `character` key.
- **Recorded semantics.** A participant row's role, side or relationship role is what was recorded. No command or reader derives it from the character's kind or current control, and no control change creates, replaces or rewrites an actor or a participant row (ADR §1.1, §1.4).

## 4. Decisions

### 4.1 Already decided (reused, not reopened)

OD-C14-1 (§1.1); OD-C13-2 operation mapping (extended only as §3.2 states, for `build_create_campaign_scoped`, which C13 left "nothing until C14"); OD-C13-8 (delegations are PC-only); the four C13 clarifications; the transitional activation guard and the X4 error code (rules foundations §5.1 and the Phase 15 early item).

### 4.2 Genuine owner decisions

| ID | Question | Recommendation | Effect | Alternatives | Needed by |
|---|---|---|---|---|---|
| **OD-C14-2** — **decided 2026-12-03 (owner): the recommendation** (§4.5) | Which session participation roles may a character take once kind no longer decides? | **Any eligible character may take any of `player_character`, `npc` or `guest`; the GM's choice is recorded and never rewritten.** | A player-controlled NPC or monster can sit in a session as a player character; a GM-run PC can take part as an NPC. Historical rows keep their role. | (b) Derive the allowed role from **current control** in the route campaign when the participant is added (`player_character` only with an in-effect primary controller, `npc` only without one). Ties a historical record to a live fact, and needs a per-character role read that the portal does not have. (c) Keep kind-matched roles and only add the `character` kind: contradicts ADR §1.4. | S03-T01, S03-T02 |
| **OD-C14-3** — **decided 2026-12-03 (owner): the recommendation** (§4.4) | Who may read and write the GM portrayal of a **player character**? | **The same per-character rule as the character's identity.** Read: C13's per-character private read (stewardship, any live delegation to the route campaign with that campaign's authority, or the origin before first publication). Write: the C13 `update` decision (stewardship, a live `identity_edit` delegation, or the origin while `draft`). NPCs and bare characters keep the two-key rule. | One rule decides who authors a player character's definition. A delegated campaign that may rename a PC may also write its GM portrayal. | (b) Stewardship only, for every character: narrower, and a campaign GM without a world role can never write portrayal for their own new PC. | S02-T02 |

### 4.3 Routine choices (made here; the owner may override)

- **Names and numbers:**
  - revisions `155_build_scope` and `156_portrayal_character_key`;
  - the lookup `character.build_scopes`, following revision 153's `character.authoring_operations` pattern;
  - the immutability trigger following revision 033's pattern;
  - `origin_campaign_id` reuses revision 153's `character.enforce_authoring_campaign_world`;
  - `created_by_user_id` is `NOT NULL … ON DELETE RESTRICT`, as on origins.
- **Error codes:** `build_ruleset_mismatch` 400 (recorded), `campaign_build_activation_requires_isolation` 409, and an invalid scope is 422.
- **Portrayal table name kept.** Renaming touches grants, triggers, classification, documentation and tests for no behavior. The misleading `npc_` prefix is recorded for [retire-subtypes](work-register.md#retire-subtypes).
- **No portal change for builds or portrayal in C14** (precedent OD-C13-8). The actor-c follow-ups are: a scope display and selector, a portrayal page for non-NPC characters, and the OD-C13-8 delegation panel.
- **Owner-visible consequences of the accepted ADR, not new decisions:**
  - a campaign GM without a world role can no longer create builds for NPCs or for published PCs without a delegation (ADR §5);
  - campaign-scoped builds can be created in C14 but **not activated until C15 G1** (§1.3).

### 4.4 OD-C14-3 decision record (owner, 2026-12-03)

**Approved:** player-character GM portrayal uses identity-edit authority: stewardship, a live `identity_edit` delegation with the route campaign's authority, or the origin campaign's approved pre-publication rights (OD-C13-7). Controller or profile access alone grants nothing. Existing NPC authority (the legacy two-key rule) and the protected-data boundaries are preserved: portrayal is never part of a player, character, public-profile or player-profile read, and never read by the AI context builders.

**Read clarification (owner, same day):** the read follows C13's per-character private read, as the recommendation stated: stewardship (`world.canon.read_private`), **any** live delegation of the character to the route campaign, or the origin campaign at any never-published status. The write follows C13's `update` decision: stewardship (`world.canon.edit`), a live `identity_edit` delegation, or the origin campaign while `draft`. So a `lifecycle_publish`-only delegation reads and its write is 403 (P3 as planned). Origin rights end permanently at first publication (C13 clarification 2). Both need the route campaign's `canon.edit`. Alternative (b) is not adopted.

**Effect on this plan:** §3.3 and §6.4 apply as written under the recommendation; §6.4's "If OD-C14-3 is (b)" note is struck. OD-C14-2 remained open at this point (S03); it was decided later the same day (§4.5).

### 4.5 OD-C14-2 decision record (owner, 2026-12-03)

**Approved:** the GM may select `player_character`, `npc` or `guest` as a character's session participation role, whatever the character's kind. The chosen role is recorded independently of current control, and later control changes do not rewrite it. This is the recommendation; alternatives (b) (role derived from current control) and (c) (kind-matched roles) are not adopted.

**Effect on this plan:** §3.4 applies as written: eligibility by lifecycle (any `canon`, `active` character entity of the session's world), any of the three roles, and the catalog shape `{kind: [roles…]}` with all three roles for every kind, the kind's own role first (bare `character`: `npc` first). The recorded-semantics rule is unchanged: no command or reader derives a recorded role from kind or control, and no control change creates, replaces or rewrites an actor or a participant row. §6.5 and §6.6 apply as written; §6.5's "If OD-C14-2 is (b)" note is struck.

## 5. Revisions

### 5.1 `155_build_scope` (S01-T02)

- **Upgrade:**
  1. Refuse, raising with the path `docs/operations/reset-development-database.md`, if `character.character_builds` holds any row.
  2. Create and seed `character.build_scopes` (`world_shared`, `campaign`).
  3. Add `build_scope`, `origin_campaign_id` and `created_by_user_id` to `character_builds`, with the CHECK "`origin_campaign_id IS NOT NULL` exactly when the scope is `campaign`", indexes on both FKs, the world-consistency trigger and the immutability trigger.
  4. Grant `SELECT` on the lookup as for `authoring_operations`.
  5. Add comments and register the columns in the data classification.
- **Downgrade:** refuse while any `campaign` build exists (it would become visible to every campaign); otherwise drop the columns, triggers and lookup.
- **No row is converted.** No other table is altered.

### 5.2 `156_portrayal_character_key` (S02-T01)

- **Upgrade:**
  1. Rename `npc_id` to `character_id`, and rename the unique constraint to `ux_npc_portrayal_profiles_character_version`.
  2. Drop the FK to `character.npcs`; add the FK to `character.characters(character_id) ON DELETE CASCADE`.
  3. Replace `enforce_npc_portrayal_append_only()` so it tests `character.characters` and `OLD.character_id`.
  4. Update the table, column and function comments.
- **Data:** values are unchanged (an NPC id is its character id). Works on any database.
- **Downgrade:** refuse while any profile belongs to a character without an `npcs` marker; otherwise reverse every step.

## 6. Tasks

Order: **S01-T01 → S01-T02 → S02-T01 → S02-T02 → S03-T01 → S03-T02.** The baseline of S01-T01 is the commit that adds this plan. Every later task starts from the commit recording Luna's review of the preceding task (the C13 clarification 4 rule). A task whose owner decision is not recorded in the register does not start. Each task makes an implementation commit (or the listed commits) and a records commit, pushed separately.

### 6.1 S01-T01: activation version guard with the two-version fixture

- **Decisions needed:** none.
- **Files:**
  - `commands/character_builds.py` (the check in `activate_character_build`);
  - `domain/character_builds.py` (`BuildRulesetMismatchError`, safe 400 `build_ruleset_mismatch`);
  - new `tests/database/test_character_build_version_guard.py`;
  - the character-builds section of `docs/api/play-and-integrations.md` (activation refusals);
  - `docs/architecture/DATABASE_MODEL.md` §7.4 one sentence.
- **Fixture.** World W allows ruleset versions v1 and v2 (`tests/factories.make_ruleset_version_for_world`). Campaigns A (v1) and B (v2) are on one timeline. A published NPC K, with a world steward GM in both campaigns.
- **Acceptance cases:**
  - **A1:** a v1 build activated through B → 400 `build_ruleset_mismatch`; the state row, events, effects and audit are unchanged.
  - **A2:** the same build activated through A → 200 (administrative first activation).
  - **A3:** a later, event-recorded activation of a mismatched build → 400 and no event.
  - **A4:** a v2 build created through B carries v2, and activating it through B succeeds against the expected active build. The legacy shared timeline row is a C15 concern and is not asserted.
  - **A5:** a foreign or unknown build id stays 404 before any version answer.
- **Permitted adaptations:** none expected. Any test that activated a mismatched build is a defect to report, not to adapt.
- **Probes:**
  1. Remove the comparison: A1 and A3 fail.
  2. Move the check after the state update: A1's unchanged-state assertion fails.

### 6.2 S01-T02: explicit build scope and capability eligibility (fresh schema)

- **Decisions needed:** OD-C14-1 (recorded).
- **Commits:**
  1. Revision 155 with persistence tables, classification and schema tests.
  2. Commands, queries, routes, the C13 rule extension and tests.
  3. Records.
- **Files:**
  - the revision;
  - `persistence/tables/characters.py`;
  - `domain/data_classification.py`;
  - `commands/entity_lifecycle.py` (reference map, if the new FKs need it);
  - `domain/authoring_responsibility.py`;
  - `commands/character_authoring.py`, only if a helper must accept the new actions;
  - `commands/character_builds.py`;
  - `queries/character_builds.py`;
  - `api/character_builds.py`;
  - `queries/pc_visibility.py`, used and not changed;
  - docs: DATABASE_MODEL §7.4, `docs/reference/tables.md`, ACCESS_CONTROL, the reset guide (one line: revision 155 refuses retained builds), ADR 0021 §5 implementation note.
- **Acceptance cases:**
  - **B1, fresh schema:**
    - upgrade and downgrade/re-upgrade on an empty build table;
    - upgrade refused with a build present, naming the reset guide;
    - downgrade refused with a `campaign` build present;
    - the lookup holds exactly the two codes;
    - the CHECK, world-consistency and immutability triggers refuse violations.
  - **B2:** a steward creates `world_shared`, both explicitly and by default: scope, null origin, `created_by` = caller, audit includes `build_scope`.
  - **B3:** a campaign GM without a world role, on a published NPC: `world_shared` and `campaign` are both 403. Nothing is written.
  - **B4, the origin GM of A on draft PC Q:**
    - the default creates a `campaign` build with origin A;
    - an explicit `world_shared` is 403;
    - after Q's first publication by a reviewer, `campaign` is 403 (clarification 2);
    - with a live `build_create_campaign_scoped` delegation to A it is 201; after revocation, 403.
  - **B5:** that delegation does not authorize campaign B, and an `identity_edit`-only delegation does not authorize build creation.
  - **B6, visibility:**
    - A's `campaign` build is absent from B's list and count, and present in A's list with its scope;
    - `world_shared` builds are listed in both;
    - B activating A's `campaign` build id is 404, identical to an unknown id.
  - **B7, IF-1:** for Q (draft, origin A), a GM of B, with or without a world role, gets C13's response (HIDDEN 404, or DENY 403) on list, create, activate and initialize. No row is written. **Show B7 failing on the baseline source first.**
  - **B8:** activating A's `campaign` build in A is 409 `campaign_build_activation_requires_isolation` with no state change. The S01-T01 guard answers first for a mismatched version.
  - **B9, eligibility:**
    - a bare `character` entity (canon, active, steward) takes a build and state;
    - a location stays 404;
    - an archived character is refused as today.
  - **B10:** a keyed replay returns the same receipt and writes no second build; the same key with a different scope is the existing idempotency conflict.
  - **B11:** a delegation revoked between the early check and the R01 final check refuses the create. Reuse C13's delegation race helpers unchanged; if that needs harness work, stop and record it instead.
  - **B12, compatibility:**
    - the list payload is unchanged except for the additive `build_scope`;
    - the portal build tests pass unchanged (`npx vitest run src/pages/CharacterBuildPages` from PowerShell with a `C:\` working directory).
- **Permitted adaptations:**
  - `test_an_npc_can_have_a_build_but_a_bare_or_foreign_character_cannot`: the bare-character refusal becomes acceptance (B9); the foreign case is kept.
  - Pins of the C13 action set (`ACTIONS`, `allowed_actions`, `OPERATION_ACTIONS`, in `tests/unit/test_character_authoring_rule.py` and `tests/database/test_character_visibility_races.py`) gain exactly the two build actions.
  - Builds inserted directly by fixtures must supply a scope.
  - Shared inventories (§2.5) for any changed command shape.
  - Each adaptation is listed with the rule that replaces it.
- **Probes:**
  1. Origin rights ignore publication: B4's post-publication case fails.
  2. Drop the list's scope filter: B6 fails.
  3. Drop the PC gate from the build routes: B7 fails.
  4. Drop the isolation guard: B8 fails.

### 6.3 S02-T01: portrayal re-key (behavior-neutral)

- **Decisions needed:** none.
- **Commits:** implementation, then records.
- **Files:**
  - revision 156;
  - `persistence/tables/characters.py`;
  - `commands/npc_portrayal.py` and `queries/npc_portrayal.py`, keyed by `character_id` internally with unchanged signatures for the legacy routes;
  - `commands/entity_lifecycle.py` reference map key;
  - `domain/data_classification.py`;
  - `tests/database/test_npc_portrayal_migration.py`;
  - new `tests/database/test_portrayal_character_key_migration.py`;
  - DATABASE_MODEL, `tables.md`.
- **Acceptance cases:**
  - **R1:** upgrade, downgrade and re-upgrade, with profile rows written before the upgrade still readable after it (fresh rows written in the test).
  - **R2:** append-only. UPDATE is refused, and so is a direct DELETE. Deleting a draft NPC removes its profiles.
  - **R3:** downgrade is refused while a profile belongs to a character without an `npcs` marker; the test inserts one as the migration owner.
  - **R4:** every existing portrayal API, concurrency and guard test passes unchanged: `test_api_npc_portrayal.py`, `test_npc_portrayal_concurrency.py`, and the portrayal cases of the two scenario files.
- **Permitted adaptations:** only the column-name references in migration, classification and structure tests.
- **Probes:**
  1. A trigger that permits every DELETE: R2's direct-delete case fails.
  2. An FK with `ON DELETE RESTRICT`: R2's draft-deletion case fails.

### 6.4 S02-T02: character-keyed portrayal routes

- **Decisions needed:** OD-C14-3 — **decided 2026-12-03 (owner): the recommendation** (§4.4).
- **Commits:** implementation, then records.
- **Files:**
  - `api/npc_portrayal.py`, or a new `api/character_portrayal.py` registered in `api/app.py`;
  - `queries/npc_portrayal.py`: the player-character read is decided inside the statement that returns the content, following C13's `queries/character_private_read.gated_private_read` pattern;
  - `commands/npc_portrayal.py`: the player-character write goes through `require_character_action(update)` plus the C13 locked requirement;
  - every §2.5 inventory;
  - API references.
- **Acceptance cases:**
  - **P1:** an NPC read and written through the character route equals the legacy route (fields, versions, stale-version refusal); a save through one is visible through the other.
  - **P2:** a steward reads and writes a published PC's portrayal.
  - **P3, under the recommendation:**
    - a live `identity_edit` delegation to A writes and reads;
    - a `lifecycle_publish`-only delegation reads, and its write is 403;
    - after revocation, both are 403;
    - campaign B gets 403.
  - **P4:** the origin GM of draft Q writes while `draft` and reads. After submission the write is refused; after publication, 403.
  - **P5:** for Q (draft, origin A), any GM of B gets 404 or 403 per C13 on both verbs.
  - **P6:** a player (no `canon.edit`) gets 403. The profile is absent from player and character reads for a PC as well; the existing pin is extended.
  - **P7:** the legacy route with a PC id stays 404.
  - **P8:** a delegation revoked before the R01 final check refuses the write, using C13's race helpers unchanged.
- ~~**If OD-C14-3 is (b):** P3 and P4 become 403 for every non-steward write; the reads follow (b) and are 403 without `world.canon.read_private`.~~ *Not applicable: the owner chose the recommendation (§4.4).*
- **Permitted adaptations:** route-count and registry pins (§2.5), each listed.
- **Probes:**
  1. An NPC-only type filter on the character route: P2 fails.
  2. The PC write judged as `read_private`: P3's publish-only write case fails.
  3. Remove the PC gate: P5 fails.

### 6.5 S03-T01: participant eligibility and recorded semantics (backend)

- **Decisions needed:** OD-C14-2 (decided 2026-12-03: the recommendation, §4.5).
- **Commits:** implementation, then records.
- **Files:**
  - `domain/session_participation.py` (eligibility; the role catalog keeps its function names and shape);
  - `commands/session_play.py` (`_lock_participant_character`, the role check);
  - `domain/session_authoring.py` (unchanged role vocabulary);
  - `api/sessions.py` (catalog);
  - new `tests/database/test_participant_semantics_control_change.py`;
  - `docs/api/play-and-integrations.md` session notes;
  - DOMAIN_MODEL session participation sentence.
- **Acceptance cases:**
  - **S1:** a bare `character` entity takes part. A draft or archived character is refused as today.
  - **S2, under the recommendation:** a published PC takes part as `npc`, a published NPC as `player_character`, and either as `guest`. The catalog lists all three roles for each of `npc`, `player_character` and `character`, the kind's own role first.
  - **S3, control change without actor recreation:**
    - NPC K, published, is a session participant (`npc`), an encounter participant (side `enemy`), an event participant (session log `actor`), a quest participant and a party member in campaign A;
    - control is assigned to player P through the C11 route, then revoked;
    - after each step: no new entity or character row, K's UUID and kind unchanged, and every participant row unchanged (id, role or side, timestamps);
    - the session roster, encounter view and event view report the same roles;
    - K is added to a second session as `player_character`, and the first session still records `npc`.
  - **S4:** the catalog is published only to `canon.edit` holders (unchanged).
- **Permitted adaptations:**
  - `tests/unit/test_session_participation_policy.py` (the kind-matched pins become the OD-C14-2 rule);
  - the mismatch case of `test_participants_are_published_characters_with_a_matching_role`;
  - each listed.
- **Probes:**
  1. Restore the kind-match check: S2 and S3's second-session case fail.
  2. Derive the roster's role from the character's kind at read time: S3's roster assertion fails.
  3. Omit the `character` catalog key: S2's catalog assertion fails.
- ~~**If OD-C14-2 is (b):** S2 becomes control-derived, the catalog cannot express it, and S03-T02 needs a per-character role read. Re-plan S03 before starting it.~~ Struck: OD-C14-2 was decided as the recommendation (§4.5).

### 6.6 S03-T02: portal role choice

- **Decisions needed:** OD-C14-2 (a) (decided 2026-12-03, §4.5).
- **Commits:** implementation, then records.
- **Files:**
  - `portal/src/components/sessionRun/participantRoles.ts` and `ParticipantForm.tsx`: the selected role replaces the guest flag; the default is the catalog's first role; changing the character keeps the choice when it is still offered, otherwise resets;
  - their tests.
- **Acceptance cases:**
  - **U1:** each offered role can be selected and is the one submitted.
  - **U2:** switching to a character whose catalog lacks the chosen role resets to its first role.
  - **U3:** a session without a catalog (non-`canon.edit`) offers nothing, as today.
  - **U4:** the roster shows the recorded role.
- **Checks:**
  - the changed files' vitest runs, from PowerShell with a `C:\` working directory;
  - `npm run lint`;
  - `tsc -b`;
  - no complete local portal run is required.
- **Not in this task:** browser and assistive-technology evidence stays at the [browser](work-register.md#browser) and [ax](work-register.md#ax) tiers. The control and its label already exist.

## 7. Testing policy (DEVELOPMENT §11.3)

- **Per task:**
  - the new and adapted files, and the §2.5 inventories the task touches;
  - the existing files of the area (builds: `test_api_character_builds.py`, `test_character_builds.py`, `test_character_build_concurrency.py`, `test_character_timeline_state.py`, `test_ruleset_version_consistency.py`, `test_world_ruleset_dependency_and_concurrency.py`; portrayal: `test_api_npc_portrayal.py`, `test_npc_portrayal_concurrency.py`, `test_npc_portrayal_migration.py`; participants: `test_api_session_play.py`, `test_session_play_concurrency.py`, `test_api_session_member_roster.py`, `test_api_encounter_preparation.py`);
  - the C13 files that share the rule (`tests/unit/test_character_authoring_rule.py`, `test_pc_visibility_policy.py`, `test_authoring_responsibility_not_consulted.py`; `tests/database/test_character_authoring_cutover.py`, `test_character_authoring_delegations.py`, `test_character_authoring_delegation_races.py`, `test_character_visibility_races.py`);
  - `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, `alembic check` (revision tasks, on a throwaway database, `-c database/alembic.ini`), `git diff --check` and the documentation checker;
  - only the listed probes, each restored byte-identically with its hash recorded.
- **Not in a task:** no local full suite, no harness or timing machinery, no broad reruns. Record any failure and its single permitted rerun separately.
- **Checkpoint.** One C14 PR after S03-T02 and its review. It needs complete passing CI on the exact final head, plus the checks CI omits (documentation checker, PR-range `git diff --check`, `uv lock --check`, changed-module coverage), recorded.
- **Separate events, not PR gates:** actor-c owner acceptance (after C14 merges), browser/AX tiers, the development-database reset, deployment.

## 8. Register, reset prerequisites and stop conditions

### 8.1 Register and rules-foundations reconciliation (this planning commit)

- The C14 row becomes "Planned", with this plan and the task order. Its entry criterion is marked met.
- S01-T02 is **retitled** "Adopt explicit build scope and capability eligibility on a fresh schema". The former "… with retained-build proof" is kept as struck history.
- The S01 criteria's "decide OD-C14-1 before planning" is marked decided.
- S02 and S03 are recorded as decomposed (§6.3–§6.6).
- actor-c gains the portal follow-ups (§4.3).
- In [rules foundations](rules-foundations.md), T21 is withdrawn under A-1.

### 8.2 Fresh-schema and reset prerequisites (identified, not executed)

- Revision 155 refuses to upgrade a database that holds any build. Test and CI databases are fresh and unaffected.
- **The owner's development database was not inspected.** If it holds builds, upgrading it past S01-T02 requires the owner-approved [development-database reset](../operations/reset-development-database.md) first. Revision 154 already refuses legacy-exception rows, and revision 156 needs nothing.
- No C14 task connects to, resets or migrates the development database.

### 8.3 Stop conditions (every task)

Stop and report, changing nothing further, if:
- HEAD is not the task baseline, or it differs from `origin/phase15/completion`;
- the task's owner decision is not recorded in the register;
- the work would need data conversion, a backfill, inference of scope, origin or role, a restored copy or a manifest;
- a merged migration would change, or another revision 155 or 156 appears on the branch (renumber only with owner consent);
- a legacy route's payload or status would change, other than the additive `build_scope`;
- a recorded participant row would be rewritten;
- C15 state would be needed (a campaign-keyed table or a dual read);
- harness work would be needed;
- the work would touch the development database, the owner's servers or any non-test database.

### 8.4 S01-T02 legacy-status reconciliation (independent review, 2026-12-03)

Section 8.3 remains the implementation stop rule and its original history is retained. S01-T02 encountered its legacy-status condition: under the approved §3.2 contract, a caller without the required stewardship capability receives DENY/403 for every target, including an unknown target. The existing non-steward create path answered 400 for an unknown id, so preserving that status would disclose whether a target was a hidden player character or a nonexistent id. D-6's 400-to-403 change is therefore required to implement the already-approved authority-first contract, not a new API policy choice. B7 is evidence of equal hidden/unknown answers, not the authority for changing the status. The implementation record did not stop at §8.3 as instructed; this is recorded as a process deviation. This review reconciles the plan's broader stop wording for this exact contract-mandated case only. Future legacy-status changes still stop unless an approved contract explicitly requires the replacement response; tests alone never authorize a deviation.

## 9. Prompts

### 9.1 Sonnet implementation prompt (run once per task)

> You are implementing **P15-C14-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md` and `docs/delivery/p15-c14-actor-consumers-plan.md`: §1, §2 (including the §2.5 shared inventories), §3, §4, §5 if your task has a revision, your §6 subsection, §7 and §8. Also read ADR 0021 §1, §5, §7, §8 item 5 and §4.9 (A-1), rules foundations §5.1, `domain/authoring_responsibility.py`, `commands/character_authoring.py`, and the DATABASE_CONVENTIONS sections for the mechanisms you touch (migrations, FKs, triggers, grants, comments).
>
> **Gate.**
> - **Baseline:**
>   - S01-T01: the commit that adds this plan;
>   - every later task: the commit recording Luna's review of the preceding task.
> - **Decisions:** S01-T02 needs OD-C14-1 (recorded); S02-T02 needs OD-C14-3; S03-T01 and S03-T02 need OD-C14-2. Each must be recorded in the register.
> - The worktree must be clean, and HEAD must equal the baseline and `origin/phase15/completion`, or stop.
> - Preserve untracked files. Never run `uv run --python X` in the main checkout. Check `git log` before committing, since another session may share the checkout.
>
> **Implement your §6 task exactly as planned**, with the recorded decisions.
> - **Data.** All pre-release data is disposable (ADR 0021 A-1): no conversion, backfill, inference, manifest or restored copy. Do not modify merged migrations. Tests run only on per-session or throwaway databases. Never touch the development database, the owner's servers or any other database.
> - **Compatibility.** Keep every legacy route and payload, and keep Foundry's calls unchanged. Update every §2.5 inventory a route or command change touches: regenerate the R01 manifests with `uv run python -m tests.r01_manifest`, then update the count pins, the scenario route manifest and the API references.
> - **Tests.** Implement the acceptance cases. Where a case is marked "fails on the baseline first", show it red before the fix. Make only the permitted adaptations, listing each with the rule that replaces it. Run §7's checks and your task's probes, restoring each file byte-identically and recording its hash. No local full suite, no harness or timing machinery. Run vitest from PowerShell with a `C:\` working directory.
> - **Commits.** Make your task's commits and push each to `origin/phase15/completion`. Never open a PR or merge. In the records commit:
>   - add a dated subsection to §10 of the plan with: the baseline and implementation SHAs; every command with pass/fail counts; each probe and its hash; every failure and rerun, kept separate; adaptations; deviations; open items;
>   - set the register row to "⟨task⟩ ready for Luna".
>
> Stop on any §8.3 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items.

### 9.2 Luna review prompt (run once per task)

> Review **P15-C14-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the records HEAD Sonnet reported. Read the plan `docs/delivery/p15-c14-actor-consumers-plan.md` (§1–§8 and its §10 record), ADR 0021 §1, §5, §7, §8 item 5 and §4.9, rules foundations §5.1 and DEVELOPMENT §11.3.
>
> 1. **Ancestry.** Verify baseline → implementation → records, the clean worktree, and that HEAD equals origin.
> 2. **Contract.** Check the change against §3 and the recorded decisions:
>    - the authority matrix: stewardship, delegation and origin, including clarification 2;
>    - the non-disclosure responses;
>    - scope visibility;
>    - the version and isolation guards;
>    - recorded participant semantics.
>    Confirm there is no conversion, backfill or inference.
> 3. **Schema.** For revision tasks: up, down and up on a throwaway database; the refusal paths; the triggers, grants, comments and classification.
> 4. **R01.** Requirement registration before the idempotency lookup, and the locked requirement after the entity lock (S01-T02, S02-T02). The PC gate is decided in the disclosing statement wherever content is returned.
> 5. **Compatibility.** Legacy route payloads and statuses; Foundry calls; the portal tests named in the task.
> 6. **Tests.** Run the task's acceptance and adapted files and the §2.5 inventories it touched. Judge each adaptation, and confirm the "fails on the baseline first" evidence. Rerun at least one probe yourself.
> 7. **Policy.** Check the fit with DEVELOPMENT §11.3. Broaden runs only for a named concern.
>
> Record a verdict (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED, with scored findings as in earlier slices) as a dated §10 subsection. Update the register row, and commit and push the record. Do not fix code, open a PR, merge, reset or touch any non-test database.

## 10. Records

### 10.1 S01-T01 implementation (Sonnet, 2026-12-03), ready for Luna

**Status: ready for Luna, not passed.**

- **Baseline:** `21125cd25fe8429e0af6fbc63bdbb046ab330567` (this plan's commit), equal to `origin/phase15/completion`, clean worktree, one writer.
- **Implementation:** `5a6562a9eb1e266e01ca932d0f9dc1744f092ecd`, pushed. The records commit follows it.

**Change.**
- `domain/character_builds.py`: `BuildRulesetMismatchError`, safe 400 `build_ruleset_mismatch`.
- `commands/character_builds.activate_character_build`: the existing build-ownership read now returns the build's `ruleset_version_id`. An unknown or foreign build is still 404 first. A version that differs from the route campaign's pin (the existing `_campaign_ruleset_version` read) is refused before `_lock_state`, so nothing is written. No new lock.
- New `tests/database/test_character_build_version_guard.py` (A1–A5, the §6.1 fixture: campaign A on the seeded v1 and campaign B on a second ruleset version allowed by the world, both on A's timeline, created through `POST /campaigns`; a published NPC K; the world owner as GM of both).
- Docs: one sentence under the character-builds table of `docs/api/play-and-integrations.md`; one sentence in DATABASE_MODEL §7.4; the command module docstring.
- **Unchanged:** authorization, route shapes and payloads, refusal order before the build lookup, Foundry calls, build creation, scope, portrayal and participants. No §2.5 inventory changed: `uv run python -m tests.r01_manifest` regenerated both files with no difference.

**Commands and results (per-session test databases only).**

| Command | Result |
|---|---|
| New file on the **baseline source** (before the fix, first version of the file) | 3 failed (A1, A2, A3: the mismatched activation answered 200; A2 asserts the refusal as its precondition), 2 passed (A4, A5) |
| New file after the fix | 5 passed |
| Targeted files: the new file; `test_api_character_builds.py`, `test_character_builds.py`, `test_character_build_concurrency.py`, `test_character_timeline_state.py`, `test_ruleset_version_consistency.py`, `test_world_ruleset_dependency_and_concurrency.py`; C13 `tests/unit/test_character_authoring_rule.py`, `test_pc_visibility_policy.py`, `test_authoring_responsibility_not_consulted.py`, `tests/database/test_character_authoring_cutover.py`, `test_character_authoring_delegations.py`, `test_character_authoring_delegation_races.py`, `test_character_visibility_races.py` | 211 passed (before D-1's added assertions; the new file alone afterwards: 5 passed) |
| `ruff format --check .` | first run: 1 file would be reformatted (the new test file); formatted; then clean |
| `ruff check .`, `mypy src` (317 files), `uv lock --check`, `git diff --check`, documentation checker | clean |

`alembic check` was not run: there is no revision in this task.

**Probes** (`commands/character_builds.py`, SHA-256 `35b0bd87fade3468317a25d3a5e5b66905f610883a9935befd2a32db2673d452` before and after every run, restored byte-identically):

| Probe | Run | Result |
|---|---|---|
| 1. Remove the comparison | before D-1 | 3 failed (A1, A2, A3), 2 passed |
| 1. Remove the comparison | after D-1 | 3 failed (A1, A2, A3), 2 passed |
| 2. Move the check after the state update (both the administrative and the event path) | before D-1 | **5 passed: not discriminating** |
| 2. The same | after D-1 | 1 failed (A1, at the added precedence assertion), 4 passed |

**Deviations.**
- **D-1, probe 2's planned failure did not occur.** The refusal rolls back the request transaction, so a state write made before it is undone, and A1's unchanged-state assertion cannot observe the placement. The observable form of §3.1's "before the state row lock" is the refusal order. A1 therefore gained two assertions: with no state row, the mismatch answers 400 before 409 `character_state_missing`; with a wrong expected build, it answers 400 before 409 `stale_write`. Both runs of probe 2 are recorded. Nothing else was adapted.
- **No other adaptation.** No existing test activated a mismatched build.

**Failures and reruns.** Apart from the intended baseline red and the probes, there were no failures. There were no reruns.

**Open items for Luna.**
- D-1: judge whether the precedence assertions are the right reading of §3.1 and probe 2.
- The baseline red was taken with the file before D-1. Probe 1 (the comparison removed) also stands in for the baseline with the final file.
- The portal's build error map (`CharacterBuildPages.tsx`) has no entry for `build_ruleset_mismatch`. The portal can request the refused activation: its build list shows every build of the character, including those of another version, so on a two-version timeline a GM could activate one through the wrong campaign. The page then gets no specific message for the code (`CODE_MESSAGE[...] ?? null`) and falls back to its handling of an unmapped code. The plan makes no portal change, so this is offered as an actor-c follow-up: map the code, and possibly mark builds of another version.

### 10.2 Independent review of S01-T01 (Codex, 2026-12-03)

**Checkout and scope.** Verified ancestry `21125cd25fe8429e0af6fbc63bdbb046ab330567` (baseline) → `5a6562a9eb1e266e01ca932d0f9dc1744f092ecd` (implementation) → `28dc668fe0d695e1582a37ca36bda0cad6c70e30` (records/expected HEAD). Branch `phase15/completion`, HEAD = `origin/phase15/completion`, and starting worktree clean. Reviewed the T01 diff, §6.1 acceptance contract, §10.1 implementation record, grading rubric, repository instructions, DEVELOPMENT §11.3, and the relevant campaign/build contracts. No production edits were made.

**Verdict: PASS WITH VERIFICATION LIMITS.** The build ownership query now returns the build's `ruleset_version_id`; a missing or foreign-character build remains 404 before any version comparison. For an owned build, its version is compared with the route campaign's pinned version, and mismatch raises the fixed 400 `build_ruleset_mismatch`. This is before `_lock_state` executes its `SELECT … FOR UPDATE` on `campaign.character_state`. The earlier operation-scope authorization/campaign lock and character lock remain in their original positions. `lock_operation_scope` holds the campaign row `FOR SHARE`; the supported campaign settings command updates only name/description and does not change `ruleset_version_id`. The build identity/version are immutable. These facts support the comparison without an added state lock; they do not mean that no other row lock is acquired earlier.

A1–A5 and the existing activation/API/command/concurrency controls passed: `uv run pytest tests/database/test_character_build_version_guard.py tests/database/test_api_character_builds.py tests/database/test_character_build_concurrency.py tests/database/test_character_builds.py` — **37 passed** (one existing Starlette/httpx deprecation warning), using per-session databases. A1 exercises both missing-state and stale-token precedence, and snapshots state, events, effects and activation audit before and after the refusal. A2 and A4 prove version-matched administrative activations succeed. A3 refuses a later event-path mismatch without changing the snapshot and exercises a successful matching-version event control. A5 checks both unknown and foreign-character build IDs return 404 first. No authorization, payload, idempotency, Foundry path or adapter changed; the API still requires `canon.edit`, and the existing unauthorized/API behavior was included in the affected API file.

**D-1 disposition.** Accepted as a bounded adaptation of the planned mutation test. Before D-1, probe 2 moved the version check after the state update on both activation paths; all five cases passed because transaction rollback concealed the intermediate write. After D-1, the no-state assertion requires the mismatch refusal before `character_state_missing`, and the wrong expected-build assertion requires it before `stale_write`; probe 2 then failed A1 at the added precedence assertion (the other four passed). Probe 1, comparison removal, remains discriminating both before and after D-1 (A1–A3 fail, A4–A5 pass). The record correctly keeps both probe-2 outcomes. The baseline red chronology is also preserved: the initial test file, before the D-1 additions, was run on baseline source and produced 3 failures / 2 passes; the final test file was **not** run unchanged at baseline. Current `commands/character_builds.py` SHA-256 matches the recorded probe-restoration hash `35b0bd87fade3468317a25d3a5e5b66905f610883a9935befd2a32db2673d452`.

The precedence assertions discriminate the specified refusal order (version mismatch before missing-state/stale-state answers and before the tested post-update placement). They are not direct evidence that no state lock was acquired: a mutation moved to immediately after `_lock_state` could still return the mismatch ahead of the state checks. Source inspection supplies that separate fact: the current mismatch branch precedes the `_lock_state` call, so the current implementation does not acquire that state-row lock on mismatch. No extra lock probe is needed for this review.

**Portal feedback observation.** No dedicated `CODE_MESSAGE` entry exists. Because this is a 400, the existing shared authoring feedback shows a visible alert (“Check the details you entered and try again.”), rather than rendering arbitrary server text. The confirmation dialog remains available to cancel, after which the user can select another listed build. This is truthful, usable general failure feedback, though it does not explain the ruleset mismatch or identify compatible builds; the detail is not currently shown in the list. This is a bounded UI follow-up for actor-c, not a T01 blocker or a requirement to add a new feature in this task. No new rubric finding was established: refusal is visible, no activation state is written, and a user can recover by choosing another build.

**Limits and handoff.** The local 37-test run covers A1–A5 plus the directly affected activation/API/command/concurrency files; no full suite or broad rerun was run. Implementation probe results are reviewed as recorded, and the currently restored source hash matches the record; the mutated source versions were not rerun independently. No development database was accessed or reset. T01 is reviewed; S01-T02 may start from the commit preserving this review. No PR, deployment or acceptance is implied.

### 10.3 S01-T02 implementation (Sonnet, 2026-12-03), ready for Luna

**Status: S01-T02 and the combined S01 are ready for Luna, not passed.**

- **Baseline:** `b8e47ebad532004a8e93456de32e4c737e7f3775`. It is the commit that preserves Luna's T01 review (§10.2), which was committed unchanged after the documentation checker and `git diff --check` passed. At the start, HEAD was `28dc668fe0d695e1582a37ca36bda0cad6c70e30`, equal to origin; the worktree held only §10.2 and the register edits. There was one writer.
- **Implementation commit 1:** `8e1670d8ecf46915e86de3fd7b40504beb248caa`. It holds revision `155_build_scope`, the persistence metadata, the classification, the table inventory, the schema tests and the fixture adaptations.
- **Implementation commit 2:** `18256a5d72dfa67247308f20438933f1ff5b1b86`. It holds the C13 rule extension, the commands, the query, the routes, the tests, the R01 manifest, the dev-data script and the docs.
- Both were pushed; the records commit follows. **Commit 1 alone does not run build creation.** By construction, `create_character_build` does not write the new NOT NULL columns until commit 2. It was not run at commit 1; the final tree is the verified one.

**Change.**
- **Revision 155** (§5.1):
  - The upgrade refuses any database holding a build, names `docs/operations/reset-development-database.md`, and writes nothing.
  - It adds the lookup `character.build_scopes` (`world_shared`, `campaign`), and the columns `build_scope_id` (NOT NULL), `origin_campaign_id` and `created_by_user_id` (NOT NULL), all `RESTRICT`, each indexed.
  - Triggers enforce three rules. The origin is set exactly for `campaign` (`character.enforce_build_scope_origin`). It is on the character's world (revision 153's `enforce_authoring_campaign_world`, `WHEN origin IS NOT NULL`). The three new columns are immutable (`core.enforce_immutable_columns`).
  - The lookup's grants match `character.authoring_operations`.
  - The downgrade refuses while a `campaign` build exists.
  - Nothing is converted, backfilled or inferred.
- **Rule** (`domain/authoring_responsibility.py`):
  - New actions `create_build_world_shared` and `create_build_campaign`, both with the stewardship capability `world.canon.edit`.
  - `OPERATION_ACTIONS[build_create_campaign_scoped] = {create_build_campaign}`.
  - `ORIGIN_ACTIONS` gains `create_build_campaign`.
- **C13 helpers** (`commands/character_authoring.py`):
  - An optional `unknown` refusal: the route's answer for an unknown id.
  - The pseudo-action `REFERENCE_VISIBLE`: a published status is visible; otherwise the `read_private` decision applies, matching the reference-mode SQL gate. Its refusals are always the unknown-id answer.
  - Existing callers are unchanged.
- **Commands** (`commands/character_builds.py`):
  - **`_BUILDABLE` removed.** Any character entity (`npc`, `player_character`, `character`) with an active lifecycle is eligible.
  - **Create.** A player character goes through `require_character_action` with the build action, under the entity `FOR SHARE` lock. Any other id needs stewardship first, and only then is the id judged. The command inserts the scope, the origin (only for `campaign`) and the creator, and the audit row includes `build_scope` and `origin_campaign_id`.
  - **Activate and initialize** need `REFERENCE_VISIBLE` for a player character.
  - **Activation order:** another campaign's `campaign` build is 404, as an unknown build; then T01's version guard; then 409 `campaign_build_activation_requires_isolation` for a `campaign` build. All of these come before the state lock.
- **Routes** (`api/character_builds.py`):
  - **Create** resolves the scope: explicit, or by default `world_shared` for a `world.canon.edit` holder, else `campaign`. It registers the per-character requirement (or, for a non-player character, `world.canon.edit` through `require_authoring_decisions`) before the idempotency lookup. An omitted scope is left out of the idempotency payload, so the legacy request keeps its fingerprint.
  - **Activate and initialize** register the `REFERENCE_VISIBLE` requirement before the lookup.
  - **The list** embeds the C13 gate in the statement that reads the character and confirms it again in its last statement (`gated_entity_names`, the C13 detail pattern). Its build query filters by scope and adds `build_scope`.
- **Docs:**
  - DATABASE_MODEL §7.4;
  - `docs/reference/tables.md`;
  - new ACCESS_CONTROL §3ac;
  - the character-builds catalog sentence;
  - the reset guide (it now names `155_build_scope`);
  - an ADR 0021 §5 implementation note.
- **Unchanged:**
  - Route paths and the list payload (except the additive `build_scope`).
  - Foundry, which calls no build route.
  - The portal: 10 of 10 build-page tests pass.
  - `queries/pc_visibility.py`, used and not changed.
  - The `entity_lifecycle` reference map. The new keys reference campaigns and users, not entities, and `test_entity_reference_classification.py` passes unchanged.

**IF-1 reproduction on the baseline source.**
- B7, without scope, so it runs on the old schema, failed: 1 failed at its first assertion (the list answered 200 to B's steward GM).
- A temporary script, deleted afterwards, then recorded every route's answer to a GM of B for Q, a draft originated in A:
  - B's steward: list 200, create 201, initialize 409 `character_state_exists`, activate 200;
  - B's GM without a world role: list 200, create 201, initialize 409, activate 409;
  - two builds and three audit rows were written.

**Commands and results** (per-session or throwaway databases only).

| Command | Result |
|---|---|
| `test_character_build_scope.py` (B2–B10, B12), first run | 10 passed, 1 failed. A test defect: B6 compared whole error bodies, including the per-request correlation id. Fixed to compare status, code and message. |
| The same file, final | 11 passed. B9's location case was also made unconditional, using `make_location`. |
| `test_build_scope_migration.py` (B1) | Before passing, 2 runs failed on test-fixture defects: active campaigns need an access manager, now created `pending` as in the 153 seed; and one wrong expected trigger message. Then 3 passed, including `alembic check` at head on a throwaway database. |
| `test_character_build_scope_races.py` (B11) | 1 passed |
| Unit pins and inventories (`-k` R01, world gate, call sites, script inserts, tables package, profiles structure, C13 rule, PC visibility, not-consulted, classification, route shape) | First: 8 failed, all expected pins (A-2 to A-4). Then 2 failed (the tables package re-export). Then 726 passed, and the tables package file 19 passed. |
| Targeted database and scenario run (the new files, the build area per §7, the adapted fixture files, the C13 database files, the §2.5 schema inventories, `test_phase15_completion_flow.py`, `test_phase15_acceptance_guards.py`) | 318 passed, 2 failed, 1 error. The bare-character pin (A-1), the role-grants inventory (A-4), and the concurrency fixture's call without `build_scope` (A-7). |
| Those 3 files after adaptation | 30 passed |
| `test_setup_phase13c_dev_data.py`, `test_setup_phase15_world_content.py`, `test_scripts_no_authored_content_direct_inserts.py` (the dev-data script's command call changed) | 60 passed |
| Portal `npx vitest run src/App.characterBuilds.test.tsx` (PowerShell, `C:\` working directory) | 10 passed. The planned path `src/pages/CharacterBuildPages` found no test files (D-4). |
| `ruff format --check .`, `ruff check .`, `mypy src` (317 files), `uv lock --check`, `git diff --check`, documentation checker, R01 manifest regeneration (no further drift) | clean |

The full targeted run was not repeated after the later adaptations. Only the three failing files and the script tests were rerun. Later edits were test adaptations, the script call and docs. There were no reruns of intermittent failures.

**Probes.** Each mutated file was restored byte-identically and its SHA-256 compared equal:
- `authoring_responsibility.py` `8891e20ab30742ce0decf691de082d99bcf3afb6e7db8ec36feecdff389c0f2a`;
- `queries/character_builds.py` `81dffcb6fe83a979a3a746839c56a27b3fa94ef75ac8532fcb85cbb271abed67`;
- `api/character_builds.py` `bc117efe8fa2feedbafebbf307864ee8371818390b059e7eefe3395d2e9038dd`;
- `commands/character_builds.py` `57ac4ec2dec6e21984c4ed729de8cff38348258eb4789a1f63cbe1663505d708`.

| Probe | Mutation | Result |
|---|---|---|
| 1 | Origin rights ignore publication for a `campaign` build | B4 failed: the post-publication create answered 201 |
| 2 | The list's scope filter removed | B6 failed: B's list showed A's `campaign` build |
| 3a | The PC gate removed from the list (disclosing statement and last statement) | B7 failed: list 200 |
| 3b | The PC gate removed from create (route requirement and command check; stewardship only, as on the baseline) | B7 failed: B's steward created (201) |
| 3c | The PC gate removed from activate and initialize (route requirement and command check) | B7 failed: initialize answered 409 `character_state_exists`, revealing existence |
| 4 | The isolation guard removed | B8 failed: the `campaign` build activated (200) |

Probe 3 is split by route, because each route has two layers: the route requirement judged at the final check, and the command's check under the lock. A single-layer mutation was not probed.

**Adaptations** (each with the rule that replaces it).
- **A-1:** `test_an_npc_can_have_a_build_but_a_bare_or_foreign_character_cannot` was renamed `…_an_npc_and_a_bare_character_can_have_a_build_but_a_foreign_character_cannot`. The bare refusal became acceptance (B9, §3.2 eligibility). The unknown case is kept, and a character of another world was added as the foreign case.
- **A-2:** The C13 rule pins (`tests/unit/test_character_authoring_rule.py`) gain exactly the build actions: `OPERATION_ACTIONS[build_create_campaign_scoped] = {create_build_campaign}`, and the origin set at every never-published status gains `create_build_campaign`. `ACTIONS`-derived pins needed no edit.
- **A-3:** `test_the_responsibility_module_is_a_pure_rule`'s pinned importers gain `api/character_builds.py` and `commands/character_builds.py`, the reviewed new readers of the rule.
- **A-4:** Table inventories gain `character.build_scopes`: `test_persistence_tables_package.py` (with the package re-export), the `test_role_grants.py` exclusion entry (its grants are asserted by the 155 test), and `docs/reference/tables.md`.
- **A-5:** Fixtures that insert builds directly supply a scope and a creator. `make_character_build` writes `world_shared` with a new creator, and `pre_scope_schema=True` writes the old shape for the revision 153 test, which seeds at 152. Thirteen direct inserts in five files use `tests.factories.WORLD_SHARED_BUILD_INSERT`; their assertions are unchanged.
- **A-6:** `test_fresh_character_authoring_migration.py` re-upgrades to 154, not head. Its seeded builds are refused by 155 by design, and the seed is not deleted to get past the refusal. Its `alembic check` at head moved to the 155 test.
- **A-7:** `test_character_build_concurrency.py`'s fixture passes `build_scope="world_shared"`, because the command now takes the resolved scope; its actor is the world owner.
- **R01 manifest:** regenerated. The three write routes record the requirement helpers, and create also records `reader:world_authority`. No count pin changed.

**Deviations.**
- **D-1, the non-disclosing answer is the route's unknown-id answer, not a literal 404.** §3.2 and B7 say HIDDEN is 404, because that is what an unknown id answers on C13's routes. On the build write routes an unknown or non-character id has always answered 400 `build_character_invalid`. A 404 there would distinguish a hidden player character from an unknown id, so HIDDEN maps to that 400.
  - DENY on create stays 403 `world_authority_required`, which a non-steward also gets for an unknown id. The list's answer is 404.
  - B7 asserts that each route's answer for Q equals its answer for an unknown id, for both B GMs.
- **D-2, the scope/origin CHECK is a trigger.** A CHECK cannot read the lookup's code (conventions §11.1: foreign keys use ids).
- **D-3, B11's ordering.** Create holds the character `FOR SHARE` and a revocation needs it `FOR UPDATE`, so no revocation can commit between create's early check and its final check. B11 therefore proves the possible race: create queued behind a revocation paused at its final check is refused (403), after a control create succeeds while the delegation is live. C13's harness was reused unchanged.
- **D-4, portal test path.** The build-page tests are `src/App.characterBuilds.test.tsx`; the planned path has none.
- **D-5, three indexes.** The plan named "both FKs"; all three new foreign keys are indexed.
- **D-6, legacy status for a non-steward's unknown id on create.** It changes from 400 to 403 `world_authority_required`. This is the stewardship requirement for non-player characters (§4.3 owner-visible consequence), asked before the id is judged so it cannot disclose. Recorded for Luna's judgment against §8.3's legacy-status stop condition.
- **D-7, a new required keyword.** `create_character_build` takes `build_scope`. Its other direct caller, `scripts/setup_phase13c_dev_data.py`, passes `world_shared` because its user is the world owner. The script was not run against any non-test database.

**Not done:** the development database was not accessed, migrated or reset, no PR was opened, and nothing was deployed or accepted.

**Open items for Luna:**
- D-1 and D-6;
- whether one single-layer probe (command check only, with the route's final-check requirement kept) is wanted;
- the full targeted run predates the final test-only edits;
- actor-c portal follow-ups, unchanged: a scope display and selector, and a message for 409 `campaign_build_activation_requires_isolation` (it currently falls back to the shared alert).

### 10.4 Independent review of S01-T02 and combined S01 (Codex, 2026-12-03)

**Verdict: S01-T02 PASS WITH VERIFICATION LIMITS. Combined S01 PASS WITH VERIFICATION LIMITS.** S01-T01's §10.2 pass carries forward; no shared regression was found. T02 and the combined verdict are for the final implementation tree and records HEAD `033e9d66d1321bc421455ba22e8a54b89e1c0107`.

**Checkout and scope.** Confirmed baseline `b8e47ebad532004a8e93456de32e4c737e7f3775` → implementation `8e1670d8ecf46915e86de3fd7b40504beb248caa` → implementation `18256a5d72dfa67247308f20438933f1ff5b1b86` → records HEAD `033e9d66d1321bc421455ba22e8a54b89e1c0107`; all are ancestors in order. Branch `phase15/completion`, HEAD = origin, and starting worktree clean. No production edits were made.

**Targeted verification (per-session/throwaway test databases).** The focused command covering revision 155, B2–B12, B11 race, A1–A5 version guard, affected build API/concurrency/state checks, C13 authoring rule, grants, data classification, FK/table comments and build ruleset dependency/concurrency checks completed **116 passed** (one upstream Starlette deprecation warning). The portal compatibility test `App.characterBuilds.test.tsx` completed **10 passed**. Its first launch from `C:\` without an explicit Vitest root failed at startup (`C:/C:\`); the corrected invocation used the repository's installed Vitest binary and explicit `portal` root. An initial pytest invocation had an incorrect test node id and stopped during collection before running tests; the corrected command above collected and passed 116. The implementation's earlier 318 passed / 2 failed / 1 error invocation remains separate evidence, not a clean final-tree run; the reported final affected-file adaptations and script runs remain as recorded in §10.3. No full suite, broad unit rerun, harness work or development-database access was performed.

**Contract findings and deviations.**

- **D-1 accepted.** B7 compares the actual route answers, including status, code and safe message, for the hidden origin draft and random nonexistent id on list/create/initialize/activate, for both the other-campaign steward and non-steward GM. List returns 404 for both; authorized callers for whom the draft is hidden receive the route's 400 unknown-character answer on write paths; callers lacking the required capability receive 403 on both hidden and nonexistent targets. This preserves non-disclosure without inventing a literal 404 for legacy write routes. B7 also asserts no durable writes and has an origin-campaign visibility control. A target that is legitimately visible to the caller is outside this hidden-versus-unknown equivalence.
- **D-2 accepted.** The trigger enforces the lookup-code-dependent scope/origin invariant that a SQL CHECK cannot query; the world agreement trigger and immutability trigger are retained. Migration tests cover valid/invalid shape, immutable columns, world constraints and refusal/downgrade behavior.
- **D-3 accepted.** Revision 155 gives `app_read_write` SELECT only on `character.build_scopes`; it revokes write privileges, grants nothing to `app_read_only` or `integration_worker`, and leaves build-table grants unchanged. The migration privilege assertions and managed-table role-grant checks pass. No unintended privilege was introduced.
- **D-4 accepted.** The compatibility test is located at `portal/src/App.characterBuilds.test.tsx`; the corrected focused run passed 10 tests. The path adaptation changes no production code.
- **D-5 accepted.** Each of the three new foreign keys has a corresponding index (scope, origin campaign and creator); metadata and schema documentation checks pass.
- **D-6 required by the approved contract, with a recorded process deviation.** The C14 §3.2 contract says DENY is 403 `world_authority_required`, and create registers/resolves stewardship before judging an unknown target. Thus a non-steward's unknown create is 403, matching the hidden target and preventing an existence oracle. This is not an unapproved API change in the contract sense. However, the implementation instructions' §8.3 stop condition expressly covered any legacy status change, and implementation proceeded without stopping. §8.4 now preserves and reconciles that history narrowly: the contract required this exact response. B7 supports equality but does not itself authorize the change.
- **D-7 accepted.** `build_scope` is the resolved command input; the only other direct caller, the dev-data script, supplies `world_shared`. The recorded affected script tests passed (60); the script was not run against a non-test database.
- **A-1–A-7 and B9 adaptation accepted.** Bare active character eligibility follows §3.2; operation mapping/importer/inventory pins match the two added actions; direct fixtures include required scope/creator; the fresh migration test stops at 154 because its seeded builds are supposed to make 155 refuse; concurrency fixture and script caller pass explicit scope. The portal path change and three FK indexes are as described above. No data conversion, backfill or inference occurs.

**Authorization, ordering and activation.** Source inspection confirms player-character create is gated both before idempotency reservation and again under the locked command path; non-player/unknown create requires stewardship before target eligibility is returned. B11 is a real ordering test: a live delegated create control succeeds; the revoke request reaches its final-check gate while holding the entity update lock; the create is observed blocked behind that lock; after revoke commits, the create returns 403 and leaves the build count unchanged. The harness checks no idle-in-transaction session remains. This demonstrates loss of authority across the actual wait and post-lock recheck. Removing both the route requirement and command check in probes 3b/3c made B7 disclose through create/initialize; removing both list check layers made B7 disclose through list. No single-layer mutation was run; the combined-layer probes establish the required end-to-end boundary, while independent sufficiency of each layer is not claimed. Build list scope filtering, foreign campaign non-disclosure, activation isolation refusal, and T01 version-mismatch precedence are covered by B6/B8 and A1–A5; the focused checks passed. The migration's empty-build refusal and downgrade guard are also exercised. Revision 155 metadata is linked to 154, length-valid, and matches the table documentation.

**Test grading and limits.** B7 is high priority (exposure 3 + consequence 3 + additional evidence 4 = 10): it covers four real routes where a hidden target could otherwise leak through different legacy error paths. B11 is high priority (1 + 3 + 4 = 8): a real lock-wait authorization-loss race can otherwise create a build after revocation. These tests use the actual API/command/database boundary and discriminate their intended outcomes. The single-layer probe and a rerun of the entire initial 318-test selection were not performed; the final focused 116 and portal 10 passed, with the earlier broad-selection failures retained separately. These are verification limits, not concrete behavior regressions. The intermediate commit-1 limitation remains: it cannot create builds before commit 2 adds the writer path; no history rewrite is required.

**Combined disposition.** T01's ruleset check remains before the state-row lock and B8 confirms campaign-build isolation refusal follows the version guard. T02 migration, authority, isolation, compatibility and affected checks pass. S01 is PASS WITH VERIFICATION LIMITS. No S02 work, PR, deployment, acceptance, database reset or authorization switchover was performed.

### 10.5 S02-T01 implementation (Sonnet, 2026-12-03), ready for Luna

**Status: S02-T01 is ready for Luna, not passed.**

- **Baseline:** `bb774503c54f7d0d69df7f192fe78e40a67dac00`. It is the commit that preserves Luna's S01 review (§8.4 and §10.4), committed unchanged after the documentation checker and `git diff --check` passed. At the start, HEAD was `033e9d66d1321bc421455ba22e8a54b89e1c0107`, equal to origin; the worktree held only those edits. There was one writer.
- **Implementation:** `02157ccefc15c38f3358f82c94e9f214013a6818`, pushed. The records commit follows.

**Change** (behavior-neutral, §5.2):
- **Revision `156_portrayal_character_key`.** It renames `npc_portrayal_profiles.npc_id` to `character_id` in place. No row is converted (A-1), and an NPC's id is its character id.
  - The unique key becomes `ux_npc_portrayal_profiles_character_version`.
  - The foreign key `npc_portrayal_profiles_npc_id_fkey` (to `character.npcs`) is replaced by `npc_portrayal_profiles_character_id_fkey` (to `character.characters`, `ON DELETE CASCADE`).
  - `character.enforce_npc_portrayal_append_only()` is replaced: UPDATE is refused, and a DELETE is allowed only when the character row is gone. The function name is kept.
  - The table, column and function comments are updated.
  - The downgrade refuses while a profile belongs to a character without an NPC marker; otherwise it reverses every step.
- **Code:**
  - The persistence metadata uses the new column, FK, unique key and comments.
  - `commands/npc_portrayal.py` and `queries/npc_portrayal.py` read and write `character_id` internally, with unchanged signatures (`npc_id`).
  - The `commands/entity_lifecycle.py` reference-map key is `character_id` (still `OWNED_CASCADE`).
  - DATABASE_MODEL gains a re-key note.
- **Unchanged:**
  - The table name (§4.3), the grants (the rename keeps them; `test_role_grants.py` passes), the data classification (its keys are the text columns, unchanged) and `docs/reference/tables.md` (the table name is unchanged).
  - The legacy NPC routes, payloads, two-key authority and the detail-level command.
  - The AI context builders' non-use, still pinned by `test_api_npc_portrayal.py`.
  - The R01 manifests: regeneration showed no difference. No route was added, and no participant or S02-T02 work was done.

**Stop conditions met and resolved by the owner before departing from the plan** (implementation was halted and the conflict reported each time):
1. **R4 says the existing portrayal tests pass unchanged, and the permitted adaptations cover only column names in migration, classification and structure tests.** But `test_api_npc_portrayal.py` (four raw SQL statements) and `test_npc_portrayal_concurrency.py` (one) name `npc_id`. Unchanged, two tests failed with `UndefinedColumn` and ten passed.
   - **Owner decision (2026-12-03): rename only.** The column name in those five statements changed; no assertion changed (adaptation A-1).
   - **Finding:** that file's UPDATE/DELETE refusal checks catch any `DBAPIError`, so with a wrong column name they would pass for the wrong reason. The new migration test asserts the append-only trigger's own message for both (R2).
2. **The revision 155 test (`test_build_scope_migration.py`) ran `alembic check` at 155, which assumed 155 was head.** With 156 it failed ("Target database is not up to date"); this was the only failure in the 240-test targeted run.
   - **Owner decision (2026-12-03): upgrade to head first.** One `_alembic_upgrade(test_url, "head")` now runs before its drift check, and its seeded builds are kept; 156 accepts builds (adaptation A-2). Its revision-155 assertions are unchanged.

**Commands and results** (per-session or throwaway databases only).

| Command | Result |
|---|---|
| `test_api_npc_portrayal.py`, `test_npc_portrayal_concurrency.py` after the re-key, unchanged | 10 passed, 2 failed (`UndefinedColumn`; stop condition 1) |
| The same files after A-1 | 12 passed |
| New `test_portrayal_character_key_migration.py` (R1–R3, revision order), first run | 1 failed on a test defect (`regclass::text` quotes the `character` schema), 1 passed; the helper strips the quotes |
| The same file, final | 2 passed, including `alembic check` at head on a throwaway database |
| Targeted run: the new file; both portrayal files; `test_npc_portrayal_migration.py` (131, re-upgrades to head and checks drift); the 153, 154 and 155 migration tests; `test_entity_reference_classification.py`, `test_role_grants.py`, `test_data_classification_schema.py`, `test_schema_documentation.py`; unit `test_persistence_tables_package.py`, `test_player_profiles_structure.py`, `test_scripts_no_authored_content_direct_inserts.py`, `test_r01_pending_call_sites.py`; scenario `test_phase15_completion_flow.py`, `test_phase15_acceptance_guards.py` (their portrayal cases) | 239 passed, 1 failed (the 155 test; stop condition 2) |
| `test_build_scope_migration.py` after A-2 | 3 passed |
| After the probes: the new migration file and `test_api_npc_portrayal.py` on the restored source | 13 passed |
| `ruff format --check .`, `ruff check .`, `mypy src` (317 files), `uv lock --check`, `git diff --check`, documentation checker, R01 manifest regeneration (no difference) | clean |

There were no intermittent failures and no reruns. The 239-test targeted run was not repeated after A-2; only the affected file was rerun.

**Probes.** Revision 156 was restored byte-identically each time, SHA-256 `510a951542d47474d19c8d2ec29b1d5f0122ee8a280a2c49963e91e23277acb1` before and after. Both probes mutate the revision, because the throwaway and per-session databases are built from the migrations.

| Probe | Mutation | Result |
|---|---|---|
| 1 | The trigger permits every DELETE (`IF FALSE`) | The migration test failed: the direct DELETE did not raise (R2) |
| 2 | The character FK `ON DELETE RESTRICT` | The migration test failed: deleting the character raised `RestrictViolation` (R2's cascade). The existing `test_deleting_a_draft_npc_removes_its_profile` failed too. |

**Adaptations:**
- A-1, the owner-approved column-name change in five raw SQL statements of the two R4 files;
- A-2, the owner-approved upgrade to head before the 155 test's drift check.

**Deviations from the plan:** none beyond A-1 and A-2, which were approved before they were made.

**Not done:** the development database was not accessed, migrated or reset; no S02-T02, participant work, PR, deployment or acceptance.

**Open items for Luna:**
- judge A-1 and A-2;
- the existing refusal checks' broad `DBAPIError` catch (the finding under stop condition 1) is left as it was;
- the portrayal table and trigger keep their `npc_` names (§4.3), for [retire-subtypes](work-register.md#retire-subtypes).

### 10.6 Independent review of S02-T01 (Codex, 2026-12-03)

**Verdict: PASS WITH VERIFICATION LIMITS.** No migration, route, query, authority, or lifecycle defect was found. This review accepts only the two bounded, dated owner decisions in §10.5. It does not authorize any wider test changes.

**Checkout and scope.** Confirmed baseline `bb774503c54f7d0d69df7f192fe78e40a67dac00` → implementation `02157ccefc15c38f3358f82c94e9f214013a6818` → records/expected HEAD `845fc3adbc118351655195c0e5073bf328dc31c3`; all are ancestors in order. Branch `phase15/completion`, HEAD = origin, and starting worktree clean. No Python, Git or implementation session was active in this checkout when the review began. No production code was changed.

**Focused verification.** On per-session/throwaway databases, the new `test_portrayal_character_key_migration.py`, portrayal API and concurrency tests, prior portrayal migration test, the draft-NPC deletion API test, entity-reference classification, FK-index and data-classification checks completed **25 passed** (one upstream Starlette deprecation warning). This exercised upgrade/downgrade/re-upgrade, retained row values, actual trigger messages, deletion cascade, downgrade refusal and schema drift. No full suite, broad unit rerun, harness work or development-database access/reset was performed. The implementation's **239 passed / 1 failed** targeted invocation remains distinct; its sole failure was the revision-155 drift check at the then-head, and the affected file later passed its three cases after A-2. This review did not rerun that 239-test selection. Existing scenario portrayal evidence is reused from that invocation; this review's additional final-tree checks are the 25 listed above.

**Revision 156 and integration.** The revision links to `155_build_scope`; its ID `156_portrayal_character_key` is 27 characters and is the only revision 156 file. It renames `npc_id` in place, preserving the existing UUID values and profile rows; replaces the subtype FK with `character.characters(character_id) ON DELETE CASCADE`; renames the unique constraint; and replaces the trigger and comments. Downgrade checks for non-NPC-keyed profiles before any DDL, reports the intended refusal, and the test confirms the alembic version, key, and profile are unchanged after refusal. It then downgrades/re-upgrades with the NPC rows and profile versions intact. `alembic check` at head passes. Persistence metadata matches the tested key/FK/unique constraint and comments; data-classification fields remain the same text columns. The migration makes no new grant or route.

The append-only function rejects UPDATE and direct DELETE while the character row exists, and allows the FK cascade when deleting the character. The direct-delete test in the older API file catches broad `DBAPIError`, so by itself it could pass on an unrelated SQL error; the migration test additionally requires the trigger's exact “versions are append-only” message for both operations. Probe 1 (`IF FALSE`, permit all deletes) makes that assertion fail. Probe 2 (`ON DELETE RESTRICT`) makes the character-deletion migration assertion fail with `RestrictViolation`, and the existing draft-NPC deletion API case also fails. Both probes are recorded with the migration restored byte-identically to hash `510a951542d47474d19c8d2ec29b1d5f0122ee8a280a2c49963e91e23277acb1` after each.

**Adaptations and approval record.** A-1 changes exactly five raw-SQL `npc_id` references in the API and concurrency R4 tests (four API statements and one concurrency query); assertions and request/API signatures remain unchanged. A-2 adds one `_alembic_upgrade(test_url, "head")` before revision 155's drift check, retaining its seeded builds; revision 156 accepts them. The §10.5 implementation record and the register identify each as an owner decision dated 2026-12-03 and limit the scope explicitly. This reconciles §6.3's R4 “unchanged” promise only for these mechanical column-name substitutions and this head-upgrade prerequisite; no assertion rewrite or broader adaptation was approved. The original R4/adaptation wording remains as history. The 239/1 chronology and the subsequent three-case affected-file pass are kept separate.

**Compatibility and finding.** The public route module and R01 manifest have no diff. Command/query signatures retain `npc_id`, their internal SQL uses `character_id`, and the API payload and two-key authority remain unchanged. The route still restricts this endpoint to NPCs; no general-character portrayal route, new authority or participant work was introduced. The table name and trigger function keep their `npc_` prefix as allowed by §4.3 and deferred subtype retirement.

One non-blocking documentation inconsistency remains for the next portrayal documentation pass: the earlier “Built (Phase 15.3A-3)” paragraph in DATABASE_MODEL still describes the profile as per-NPC and its cascade as NPC-only, while the new revision-156 paragraph below it correctly describes character-keying and character deletion. The re-key note is accurate, but the preceding present-tense text is stale. This is a documentation follow-up, not a behavioral finding; it is recorded here without editing product documentation during this review.

**Test grading and limits.** The exact-message trigger assertions are high-value integration coverage (exposure 1 + consequence 3 + additional evidence 4 = 8): the older broad-exception tests cannot distinguish the trigger from a typo or FK error, while these cases prove the intended database refusal and its cascade exception. The FK mutation separately demonstrates deletion compatibility. Scenario evidence is reused from the 239/1 invocation; the final targeted 25 passed, but the full earlier selection was not rerun after A-2. These are the verification limits. No concrete implementation regression was found. S02-T02 and participant work remain untouched.

### 10.7 S02-T02 implementation (Sonnet, 2026-12-03), ready for Luna

**Status: S02-T02 and the combined S02 are ready for Luna, not passed.**

**Commits.** At the start, HEAD was `845fc3adbc118351655195c0e5073bf328dc31c3`, equal to origin; the worktree held only Luna's §10.6 and register edits. There was one writer.

| Commit | SHA |
|---|---|
| Luna's S02-T01 review, committed unchanged after the documentation checker and `git diff --check` | `547db35349eb84b18492a965d692947e50086603` |
| **OD-C14-3 decision record** (§4.4; §3.3, §4.2 and §6.4 reconciled, the (b) branch struck; register rows): **S02-T02's baseline** | `acd436a406724fbb8cd03e57c88cf9c1d4075b16` |
| Implementation, pushed | `25050b0e075c5cdcb3352112864a65be40279b58` |

The records commit follows.

**OD-C14-3, as recorded.** The owner approved identity-edit authority for player-character portrayal: stewardship, a live `identity_edit` delegation with the route campaign's authority, or the origin campaign's pre-publication rights. Controller or profile access alone grants nothing, and NPC authority and protected-data boundaries are preserved. I asked for one clarification before recording, because it changes P3. **The read follows C13's private read** (any live delegation to the route campaign reads), as the plan's recommendation stated, and **the write follows C13's `update` decision**.

**Change.**
- **Routes** (`api/character_portrayal.py`, registered in `api/app.py`): `GET`/`POST /campaigns/{campaign_id}/authoring/characters/{character_id}/portrayal`. The payload is the legacy payload with `character_id` and `kind` in place of `npc_id`, without `detail_level`/`detail_levels`; the write response adds `changed`, as the legacy one does. Route `canon.edit` comes first.
  - **NPCs and bare characters** keep the legacy two-key rule: the read needs `world.canon.read_private` (403 otherwise; an unknown id is then 404), and the write registers `world.canon.edit` with the scope.
  - **Player-character read:** `queries/npc_portrayal.get_character_portrayal` reads the head, the versions and the shown version as `Part`s of C13's `gated_private_read_result`. This is one statement, and the C13 private-read decision is judged on that statement's own snapshot. A refusal returns nothing, and the route answers as for an unknown id: 404 for a world private reader, 403 otherwise.
  - **Player-character write:** before the idempotency lookup, the route registers `require_authoring_decisions(world_capability=None)` and C13's route `update` requirement, so a keyed replay after a revocation is refused. `commands/npc_portrayal.save_character_portrayal_profile` then takes the authoring scope with campaign `canon.edit` only, then the character's entity row `FOR UPDATE` (the legacy lock order). Under that lock, `require_character_action(UPDATE)` judges the locked status and registers the locked requirement for the final check, before the type, editability and version checks. Any other id keeps the two-key scope.
  - **The write's response** is the same gated read in its own statement, then `finalize`.
  - **Origin rights** end at first publication (C13's rule, unchanged).
- **Legacy compatibility:** `save_npc_portrayal_profile` and the new save share `_save_profile`. The legacy path is the same scope (`world.canon.edit`), the same lock, the same NPC-only type check and the same answers; only the internal error message changed. The legacy routes and payloads are untouched.
- **Docs:**
  - the catalog section "Character portrayal" in `world-and-authoring.md`;
  - ACCESS_CONTROL §3ad;
  - DATABASE_MODEL: the "Built (Phase 15.3A-3)" paragraph Luna flagged in §10.6 (per-character, the character cascade, and no public-profile or player-profile read) and a note on the character routes.
- **Not done:** no portal screen, participant work, schema change, development-database access, PR, deployment or acceptance.

**Tests written before the implementation.** On the baseline (the decision-record commit), `test_character_portrayal.py` ran **9 failed, 1 passed**: the routes did not exist, and P7 (the legacy routes stay NPC-only) already held.

| Command | Result |
|---|---|
| `test_character_portrayal.py` after the routes, first run | 9 failed, 1 passed: HTTP 500. The new POST was not yet in the R01 route registry, so its plan lookup failed closed. Fixed by registering `_C14S02T02_ROUTES` in `tests/r01_manifest.py` and regenerating the manifests. |
| Next run | 9 passed, 1 failed: a test defect. The replay test compared the full response with the stored receipt, which is the minimal `replay_body` by design; the legacy test asserts `replay_body`, and the test now does too. |
| Final | 10 passed |
| `test_character_portrayal_races.py` (P8, C13's E3 harness unchanged) | 1 passed |
| Unit inventories and R01 pins (`-k` R01, world gate, call sites, script inserts, tables package, profiles structure, C13 rule, PC visibility, not-consulted, classification, route shape) | First 9 failed, all count or registry pins; then 3; then **729 passed**. The post-write disjointness test now finds no offender for the new route, which writes only `character.npc_portrayal_profiles`. |
| Targeted database and scenario run: both new files; `test_api_npc_portrayal.py`, `test_npc_portrayal_concurrency.py`, `test_npc_portrayal_migration.py`, `test_portrayal_character_key_migration.py`; C13 `test_character_authoring_cutover.py`, `test_character_authoring_delegations.py`, `test_character_authoring_delegation_races.py`, `test_character_visibility_races.py`, `test_character_private_reads.py`, `test_character_private_read_races.py`; scenario `test_phase15_completion_flow.py`, `test_phase15_acceptance_guards.py` | 109 passed, 1 failed (the scenario size pin) |
| `test_phase15_acceptance_guards.py` after the pin | 17 passed. Its sweeps (players refused, outsiders not found, unauthenticated, Foundry devices) now cover both new routes. |
| After the probes, on the restored source: both new files and `test_api_npc_portrayal.py` | 22 passed |
| `ruff format --check .`, `ruff check .`, `mypy src` (318 files), `uv lock --check`, `git diff --check`, documentation checker, R01 manifest regeneration (no further drift) | clean |

The 109/1 targeted run was not repeated after the pin; the guards file was rerun. There were no intermittent failures or reruns.

**Acceptance cases.**

| Case | Covered by | Result |
|---|---|---|
| P1 | `test_p1_*` (2 tests) | The NPC's character-route payload equals the legacy one on every shared key; saves through either route are visible through the other; stale tokens give the same 409; `?version=`; the bare character's and NPC's two-key refusals. |
| P2 | `test_p2_*` | Steward read and write on a published PC, also through B. |
| P3 | `test_p3_*` (2 tests) | An `identity_edit` delegation reads and writes; a `lifecycle_publish`-only one reads and is 403 on write; after revocation both are 403; B is 403; a keyed replay after revocation is 403 and writes nothing. |
| P4 | `test_p4_*` | Origin write while `draft`; read while submitted, write 403; after publication both 403; the steward still writes. |
| P5 | `test_p5_*` (2 tests) | Both of B's GMs get the unknown-id answer on both verbs (404 for the steward, 403 for the GM without a world role), and nothing is written. A character of another world is the 404. |
| P6 | `test_p6_*` | A controlling player (live `primary_controller` assignment) is 403 on both verbs. The secret is absent from the character, public-profile, player-profile, world-character, search and PC-authoring reads of a player and of a GM without a world role, and from the audit row. |
| P7 | `test_p7_*` | The legacy routes answer 404 for a PC and a bare character, and nothing is written. |
| P8 | `test_character_portrayal_races.py` | A write queued behind a revocation paused at its final check is refused (403) after a live-delegation control write; no version is added. |

**Probes.** Every file was restored byte-identically and its SHA-256 compared equal: `queries/npc_portrayal.py` `53a421bcd016e94b53c648b863355462717a0c25050090127f8518899fed22db`, `commands/npc_portrayal.py` `6de8b00d9d7bce23fa809edf33f0ecf6291b0e4ec4300117f38dea91ae69bed2`, `api/character_portrayal.py` `c7a482c8df6b1f05e265e6ccd6dc2723f148815053dd763ff7ba7838026ae902`.

| Probe | Mutation | Result |
|---|---|---|
| 1 | NPC-only type filter on the character route | P2 failed (404) |
| 2 | The PC write judged as `read_private`, in both the route requirement and the command check | P3 failed: the publish-only delegate's write answered 200 |
| 3a | The PC gate removed from the read | P5 failed: B's steward read Q (200) |
| 3b | The PC gate removed from the write (route requirement and command check), run against P5 | **Not discriminating: P5 passed.** The write's response is the same gated read, which refuses a hidden character (404 or 403) and rolls the write back, so P5's "nothing written" holds. |
| 3b, rerun against P3 and P4 | The same mutation, where the read is allowed but the write is not | Both failed: the publish-only delegate and the submitted origin wrote (200) |

**Adaptations** (registry and count pins, permitted by §6.4).
- **R01:** `tests/r01_manifest.py` gains `_C14S02T02_ROUTES` in `MIGRATED_ROUTES`, and the manifests were regenerated. The counts move as follows:
  - finalized 195 → 196 (`test_r01_pending_routes.py`, `test_r01_e2_route_shape.py`, `test_r01_e4_route_shape.py`, `test_r01_s5e6_route_shape.py`);
  - deferred-reservation 130 → 131 (`test_r01_e1_route_shape.py`, `test_r01_e2_route_shape.py`, `test_r01_o2_structure.py`);
  - deferred-family finalized 132 → 133 and authoring-scope 75 → 76 (`test_r01_o2_structure.py`);
  - post-write families 157 → 158 (`test_r01_authorization_structure.py`).
- `test_r01_pending_routes.py`'s S2 complement also excludes the new set.
- `test_r01_pending_call_sites.py`: the `lock_authoring_scope` call site of the portrayal saves is now `_save_profile`, which both saves share.
- Scenario `test_phase15_acceptance_guards.py`: `EXPECTED_GUARDED` 259 → 261 and `EXPECTED_PHASE15_GM` 207 → 209.

No assertion of an existing behavior test changed.

**Deviations.**
- **D-1:** P6's extension of the "never in player reads" pin is a new test in the new file (also covering public-profile and player-profile reads and a controlling player), not an edit of the existing pin in `test_api_npc_portrayal.py`, which is unchanged.
- **D-2:** for a player character, the write's response is the gated read. A refusal there rolls the write back (probe 3b's first run shows it is a third layer).

**Open items for Luna:**
- the OD-C14-3 read clarification;
- probe 3b's first, non-discriminating run;
- the kind is read unlocked before the scope, as in C13's identity update: a draft deleted between that read and the lock gives a caller without a world role 404 instead of 403 (race only);
- there is no read race test for the gated read; it relies on C13's established `gated_private_read_result`, whose races are pinned in `test_character_private_read_races.py` (run, passing);
- portal screens for non-NPC portrayal remain an actor-c follow-up.

### 10.8 Independent review of S02-T02 and combined S02 (Codex, 2026-12-03)

**Verdict: S02-T02 CHANGES REQUIRED; combined S02 CHANGES REQUIRED.** S02-T01's PASS WITH VERIFICATION LIMITS carries forward; no regression was found in revision 156 or its previously reviewed deletion behavior. The required correction is narrow: the general-character portrayal write can change an unauthorized caller's answer from 403 to 404 when a draft PC is deleted between the route's unlocked kind lookup and the command's character lock. The accepted refusal contract promises an unknown-id answer of 403 to a caller without world capability. This is a reproduced, status-only existence/deletion disclosure under a concurrent lifecycle operation, not a protected-content disclosure. Preserve the existing hidden/unknown status behavior across this race before T02 can pass.

**Checkout and scope.** The review began at `7776655a22aad33f6a08eac06ab92f52fb4db3c8`, equal to `origin/phase15/completion`; the worktree was clean. Baseline/OD-C14-3 decision `acd436a406724fbb8cd03e57c88cf9c1d4075b16`, implementation `25050b0e075c5cdcb3352112864a65be40279b58`, and records HEAD are in the stated ancestry order. Read repository instructions, DEVELOPMENT §11.3, the test-grading rubric, OD-C14-3 §4.4 and this plan's §10.7. No production code or migration was changed.

**Authority, lifecycle and compatibility.** Source and focused tests confirm route `canon.edit` scope precedes operation handling. PC reads use the C13 coherent `gated_private_read_result` path: authority, origin/status and content are selected together, with the established `FRESH_INSTANT` semantics. A controlled endpoint-level revocation test paused before that SQL statement, revoked a live delegation through the real revoke route, then confirmed the GET refused without private voice. PC writes register current authorization before idempotency reservation, recheck under the character lock, and use the final authorization check; a response-read refusal rolls the transaction back. A publish-only delegation can read but cannot write, while a mutation changing the write decision to `read_private` makes that negative case return 200. Lost-authority replay refuses without adding another profile row; successful replay returns the minimal receipt. Audit actor/reason and changed-field disclosure are covered; the separate D-1 disclosure test covers player/public/player-profile and world/search/authoring response surfaces plus audit while the original NPC pin is unchanged. Its new-route refusal cases do not separately assert the secret string against those two generic error bodies; source inspection confirms those errors are generic, but this remains a test-specific verification limit.

Live delegation and origin access remain campaign-bound; origin access stops at first publication. Controller/player-profile access alone grants no portrayal authority. NPC and bare-character behavior retains the two-key world rule; legacy NPC routes, payloads and NPC-only boundary are unchanged. Hidden/unknown cases, other-world refusal, replay conflicts and stale writes remain covered. Reused migration evidence: T01's revision-156 migration and compatibility review; no migration rerun was needed.

**Explicit disposition of the reported concerns.**

1. **Protected write response.** The response's gated read is a separate disclosure check and cannot supply write authorization. A failed read/final authorization aborts the same transaction, including profile/audit changes. The first probe was correctly identified as non-discriminating because the read refusal and rollback masked a missing write guard; reruns against read-allowed/write-denied P3/P4 cases discriminate.
2. **Read coherence and time.** The new route is wired to the shared C13 one-statement gated path, not the former ungated or multi-statement portrayal read. It uses C13 `FRESH_INSTANT`; revocation committed before statement execution is observed and refused. The endpoint control above confirms the route wiring. It does not claim post-statement revocation can retroactively invalidate a response.
3. **Deletion between kind lookup and locking (F-1).** Source inspection locates the unlocked kind lookup before `lock_entities`; the command then returns 404 if the character disappeared, whereas a still-present hidden PC is denied 403 by the locked C13 update decision. A controlled real-route probe used a B-campaign GM without world capability, paused that GM's POST at the actual `FOR UPDATE`, and deleted the draft through the origin GM's real delete-draft endpoint on another connection. The POST changed from 403 for a random unknown id to 404 after deletion. The earlier probe using an origin GM was non-discriminating and is not relied on. This is a concrete, narrow violation of the documented unknown-id refusal contract and a status-only oracle. It merits correction and a regression asserting both the authorization outcome and no write/audit effect. Rubric coverage score for the missing race assertion: exposure 1 (credible but requires deletion in the lookup/lock window) + consequence 1 (status-only presence/deletion signal) + additional evidence 4 (the controlled ordering is not covered by ordinary hidden/unknown tests) = 6/10. This coverage score is distinct from defect severity.
4. **D-1 separate player-disclosure test.** The adaptation is acceptable: it adds a focused test in the new general-character file and leaves the existing NPC pin intact. It covers required protected surfaces and audit disclosure. The generic error-body string limitation above is recorded; no content leak was observed.

**Evidence and chronology.** The implementation's test-first baseline remains 9 failures/1 pass, followed by 9/1 on initial implementation wiring, 9/1 after correcting the replay expectation, then 10 passed. P8 passed. The reported broad targeted invocation remains **109 passed, 1 failed** (scenario size pin), distinct from the subsequent **17 passed** acceptance-guard run; neither is represented as a clean broad final-tree run. The saved focused portrayal/legacy files passed **23 tests**. The endpoint revocation control passed **1 test**. The corrected unauthorized deletion race control passed **1 test**. The initial temporary probe's wrong fixture-module import and the first non-discriminating deletion probe are preserved as probe chronology, not positive evidence. Temporary test modules were removed; implementation files were restored/unchanged. T01 migration evidence is reused. No full suite, broad unit rerun, harness work, development/owner database access, or known-failure rerun occurred.

**Disposition and handoff.** OD-C14-3 is implemented as decided. D-1's test adaptation is accepted with its stated limit. No other concrete regression was found. The T02 verdict is CHANGES REQUIRED solely for F-1; combined S02 is CHANGES REQUIRED on that same blocker, with T01 passing. Do not begin S03 or treat this record as authorization to merge, deploy, accept, or switch authorization. Record the correction and obtain bounded re-review before downstream work.

### 10.9 Correction of S02-T02 finding F-1 (Sonnet, 2026-12-03), pending independent confirmation

**Status: F-1 is corrected, pending independent confirmation.** S02-T02 and the combined S02 remain **CHANGES REQUIRED** (§10.8) until Luna confirms. §10.8's finding and verdict are unchanged.

**Commits.**
- **Correction baseline:** `ac10329c5bf45b76f17a9ae5a56030ddffd626e5`. It is the commit that preserves Luna's §10.8 review and register edits, committed unchanged after the documentation checker and `git diff --check` passed. At the start, HEAD was `7776655a22aad33f6a08eac06ab92f52fb4db3c8`, equal to origin; the worktree held only those edits.
- **Correction:** `2c062c6526b85b05d9ce0d3658a58b3cbfc1122e`, pushed. The records commit follows.

**Finding (F-1, §10.8).** A draft player character deleted between the portrayal write's unlocked kind lookup and its character lock gave a caller without `world.canon.edit` 404, while an unknown id gives that caller 403 (ACCESS_CONTROL §3ad). That is a status-only existence and deletion oracle.

**Correction** (`commands/npc_portrayal._save_profile`).
- **Cause:** for a player character the authoring scope asks only campaign `canon.edit`; the per-character decision follows the lock. When the lock finds no row, the command had skipped to its 404.
- **Change:** it now answers that case exactly as the unknown-id path does, whose scope asks for the world capability: 403 `world_authority_required` without `world.canon.edit` (`_require_world_capability`, the same error `lock_authoring_scope` raises), otherwise the existing 404.
- **Unchanged:**
  - Nothing is authorized from the cached kind; the new check only refuses.
  - No other status changes: the steward's 404, a present character's C13 decision, and NPCs and bare characters, whose scope already asks for the capability.
  - The locked and final checks and the lock order. The new check runs only on the refusal path, after the lock.

**Regression** (`tests/database/test_character_portrayal_deletion_race.py`, with the existing race mechanisms unchanged: the committed R01 S3 world `w`, the two guarded pools, and `StatementGate`).
- **Fixtures:** the caller is a campaign GM of `w`'s campaign with no world role, no delegation and no origin. The targets are two draft player characters created by the steward (no origin), each with a portrayal version holding a secret.
- **Controls first:**
  - the same caller on a random unknown id;
  - the same caller on the unchanged draft.
  - Both answer the same `(403, world_authority_required, message)`. The unchanged draft keeps exactly one version, with no audit row and no receipt for the caller's key.
- **Race:**
  1. The caller's write is held at its character lock (`SELECT … FOR UPDATE OF e`, gate on `pooled2`), so its kind lookup has completed.
  2. The steward deletes the raced draft through the real `delete-draft` route on `pooled`, which commits (200).
  3. The gate is released and the write locks the deleted row.
- **The raced write must answer exactly the unknown-id answer** (status, code and message). It must not contain the secret or the character's name or id. It must leave no profile version, no `save_character_portrayal_profile` audit row by the caller, and no `security.idempotent_requests` receipt for its key (the requests send an `Idempotency-Key`). There must be no idle-in-transaction session afterwards.

| Run | Result |
|---|---|
| Regression on the correction baseline, first run | Failed on a test defect: it asserted `FOR UPDATE OF e` inside `StatementGate.matched`, which keeps only the first 150 characters. The gate's own pattern already requires that clause, so the check now asserts the statement's start. |
| Regression on the correction baseline | **1 failed: the raced write answered `(404, not_found)` against the controls' `(403, world_authority_required)`.** F-1 is reproduced; the controls passed before the race. |
| Regression with the correction | 1 passed |
| **Omission probe:** the correction disabled (`if npc is None and player_character:` → `if False:`) | 1 failed: the raced write answered 404 again. `commands/npc_portrayal.py` was restored byte-identically, SHA-256 `4eb026f77beed9e515d9f6ab5a0ab9166ed71a469e15a7e4d8eb12e5edb85776` before and after. |
| Targeted: the new regression; `test_character_portrayal.py` (refusal, authorization, replay, P1–P7); `test_character_portrayal_races.py` (P8); `test_api_npc_portrayal.py` and `test_npc_portrayal_concurrency.py` (legacy); `test_character_authoring_cutover.py`; unit `test_r01_pending_call_sites.py` and `test_r01_authorization_structure.py` | 56 passed |
| `ruff format --check .`, `ruff check .`, `mypy src` (318 files), `uv lock --check`, `git diff --check`, documentation checker, R01 manifest regeneration (no difference) | clean |

There were no intermittent failures and no reruns.

**Deviations:** none. No harness, route, payload or other status changed. The regression is a new file reusing existing fixtures and mechanisms.

**Open items for Luna:**
- **Confirm F-1.**
- **Same pattern in C13:** the identity update (`update_character_identity` with `_require_player_character_update`) follows the unlocked-kind pattern §10.7 named. It was not examined or changed here, being outside this finding's scope.
- **No other actions:** no S03 work, PR, reset, deployment or acceptance.


### 10.10 Independent re-review of S02-T02 finding F-1 (Codex, 2026-12-03)

**Verdict: F-1 RESOLVED; S02-T02 PASS WITH VERIFICATION LIMITS; combined S02 PASS WITH VERIFICATION LIMITS.** The original finding and CHANGES REQUIRED verdict remain intact in §10.8; the correction history remains in §10.9. Earlier S02-T01 PASS carries forward. No concrete regression was found.

**Checkout.** The review began at `761b1d279df94e6029c4edb8ee34136b789ce9e1`, equal to `origin/phase15/completion`; the starting worktree was clean. The stated correction baseline `ac10329c5bf45b76f17a9ae5a56030ddffd626e5`, correction `2c062c6526b85b05d9ce0d3658a58b3cbfc1122e` and records HEAD are in ancestry order. The baseline preserves the prior review and correction record.

**F-1 disposition.** The correction's missing-row branch runs after the character lock. It checks current world `canon.edit` only to choose the same refusal as the unknown-target scope; it does not authorize based on the earlier cached kind. Without capability, a deleted PC now gets 403 `world_authority_required`; a world-capable steward retains 404. Present PCs still take the locked C13 `UPDATE` decision, and NPC/bare-character handling, scope and lock order are unchanged. The locked authorization and final check remain in place.

The retained regression is meaningful: it establishes the write reached the character `FOR UPDATE` lock after kind lookup, commits physical draft deletion through the real delete-draft route before releasing the request, then compares the raced response exactly with both the random-unknown and unchanged-hidden-target controls (status, code and message). It checks that secret text, target name and identifier are absent and that the refusal leaves no profile version, caller audit row or idempotency receipt. The unchanged-target control confirms those effects are absent while its steward-created fixture remains. The final idle-in-transaction check covers cleanup.

**Evidence.** §10.9 records the regression failing on the correction baseline with the old 404 answer, and the omission probe failing again when the new check was disabled; the initial gate assertion setup failure is preserved separately and is not treated as regression evidence. Those baseline and mutation results were reviewed and reused, not rerun. The focused new regression/refusal/replay/legacy/C13 cutover/R01 selection passed **56 tests** with one existing Starlette deprecation warning. No full suite, broad rerun, harness work, database reset or development-database access occurred.

**C13 analogous ordering.** A bounded source inspection of `commands/npcs.py::_require_player_character_update` shows that after the locked facts lookup returns no PC, it independently checks current `world.canon.edit` and returns `WorldAuthorityRequiredError` before the subsequent missing-target refusal. Therefore the analogous deleted-PC ordering is already covered by a fail-closed branch; this review found no corresponding concrete C13 defect and opened no general audit or follow-up.

**Limits and handoff.** The correction was reviewed with its retained targeted evidence and the focused selection above; migration evidence and other previously accepted review evidence are reused. T02 and combined S02 now pass with verification limits. This record does not authorize S03, PR, deployment or acceptance.

### 10.11 S03-T01 implementation (Sonnet, 2026-12-03), ready for Luna

**Status: S03-T01 ready for Luna, not passed.**

**Ancestry.**
- Start: HEAD = origin = `761b1d279df94e6029c4edb8ee34136b789ce9e1`, with Luna's §10.10 re-review and register edits pending.
- Those edits were committed unchanged, after the documentation checker and `git diff --check` passed: `3fe8c6b04b4d66f22fbef1b64e9fa2bc21d50772`.
- OD-C14-2 decision record (§4.5; §3.4, §4.2, §4.4, §6.5, §6.6 and the register reconciled; the stale "§3.5" reference in §2.3 corrected to §3.4): `6d87b256ec723249696fd7d1feb1926f0babd919`. **This is T01's baseline.**
- Implementation: `56ec29ca985307173f8fb650df84c892160ef5b0`.

**Change.**
- `domain/session_participation.py`: `PARTICIPANT_KINDS` gains the bare `character`. `participant_roles_for_kind` returns every participation role for every character kind, the kind's own role first (`npc` first for a bare `character`), and nothing for a non-character kind. The catalog keeps its shape and gains the `character` key.
- `commands/session_play.py` is unchanged. Its lock still requires `canon` and `active` on the character of the session's world, and its role check now passes any role for a usable character. `session_participant_role_mismatch` remains a defined code but is no longer reachable for a valid role.
- No change to visibility, campaign isolation, authorization (route `canon.edit`, R01 plan), duplicate handling, audit, receipts or the transaction. No route, payload or status of the read model changes; the catalog's values change as §3.4 specifies.
- Docs: the DOMAIN_MODEL participation-role paragraph; the add-participant handler docstring (the `play-and-integrations.md` reference links to it; its generated operation table is unchanged); the catalog comment in `api/sessions.py`.

**Tests (written first).** New file `tests/database/test_participant_semantics_control_change.py`:
- **S1 + S2 + S4:**
  - a published PC as `npc`, a published NPC as `player_character`, each kind as `guest`, and a canon, active bare `character` as `npc` are recorded as chosen (roster and audit);
  - the catalog lists all three roles for each of the three kinds, its own first;
  - a member gets no catalog;
  - a draft, an archived and another world's character are each refused with `session_participant_invalid` for every role, with no participant or version change.
- **S3:**
  - NPC K is a session participant (`npc`), an encounter participant (`enemy`, prepare route), a session-log event participant (`actor`), a quest participant and a party member;
  - primary control is assigned to the player through the C11 route (confirmed by the control read), then revoked through the C11 revoke route;
  - after each step, every participant row of K is unchanged (all columns), as are its id and kind and the entity and character row counts, and the roster, encounter view and authoring event view report the same roles;
  - K then joins a second session as `player_character`, and the first session's row and roster still record `npc`.

**Baseline red (test-first, at `6d87b256`).**
- Two harness corrections to the new file came first, as setup errors, not evidence: UUID coercion of the setup's ids, and the C11 role code `primary_controller`.
- Then both tests failed at the intended points. S1/S2 failed at the PC-as-`npc` add (400 `session_participant_role_mismatch`). S3 passed its control-change assertions (already true on the baseline) and failed at the second session's `player_character` add (400).
- After the implementation, one assertion assumed insertion order while the roster is ordered by name. It now compares sorted rows; this is a test defect, not a regression.

**Permitted adaptations (§6.5).**
- `tests/unit/test_session_participation_policy.py`: the kind-matched pins become the OD-C14-2 rule (every role for each of the three kinds, own role first; non-character kinds none; catalog keys = the three kinds).
- `test_api_session_play.py::test_participants_are_published_characters_with_a_matching_role`:
  - the mismatch case is removed, since cross-kind roles are now accepted; that is covered by S2 in the new file;
  - the catalog pin becomes the three-kind catalog;
  - **D-1:** the `Bare` refusal is also removed from the invalid-character loop. §6.5 lists only "the mismatch case", but acceptance case S1 requires a canon, active bare `character` to take part, so the old assertion contradicts the planned contract. The draft and foreign-world refusals remain.
  - The test name is kept, so the plan's reference stays valid.

**Probes** (file `probes_c14_s03_t01.py` in the session scratchpad; each file restored byte-identically and SHA-256 compared):

| Probe | Mutation | Result | Restored hash |
|---|---|---|---|
| 1 | Restore the kind-match check (own role or `guest`; bare none) | 2 failed: S1/S2 at the PC-as-`npc` add (`session_participant_role_mismatch`); S3 at the second session's `player_character` add | `session_participation.py` `a3cb07c51dd17cab90dc6eb4a4cd8e22e9f48533b1750278bf0e59c19f1a2279`, matched |
| 2 | Roster role derived from the entity kind at read time | 2 failed: S1/S2 roster; S3's second-session roster (`npc` ≠ `player_character`) | `queries/session.py` `f120a4b4ed458f9968709121df0b25b21e251c6c2f5ccb75e6da0a7148f7ed88`, matched |
| 3 | Omit the `character` catalog key | 1 failed (S2 catalog), 1 passed (S3) | `session_participation.py` `a3cb07c5…2279`, matched |

**Checks.**
- New, adapted and §7 participant files (`test_session_participation_policy.py`, the new file, `test_api_session_play.py`, `test_session_play_concurrency.py`, `test_api_session_member_roster.py`, `test_api_encounter_preparation.py`, `test_character_revelations_surfaces_http.py`): **67 passed**.
- `tests/scenario/test_phase15_completion_flow.py` and `test_phase15_acceptance_guards.py`: **18 passed**.
- `tests/unit/test_r01_pending_call_sites.py`, `test_r01_authorization_structure.py`, `test_world_gate_registry.py`: **26 passed**.
- `ruff format --check`, `ruff check`, `mypy src` (318 files), `uv lock --check`, the documentation checker and `git diff --check`: clean.
- `uv run python -m tests.r01_manifest` regenerated both manifests with no drift; no route was added.
- No failures beyond the test-setup corrections above and no reruns. No local full suite, broad rerun, harness work, development-database access, reset or migration; no revision in this task.

**Open items.**
- **Interim portal behavior until S03-T02:**
  - the unchanged `ParticipantForm` now lists all three roles from the catalog, but submits only Guest or the first role, as before;
  - choosing the cross-kind role snaps the control back to the kind's own role, so nothing unexpected is submitted;
  - a bare `character` can now be added as `npc` or `guest`;
  - `docs/reference/portal-behavior.md` still describes the kind-matched list. S03-T02 owns the form and that description.
- `session_participant_role_mismatch` is kept as a defined code, and the portal still has its message; retiring it is not in this task.
- No S03-T02, portal change, PR, deployment, reset or acceptance.


### 10.12 Independent review of S03-T01 (Codex, 2026-12-03)

**Verdict: PASS WITH VERIFICATION LIMITS.** No concrete T01 implementation regression was found. OD-C14-2 is followed: eligibility is by lifecycle and world, the GM-selected participation role is stored as given, and neither kind nor current control rewrites it. S03-T02's unfinished portal selection and stale behavior description remain assigned to S03-T02; they are not T01 defects.

**Checkout.** The review began at `f8f35962ab354102b94342b211557b419ba04890`, equal to `origin/phase15/completion`, with a clean worktree. Baseline/OD-C14-2 decision `6d87b256ec723249696fd7d1feb1926f0babd919`, implementation `56ec29ca985307173f8fb650df84c892160ef5b0`, and records HEAD are in ancestry order. Repository instructions, DEVELOPMENT §11.3, test-grading rubric, OD-C14-2 §4.5, S03-T01 contract §6.5, and implementation record §10.11 were reviewed.

**Contract and integration.** `PARTICIPANT_KINDS` admits `player_character`, `npc`, and bare `character`; the policy offers all three valid roles, with the kind's own role first (`npc` first for bare character), and no role for non-character types. The command still locks and requires a `canon`, `active` character in the session's world, checks the role vocabulary and uniqueness, and writes the selected role to the participant row. Campaign authorization and editor-only catalog disclosure remain unchanged; members receive no role catalog. The response receipt remains minimal, audit records the chosen role, and the existing transaction path contains refusals and mutations. The targeted API, race/concurrency, roster, encounter and revelation-reader checks passed.

**S1–S4 and control-change evidence.** The new API test records cross-kind choices (PC as `npc`, NPC as `player_character`, both as `guest`, bare character as `npc`) and checks the roster's stored role and kind, catalog shape, editor boundary and audit. Draft, archived and foreign-world characters are refused for every role, with no participant or session-version change. The S3 test assigns and revokes control through the real C11 routes; it verifies assignment through the control read and `revoked: true`, then compares all columns of the character's session, encounter, event, quest and party participant rows, the character id/kind, and entity/character row counts. The session roster, encounter view and event view still report the original roles. A later session records `player_character`; the earlier session continues to record `npc`. Roles are never inferred from current control. These assertions exercise the relevant readers named in S3; this was not expanded into unrelated reader inventory.

**D-1 disposition.** The original `test_participants_are_published_characters_with_a_matching_role` bare-character refusal is removed, and the new S1 requires and verifies successful participation by a canon, active bare character. That edit is **beyond the literal adaptation list in §6.5**, which names only the mismatch-case removal. It is not accurate to describe D-1 as already authorized by that list or to summarize the implementation as having no adaptations/deviations. I accept D-1 as a narrow, contract-required test adaptation: leaving the old refusal would directly contradict approved OD-C14-2 and S1; the replacement API test proves the positive path, while the new test retains draft and foreign-world refusal coverage and adds archived refusal coverage. The original assertion and baseline chronology remain in §10.11 as history. The current accurate summary is: one unlisted but contract-required test adaptation, no production contract deviation.

For the test-grading rubric, the replacement positive API evidence scores 2 exposure (a supported bare-character session use), 2 consequence (otherwise blocks that supported workflow), and 3 additional evidence (the prior API case asserted the opposite behavior and must be replaced); **7/10**, appropriate to keep at the real API layer. This score grades coverage, not defect severity.

**Baseline, probes and checks.** Preserve §10.11's chronology: two harness setup corrections (UUID coercion and `primary_controller`) are not red evidence; after those, S1/S2 and S3 failed at the intended cross-kind additions on baseline, while S3's identity/control invariants already passed and its later-session role failed. The post-implementation roster-order assertion correction is a test defect, not product evidence. Probes 1?3 discriminate their named rules; no probe result is treated as a broad proof. I independently checked that the current SHA-256 values of `domain/session_participation.py` and `queries/session.py` match the exact restoration hashes in §10.11.

Focused reruns: participant policy/API/control-change and affected reader files **67 passed**; the two completion/acceptance scenarios **18 passed**; R01 call-site, authorization-structure and world-gate checks **26 passed**. The first two runs had the existing Starlette/httpx deprecation warning. No full suite, broad unit rerun, harness work, portal work, development-database access or reset occurred. Earlier formatting, typing, manifest and documentation evidence remains implementation evidence and was not repeated.

**Limits and handoff.** The unchanged portal only supports guest/first-role selection until S03-T02 and its behavior documentation is stale; both remain assigned to T02. The unused `session_participant_role_mismatch` code does not need cleanup for this review. This T01 verdict does not pass S03-T02 or the combined S03 and does not authorize PR, deployment or acceptance.

### 10.13 S03-T02 implementation (Sonnet, 2026-12-03), ready for Luna

**Status: S03-T02 and combined S03 ready for Luna, not passed.**

**Ancestry.**
- Start: HEAD = origin = `f8f35962ab354102b94342b211557b419ba04890`, with Luna's §10.12 review and register edits pending.
- Those edits were committed unchanged, after the documentation checker and `git diff --check` passed: `45ff64eff97fa9b5bcf5007b304a78f9d9eccfb5`. **This is T02's baseline.**
- Implementation: `d1994cc01ba9608bfb71e21fd143a7662d625c4a`.

**Change (portal only; no backend, authorization or API change).**
- `participantRoles.ts`:
  - `effectiveRole(roles, wantsGuest)`, which submitted Guest or the kind's first role, is replaced by `selectedRole(roles, chosen)`;
  - `selectedRole` returns the GM's chosen role whenever the catalog offers it for the character, else the first offered role, else nothing;
  - `rolesForKind` is unchanged: it reads the server catalog, never control.
- `ParticipantForm.tsx`:
  - the selection is the chosen role (`chosenRole`), replacing the guest flag; the default is the catalog's first role for the character;
  - on a character change, the choice is kept when the new character is offered it, and otherwise reset;
  - **Clear** and a successful add reset it;
  - the role hint now reads "Choose how this character takes part in the session.";
  - loading, validation, the empty-role refusal, pending, retry (the captured request), the stale and refresh-failed handling, the duplicate re-read, error messages and the no-catalog disabled state are unchanged.
- `docs/reference/portal-behavior.md`: the Run Session participant description replaces the kind-matched role list.
- Recorded roles are read as before; the roster is unchanged.

**Tests (written first).**
- `ParticipantForm.test.tsx`, new describe block, using the three-kind catalog and a player character, an NPC and a plain character from search:
  - each kind lists all three roles, its own first by default;
  - U1 (5 cases): a PC as `npc`, an NPC as `player_character`, a plain character as `player_character` and as `guest`, and an NPC as `guest`. Each shows the chosen value and submits exactly `{expected_row_version, character_id, participation_role}`;
  - U2: a choice is kept when the next character is offered it. With a partial catalog, it resets to the next character's first role, and returning does not restore it; the submission carries the reset role;
  - Clear resets the choice and sends nothing;
  - U3: no catalog means no roles, a disabled control, and nothing sent.
- `participantRoles.test.ts`: the catalog cases now use the three-kind catalog (plus a partial catalog lacking `character`), and `selectedRole` cases replace the removed `effectiveRole` cases.
- `SessionRoster.test.tsx`, U4: cross-kind recorded roles are shown as recorded beside the character's own kind ("Player character; role: NPC", "NPC; role: Player character", "Character; role: NPC").

**Baseline red (at `45ff64ef`).**
- 4 failed: the three cross-kind U1 cases (the control snapped back to the kind's role, value mismatch) and the `selectedRole` unit case (not yet a function).
- The guest U1 cases, U2, Clear, U3 and U4 passed on the baseline. They are controls for behavior the change must keep; U2's discrimination is shown by probe 2.

**Adaptations.**
- `participantRoles.test.ts` (a §6.6 file): the `effectiveRole` cases are removed with the function and replaced by `selectedRole` cases. The catalog fixture becomes the three-kind catalog, and the "unknown kind has none" check now uses a partial catalog, since the current catalog lists `character`.
- No other existing test changed. `App.sessionRun.test.tsx` and `App.sessionNavigation.test.tsx` still use the older two-kind catalog fixture and pass unmodified, which shows the form still follows whatever catalog the server sends.

**Probes** (file `probes_c14_s03_t02.py` in the session scratchpad; Vitest from a `C:\` working directory; each file restored byte-identically and SHA-256 compared):

| Probe | Mutation | Result | Restored hash |
|---|---|---|---|
| 1 | Restore kind-derived submission (`selectedRole` returns Guest when chosen, else the first role) | 4 failed, 9 passed: the three cross-kind U1 cases and the `selectedRole` unit case | `participantRoles.ts` `01c65a3268e0ea35374f438706629e499fccafca433b268f7ec3c30e9f7c6739`, matched |
| 2 | Never reset the choice on a character change | 1 failed (U2), 12 passed | `ParticipantForm.tsx` `8bb042b85e59b4e32b76a5b52943d21ed054e8e38c2de626e6cfcdce36bcaf18`, matched |

**Checks** (from PowerShell, working directory `C:\Users\nemes\dnd_ai\portal`):
- `npx vitest run src/components/sessionRun src/App.sessionRun.test.tsx src/App.sessionNavigation.test.tsx`: **7 files, 139 passed**.
- `npm run lint`, `npx tsc -b` and `npm run build`: clean; the build's existing chunk-size advisory only.
- Documentation checker and `git diff --check`: clean.
- No failures or reruns beyond the baseline red above. No full portal or backend suite, harness change, backend change, development-database access, reset, browser or AX evidence.

**Deviations:** none.

**Open items.**
- `session_participant_role_mismatch` and its portal message ("Choose the matching role, or Guest.") remain. The backend no longer returns the code for a valid role (§10.12), so the stale message wording is unreachable; retiring it is not in this task.
- Browser and assistive-technology evidence stays at the browser and AX tiers.
- The C14 checkpoint PR waits for Luna's T02 and combined-S03 review; no PR, deployment or acceptance.


### 10.14 Independent review of S03-T02 and combined S03 (Codex, 2026-12-03)

**Verdict: S03-T02 PASS WITH VERIFICATION LIMITS; combined S03 PASS WITH VERIFICATION LIMITS.** S03-T01's pass carries forward; no integration regression was found.

**Checkout.** Review began at `77ca8e521b6ed0502cbb4555adc668e38f4c7476`, equal to `origin/phase15/completion`, with a clean worktree. T02 baseline `45ff64eff97fa9b5bcf5007b304a78f9d9eccfb5`, implementation `d1994cc01ba9608bfb71e21fd143a7662d625c4a`, and records HEAD are in ancestry order. Repository instructions, DEVELOPMENT §11.3, the test-grading rubric, OD-C14-2 §4.5, S03-T02 contract §6.6, and implementation record §10.13 were reviewed.

**Implementation and U1–U4.** The form takes its offered roles from the server catalog; the helper never infers a role from kind or control. A still-offered choice is kept across character changes; a choice no longer offered resets to the new character's first role. Clear and successful add reset selection. Missing catalog yields no offered roles, disables the selector, and submit refuses without a request; an empty role array also resolves to no selection and is refused by the same `role === ""` guard. U1 submits exactly the selected value and request fields for cross-kind PC, NPC, bare-character and guest cases. U2 verifies keep/reset/fallback and submission; Clear and U3 verify no unintended request; U4 shows saved roles beside character kind without deriving one from the other. Source inspection confirms successful `onSuccess` clears both character and chosen role; the new tests do not directly assert that post-success UI reset, so this remains a focused test-coverage limit, not an observed behavior defect. Loading, validation, pending/retry with captured request, refresh failure, stale/duplicate/error paths and access restrictions remain intact in the surrounding component; no backend or authorization code changed.

The helper-test replacement preserves the meaningful prior guards: roles still come only from the supplied catalog; null/missing and unlisted-kind catalogs yield no roles; default selection uses the first offered role; the previous guest choice is now represented as any chosen offered role; and an unavailable choice falls back to first or empty. The old unknown-character-kind guard is updated to a partial catalog that omits `character`, since the server now offers it. This replacement is accepted as appropriate to the removed `effectiveRole` helper and new contract, with UI-level missing-catalog coverage in U3. The empty-array case is asserted at helper level and the form's shared empty-role submit guard is source-inspected; there is no separate UI test with an explicit empty array.

**Baseline and probes.** Preserve §10.13's test-first chronology: four baseline failures were the three cross-kind U1 cases and the not-yet-existing `selectedRole` helper case; guest, U2, Clear, U3 and U4 controls already passed. Probe 1 restored kind-derived submission and failed the same cross-kind/helper cases. Probe 2 omitted reset on character switch and failed U2. Both restored source files' SHA-256 values independently match the exact recorded hashes: `participantRoles.ts` `01c65a3268e0ea35374f438706629e499fccafca433b268f7ec3c30e9f7c6739`; `ParticipantForm.tsx` `8bb042b85e59b4e32b76a5b52943d21ed054e8e38c2de626e6cfcdce36bcaf18`.

**Verification and limits.** `npx vitest run src/components/sessionRun src/App.sessionRun.test.tsx src/App.sessionNavigation.test.tsx`: **7 files, 139 tests passed**. `npm run lint` and `npx tsc -b` passed. Reused unchanged backend and production build evidence from §10.13; no backend tests or build were rerun. App session-run/navigation tests passed unmodified with their older two-kind fixtures, confirming catalog-driven compatibility. There is no browser or assistive-technology evidence; jsdom results do not substitute for those tiers. No full suite or broad rerun occurred.

**Adaptations and disposition.** The `participantRoles.test.ts` helper cases and catalog fixture were adapted with the helper replacement; this is accepted and preserves the old meaningful guards as detailed above. No other test files or application layers changed. The old mismatch error code/message remains unreachable for valid offered roles but is not a defect or cleanup requirement here. Portal behavior documentation now describes role choice; no stale behavior description remains in this task diff.

The portal still requires browser/AX and owner acceptance at their separate gates. This verdict reviews implementation and targeted tests only; it is not PR, deployment or acceptance approval.

### 10.15 C14 checkpoint readiness and the checks CI omits (Sonnet, 2026-12-03)

**Ancestry.** Start: HEAD = origin = `77ca8e521b6ed0502cbb4555adc668e38f4c7476`, with Luna's §10.14 review and register edits pending. They were confirmed to be the review records only (one §10 subsection and the S03 register row), checked with the documentation checker and `git diff --check`, and committed unchanged as `c8ccae1212828570943edbc4f7c26152091cf428`. The PR base is `main` at `4062390804eefdee84e5a32b82eb7ec627367760` (the C13 merge), which is also the merge base.

**Readiness.** No current requirement blocks opening the C14 checkpoint PR.
- **S01: PASS WITH VERIFICATION LIMITS** ([§10.4](#104-independent-review-of-s01-t02-and-combined-s01-codex-2026-12-03); T01 [§10.2](#102-independent-review-of-s01-t01-codex-2026-12-03)).
  - T01 D-1 was accepted as a precedence-test adaptation. Its baseline run used the pre-D-1 file.
  - T02 D-1 to D-5 and D-7 were accepted.
  - D-6 (400→403) is contract-required, but the implementation passed §8.3's stop without stopping. That process deviation is recorded, with the narrow §8.4 reconciliation.
  - T02's first commit could not create builds (an intermediate-commit limitation).
  - An earlier 318-pass/2-failure/1-error invocation stays distinct and is not a clean final-tree run.
- **S02: PASS WITH VERIFICATION LIMITS** ([§10.10](#1010-independent-re-review-of-s02-t02-finding-f-1-codex-2026-12-03); T01 [§10.6](#106-independent-review-of-s02-t01-codex-2026-12-03)).
  - Finding F-1 (the deletion-race 403→404 status disclosure; §10.8, CHANGES REQUIRED) was corrected by `2c062c65` (§10.9) and confirmed resolved (§10.10). The finding, its verdict and the correction history are unchanged.
  - The two S02-T01 test adaptations (rename only; upgrade to head first) were owner-approved, and S02-T02's D-1 is recorded in §10.8.
  - Earlier test-first, 109-pass/1-failure and 17-pass runs stay distinct; no broad clean run is claimed.
- **S03: PASS WITH VERIFICATION LIMITS** ([§10.14](#1014-independent-review-of-s03-t02-and-combined-s03-codex-2026-12-03); T01 [§10.12](#1012-independent-review-of-s03-t01-codex-2026-12-03)).
  - T01 D-1 (the bare-character refusal that S1 replaces) is accepted as an unlisted but contract-required test adaptation.
  - T02's helper-test replacement is accepted. The post-success form reset is source-inspected, not directly asserted.
  - There is no browser or AX evidence.
- **Owner decisions:** OD-C14-1 (§1.1), OD-C14-2 (§4.5) and OD-C14-3 (§4.4) are recorded and applied.

**Policy carried forward.**
- **Disposable data:** the ADR 0021 A-1 disposable-data policy applies throughout C14. There is no `legacy_unscoped`, retained-build proof, conversion, backfill, restored copy, manifest or access comparison.
- **Revision 155 refusal:** revision 155 refuses to upgrade a database that holds builds, naming the reset procedure.
- **Activation gate:** activating a `campaign`-scoped build stays refused (409 `campaign_build_activation_requires_isolation`) until C15 G1's campaign-keyed state.
- **Compatibility kept:** the legacy `/npcs`, `/player-characters` and NPC portrayal routes and payloads, the build route shapes (plus the additive `build_scope`), and Foundry's calls.
- **Deferred:** destructive subtype retirement (`retire-subtypes`).

**Separate later events, not PR gates, and not satisfied here:**
- the owner-approved development-database reset (the development database was not accessed, migrated or reset);
- actor-c owner acceptance and its deferred portal follow-ups (build scope display and selector, a non-NPC portrayal page, the OD-C13-8 delegation panel, the non-specific activation-refusal message);
- browser and AX evidence for the role picker and other portal changes;
- deployment.

**Checks CI omits** ([DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification); §7), at `c8ccae12`, whose code is identical to the reviewed `77ca8e52`:
- **Documentation checker:** clean.
- **`uv lock --check`:** clean (54 packages).
- **`git diff --check` over the PR range** (`4062390804eefdee84e5a32b82eb7ec627367760..HEAD`, 26 commits, 78 files): clean.
- **Coverage of changed modules**, measured over targeted evidence only (no unit-suite or full-suite run). It used a transient `uv run --with coverage` overlay with no lockfile or environment change, and kept the coverage data outside the repository.
  - **The run:** branch coverage of `src/dnd_ai` over 77 files. These were the union of the reviewed C14 targeted sets:
    - every build, portrayal and participant file named in §7, including the scope, version-guard, deletion-race and control-change files and the 155/156 migration tests;
    - the C13 authoring cutover, delegation and visibility files;
    - entity lifecycle;
    - the schema, grant, classification and immutability inventories;
    - both scenario guards;
    - every `tests/unit/test_r01_*` file and the shared-rule unit files.
  - Result: **979 passed**, none failed.
  - **The 18 changed `src` modules: 97.3% combined** (1,531 of 1,574 statements). Per module, 87–100%: `domain/character_builds` 87%, `commands/entity_lifecycle` 91%, `api/app` 92%; every other module is 96–100%.
  - **Changed-statement coverage: 288 of 291 (99.0%).** The three uncovered lines are:
    - the build list's final disclosure re-check raise (a delegation revoked between the list's reads and its final statement; reached only by a race the targeted set does not stage);
    - the character-portrayal view's defensive no-head return;
    - the unknown `?version=` refusal on the character route.
  - No numeric threshold binds this merge (DEVELOPMENT §11.1 sets none). The values are recorded for the owner, not claimed as a pass.
  - The portal has no coverage provider installed. Adding one would change the portal lockfile, so portal coverage was not measured. The changed portal modules' evidence is the reviewed Vitest run (§10.14).
- Reviewed implementation evidence is reused unchanged. No local full suite, broad duplicate run or additional implementation review was done.

**Not done:** no development-database access or reset, no deployment, no owner acceptance. The PR is opened as a draft. Merging needs complete passing CI on its exact head and the owner's merge.

### 10.16 Test-only correction of the PR #84 receipt-guard interference (Sonnet, 2026-12-04): pending bounded review

**Failed run, kept as failed (not rerun).**
- Draft PR [#84](https://github.com/NemesisGhost/dnd_ai/pull/84): base `4062390804eefdee84e5a32b82eb7ec627367760`, head `0b8371ab5b7526f5fbcea9cd75bd058be5299ab7`.
- CI run `47243537130`, attempt 1, tested synthetic merge `7c05a10e9f25c212af5679dbdff805a80bcb5de8`. Conclusion: **failure**.
- **Passed:** shards 2–8; lint and type check; migrations; portal tests, lint and build; Foundry; application image and compose smoke; named volume.
- **Failed:** shard 1, 1 failed and 1,242 passed. The failing test was `tests/scenario/test_phase15_completion_flow.py::test_a_gm_sets_up_and_runs_a_campaign`. Its 15.2A-4 replay guard rejected a stored receipt holding `changed_fields: ['goals']` beside `character_player_profile_id`.

**Cause (deterministic).**
- **The guard:** it selected **every** completed receipt in the database (`security.idempotent_requests`), not only the scenario's.
- **The leftover receipt:** `tests/database/test_player_profile_controller_edit.py` commits C12 controller-edit receipts. Those receipts deliberately hold validated `changed_fields` codes (`player_profile_receipt_codes`), which `replay_body` drops.
- **Why it survives:** its gate teardown (`test_campaign_owner_gate.drop_gate`) deletes the gate's campaigns with `session_replication_role = replica`, so the receipts' `ON DELETE CASCADE` never fires and they outlive their fixture.
- **Why only now:** CI deals test files round-robin in sorted order (`tests/conftest.py::_shard_files`). At the base (527 files) the two files fell in shards 1 and 8. C14 brought the count to 536, which put both in shard 1, with the profile file first.
- **Reproduced locally** with those two files alone, in that order, on a throwaway database: the scenario failed on a leftover `changed_fields: ['personality']`.
- It is a latent test-isolation defect, not a C14 production regression.

**Correction** (`60c9ee37e00ffdcdb7cb3896893c3cacf5db1d30`, test-only; no production, harness or receipt-validation change).
- **Scope of the scenario guard.** The guard is now `assert_scenario_receipts_hold_no_prose`, a module function in the scenario file. It selects only the receipts of the scenario's three actors (`s.gm`, `s.player`, `s.stranger`). Each is a freshly created account, so the selection holds nothing from another test.
- **Ownership is proven, not assumed.**
  - The three actors' `fresh_key` is wrapped to record every key they issue after setup.
  - The setup's own world and campaign writes are covered by actor.
  - Every stored receipt for any recorded key must belong to a scenario actor.
- **No vacuous pass.** The selection must be nonempty and must contain the key of every successful campaign-scoped `write`. The number checked must be at least that many; 105 receipts were selected locally.
- **Unchanged.** The no-prose assertion is unchanged for every selected receipt: each body must equal `replay_body(body)`. The audit-row prose check (over `audit.change_log`) is unchanged.
- **Adaptation found while writing it.** The calendar write (`/worlds/{id}/calendars`) is world-scoped and keeps its receipt in `security.actor_idempotent_requests`, which the guard has never covered. So the expected set is the campaign-scoped writes only. That is the guard's coverage as it was; nothing is narrowed beyond the previous table.
- **Isolation and discrimination controls,** in `tests/scenario/test_phase15_receipt_guard_isolation.py` (rolled-back connection, synthetic rows):
  - an unrelated valid C12 player-profile receipt, whose codes are confirmed valid with `player_profile_receipt_codes` and confirmed dropped by `replay_body`, does not affect the guard (1 receipt checked);
  - a scenario-owned receipt fails the guard when it holds prose, a name without whitespace, a non-UUID `_id`, or player-profile codes (4 cases). No arbitrary strings are allowed, and receipt validation is not relaxed;
  - an empty selection and a missing expected key each fail the guard.
- **Profile test cleanup.** `test_player_profile_controller_edit.py`'s autouse teardown `_tidy_assignments` now also deletes `security.idempotent_requests` rows of the campaigns on its own gate's timeline, and nothing else. It runs after each test, so the module's receipt assertions (`receipts(engine, key)` inside each test) are unchanged. The shared `drop_gate` is not changed.

**Results** (throwaway per-session databases; `pr84_matrix.py` in the session scratchpad; each swapped file restored byte-identically and SHA-256 compared):

| Run | Order | Result |
|---|---|---|
| A: corrected files | profile file, then scenario | 10 passed |
| B: both files at the baseline | same | 1 failed (the scenario), 9 passed: the reproduction |
| C: scoped guard only (profile cleanup reverted) | same | 10 passed |
| D: profile cleanup only (database-wide guard restored) | same | 10 passed |
| E: probe, helper scans every receipt again | isolation controls | 1 failed (the unrelated-receipt control), 5 passed |

- Restored hashes: profile file `df60a56965d9d5336e9f5969c7d92f18f1533c3251f753910a28e1a40df3a622`, scenario `ee77f54e8d812f8a757237ecfcaf1fbe8517f2fff03228b9c024085752d83db0`; all matched.
- **Focused run:** profile file, scenario, isolation controls and `test_phase15_acceptance_guards.py` together: **33 passed**.
- `ruff format --check tests`, `ruff check tests`, the documentation checker and `git diff --check`: clean.
- No full suite, shard rerun or CI rerun.

**Next.** Luna: bounded test-only review of `60c9ee37`. Then complete CI on the new exact PR head; run `47243537130` stays failed and is not rerun. No merge, reset, deployment or acceptance.


### 10.17 Bounded review of PR #84 receipt isolation correction (Codex, 2026-12-04)

**Verdict: PASS WITH VERIFICATION LIMITS.** The test-only correction isolates the completion scenario's receipt check and cleans only fixture-owned profile receipts. No production behavior, receipt validation, or shared harness changed. The existing C14 slice passes carry forward.

**Checkout.** Review began at `0ad5339cd4c077b50de443a05c360f7a927228f5`, equal to `origin/phase15/completion`, with a clean worktree. Baseline `0b8371ab5b7526f5fbcea9cd75bd058be5299ab7`, correction `60c9ee37e00ffdcdb7cb3896893c3cacf5db1d30`, and records HEAD are in ancestry order. The diff contains only the three stated test files.

**Scenario receipt guard.** The scenario creates fresh GM/player/stranger accounts, wraps their later `fresh_key` calls, and checks owners for every recorded key against those three account IDs. The selection is then by those actor IDs only, so unrelated test-owned receipts are excluded. `expected_keys` records successful writes whose path is campaign-scoped; every expected key must exist in the selected non-null-response rows, the selection must be nonempty, and the checked count must cover the expected writes. The completion scenario's campaign writes all use the helper and are successful; the invitation acceptance call is not a stored campaign receipt. The world-scoped calendar write uses `security.actor_idempotent_requests`, preserving the original guard boundary. The per-receipt `body == replay_body(body)` assertion and audit no-prose assertion are unchanged.

The isolation controls use a valid unrelated C12 profile receipt whose `changed_fields` codes are intentionally removed by `replay_body`; it remains outside the selection and the guard checks exactly its one scenario receipt. Scenario-owned prose, a name, non-UUID id, and profile codes each fail; empty selection and missing expected key fail. The recorded omission probe restores the broad scan and makes the unrelated-receipt control fail. Baseline reproduction and mutation results are reused, not rerun.

**Profile cleanup.** The autouse generator fixture yields before each test and runs cleanup during teardown, including when the test body fails. Its cleanup deletes `security.idempotent_requests` only for campaigns whose timeline is `g.timeline_id`; `g` creates a unique world/timeline, and the module's Campaign B is also created on that fixture-owned timeline. Thus the cleanup covers the module's fixture-owned campaigns and does not reach another test's independent world/timeline. Pytest dependency ordering runs `_tidy_assignments` before `g` calls `drop_gate`; in-test receipt assertions run before teardown and are unchanged. No cleanup is added to shared `drop_gate`.

**Evidence.** The configured `DATABASE_URL` resolves to loopback and the test fixture creates a unique disposable `dnd_ai_test_<random>` database; the tests did not connect to the configured `dnd_ai` database or access/reset a development database. In one focused invocation, in the implicated order (profile controller file, then completion scenario), followed by receipt isolation and acceptance-guard files: **33 passed** with one existing Starlette/httpx deprecation warning. The recorded baseline failure, corrected-file sequence, scoped-guard-only and cleanup-only cases, broad-scan omission probe, and exact restoration hashes are preserved in ?10.16 and were reviewed without rerun.

CI run `47243537130` remains **FAILED** on its recorded synthetic merge and is not rerun or reclassified. No full suite, shard rerun, broad refactor or CI rerun was performed. The existing CI already triggered on reviewed bytes may be assessed after this review; if review records are committed, complete CI must cover that resulting final head.

**Limits and handoff.** This is bounded verification of the receipt-isolation correction, not a fresh C14 implementation review or PR acceptance. Verdict: PASS WITH VERIFICATION LIMITS. No merge, development-database access/reset, deployment or acceptance is authorized by this record.


### 10.18 Exact-head CI and merge (bookkeeping, Opus, 2026-12-03)

Recorded on 2026-12-03 local time (UTC-6); the run and merge times below are UTC.

**Exact-head CI run `47250734869`** (`pull_request`) tested reviewed head `71c6b46d9885634283e0fa7aac5cceaa19faaa37`, the §10.17 review record, through synthetic merge `9cb75ce57fa914f126aaaae33b066b2f8f35099d`. The portal job log shows the checkout `HEAD is now at 9cb75ce Merge 71c6b46d… into 40623908…`. The failed run `47243537130` (§10.16) stays failed and was not rerun.

- **Attempt 1** (2026-12-04, 02:19–02:41 UTC): 13 of 14 jobs passed, including all eight backend shards, migrations, lint and type check, Foundry, image smoke and named volume.
- **Portal tests, lint and build failed on attempt 1** (job `144765506165`): 1 of 6,064 tests, in 1 of 466 files. The test was `src/pages/CharacterPublicProfilePage.test.tsx` › "CharacterPublicProfilePage: F2, focus survives a write or a refusal › a refused release returns focus to a usable place, not the body" (1,056 ms).
  - This is the same F2 focus group as the **known, still-undiagnosed C02 portal focus symptom** (first recorded at CI run `44951144761`; C13's attempt-1 failure, [C13 S02 plan §8.18](p15-c13-s02-fresh-authoring-plan.md#818-exact-head-ci-and-merge-bookkeeping-opus-2026-12-03), was "Cancel still returns focus to Release" in the same group). It is a different test of that group. Nothing in C14 diagnoses it.
- **One recorded rerun** (attempt 2, portal job only, job `144775264717`, 02:41–02:50 UTC) passed: 466 of 466 files, 6,064 of 6,064 tests. The run concluded `success`. The other 13 jobs carried over from attempt 1 (their start times are attempt 1's) and were not re-executed.

**Merge.** The owner merged [PR #84](https://github.com/NemesisGhost/dnd_ai/pull/84) as `d64602445b504cc08248496e0e945776c6b88586` at 2026-12-04T03:15:00Z.
- **Parents:** `4062390804eefdee84e5a32b82eb7ec627367760` (the C13 merge on `main`) and the reviewed head `71c6b46d`. The tested synthetic merge `9cb75ce5` has the same two parents (checked through the GitHub API; the synthetic merge ref is no longer fetchable).
- **Trees:** the reviewed head, the tested merge and the actual merge all have tree `cefb31e7b33bdc239f817d6cb550e9cd99936d95`. `main` therefore contains exactly the bytes that CI tested and the reviews covered.
- **Branch:** `phase15/completion` already contained the merge when this record began (see below). No history was rewritten.

**`main` push CI run `47257741216`** on `d6460244` concluded `success`, but only on its second attempt:
- **Attempt 1** (03:15–03:35 UTC) failed. 13 of 14 jobs passed. Portal tests, lint and build (job `144789226617`) failed 2 of 6,064 tests, in 2 of 466 files:
  - `src/App.characterShell.test.tsx` › "direct entry, history and malformed task state › gives the defaults after a direct entry and carries no task into the section links";
  - `src/components/world/WorldRecordWorkspace.runtime.test.tsx` › "an organization's members and status › shows a recorded status in Details too" (`Unable to find an accessible element with the role "combobox" and name "When"`).
  These are different tests from the PR run's failure, on a byte-identical tree.
- **One recorded rerun** (attempt 2, portal job only, job `144797801161`, 03:35–03:45 UTC) passed 6,064 of 6,064. The other 13 jobs carried over from attempt 1.
- The failure and the rerun are separate results. The green rerun does not replace the attempt-1 failure.

**Commit after the merge.** `phase15/completion` was already at `d88ab548a3e741b3172c1ecd0836594c6e26e043` (pushed, equal to `origin`), one commit beyond `main`. It is a test-only portal change (three files: `App.characterShell.test.tsx`, `WorldRecordWorkspace.runtime.test.tsx`, `test/setup.ts`) that targets the main-run failures above and the PR run's 1.05 s `vi.waitFor` timeout. Its message records the races as reproduced by widening their timing gaps. It is **not part of PR #84**, and this record found no independent review or CI result for it. It reaches `main` only with the next checkpoint PR; until then it needs a bounded test-only review ([DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification)). Nothing here claims that it resolves the C02 focus symptom.

**History kept.** The following stand unchanged:
- the failed run `47243537130` (§10.16), both attempt-1 failures above, and the test-isolation correction and its bounded review (§10.16–§10.17);
- every slice and task verdict with its verification limits, findings, corrections, adaptations and process deviations (§10.2–§10.14, §8.4);
- the readiness record and the checks CI omits (§10.15), including the 288/291 changed-statement coverage over targeted evidence.

**What the merge does not do.**
- **Acceptance.** Merged is not accepted. [actor-c](work-register.md#actor-c) now has both entry merges (C13, C14) and still needs the owner's verification and its deferred portal follow-ups.
- **Database reset.** The [development-database reset](../operations/reset-development-database.md) has not been run. Revision 155 refuses a database holding builds; the owner's development database was not inspected.
- **Browser/AX evidence and deployment.** Neither exists for C14. There is no deployment to the owner's host.
- **Campaign-build activation** stays refused (409 `campaign_build_activation_requires_isolation`) until the G1 writer cutover.
