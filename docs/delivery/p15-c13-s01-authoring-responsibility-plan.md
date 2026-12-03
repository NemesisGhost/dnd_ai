# P15-C13-S01 plan: stage authoring responsibility and the per-character manifest

**Replanned 2026-12-03 under [ADR 0021 amendment A-1](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#49-amendment-a-1-disposable-pre-release-data-owner-decision-2026-12-03) (all pre-release data is disposable).** The S02 handoff (§7, including §7.4–§7.5), the T02 manifest and diff, and the character-manifest gate are superseded by the [S02 plan](p15-c13-s02-fresh-authoring-plan.md). S01's work and reviews remain recorded below as history. §10.8 records the replan.

**Current status:** S01 merged with C13 in PR #83 at `4062390804eefdee84e5a32b82eb7ec627367760` (2026-12-03); the record is in [S02 plan §8.18](p15-c13-s02-fresh-authoring-plan.md#818-exact-head-ci-and-merge-bookkeeping-opus-2026-12-03). Its manifest tooling was removed earlier, by S02-T01. The original status line below is kept as history.

**Status:** Opus plan, 2026-12-03. This is a planning document only. It changes no code or data, runs no manifest, applies nothing, opens no PR, and grants no acceptance.

**Register rows:** [P15-C13](work-register.md#p15-c13), [S01](work-register.md#p15-c13-s01), [T01](work-register.md#p15-c13-s01-t01), [T02](work-register.md#p15-c13-s01-t02), [S02](work-register.md#p15-c13-s02). Attached gate: [character-manifest](work-register.md#character-manifest). Downstream: [P15-C14](work-register.md#p15-c14), [actor-c](work-register.md#actor-c).

**Baseline:** `phase15/completion` at `9741a495752f2527174eef9f605f05463de33e93`, equal to `origin`. It is the C12 merge `29f76512a5b08dd0561890052c8da7826924ef6e` (PR #82) plus the C12 bookkeeping commit. Migration head: `152_controller_player_profiles`.

**Contract sources:** [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) §1, §2.10, §4 (OD-5, OD-19), §5, §8 and its acceptance scenarios; [rules foundations](rules-foundations.md) (P19-C02 P03-C obligations, X2, T21, T26, T81, OD-5, OD-19); [ADR 0020](../adr/0020-scoped-system-world-and-campaign-roles.md) decision 6 (still in force until the P03-C cutover).

## 1. Gate

| Entry criterion | State | Evidence |
|---|---|---|
| [adr21](work-register.md#adr21) approved contract | **Met** | Owner accepted the reviewed ADR at `2ca4648` on 2026-11-06. OD-5 and OD-19 were owner approved on 2026-11-03. |
| [P15-C11](work-register.md#p15-c11) independently reviewed | **Met** | S01 and S02 PASS WITH VERIFICATION LIMITS; merged in PR #80 at `e3a42de1` ([C11 S01 plan §12.15](p15-c11-s01-assignment-storage-plan.md#1215-checkpoint-pr-final-head-ci-and-merge-bookkeeping-2026-12-02)). |

S01 has no slice-specific gate. **OD-C13-1 is recorded: option (b)** (§3.1, [§10.0](#100-owner-decision-od-c13-1-2026-12-03)). T01 starts on `phase15/completion` from the OD-C13-1 decision-record commit. T02 follows T01's records commit.

**S02 stays gated** (§7): it needs S01 independently reviewed **and** [character-manifest](work-register.md#character-manifest) owner accepted. Nothing in S01 authorizes a manifest apply, a disposition, a delegation or the cutover.

## 2. Current implementation (inventory at the baseline)

### 2.1 Storage

- **Identity.** `core.entities` → `character.characters` (`character_id` is the entity UUID). Markers: `character.player_characters` (`player_character_id`, `player_user_id`, never set since D-8) and `character.npcs` (`npc_id`, `detail_level`). Descriptions: `character.character_descriptions`.
- **Campaign links.** There is no campaign-character table. A character relates to campaigns only through evidence rows:
  - `security.membership_character_relationships` (legacy rows and, since C11, `is_control_assignment` rows; `campaign_id` denormalized);
  - `campaign.session_participants` (via `sessions.campaign_id`);
  - `narrative.encounter_participants` (via `encounters.campaign_id`, nullable);
  - `narrative.event_participants` (events are timeline-scoped);
  - `campaign.character_state` (timeline-keyed; a timeline may host several campaigns);
  - the campaign-scoped profile, revelation and grant tables (`character_public_profiles`, `character_player_profiles`, `security.character_revelations`, `security.resource_grants`).
- **Audit.** `audit.change_log` has `entity_id`, `world_id`, `actor_user_id` and `command_name`, but **no campaign column**. Audit can name actors, never campaigns.
- **Builds and portrayal.** `character.character_builds` (immutable, no scope columns) and `character.npc_portrayal_profiles` (keyed by `npc_id`). Both are C14's (§5 of the ADR, C14-S01-T02 and C14-S02).
- **Not present.** No delegation, legacy-exception or origin table exists. Migration 153 is free.

### 2.2 Authority (the rule S01 must reproduce exactly as "prior" access)

| Operation | Code path | Who may do it today |
|---|---|---|
| Create identity | `commands/player_characters.py` → `commands/npcs.py::create_character_identity` → `lock_authoring_scope(world_capability=_identity_world_capability(kind))` | PC: campaign `canon.edit`. NPC: campaign `canon.edit` + `world.canon.edit`. |
| Edit identity | `update_character_identity`, same helper; `lock_entities(world_id=scope.world_id)` restricts the target to the campaign's world | PC: campaign `canon.edit` of **any** campaign on the character's world. NPC: plus `world.canon.edit`. |
| Lifecycle (9 actions) | `commands/entity_lifecycle.py::lifecycle_world_capability_of` → `domain/record_authoring.lifecycle_world_capability` | PC (`CAMPAIGN_ORIGINATED_TYPES`): campaign `canon.edit` only. NPC: `LIFECYCLE_ACTION_CAPABILITIES` (submit/return/delete draft = `world.canon.edit`; approve/reject/publish/supersede/archive/restore = `world.canon.review`). |
| Private read (lifecycle view, drafts, revisions) | `api/entity_lifecycle.py::_require_private_read`; `queries/entity_lifecycle.py` hidden-ID query (`originated` CASE) | PC: campaign `canon.edit`. NPC: plus `world.canon.read_private`. |
| Eligibility flags to the portal | `api/access.py::resolve_record_authoring` → `record_authoring(entity_type_code=…)` | Per **type**, not per character (`campaign_originated`). |
| Create a build | `commands/character_builds.py::create_character_build` → `lock_operation_scope`; `_lock_buildable_character` (`_BUILDABLE`, active) | Campaign `canon.edit` on the character's world, **no world check, both kinds**. |
| Activate a build | `activate_character_build` | Campaign `canon.edit` where the state row is on the campaign's timeline. |

Every path also requires an active world, campaign and account, an open membership, and the R01 final check. An archived campaign's GMs lose authoring only while it stays archived.

So the ADR §4.1 author set holds: a PC's identity, lifecycle and private read belong to every campaign `canon.edit` holder of every campaign on its world, including archived campaigns (latent) and campaigns not yet created.

### 2.3 Tests that pin today's behavior (must pass unchanged in S01)

`test_api_player_character_authoring.py`, `test_player_character_concurrency.py`, `test_api_npc_authoring.py`, `test_world_canon_boundary.py`, `test_authoring_concurrency.py`, `test_api_character_builds.py`, `test_character_build_concurrency.py`, `test_r01_s3_authoring_routes.py`, `test_scoped_roles_current_surfaces.py`, the entity-lifecycle tests, and the unit tests of `domain/record_authoring.py`.

## 3. Decisions

### 3.1 Owner decisions

| ID | Question | Options | Recommendation | Needed before |
|---|---|---|---|---|
| **OD-C13-1** | Where S01 is committed, given that S02 waits for owner adjudication of unknown length while other Phase 15 work continues. | (a) Dedicated branch `p15-c13/authoring-responsibility` from the C13 planning commit; the C13 PR is cut from it after S02, with `main` merged in first. (b) `phase15/completion`, with nothing else proceeding there until C13 merges (the OD-C12-1 pattern). (c) `phase15/completion`, letting behavior-neutral S01 ride into whichever checkpoint PR is cut next. | **(a).** S01 is behavior-neutral but belongs to the C13 checkpoint. (b) blocks C15 and other eligible work for the whole adjudication. (c) merges C13 storage under another checkpoint's review boundary. Cost of (a): a migration number may need renumbering at integration (§8). **Owner decision (2026-12-03): (b)**; see [§10.0](#100-owner-decision-od-c13-1-2026-12-03). | **T01 start** (decided) |
| **OD-C13-2** | ADR §4.2 names five delegable operations; the code has nine lifecycle actions plus edit and private read. How they map decides the "new" side of every `replace` diff. | See §4.4's provisional mapping, or a different one. | The §4.4 mapping. | Owner acceptance of [character-manifest](work-register.md#character-manifest) (not T01 or T02) |

T02 implements the §4.4 mapping as **provisional**, named in every diff it writes. Under `pending` and `kept` the mapping changes nothing, so all-`pending` results do not depend on it.

S02 decisions OD-C13-3 to OD-C13-5 are listed in §7.2; none blocks S01. [§7.4](#74-owner-decision-brief) consolidates OD-C13-2 to OD-C13-5 and the pre-S02 draft-deletion decision (OD-C13-6, from T01's D-1) with proposed choices; none is decided.

### 3.2 Routine resolutions

- **RC-1 "Explicit scope" (register T01 title)** means the explicit responsibility scope of ADR §4.2: stewardship (computed, never stored), delegation scope (character × campaign × closed operation), and the legacy exception. Build scope is C14-S01-T02's. If Luna or the owner reads it otherwise, stop (§8).
- **RC-2 S01 writes no rows into the three new tables.**
  - No migration backfill: the `pending` exceptions are written by S02 at the cutover, for every PC that exists then (ADR §4.4 last paragraph, §4.5).
  - No origin row is ever inferred for an existing character (creator, first campaign and audit are evidence only).
  - No delegation is created.
  - Access is therefore unchanged by construction, and the manifest reports what S02 would write.
- **RC-3 No production reader or writer.** Only the persistence metadata, the T01 domain vocabulary and T02's read-only query module may name the new tables. A structure test enforces this (A8).
- **RC-4 Delegations are one row per (character, campaign, operation) grant.** This is equivalent to ADR §4.2's operations set, needs no deferred "at least one operation" constraint, and lets one operation be revoked without editing a row. A partial unique index allows one live row per triple.
- **RC-5 Columns follow ADR §4.2 and §4.4 exactly.** Nothing is added for the OD-19 record or a revocation reason (§7.2 gaps G3 and G11). Lookups follow DATABASE_CONVENTIONS §5.9/§11: operations and dispositions are lookup tables; `basis` is a single-value CHECK.
- **RC-6 Grants.** `app_read_write` and `app_read_only` get `SELECT` on the new tables and lookups. No write grant until S02's writers, as revision 152 did for the profile writer.
  **T01 review reconciliation (2026-12-02; original RC-6 retained as plan history):** `app_read_write` gets `SELECT` only; `integration_worker` and `app_read_only` get no privilege. Revision 115's reporting role is deny-by-default, so it receives access only through its explicit reporting allowlist. S02 must request any reporting access as a separate contract change with a sensitivity and boundary review; T01 does not authorize it.
- **RC-7 The manifest reuses production resolvers for "prior" access**: `resolve_access_context`, `resolve_world_authority`, `record_authoring` and `lifecycle_world_capability`. It never re-implements them. A parity test ties its output to the real commands (B3).
- **RC-8 Archived and future campaigns are explicit principals.** Each campaign carries its lifecycle. A symbolic principal `future_campaigns_on_world` stands for campaigns not yet created. Any reduction records them (G6).
- **RC-9 Operator data stays out of Git.** Manifests, disposition files and diffs contain names and IDs from a restored copy. The CLI refuses an output path inside the repository working tree. The gate record keeps digests and counts, not content.

## 4. T01: represent explicit scope, origins and pending legacy exceptions

### 4.1 Migration `153_character_authoring_responsibility`

| Object | Shape |
|---|---|
| `character.authoring_operations` (lookup) | `authoring_operation_id`, `code`, `display_name`, `description`, `sort_order`, `is_active`. Seeded exactly: `identity_edit`, `lifecycle_submit`, `lifecycle_publish`, `lifecycle_archive_restore`, `build_create_campaign_scoped`. |
| `character.authoring_exception_dispositions` (lookup) | Same lookup shape. Seeded exactly `pending`, `kept`, `replaced` (ADR §4.2). A `steward_only` row is S02's, per OD-C13-3. |
| `character.character_authoring_delegations` | `character_authoring_delegation_id` UUID PK; `character_id` FK `character.characters`; `campaign_id` FK `campaign.campaigns`; `authoring_operation_id` FK; `granted_by_user_id` FK `security.users`; `granted_at` TIMESTAMPTZ; `revoked_by_user_id` NULL; `revoked_at` NULL; `reason` TEXT (1–1000). Partial unique `(character_id, campaign_id, authoring_operation_id) WHERE revoked_at IS NULL`. |
| `character.character_authoring_legacy_exceptions` | `character_id` PK FK; `basis` TEXT CHECK `= 'adr0020_d6_player_character'`; `recorded_at` TIMESTAMPTZ; `authoring_exception_disposition_id` FK; `disposed_by_user_id` NULL; `disposed_at` NULL. |
| `character.character_authoring_origins` | `character_id` PK FK; `origin_campaign_id` FK; `created_by_user_id` FK; `created_at` TIMESTAMPTZ. |

**Integrity (database-enforced):**

- **Scope trigger on delegations and origins:** the campaign's world (through its timeline) is the character's world.
- **Delegation immutability:** every column is immutable except the revocation pair. That pair is set at most once, both or neither, and `revoked_at >= granted_at`.
- **Exception rules:**
  - an insert requires a `character.player_characters` marker (the basis is the PC rule it preserves);
  - `character_id`, `basis` and `recorded_at` are immutable;
  - `disposed_*` are NULL exactly while the disposition is `pending`;
  - a row never returns to `pending`.
- **Origin immutability:** no UPDATE.
- **Deletes:** ON DELETE follows the existing `character.*` child tables, so `delete_draft`'s physical deletion still works (ENTITY_LIFECYCLE §14). Stop if that would cascade away history of a non-draft character (§8).
- **Housekeeping:** every FK is indexed; table and column comments; `reason` classified in `domain/data_classification.py`, the lookups in `REFERENCE_DATA_TABLES`.

**Downgrade:** drops the five objects. It is lossless in S01 because nothing writes them; the docstring states that it becomes lossy once S02 writes rows.

### 4.2 Code

- `src/dnd_ai/persistence/tables/characters.py`: metadata for the five tables (`alembic check` clean).
- `src/dnd_ai/domain/authoring_responsibility.py` (new, pure): the operation codes, the disposition codes, the basis constant and their docstrings. **No authorization function in T01.**
- `src/dnd_ai/domain/data_classification.py`: the new entries.
- No command, query, API, portal, R01 registry or route change.

### 4.3 Documentation

- `docs/architecture/DATABASE_MODEL.md`: a subsection for the three tables, stating "stored, not consulted until the P15-C13-S02 cutover".
- `docs/reference/tables.md`: the declared inventory.
- `docs/api/ACCESS_CONTROL.md`: one note that ADR 0020 decision 6 still governs and the tables confer nothing yet.

### 4.4 Provisional action mapping (OD-C13-2; used by T02 only)

| Delegated operation | Actions it covers |
|---|---|
| `identity_edit` | `update` (identity fields) and the private read |
| `lifecycle_submit` | `submit_for_review`, `return_to_draft` |
| `lifecycle_publish` | `approve`, `reject`, `publish` |
| `lifecycle_archive_restore` | `archive`, `restore` |
| `build_create_campaign_scoped` | creating a `campaign`-scoped build (C14). Prior build-create access is reported, not changed, in C13 (G5). |
| *(none: stewardship only)* | `supersede`, `delete_draft` |

### 4.5 Acceptance cases

- **A1. Preservation on upgrade.** On a database seeded with PCs, NPCs, legacy controller rows, an assignment, builds and portrayal versions, upgrade to 153:
  - the three tables are empty;
  - row counts and UUIDs of `core.entities`, `character.*`, `security.membership_character_relationships` and `character.character_builds` are unchanged.
- **A2. Seeds.** Exactly the five operation codes and the three disposition codes.
- **A3. Delegation scope.** A campaign of another world is refused, and so is an unknown operation.
- **A4. Delegation history.**
  - UPDATE of any structural column is refused.
  - Revocation is set once, as a consistent pair, never before the grant.
  - The reason must be 1–1000 characters.
- **A5. Live uniqueness.**
  - A second live row for one (character, campaign, operation) is refused.
  - After revocation, a new row is accepted.
- **A6. Exception rules.**
  - Insert for an NPC-only character is refused.
  - `disposed_*` must match `pending`.
  - `kept` → `pending` is refused.
  - `character_id`, `basis` and `recorded_at` cannot change.
- **A7. Origin.** UPDATE is refused, and a cross-world campaign is refused.
- **A8. Not consulted.** A structure test fails if any module under `src/dnd_ai` names a new table, except the persistence metadata, `domain/authoring_responsibility.py` and (from T02) `queries/authoring_manifest.py`.
- **A9. Compatibility.** The §2.3 tests pass unchanged.
- **A10. Downgrade** to 152 and upgrade again succeed; the guarded objects are gone after the downgrade.

**Mutation probes** (restore byte-identical afterwards and record the result):

1. Remove the world comparison from the scope trigger: A3/A7 must fail.
2. Allow a disposition to return to `pending`: A6 must fail.
3. Add a reference to a new table in `commands/npcs.py`: A8 must fail.

**Permitted test adaptations:**

- registry entries in `tests/database/test_role_grants.py` and `tests/unit/test_persistence_tables_package.py`;
- data-classification registry entries.

No existing assertion is weakened.

**Commits:**

1. `feat(db): stage authoring delegations, legacy exceptions and origins` (migration, metadata, domain vocabulary, classification, tests, docs).
2. `docs: record P15-C13-S01-T01` (this plan's §10 and the register).

## 5. T02: per-character manifest and reproducible effective-access diff

### 5.1 Behavior

**One read-only snapshot.** A single `REPEATABLE READ, READ ONLY` transaction. The tool refuses to run unless the database revision equals the code's head.
  **T02 reconciliation (owner decision, 2026-12-03; bounded guarantee clarified in §10.6):** the production resolver `resolve_access_context` refuses any isolation but `READ COMMITTED` (the R01 final-check guarantee), so RC-7 and a repeatable-read snapshot cannot both hold. The manifest reads one `READ COMMITTED, READ ONLY` transaction and compares PostgreSQL's `xmin:xmax:xip` visibility representation around the complete build. This detects visibility changes such as a source-row writer committing during the multi-statement build; it does not detect every transaction start or end. A changed representation discards the build and retries up to three times, then refuses ([§10.3](#103-t02-implementation-record-sonnet-2026-12-03), [§10.6](#106-independent-re-review-of-the-b2-evidence-correction-and-snapshot-wording-codex-2026-12-03)).

**Manifest** (canonical JSON, sorted by world, then character ID). It covers every `character.characters` row on every world.

- **Identity.** World, canon status, lifecycle, and markers (`player_character`, `npc`, both, neither). The entity type code is shown beside the markers.
- **Evidence (cited, never used to decide):**
  - legacy relationship rows by type, live and historical, listed separately from control assignments; legacy `primary_controller` and `co_controller` rows are listed as ADR §2.10 candidates;
  - session, encounter and event participations, each with its campaign or timeline;
  - campaigns sharing each `character_state` timeline, and their ruleset pins;
  - profiles, revelations and resource grants by campaign;
  - counts of builds and portrayal versions (T21 preservation counts);
  - audit row counts by actor and command;
  - `player_user_id`.
- **Prior access**, per operation (`update`, the nine lifecycle actions, private read, build create). Principals:
  - campaigns, each with its lifecycle;
  - `future_campaigns_on_world`;
  - users, with each user's campaign `canon.edit` and world authority flags.

  It is computed through the RC-7 resolvers.
- **What S02 would write:** a `pending` exception for each PC.
- **Ambiguity flags** (listed and counted, never resolved):
  - `no_usage_evidence`;
  - `marker_conflict` (both markers, neither, or a type and marker mismatch);
  - `cross_world_evidence`;
  - `draft_or_archived`;
  - `legacy_controller_without_assignment`.
- **Content digest.** SHA-256 over the canonical body. It excludes the generation time and the tool version, which are recorded beside it.

**Dispositions file** (owner-authored input; JSON). One entry per character ID: `keep`, `replace` with named campaigns and operations, or `steward_only` (a proposal; storage per OD-C13-3), plus a `reason`. It names the manifest digest it adjudicates.

The tool refuses (exit status 2, every problem listed):

- an NPC or unknown character;
- a campaign on another world;
- an unknown operation;
- a missing or empty reason;
- duplicate entries;
- any world-wide, bulk or wildcard form (OD-19);
- a stale manifest digest;
- any entry that would **add** a principal (C13 never widens access).

**Diff** (canonical JSON plus a text summary). For each character: prior principals, new principals under the rule of ADR §4.2 and §4.4 (with the provisional §4.4 mapping), and the removed campaigns, symbolic principals and users per operation, with the reason. Characters without an entry stay `pending` and must show no difference.

The diff records the manifest and dispositions digests and names the mapping as provisional until OD-C13-2 is decided. With no dispositions file, the result is "no differences" for every character.

### 5.2 Files

- `src/dnd_ai/domain/authoring_responsibility.py`: the pure post-cutover rule, the dispositions model and validation, and the diff. Unit-testable.
- `src/dnd_ai/queries/authoring_manifest.py` (new): the snapshot loader and evidence queries; prior access through the production resolvers.
- `scripts/character_authoring_manifest.py` (new): a thin CLI with `manifest` and `diff` subcommands. The database comes from `DND_AI_DATABASE_URL`/`DATABASE_URL`, as in `scripts/audit_relationship_compatibility.py`. `--output` is required and must lie outside the working tree.
- `docs/operations/character-authoring-manifest.md` (new) covers:
  - restoring a copy (DATABASE_RECOVERY);
  - running read-only;
  - where output goes;
  - what the owner adjudicates;
  - which digests the [character-manifest](work-register.md#character-manifest) record keeps.

  Link it from the documentation hub.
- `docs/api/ACCESS_CONTROL.md` (pointer); this plan's §10 and the register.

### 5.3 Acceptance cases

- **B1. Coverage.** Every character on every world appears exactly once, with correct markers. A deliberately conflicting fixture is flagged `marker_conflict`.
- **B2. Evidence.** Each listed source appears for a seeded character with its campaign or timeline. No evidence changes a proposed disposition: every PC's proposal is `pending`.
- **B3. Prior parity with production.** For a fixture matrix, the manifest's prior verdict for each (user, campaign, operation) equals the real command's outcome, run in a rolled-back savepoint on a separate writable connection. The matrix covers:
  - PC and NPC;
  - a GM with and without a world role;
  - a campaign on another world;
  - an archived campaign;
  - an ended membership.

  The commands are `update_character_identity`, one review and one edit lifecycle action, and `create_character_build`.
- **B4. T26 shape.** PC P is used by campaigns A and B. C on the same world is unrelated, D on the same world is archived, and E is on another world. P's prior identity-edit principals are A, B, C, D (archived), `future_campaigns_on_world` and their `canon.edit` users. E is not among them.
- **B5. All pending.** No dispositions gives an empty diff for every character, NPCs included (the ADR's "effective capabilities identical" scenario).
- **B6. Replace.** `replace` for P naming A with all five operations:
  - removes exactly B, C, D, `future_campaigns_on_world` and the users whose only path was the exception, for the mapped actions;
  - records the reason;
  - leaves other characters unchanged.

  `keep` gives an empty diff. `steward_only` removes every non-steward principal.
- **B7. Validation.** Each refusal in §5.1 has one table-driven case.
- **B8. Reproducibility.**
  - Two runs on an unchanged database produce byte-identical bodies and digests.
  - Changing one evidence row or one role changes the digest.
  - The diff fails on a dispositions file naming another digest.
- **B9. Read-only.** *(T02 reconciliation: the repeatable-read check becomes the read-committed, read-only check plus the drift refusal; [§10.3](#103-t02-implementation-record-sonnet-2026-12-03).)*
  - `transaction_read_only` is `on` during the build.
  - A write attempted inside the builder fails.
  - Row counts of every touched schema are equal before and after a CLI run.
  - The revision mismatch is refused.
- **B10. Privacy.**
  - The output contains no email, credential, password hash or token column.
  - An output path inside the working tree is refused.

**Mutation probes:**

1. The new rule ignores a `pending` exception: B5 must fail.
2. Prior access drops archived campaigns or `future_campaigns_on_world`: B4 must fail.
3. Validation accepts a world-wide disposition: B7 must fail.
4. Prior access requires `world.canon.edit` for PC identity edit: B3 must fail.

**Permitted adaptations:** none expected. Extend the A8 allow-list with `queries/authoring_manifest.py` only.

**Commits:**

1. `feat(tooling): per-character authoring manifest` (loader, evidence, prior access, CLI `manifest`, B1–B4, B8–B10).
2. `feat(tooling): adjudicated dispositions and the effective-access diff` (rule, validation, diff, CLI `diff`, B5–B7, operations doc).
3. `docs: record P15-C13-S01-T02`.

## 6. Testing policy

This applies [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification) and the [rubric](test-grading.md).

- **Implementation.**
  - Run the new test files, the §2.3 compatibility tests, `test_role_grants.py`, `test_schema_documentation.py`, `test_data_classification_schema.py`, `test_persistence_tables_package.py` and the migration tests for 152 and 153.
  - Run `ruff format --check`, `ruff check`, `mypy src`, `uv run alembic check`, `git diff --check` and the documentation checker.
  - Run only the mutation probes listed. **No local full suite.**
- **Proportion.**
  - Each case protects a named rule (rubric score 5 or more).
  - Validation and parity matrices are table-driven, with one database fixture per matrix, not one per row.
  - S01 has no writer, so **no race test and no harness work**.
- **Checkpoint.** The C13 PR comes after S02 (§7). It needs complete passing CI on its final head. CI omits these checks, which are run on that head and recorded:
  - the documentation checker;
  - `git diff --check`;
  - `uv lock --check`;
  - coverage of the changed modules (measured and recorded for the owner; [DEVELOPMENT §11.1](../DEVELOPMENT.md#111-coverage-targets) sets no binding threshold);
  - the manifest CLI's restored-copy run, which is the [character-manifest](work-register.md#character-manifest) gate's own event.
- **Separate events.** S01 changes no portal, so there is no browser, AX or zoom check. The restored-copy manifest run, owner adjudication, [actor-c](work-register.md#actor-c) and final Phase 15 acceptance each keep their own gate.

## 7. S02 handoff (gated; not decomposed here)

> **Superseded 2026-12-03** by the [S02 plan](p15-c13-s02-fresh-authoring-plan.md) under ADR 0021 A-1. The text below, including §7.4–§7.5, is kept as history. OD-C13-3 to OD-C13-5 and the character-manifest gate are withdrawn. OD-C13-2 and OD-C13-6 carry forward in reduced form, with OD-C13-7 and OD-C13-8 added.

### 7.1 Required inputs before decomposition

1. S01 independently reviewed (T01, T02 and combined).
2. **[character-manifest](work-register.md#character-manifest) owner accepted.** This is an operator run of T02's CLI on an owner-provisioned restored copy (never the live database), followed by owner adjudication. The record keeps:
   - the restored-copy identity (dump date and revision);
   - the manifest, dispositions and diff digests;
   - per-character dispositions, each with its reason and affected principals;
   - the ambiguous rows left `pending`;
   - the intended differences.
3. OD-C13-2 decided; OD-C13-3 to OD-C13-5 decided (§7.2); the draft-deletion decision OD-C13-6 (T01 D-1) decided. Proposed choices: [§7.4](#74-owner-decision-brief). Restored-copy procedure and owner inputs: [§7.5](#75-restored-copy-manifest-handoff).

### 7.2 Material contract gaps for S02

| Gap | Finding | Decision |
|---|---|---|
| **G1 / OD-C13-3** | ADR §4.5 offers "steward only"; §4.2 stores only `pending`, `kept` and `replaced`. | (a) Add a `steward_only` disposition code (recommended: auditably distinct). (b) Store it as `replaced` with no delegation. |
| **G2 / OD-C13-2** | Five delegable operations versus nine lifecycle actions plus edit and private read. | §3.1; mapping in §4.4. |
| **G3 / OD-C13-4** | OD-19 requires recording the reason and affected principals. The §4.2 exception row has neither column. | (a) An append-only disposition-history table: reason, manifest digest, affected principals, actor (recommended; PostgreSQL is the source of truth). (b) `audit.change_log` reason and changed fields only. |
| **G4 / OD-C13-5** | ADR §4.3 makes the granter hold `world.canon.review` on W and campaign `canon.edit` on the named campaign. A reviewed apply has no request actor. | (a) Apply through the S02 commands as a named owner account that meets §4.3, one character per transaction (recommended). (b) An administrative apply with an explicit administrative source. |
| G5 (C14) | Build creation today needs no world check for either kind. ADR §5 makes `world_shared` builds need world authority, which reduces NPC build creation without any legacy exception. | Raise at C14-S01 planning; the C13 manifest reports prior build-create access so C14 can diff it. |
| G6 | The legacy set includes archived and future campaigns. | Handled by RC-8; the owner sees them in every reduction. |
| G7 | T81 changes draft visibility: today a PC draft is visible to `canon.edit` holders of any campaign on the world (`queries/entity_lifecycle.py`). | S02 read-path change, with tests. |
| G8 | Interpretation of "explicit scope". | RC-1. |
| G9 | Cutover without a rolling deployment: stop the app, write the `pending` exceptions in the migration, start the new code. Otherwise a PC created in the window loses access without a disposition. | S02 operations procedure. |
| G10 | Marker conflicts and `player_user_id`. | Evidence and flags only; never inferred. |
| G11 | Delegations have no revocation reason. | Minor. Decide with G3. |

### 7.3 Expected S02 shape (for the decomposition, not authorized)

- **Writers.** Grant and revoke delegation, and dispose an exception, each under ADR §4.3 authority, with the lock order of the R01 regime and history-preserving rows. Delegation grant and revoke ride the R01 manifest.
- **Cutover.**
  - Write `pending` exceptions for every PC existing at the cutover (G9).
  - Remove `player_character` from `CAMPAIGN_ORIGINATED_TYPES`.
  - Make `record_authoring`, `_identity_world_capability`, the lifecycle capability, the private read and the hidden-ID query per character: stewardship ∪ live delegations ∪ (`pending`/`kept` exception → every campaign on the world).
  - `item_instance` is unchanged.
  - A restored-copy rehearsal must reproduce the accepted all-`pending` empty diff before any disposition.
- **New pending campaign PCs** (ADR §4.4, T81): an origin row when a caller without the world capability creates a PC through a campaign route. Only the origin campaign reads, edits and submits the draft. Publication needs stewardship. **No legacy exception** is written for it.
- **Pre-existing PCs** (ADR §4.5, T26): a `pending` exception, unchanged access, until an accepted per-character disposition.

  **These two rules stay distinct**: no code path gives a new PC an exception, or a pre-existing PC an origin.

### 7.4 Owner decision brief

**Status: proposed (Opus, 2026-12-03). No decision is recorded here.** Each recommendation needs the owner's explicit choice before S02 decomposition. Sources: ADR 0021 §4.2–§4.5 and §8, the T02 rule (`domain/authoring_responsibility.py`), `domain/record_authoring.py`, `commands/entity_lifecycle.ENTITY_REFERENCE_CLASSIFICATION` and `audit.change_log`.

**What these decisions cannot do.** None changes access before the S02 cutover. After it, none changes access for a character whose exception stays `pending` or `kept`. They decide:
- what a `replace` or `steward_only` disposition removes;
- what is kept as evidence;
- who applies the accepted manifest;
- what happens to responsibility rows when a draft is deleted.

**Contract versus routine.**

| Decision | Changes the accepted ADR 0021 contract? |
|---|---|
| OD-C13-2 operation mapping | It interprets §4.2's operation names. Refinement (ii), origin-campaign withdraw and delete, adds to §4.4. |
| OD-C13-3 `steward_only` | (a) amends §4.2's disposition list to match §4.5. (b) needs no amendment. |
| OD-C13-4 OD-19 record | No: the tables implement OD-19's "recording". The delegation revocation reason (G11) adds a §4.2 column, a minor amendment. |
| OD-C13-5 apply authority | Yes. The ADR names no authority for disposing an exception, and (b) also departs from §4.3. |
| OD-C13-6 draft deletion | No ADR change. It sets the reviewed reference classification (ENTITY_LIFECYCLE §14) and `delete_draft` behavior. |

**Routine, not for the owner:** names, indexes, lock order (R01 regime), grants (RC-6 as reconciled), data classification, idempotency keys, CLI flags, error codes, migration numbering and test design. S02 decides these and its review checks them.

#### OD-C13-2: mapping the five delegable operations to current actions

**Question.** A delegation names some of the five operations. Which of today's twelve manifest actions does each one allow for the named campaign's `canon.edit` holders, without the world capability? The twelve are update, the nine lifecycle actions, private read and build create.

**Recommendation.** Adopt the §4.4 mapping with two refinements:

| Delegated operation | Actions |
|---|---|
| `identity_edit` | `update` |
| `lifecycle_submit` | `submit_for_review`, `return_to_draft` (withdrawing a submission; both are "editing" in `LIFECYCLE_ACTION_CAPABILITIES`) |
| `lifecycle_publish` | `approve`, `reject`, `publish` |
| `lifecycle_archive_restore` | `archive`, `restore` |
| `build_create_campaign_scoped` | none in C13 (campaign-scoped builds are C14's; G5) |
| **any** live delegation to the campaign | private read (refinement i) |
| none (stewardship only) | `supersede`, `delete_draft` |

- **(i) The private read follows any live delegation**, not only `identity_edit`. A campaign delegated `lifecycle_publish` or `lifecycle_archive_restore` must be able to open the drafts and revisions it acts on. The private read is not one of the five operations, so it has to derive from them. It is never wider than today, because today every campaign on the world has it.
- **(ii) For a new pending campaign PC (§4.4, T81),** the origin campaign's `canon.edit` holders may, until first publication:
  - read it privately;
  - update it while it is a draft;
  - submit it for review;
  - withdraw it (`return_to_draft`);
  - delete the never-published draft (`delete_draft`).

  The ADR lists read, edit and submit. Withdraw and delete are additions. Without them, only a steward could withdraw or delete a mistaken draft that only the origin campaign can see. Today, any campaign GM on the world can do both.

**Access effect.** Take P, replaced by a delegation to campaign A of all five operations:
- A's `canon.edit` holders keep update, private read, submit, withdraw, approve, reject, publish, archive and restore.
- They lose `supersede` and `delete_draft`, which only stewards keep.
- B, C, archived D and future campaigns lose every action except build create.
- Build create is unchanged in C13 (G5).

`keep`, `pending` and every NPC: no effect.

**Alternatives.**
- (b) The provisional mapping as implemented: the private read only with `identity_edit`. A campaign delegated only `lifecycle_publish` would publish blind.
- (c) Add `supersede` to `lifecycle_publish`. Supersede publishes a replacement and retires a canonical record, so this is wider for delegated campaigns.
- (d) The strict ADR text for origin campaigns: withdraw and delete go to stewards only.

**Changes.**
- No storage change: the T01 seeds stand.
- Code:
  - replace `PROVISIONAL_ACTION_MAPPING` with the decided mapping and drop the provisional label from the diff;
  - S02's rule and `record_authoring` use it;
  - (ii) is the origin rule in S02's §4.4 path.
- **A mapping change after a manifest run needs only `diff` rerun, not a new manifest:** prior access does not depend on the mapping.

#### OD-C13-3: representing "steward only"

**Question.** ADR §4.5 offers the disposition "steward only", but §4.2 stores only `pending`, `kept` and `replaced`.

**Recommendation: (a) add a `steward_only` disposition code.**

**Access effect.** The same under every option: only stewards remain. A steward holds the world capability plus route-campaign `canon.edit`. Every non-steward campaign GM on the world loses edit, lifecycle and private read, and no delegation rows exist.

**Data effect.** The stored row states what the owner decided. `replaced` can then be required to carry at least one delegation granted in the same disposition, which is a checkable invariant.

**Alternatives.**
- (b) Store it as `replaced` with no delegation. No amendment is needed, but the row cannot be told apart from a `replace` whose delegations were all later revoked.
- (c) Remove `steward_only` from the dispositions file. Not viable: the owner could not express the ADR's third option.

**Changes.**
- The S02 migration seeds one lookup row.
- The exception trigger treats `steward_only` like `kept` and `replaced`: `disposed_*` required, never back to `pending`.
- Add the domain vocabulary and accept the code in the disposition command. T02's validation already accepts `steward_only`.
- Recommended: a later move between `kept`, `replaced` and `steward_only` only through a new reviewed disposition, recorded under OD-C13-4.

**Contract.** (a) amends §4.2's list to match §4.5.

#### OD-C13-4: retaining the OD-19 reason and affected principals

**Question.** OD-19 requires each reduction to record its reason and the affected principals. The §4.2 exception row has neither, and delegations have no revocation reason (G11).

**Recommendation: (a) append-only history in PostgreSQL.**
- `character.character_authoring_disposition_records`, one row per disposition. Columns:
  - character;
  - disposition code;
  - reason (1–1000 characters);
  - the accepted manifest, dispositions and diff digests;
  - the deciding user and the applying user;
  - `recorded_at`.
- A child table, `…_disposition_affected_principals`, with one row per action and removed principal. A principal is a campaign, a user, or `future_campaigns_on_world`.
- `revocation_reason` on delegations, required exactly when `revoked_at` is set.

**Access effect.** None.

**Data effect.** It answers "why did campaign B's GM lose P, and who decided?" from the source of truth, queryably and relationally. It holds user IDs, never emails.
- Classification: the reason is `GM_ONLY` and the rest `STRUCTURAL`.
- Grants follow the RC-6 reconciliation: `app_read_write` only, nothing for reporting.

**Alternatives.**
- (b) `audit.change_log` only, through its existing `reason` and `changed_fields` JSONB. No new table, but the principals become free-form JSON that is hard to query, and audit records "who changed what" rather than the governance decision.
- (c) The Git gate record only. Rejected: owner names and IDs do not belong in Git (RC-9), and PostgreSQL is the source of truth.

**Where the evidence lives.** Before apply, the per-character detail lives in owner-retained files identified by digest (§7.5). The Git record keeps digests, counts and the acceptance statement. After apply, the detail lives in these rows.

**Changes.**
- The two tables and the column in an S02 migration.
- The disposition command writes the record and its principals in the same transaction as the exception change.
- The revoke command requires a reason.
- Blocking classification under OD-C13-6.

**Contract.** The tables need no amendment. `revocation_reason` adds a §4.2 column.

#### OD-C13-5: authority and attribution for applying the manifest

**Questions.** (i) Who may dispose a legacy exception? ADR §4.3 covers only granting and revoking delegations. (ii) How is the reviewed apply authenticated and attributed? It has no request actor.

**Recommendation.**
- **(i) Disposing an exception** needs:
  - world `world.canon.review` on W, plus `canon.edit` on a route campaign on W (the steward two-key rule);
  - a reason.

  The command computes the affected principals itself and writes the OD-C13-4 record.
- **(ii) The reviewed apply is a CLI that calls the S02 commands** as one named account the owner designates. That account must meet §4.3 for every campaign it names, and the matching world capability for every delegated lifecycle operation.
  - **One character per transaction:** grant the delegations, then dispose the exception, atomically.
  - **Refusals:** it refuses before writing for a character when the account lacks any required authority, when that character's current prior access differs from the accepted manifest, or when the entry is not in the accepted dispositions file.
  - **Idempotent:** it skips a character whose recorded disposition already matches.
  - **Attribution:** `granted_by_user_id`, `disposed_by_user_id` and the audit actor are that account, and the disposition record carries the accepted digests.
  - **No shortcuts:** it never grants roles to itself to pass. If no account qualifies, it stops and asks.

**Access effect.** Only reductions the owner accepted happen, character by character. Nobody gains access. The account's existing roles are its whole authority.

**Practical cost.** The account needs `world.canon.review` on each affected world and `canon.edit` in every named campaign. If no account has them, the owner first grants roles through the normal, audited role commands, which is a visible access change of its own, or chooses (b).

**Alternatives.**
- (b) **An administrative apply:** a maintenance command with an explicit administrative source. The audit gets `actor_service` and the owner's user recorded as decider. Its authority is the accepted manifest record rather than per-campaign roles. It needs an ADR amendment allowing an administrative path for the one-time cutover only.
- (c) **Stewards and GMs apply each entry themselves** through the portal. There is no single reviewed apply, entries may drift from the accepted record, and it is slow.

**Contract.** (i) is an ADR addition under any option. (b) is also an exception to §4.3.

#### OD-C13-6: draft deletion and responsibility history (T01 D-1)

**Question.** T01 classified the three tables `OWNED_CASCADE`, so `delete_draft` never reads them. Once S02 writes rows, physically deleting a draft would silently remove its delegations, exception and origin. Luna made this a mandatory pre-S02 decision (§10.2).

**Recommendation, per table:**

| Table | Class | Why |
|---|---|---|
| `character_authoring_delegations` | **BLOCKING** (any row, live or revoked); character FK changed to `ON DELETE RESTRICT` | Delegations are history-preserving (ADR §4.2). The registry rule is that access-granting rows block, as for `resource_grants` and relationships. A character with delegation history is archived, not deleted. |
| OD-C13-4 disposition records (if adopted) | **BLOCKING** | OD-19 evidence outlives any deletion. |
| `character_authoring_legacy_exceptions` | OWNED_CASCADE; the `delete_draft` audit row records basis and disposition | A `pending` exception is written for every PC at the cutover. Blocking would make every pre-existing draft PC undeletable, a side-effect reduction. Under OD-C13-4 (a), a disposed exception always has a blocking disposition record. Under (b) or (c), S02 must block deletion of a non-`pending` exception by another means. |
| `character_authoring_origins` | OWNED_CASCADE; the audit row records origin campaign and creator | Keeps a mistaken new pending draft deletable (OD-C13-2 refinement ii). |

**Access and data effect.**
- Pre-existing draft PCs stay deletable exactly as today.
- New pending drafts stay deletable.
- A character with any delegation or disposition history must be archived instead.
- After a permitted deletion, the audit row keeps the origin and exception facts.

**Alternatives.**
- (b) **All BLOCKING.** Every pre-existing PC draft and every new pending draft becomes undeletable.
- (c) **All OWNED with the audit snapshot.** Simplest, but delegation history survives only as audit JSON, against "history-preserving".

**Changes.**
- Reclassify in the registry and update the pinned owned-cascade test.
- Change the delegations FK to `RESTRICT` in the S02 migration.
- Have `delete_draft` write a `changed_fields` snapshot of the owned responsibility rows it cascades.
- Tests:
  - a delegation or a record blocks deletion with `entity_referenced`;
  - a pending exception or an origin does not block, and the snapshot is present;
  - DATABASE_MODEL §7.5 is updated.

### 7.5 Restored-copy manifest handoff

The step-by-step procedure is [operations guide §1–§5](https://github.com/NemesisGhost/dnd_ai/blob/5d10d622200e3739cb20a8b9c944e7d91b3ffb6f/docs/operations/character-authoring-manifest.md#1-prepare-an-isolated-restored-copy). This section names what the owner must provide or approve. **No step has been run.** This plan creates no backup, connects to no owner database, runs no manifest on owner data and writes no dispositions.

| # | Owner provides or approves | Why |
|---|---|---|
| 1 | Which database is authoritative, and a fresh custom-format dump of it, made by the owner (`database_recovery.py backup`), with its date | The manifest must describe the real data; the tooling never connects to it. |
| 2 | The isolated environment. Recommended: a uniquely named Compose project with a disposable env file and a loopback-only published port from a scratch override outside the repository. Alternative: a throwaway database on another local cluster. | The manifest CLI runs on the host: the image excludes `scripts/`. The default drill topology publishes no port. |
| 3 | Upgrading the **copy** to the code's head (`153_authoring_responsibility`), and the fixed code commit the run uses | The tool refuses any other revision. The source is probably below 153. Prior access is the rule of the commit that runs the manifest, so the owner confirms that the deployed authoring rule matches it (ADR 0020 decision 6). |
| 4 | Who runs it: the owner, or an operator session the owner explicitly authorizes for that copy only | Running it is an operational event, not review or implementation. |
| 5 | The output directory outside the repository, the retention of the manifest, dispositions and diff files, and teardown of the copy | The files contain names and IDs; Git keeps digests and counts only (RC-9). |
| 6 | The dispositions file, written by the owner, with one entry per decided character and a reason, naming the manifest digest | Never inferred. Characters without an entry stay `pending`. |
| 7 | OD-C13-2 decided before acceptance, with the diff rerun under the decided mapping | Under the provisional mapping, the diff is provisional. |
| 8 | Acceptance of the character-manifest record | It is the S02 gate. |

**Expected order:** OD-C13-2 to OD-C13-6 decided (any order; OD-C13-2 before acceptance) → owner items 1–5 → operator run (guide §1–§4) → owner adjudication (items 6–7) → acceptance record (item 8) → S02 decomposition.
- **Reviewed apply.**
  - It consumes the accepted dispositions only.
  - It recomputes the manifest digest against the live state and refuses on drift.
  - It is idempotent on retry.
  - It never performs a bulk or per-world reduction.
  - A post-apply diff must equal the accepted diff.
- **Stop-and-ask items:** any reduction not in the accepted manifest; any PC without an exception after the cutover; any adapter (`/npcs`, `/player-characters`) left on the type rule.

## 8. Stop conditions (both tasks)

Stop and report, changing nothing further, if:

- HEAD is not the recorded baseline (for T01, the OD-C13-1 decision-record commit; for T02, T01's records commit), or OD-C13-1 is not recorded;
- any existing test in §2.3 needs an assertion change;
- the migration would write or alter an existing row, or a downgrade would drop non-empty data in S01;
- a production command, query or API would need to read a new table;
- ON DELETE behavior would remove history of a non-draft character;
- prior parity (B3) cannot be met by reusing the production resolvers;
- an all-`pending` diff is not empty;
- the manifest would need data from the owner's live database, or output inside the repository;
- another migration 153 appears on the target branch before merge: renumber only with the owner's consent and record it.

## 9. Implementation prompts

### 9.1 T01 (Claude Code Sonnet)

> You are implementing **P15-C13-S01-T01** in `C:\Users\nemes\dnd_ai`. Read `AGENTS.md`, `CLAUDE.md`, [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification), [test-grading.md](test-grading.md) and this plan (`docs/delivery/p15-c13-s01-authoring-responsibility-plan.md`), especially §1–§4, §6 and §8. Read [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) §4 and §8, DATABASE_CONVENTIONS §5.9, §10–§11, §20, §25 and §34, and migration `151_assign_control_delegations.py` as the pattern.
>
> **Gate.** The register records the owner's **OD-C13-1 = (b)** ([§10.0](#100-owner-decision-od-c13-1-2026-12-03)). Work on the existing branch `phase15/completion`; create no branch. Verify that the worktree is clean and HEAD is the OD-C13-1 decision-record commit (`docs: record owner decision OD-C13-1 (C13 on phase15/completion)`, the child of the C13 planning commit `291fd71d`), or stop. That commit, not `291fd71d`, is T01's baseline. Do not open a PR or merge; push only when the owner asks. Preserve untracked files. Never run `uv run --python X` in the main checkout.
>
> **Implement §4 exactly:** migration `153_character_authoring_responsibility`, persistence metadata, `domain/authoring_responsibility.py` (vocabulary only), data classification, and the DATABASE_MODEL, tables-reference and ACCESS_CONTROL notes.
>
> - Write no data rows other than the lookup seeds.
> - Add no reader or writer in commands, queries, API or portal.
> - Change no authorization.
>
> **Tests:** acceptance cases A1–A10 in new files (`tests/database/test_character_authoring_responsibility_migration.py`, a schema/constraint file if clearer, and a unit structure test for A8), plus only the permitted registry adaptations. Run §6's implementation checks and the three T01 mutation probes. Restore each file byte-identical and record the result. Do not run a local full suite, and add no harness, sleep or deadline machinery.
>
> **Commits:** the two in §4.5. In the records commit, add this plan's §10.1 with:
>
> - the baseline and implementation SHAs;
> - each command run, with pass/fail counts;
> - each probe result;
> - any failure or rerun, kept separately;
> - deviations.
>
> Set the register T01 row to "Ready for Luna". Stop on any §8 condition.
>
> **Report** the full SHAs, tests and counts, probes, deviations and anything left open.

### 9.2 T02 (Claude Code Sonnet)

> You are implementing **P15-C13-S01-T02** in `C:\Users\nemes\dnd_ai`, on `phase15/completion` (OD-C13-1 (b)). Start from T01's records commit (this plan's §10.1). Verify that the worktree is clean and HEAD is that commit, or stop. Read the same documents as T01, plus §5, §7.1 and §8 of this plan, `scripts/audit_relationship_compatibility.py` (CLI pattern), `domain/record_authoring.py`, `api/access.py::resolve_record_authoring`, `commands/_content.py::lock_authoring_scope`, `commands/entity_lifecycle.py` and `commands/character_builds.py`.
>
> **Implement §5:** the read-only manifest, the dispositions validation and the effective-access diff.
>
> - **Prior access** is computed only through the production resolvers (RC-7).
> - **New access** uses the §4.4 mapping, labelled provisional (OD-C13-2 pending unless the register records it).
> - **Snapshot:** one `REPEATABLE READ READ ONLY` transaction, with a revision check. *(Superseded by the owner's T02 decision: `READ COMMITTED, READ ONLY` with a drift check; §10.3.)*
> - **Output:** canonical, sorted JSON with a SHA-256 content digest. Refuse output paths inside the working tree.
> - **Data:** no email, credential or token columns.
> - **Never write** to the database. Never infer a disposition, origin or delegation from creator, kind, first campaign, `player_user_id` or audit.
> - **Touch nothing live:** do not run the CLI against any database except test databases, and do not touch the owner's data or servers.
>
> **Tests:** B1–B10 (B3 against the real commands in rolled-back savepoints on a separate writable connection) and the four probes, restored byte-identical. Run §6's checks. No local full suite and no harness work.
>
> **Commits:** the three in §5.3. In the records commit, add this plan's §10.3 with the same evidence fields as T01, and set the register T02 row to "Ready for Luna". Stop on any §8 condition.
>
> **Report** the full SHAs, tests and counts, probes, a sample all-`pending` summary from the test fixture (not real data), deviations and open items.

### 9.3 Luna review scope

- **T01.** Check:
  - the migration against ADR §4.2/§4.4 and RC-4/RC-5;
  - each constraint's refusal path;
  - that nothing in `src` consults the tables (A8 and a grep);
  - downgrade behavior;
  - the registry adaptations, which must weaken no assertion;
  - the three probes.

  Run the T01 files and the §2.3 compatibility files.
- **T02.** Check:
  - prior-parity coverage (B3), including archived campaigns, ended memberships and world-role variations;
  - that no evidence path feeds a disposition;
  - the validation refusals (OD-19: no bulk forms, no widening);
  - reproducibility and the digest's scope;
  - the read-only transaction and the output-path refusal;
  - the absence of personal-data columns;
  - the four probes.

  Run T02's files.
- **Combined S01.** T02's allow-list extension is the only A8 change. All-`pending` gives no difference. Nothing authorizes an apply.

  Verdict scale as in earlier slices. A restored-copy run is **not** part of review.

## 10. Records

### 10.0 Owner decision OD-C13-1 (2026-12-03)

The owner chose **option (b)**: C13 proceeds on `phase15/completion`. **No other checkpoint implementation proceeds on that branch until C13 merges** or the owner changes this arrangement (the OD-C12-1 pattern).

- No dedicated branch is created. The migration-renumbering cost of option (a) does not arise while this holds.
- The C13 PR is cut from `phase15/completion` after S02, under the §6 checkpoint rules.
- **T01's actual baseline** is this decision-record commit (`docs: record owner decision OD-C13-1 (C13 on phase15/completion)`), the child of the C13 planning commit `291fd71deece0a4c5ab53f574b75e34f4238756c`. The §9.1 prompt was updated and no longer requires HEAD at `291fd71d`.
- The owner asked for this decision, the T01 implementation and the T01 records to be committed and pushed separately. No PR, merge, backfill, live-data inventory, manifest application or delegation grant is authorized.

### 10.1 T01 implementation record (Sonnet, 2026-12-03)

**Ready for Luna.** Not reviewed, not accepted.

- **Baseline:** `d6cc41ab27a2fa3a4f314a9fcb51d9e76650b98e` (the OD-C13-1 decision record, §10.0), on `phase15/completion`, equal to `origin`, worktree clean.
- **Implementation:** `9e0a03b7e63ccdbd20c7778b5fbe8cfb4ba66689` `feat(db): stage authoring delegations, legacy exceptions and origins`, pushed to `origin/phase15/completion` at the owner's request.
- **Scope delivered (§4):** migration file `153_character_authoring_responsibility.py` (revision ID `153_authoring_responsibility`, D-4), the five tables and four trigger functions of §4.1, persistence metadata, `domain/authoring_responsibility.py` (codes, basis and docstrings only), data classification, DATABASE_MODEL §7.5, the tables reference and an ACCESS_CONTROL note. No row other than the eight lookup seeds; no reader or writer in commands, queries, API or portal; no authorization change; no backfill, live-data inventory, manifest run or delegation grant.

**Tests added:** `tests/database/test_character_authoring_responsibility_migration.py` (A1 and A10 in one throwaway-database run, including `alembic check`), `tests/database/test_character_authoring_responsibility_schema.py` (A2–A7, plus §4.1's delete behavior, grants and foreign-key indexes; 14 tests) and `tests/unit/test_authoring_responsibility_not_consulted.py` (A8, the vocabulary module's purity and its parity with the migration's seeds; 4 tests). A9 is the compatibility run below.

**Commands run on the implementation tree** (local PostgreSQL 18.4, ephemeral per-session databases; never the developer database):

| Command | Result |
|---|---|
| The three new files | 19 passed (final run after the probes) |
| §2.3 compatibility files (`test_api_player_character_authoring`, `test_player_character_concurrency`, `test_api_npc_authoring`, `test_world_canon_boundary`, `test_authoring_concurrency`, `test_api_character_builds`, `test_character_build_concurrency`, `test_r01_s3_authoring_routes`, `test_scoped_roles_current_surfaces`, `test_api_entity_lifecycle`, `test_entity_lifecycle_commands`) plus the unit files `test_entity_lifecycle_policy`, `test_world_gate_registry` (the `domain/record_authoring` tests) and `test_authoring_policy` | 340 passed, unchanged |
| `test_role_grants`, `test_schema_documentation`, `test_data_classification_schema`, `test_entity_reference_classification`, `test_reporting_role_boundary`, `test_controller_player_profiles_migration` (152) with the new files | 69 passed, 1 failed on the first run (the pinned owned-cascade set, D-1); after the D-1 registry entry `test_entity_reference_classification` passed 4 of 4 |
| `tests/unit` (whole directory) | 2,066 passed, 2 failed: the known environmental `test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`, and the intermittent nested-session probe `test_gate_arrival_deadline.py::test_a_nested_session_leaves_its_outer_sessions_hooks_in_place` (see below) |
| `ruff format --check`, `ruff check` (src, tests, database) | clean |
| `mypy src` | no issues in 309 files |
| `uv lock --check` | clean |
| `uv run alembic check` on a throwaway database at head (`153_authoring_responsibility`) | "No new upgrade operations detected" |
| `scripts/check_documentation.py`, `git diff --check` | clean |

No local full suite was run (§6).

**Failures and reruns, kept separate:**

1. The first schema run errored in setup: the planned name `153_character_authoring_responsibility` (38 characters) does not fit `core.alembic_version.version_num` (`VARCHAR(32)`). Corrected by D-4; all later runs passed.
2. One schema assertion compared a timestamp's calendar fields in local time; corrected to compare an aware datetime. Test-only.
3. The nested-session probe failed in the whole-directory unit run, then passed once and failed once when run alone. It is the intermittent probe already noted in the C12 records (§10 of the C12 plan); T01 changes no harness, conftest or diagnostics code. Recorded, not fixed (no harness work in this task).
4. `test_config` is the known environmental failure (a developer tunnel origin in the local environment).

**Mutation probes** (each file restored byte-identical, SHA-256 checked):

| Probe | Result |
|---|---|
| 1. Scope trigger's world comparison replaced by `false` | A3 and A7 failed (2 failed, 12 passed); restored `f48ce976…` |
| 2. Return-to-`pending` refusal replaced by `false` | `test_a6_a_disposed_exception_never_returns_to_pending` failed (1 failed, 13 passed); restored `f48ce976…` |
| 3. A SQL constant naming `character.character_authoring_delegations` appended to `commands/npcs.py` | A8 failed (1 failed, 3 passed); restored `a36e83d4…` |

**Deviations (for Luna and the owner):**

- **D-1. Entity-reference registry.** The plan's character foreign keys are caught by `test_entity_reference_classification.py`, which requires every reference to a deletable definition to be classified in `commands/entity_lifecycle.ENTITY_REFERENCE_CLASSIFICATION`, and pins the reviewed owned-cascade set. The three `character_id` references are classified `OWNED_CASCADE`, and the pinned set lists them. This is data in a command module, not a reader: owned entries are never queried, so `delete_draft` still never reads the new tables (RC-3) and keeps working as §4.1 asks. `BLOCKING` was rejected because it makes `delete_draft` query the tables (a §8 stop). The registry's own comment says access-granting rows normally block; **S02 should decide the delegations' class** once writers exist. The A8 allow-list names this module with an exact mention count, and a test pins that the entries are owned and absent from the blocking list. The added test entries strengthen the pin; no assertion is weakened.
- **D-2. Lookup classification.** RC-5/§4.1 put the lookups in `REFERENCE_DATA_TABLES`, but that set is pinned to migration 115's reporting allowlist by `test_data_classification.py`. Following the revision-147 catalogs, their text columns are classified `STRUCTURAL` in `COLUMN_CLASSES` instead; `reason` is `GM_ONLY` and `basis` is `STRUCTURAL`. `domain/data_classification.py` therefore names four of the tables (allow-listed in A8 with an exact count).
- **D-3. Grants.** RC-6 grants `app_read_only` SELECT, but revision 115 makes that reporting role deny-by-default and `test_reporting_role_boundary.py` enforces it. `app_read_write` holds SELECT only; `integration_worker` and `app_read_only` hold nothing (the revision-147 shape). The new tables are in `EXCLUDED_TABLES` of `test_role_grants.py`, asserted in the schema file.
- **D-4. Revision ID.** The file keeps the planned name; the revision ID is `153_authoring_responsibility`, because Alembic's version column holds 32 characters.
- **Choices within the plan:** campaign and user foreign keys are `ON DELETE RESTRICT` (history is never cascaded away with a campaign or user; the character foreign keys cascade like the other `character.*` children); the delegation rows carry no `created_at`/`updated_at` (RC-5: columns exactly as ADR §4.2); the downgrade drops the tables without a guard, as §4.1 states, and its docstring says it becomes lossy once S02 writes rows.

**Implementation-record open items at the time:** Luna's T01 review (§9.3); the D-1 delegation classification for S02; the intermittent nested-session probe (pre-existing). T02 had not started. The T01 review is recorded in §10.2 below; D-1 remains a pre-S02 decision and the nested-session probe remains unresolved.

### 10.2 Independent review of T01 (Codex, 2026-12-02)

**Verdict: PASS WITH VERIFICATION LIMITS.** Reviewed implementation `9e0a03b7e63ccdbd20c7778b5fbe8cfb4ba66689`, records/expected HEAD `d4802d33d477ad901d929588fa32cc2b2d57af1b`, on `phase15/completion`. Baseline `d6cc41ab27a2fa3a4f314a9fcb51d9e76650b98e` is an ancestor of the implementation; the implementation is an ancestor of the records HEAD. HEAD equals `origin/phase15/completion`; worktree was clean before this review. The baseline spelling is corrected here from the 39-character value reported in the T02 implementation note (§10.3); the review substance is unchanged.

**Scope and contract.** Migration 153 follows revision 152, has one head (`153_authoring_responsibility`, 26 characters), and documents the eight lookup seed rows, no backfill, no application reader/writer and no authorization change. The five tables and persistence metadata agree with the migration; documentation inventories the new tables. The same-world trigger, immutable structural fields and origin, one-time paired delegation revocation, partial live uniqueness, exception marker/basis/disposed-pair rules and no-return-to-pending transition are represented and covered by A1–A10. The migration uses `ON DELETE CASCADE` only for character references and `RESTRICT` for campaign/user references. The lifecycle code uses `_has_blocking_references` before its physical `DELETE FROM core.entities`; it does not query the three new tables. No S01 writer exists, so they remain empty through supported application behavior.

**D-1 — character-reference registry: accepted for S01, mandatory S02 decision.** `delete_draft_entity` permits physical deletion only for draft/rejected, unreferenced entities; its query enumerates `_BLOCKING_REFERENCES`, then the entity delete invokes the FK cascades. The three new entries are `OWNED_CASCADE`, hence are not checked. With no S01 writers, this preserves current supported behavior and has no current live-row effect. It is not harmless once S02 inserts rows: a deletable character can lose delegation history, its legacy-exception disposition, and/or its origin when its draft identity is deleted. The ADR describes delegations as history-preserving, and the exception/origin records carry responsibility history. This is not a present authorization or data-loss defect because supported S01 paths cannot populate them; it is a pre-activation design decision. **S02 must resolve and test deletion semantics before adding writers or enabling these tables** (likely blocking responsibility/history rows, or an explicitly justified lifecycle policy that preserves the required history). Keep `OWNED_CASCADE` as the T01 compatibility adaptation only; do not carry its “keeps delete_draft working” rationale forward as an S02 disposition. No production correction is required in T01.

**D-2 — classification: accepted.** The two lookups are deliberately outside `REFERENCE_DATA_TABLES`, whose membership is tied to reporting-readable tables. Their text columns instead have complete `COLUMN_CLASSES` entries; reason is GM-only and basis/lookup text is structural. A8 permits the four new table mentions. The schema completeness/staleness check and the targeted classification test pass. This keeps classification independent of reporting-role access.

**D-3 — grants: accepted; plan reconciliation required.** Revision 115 makes `app_read_only` deny-by-default with explicit allowlisting, and these responsibility tables are not reporting allowlist entries. Granting it SELECT as RC-6 proposed would widen the reporting surface. `app_read_write` has SELECT only; `integration_worker` and `app_read_only` have no table privilege. The migration introduces no unintended privilege. Keep the deviation, and amend RC-6/§4.1's planned grant table to match this approved boundary; it is documentation reconciliation, not an implementation defect.

**D-4 — revision ID: accepted.** `153_authoring_responsibility` is linked to `152_controller_player_profiles`, 26 characters (within `core.alembic_version.version_num VARCHAR(32)`), and agrees across migration metadata, tests and documentation. The longer filename/title is not the stored Alembic revision value.

**Targeted verification (review tree).** `uv run pytest tests/database/test_character_authoring_responsibility_migration.py tests/database/test_character_authoring_responsibility_schema.py tests/database/test_entity_reference_classification.py tests/database/test_data_classification_schema.py tests/database/test_reporting_role_boundary.py tests/database/test_role_grants.py tests/database/test_schema_documentation.py` — **68 passed**. This covers migration/downgrade, constraints/lifecycle, registry, classification, reporting boundary and grants. A1–A10 and the implementation-recorded mutation discrimination are accepted from the recorded implementation evidence; the compatibility suite is unchanged and not rerun for this bounded review. No full suite, broad unit rerun or harness repair was performed.

**Failures retained separately.** The `test_config` developer-tunnel-origin failure remains environmental evidence, not a T01 result. The nested-session probe remains recurring unresolved evidence: the implementation record reports a whole-unit-run failure and isolated pass/failure; the prior isolation probe already reproduced both outcomes. It was not rerun here, and no cause is attributed. Neither failure is erased by the 68 passing targeted tests.

**Disposition and handoff.** T01 is independently reviewed PASS WITH VERIFICATION LIMITS. D-1 is accepted only for the empty, unwritten S01 tables and is an explicit pre-S02 gate; D-2, D-3 and D-4 are accepted with the plan reconciliation above. No production code changed. T02 remains stopped pending the T01 review record and starts from the commit preserving this review; this review authorizes no apply, grant, switchover, deployment or acceptance.

### 10.3 T02 implementation record (Sonnet, 2026-12-03)

**T02 and combined S01: Ready for Luna.** Not reviewed, not passed, not accepted.

- **Baseline:** `0d55ef60b148f6c5d6717b62088df4e5758257ee` `docs: record the independent review of P15-C13-S01-T01`. The only pending changes at `d4802d33d477ad901d929588fa32cc2b2d57af1b` (HEAD = origin, verified) were Luna's plan and register review edits. They were inspected, committed unchanged and pushed, after the documentation checker and `git diff --check` passed. One note for Luna: §10.2 records the T01 baseline as `d6cc41ab27a2fa3a4f314a9fcb51d9e76650b98` (39 characters). The full SHA is `d6cc41ab27a2fa3a4f314a9fcb51d9e76650b98e`. The text was preserved as written.
- **Implementation commits** (both pushed):
  1. `8c1c7e682168fad309b28778f2c1f58bcc831f96` `feat(tooling): per-character authoring manifest`;
  2. `02f3152d14c0db6e63450a9a2ae997f287ed5a74` `feat(tooling): adjudicated dispositions and the effective-access diff`.
- **Owner decision during T02 (2026-12-03).** The first manifest build failed with `IsolationLevelError`. `resolve_access_context` refuses any isolation but `READ COMMITTED`, so the planned `REPEATABLE READ` snapshot and RC-7's reuse of the production resolvers cannot both hold. This is a §8 condition, so implementation stopped and the owner was asked. **The owner chose a `READ COMMITTED, READ ONLY` transaction with a `pg_current_snapshot()` drift check**, with no production change. §5.1, B9 and the §9.2 prompt are reconciled above, with the original text retained.
- **Delivered (§5):**
  - `queries/authoring_manifest.py`: the snapshot, the revision check, the evidence and prior access through `resolve_access_context`, `resolve_world_authority`, `record_authoring` and `lifecycle_world_capability`.
  - `domain/authoring_responsibility.py`: the manifest operations, the canonical digest, the **provisional** §4.4 mapping (OD-C13-2), stewardship, the dispositions validation and the diff.
  - `scripts/character_authoring_manifest.py`: the `manifest` and `diff` subcommands, each refusing output paths in the working tree with exit status 2.
  - `docs/operations/character-authoring-manifest.md`, linked from the hub, and an ACCESS_CONTROL pointer.
- **Not done:** no write, inference, apply, delegation, authorization change, S02 work, or run against any non-test database.

**Tests added:**
- `tests/database/test_character_authoring_manifest.py`: B1, B2, B3, B4, three B9 tests, B10 and B8; 9 tests.
- `tests/database/test_character_authoring_diff.py`: B5, two B6 tests, the 13 parametrized B7 refusals and the CLI refusal; 17 tests.
- `tests/authoring_manifest_support.py`: a committed synthetic fixture. It is the T26 shape plus the B3 matrix of seven users, campaigns A–D (D archived) and E (another world), the two characters Q (player character) and N (NPC), and four actions. That is 280 real command runs, each in a rolled-back transaction on a separate writable connection.

**Commands run** (local PostgreSQL 18.4; ephemeral per-session and throwaway databases only):

| Command | Result |
|---|---|
| T02 files plus the T01 structure file, final tree | 30 passed (three consecutive runs after the drift correction) |
| Commit-1 tree before commit 1 (manifest file, T01 structure file, the three adapted structure files) | 176 passed |
| Final affected set: the T02 files; the src-scanning structure tests (`test_character_public_profile_structure`, `test_control_assignment_matrix`, `test_idempotency_key_lock_structure`, `test_player_profiles_structure`, the five `test_r01_*` structure and inventory files, `test_request_transaction_lifecycle`, `test_revelation_discovery_structure`, `test_scripts_no_authored_content_direct_inserts`); `test_world_gate_registry`, `test_authoring_policy`, `test_entity_lifecycle_policy`, `test_data_classification`, `test_audit_history_query`; `test_authorization_isolation`, `test_app_read_write_role`; the T01 schema and migration files; `test_data_classification_schema`, `test_schema_documentation` | 481 passed |
| `ruff format --check`, `ruff check` (src, tests, scripts, database) | clean |
| `mypy src` | no issues in 310 files |
| `uv lock --check` | clean |
| `alembic check` on a throwaway database at `153_authoring_responsibility` | "No new upgrade operations detected" (no migration in T02) |
| `scripts/check_documentation.py`, `git diff --check` | clean |

No local full suite and no broad unit rerun.

The §2.3 compatibility files were not rerun, because T02 changes no production path they exercise: the new modules are imported only by the tooling, which a structure test pins. T01's 340-test run stays the evidence for them.

**Failures and reruns, kept separate:**

1. **Isolation (§8 stop).** The first build raised `IsolationLevelError` under `REPEATABLE READ`. Resolved by the owner decision above, not by changing the resolver.
2. **Fixture errors** during development (test-only, fixed before any recorded run):
   - a resource grant named another campaign's member, which its scope trigger refused;
   - an unseeded capability code was replaced with `character.view_summary`.
3. **B3 "not buildable".** `create_character_build` for campaign E raised `BuildCharacterInvalidError`. Q and N are active and buildable on W, so that error arises only when `lock_entities` finds no target on E's world. It is the build command's not-found refusal, the counterpart of `EntityNotFoundError`, and is counted as a refusal with that comment.
4. **Three structure pins** failed once the loader read the profile and revelation tables. Adapted as T02-D3.
5. **The T01 vocabulary pin** failed by design once the plan's rule moved into the module. Replaced as T02-D4.
6. **Intermittent drift refusals.**
   - B5 run alone errored with `ManifestRefusedError` in 2 of 4 runs, then 1 of 7.
   - The first run of mutation probe 1 errored the same way, so that probe result was discarded.
   - After a bounded retry was added (T02-D2), B5 still errored in 1 of 10 runs, and 1 of 15, each time with every attempt seeing drift.
   - Fix: the shared fixture runs `ANALYZE` once after seeding, and the operations guide asks operators to do the same after a restore.
   - After the fix, B5 passed 15 of 15 and the T02 set passed 3 of 3.
   - **Cause, inferred and not directly observed:** autovacuum's analyze on the freshly migrated database, which writes one transaction per table. The drift check itself refused correctly each time.
7. **Unchanged history, not rerun here:** the environmental `test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production` failure and the recurring, unattributed nested-session probe (`test_gate_arrival_deadline.py::test_a_nested_session_leaves_its_outer_sessions_hooks_in_place`) remain as recorded in §10.1 and §10.2.

**Mutation probes** (final code; each file restored byte-identical and its SHA-256 compared):

| Probe | Result | Restored |
|---|---|---|
| 1. The new rule ignores a `pending` exception (no disposition treated like steward-only) | `test_b5_…` failed (assertion) | `6e78a203…` match |
| 2. Prior access drops `future_campaigns_on_world` | `test_b4_…` failed | `8538f4a1…` match |
| 3. Validation accepts a world-wide disposition (top-level keys unchecked) | `test_b7_each_refusal[world-wide key]` failed; 12 other cases passed | `6e78a203…` match |
| 4. Prior access requires `world.canon.edit` for player-character identity edit | `test_b3_…` failed | `8538f4a1…` match |

**Synthetic all-`pending` sample** (test fixture on a fresh per-session database; not real data):
- Manifest summary: 2 worlds, 4 characters, 2 player characters, 2 pending exceptions S02 would write.
- Flags: `no_usage_evidence` 3, `draft_or_archived` 2, `marker_conflict` 1, `cross_world_evidence` 0, `legacy_controller_without_assignment` 0.
- Manifest digest `sha256:10af5700be7f09cf7fe4a6b1a63f946b5c0484f779a870f5699ad104b97ed4a3`; diff digest `sha256:83e0e0ff361741e10dd1024710777128df68eb7f1fee20ccfecf0dfc35591a17`.
- Summary text: "Operation mapping: provisional until OD-C13-2 is decided. 4 characters, 0 dispositions, 0 with differences."

**Deviations (for Luna and the owner):**

- **T02-D1. Snapshot isolation.** `READ COMMITTED, READ ONLY` with the drift check, as the owner decided above, in place of `REPEATABLE READ`.
- **T02-D2. Bounded retry.** A build during which a write transaction starts or ends is repeated, up to three times without waiting, before the run is refused. A returned body always comes from a build with no such change. This elaborates the approved mechanism, which refused on the first change; B9 tests both the refusal after three changed builds and the success on the second of two attempts.
- **T02-D3. Reader allow-lists.** `queries/authoring_manifest.py` is added, with a comment, to the table-reader allow-lists of `test_character_public_profile_structure.py`, `test_player_profiles_structure.py` and `test_revelation_discovery_structure.py`. It selects only `character_id` and `campaign_id`, never content, and writes nothing. The plan expected no adaptation; earlier read-only readers were added to the same lists in the same way.
- **T02-D4. T01 pin.** §5.2 places the rule in `domain/authoring_responsibility.py`, so T01's "vocabulary only" pin cannot hold. It becomes a purity pin (standard-library and domain imports only) and a sole-importer pin: in `src`, only `queries/authoring_manifest.py` imports the module.
- **T02-D5. A8 allow-list unchanged.** The plan permitted adding the loader; it names none of the five new tables, so A8 stays stricter.
- **T02-D6. B3 mechanics.**
  - Each case runs in a rolled-back transaction rather than a savepoint, on a separate writable connection, with a pending fixture plan (`tests/r01_support.py`). The parity target is the commands' authorization outcome; the R01 final check is not exercised.
  - The manifest's per-user verdict for a write additionally needs the world, campaign and account to be active, which the manifest carries. Private-read eligibility is reported without lifecycle.
  - Users are listed only if they hold campaign `canon.edit` in at least one campaign on the world. Ended memberships resolve to nothing through the resolver.
- **T02-D7. B2 coverage limit.** The public-profile and revelation evidence queries exist, but the fixture seeds neither. The player profile and resource grant represent the per-campaign records family.
- **Data access disclosure.** During T02 I read the built-in role catalog (seed rows: which built-in roles carry `canon.edit`) once from the local `dnd_ai` development database. Every manifest, diff and test ran on throwaway or per-session test databases. No owner data was inspected or modified, and no server was touched.

**Carried forward.** D-2 to D-4 accepted. **D-1 is accepted for S01 only:** responsibility records can currently cascade on draft deletion. Its resolution is required before S02 activates any writer, and T02 does not implement that lifecycle decision.

**Open:**
- Luna's T02 and combined-S01 review (§9.3).
- OD-C13-2 to OD-C13-5.
- The [character-manifest](work-register.md#character-manifest) operator run on a restored copy and owner adjudication, which are not part of review.
- D-1, before S02 writers.

### 10.4 Independent review of T02 and combined S01 (Codex, 2026-12-02)

**T02 verdict: CHANGES REQUIRED. Combined S01 verdict: CHANGES REQUIRED.** T01's §10.2 PASS WITH VERIFICATION LIMITS carries forward unchanged. T02's implementation satisfies the reviewed storage, scope, read-only, digest and no-authorization-change boundaries on inspection, and the snapshot controls passed. One explicit B2 evidence obligation remains without a committed assertion: the public-profile and revelation evidence queries have no seeded rows in the fixture and their outputs are not asserted. This is the D-7 coverage finding below; no production implementation defect was established.

**Graph and initial state.** `d6cc41ab27a2fa3a4f314a9fcb51d9e76650b98e` (combined S01 start) is an ancestor of T02 baseline `0d55ef60b148f6c5d6717b62088df4e5758257ee`; that baseline is an ancestor of implementation commits `8c1c7e682168fad309b28778f2c1f58bcc831f96` and `02f3152d14c0db6e63450a9a2ae997f287ed5a74` in order; the second implementation commit is an ancestor of records/expected HEAD `fa3ac7e03bb0187483880fb4ea4907edd4e6e92f`. At review start HEAD and `origin/phase15/completion` both equalled `fa3ac7e03bb0187483880fb4ea4907edd4e6e92f`; the worktree was clean.

**Snapshot and retry adjudication (T02-D1, D2).** `resolve_access_context` delegates to `read_authority_snapshot`, which rejects any isolation other than READ COMMITTED because each authorization decision statement needs a fresh snapshot. The builder therefore uses one READ COMMITTED, READ ONLY transaction and checks `pg_current_snapshot()` around each complete body build. PostgreSQL documents READ COMMITTED as taking a new snapshot for each command; `pg_current_snapshot()` represents `xmin`, `xmax` and the in-progress top-level XID list, while non-virtual transaction IDs are assigned when a transaction first writes. These semantics support the implemented guard for source-row commits during the multi-statement build, but snapshot equality is not proof that no transaction began or ended: read-only transactions need not acquire an XID. See [PostgreSQL 18 transaction isolation](https://www.postgresql.org/docs/18/transaction-iso.html), [transaction and identifier assignment](https://www.postgresql.org/docs/18/transaction-id.html) and [snapshot functions and components](https://www.postgresql.org/docs/18/functions-info.html).

Controlled PostgreSQL interleavings (throwaway test databases) confirmed:

- A transaction committed a character-name change and a new world-authority assignment after the character/evidence reads but before the later principal reads. That first body would have combined old character data with new authority. The horizon changed, the body was discarded, and the returned second build contained both committed changes (`test_review_writer_committing_mid_build_is_detected_and_retry_is_coherent`, passed).
- A writer transaction was opened and had already changed both character and authority rows before the build began, but stayed uncommitted through the build. Its XID remained in the snapshots; every READ COMMITTED statement excluded its uncommitted rows, and the builder accepted the consistent pre-commit view. After that writer committed, the next build contained both changes (`test_review_writer_transaction_open_before_build_is_consistently_excluded_until_commit`, passed).
- Three controlled relevant commits, one in each attempt, changed the horizon each time. The CLI refused after the third build and created no output artifact (`test_review_three_real_changes_exhaust_retries_without_writing_artifact`, passed after correcting the temporary probe's expected exception from the lower-level error to the CLI's `Refused`).

Each attempt creates a local body; it is returned only after matching horizons, and the CLI writes the envelope only after `build_manifest` returns. No partial output from a failed run was observed. A pre-existing output file is left untouched on refusal, so operators must heed the nonzero exit status. A write elsewhere in the PostgreSQL cluster can also change the horizon and conservatively trigger retry/refusal even when it cannot affect the manifest's source rows; this is availability conservatism, not an accepted mixed result. ANALYZE and repeated green runs do not establish the cause of the earlier intermittent drift refusals. The implementation's inferred autovacuum/analyze cause remains unproven and is not adopted as this review's finding. The plan and operations prose should not present the horizon as a detector for every transaction start/end.

**T02-D1:** accepted as the owner's chosen compatibility mechanism, with the bounded guarantee above. **T02-D2:** accepted; prior bodies are discarded, exhaustion refuses, and no new output is written. Neither decision proves the absence of all database activity or makes the tool suitable for a busy live database; the restored-copy gate remains required.

**T02-D3 — narrowed source reads and structure allowlists: accepted.** The added reader name is permitted by the three affected table-reader structure tests, whose assertions remain intact. The manifest loader selects only character/campaign identifiers from `character_public_profiles`, `character_player_profiles`, `character_revelations` and character-targeted `resource_grants`; it does not select their content. Other evidence fields are the IDs, lifecycle/status codes, counts and names required by the manifest. The 167 focused structure/purity tests passed. **T02-D4:** accepted; the T01 vocabulary module now contains the pure post-cutover rule and has the standard-library/domain-only purity and sole-importer pins. **T02-D5:** accepted; A8 remains stricter because the loader names none of the five new responsibility tables.

**T02-D6 — B3: accepted with its stated limit.** The 280 matrix cells call the real identity, lifecycle and build command functions, whose command-level authorization scopes perform the actual campaign and world-authority checks. Each cell rolls its transaction back on a writable connection separate from manifest construction. The `fixture_plan` is intentionally R01-pending, so this verifies the command's early authorization outcome for stable fixture state, not the final request/API R01 check or a race at commit. B3's comparison obligation is command-level parity; the implementation record does not claim request-final-check coverage. Archived campaigns are listed with lifecycle and remain latent: a controlled archived-only GM was included as a world principal. Ended membership and other-world campaign cases are also in the matrix. The test's global `0 < allowed_cases < all_cases` assertion supplements, rather than replaces, per-cell equality checks.

**T02-D7 — B2 public-profile/revelation coverage: not accepted as complete.** The fixture directly asserts player-profile and resource-grant counts but seeds neither `campaign.character_public_profiles` nor `security.character_revelations`; no committed assertion would catch either query omitting a row or assigning it to the wrong campaign. These are explicit B2 evidence sources. Rubric score for the distinct integration evidence: exposure 2 (manifest consumers use the per-character evidence), consequence 2 (missing campaign evidence can cause review rework or an incomplete disposition record), additional evidence 3 (first direct assertion for these two sources), total 7. B2 is also an explicit acceptance obligation, so this gap requires a focused fixture/assertion for one public-profile row and one revelation, checking character and campaign counts. This is a **manifest evidence coverage gap only**: neither source feeds `_prior_access`, B3, or the effective-access calculation, so it is not a prior-authority comparison gap. The SQL projections are narrow and appear correct on inspection, but that does not substitute for the missing assertion. No implementation/test change was made during this review.

**Remaining T02 checks.** The provisional operation-to-action mapping is labelled in the diff and preserved as provisional pending OD-C13-2. A missing disposition remains `pending`; neither evidence, creator, subtype, first campaign, `player_user_id` nor audit infers one. `keep` and pending preserve prior principals; replacement is validated against widening, exact character/world campaigns, closed operations and the manifest digest. Canonical JSON is key-sorted, arrays are deterministically sorted, and body/disposition digests are bound into the diff; revision mismatch, read-only violations and working-tree output paths refuse. The loader reads no emails, credentials, password hashes or tokens. A real command test confirms archived-only membership remains a latent principal. T02-D6's `BuildCharacterInvalidError` for another-world build attempts is a non-disclosing target-scope refusal, not a positive authorization result.

**Targeted verification.** `uv run pytest tests/database/test_character_authoring_manifest.py tests/database/test_character_authoring_diff.py tests/database/test_c13_t02_review_controls.py` — **28 passed** (includes the B3 280-cell comparison and two controlled snapshot tests). `uv run pytest tests/database/test_c13_t02_review_exhaustion.py` — **1 passed** after the temporary control's expected-exception correction, including no output artifact at retry exhaustion. `uv run pytest tests/database/test_c13_t02_review_archived.py` — **1 passed** for an archived-only GM; its first temporary version had a collection error from importing the fixture helper from the wrong test module, corrected before the passing run. `uv run pytest tests/unit/test_character_public_profile_structure.py tests/unit/test_player_profiles_structure.py tests/unit/test_revelation_discovery_structure.py tests/unit/test_authoring_responsibility_not_consulted.py` — **167 passed**. No local full suite, broad unit rerun, harness repair, owner-data run or repeated run to obtain green was performed. The environmental `test_config` failure and recurring nested-session probe are carried from T01 unchanged; neither was rerun or attributed.

**Out-of-scope data-access record.** As T02's implementation record says, the local built-in role catalog was read once during implementation to learn which built-in roles carry `canon.edit`. It was not accessed during this review. The implementation record says manifest builds/diffs/tests used throwaway or per-session test databases and no owner data or servers were accessed. No broader investigation is inferred or undertaken.

**D-7 disposition and handoff (original finding retained as history).** The original 7/10 rubric score and coverage finding are preserved above. §10.6 records the bounded test-only correction and updated verdict. T01's pass and its S01-only `OWNED_CASCADE`/pre-S02 gate are unchanged. T02 does not authorize a manifest run on owner data, acceptance/apply, S02, delegation grants, an authorization change, PR, deployment or acceptance.

### 10.5 B2 evidence correction (Sonnet, 2026-12-03)

**D-7 B2 gap: corrected, pending independent confirmation.** T02 and combined S01 **remain CHANGES REQUIRED** until Luna confirms. §10.4's original finding, rubric score of 7/10 and verdicts are retained as review history. T01's PASS WITH VERIFICATION LIMITS is unchanged.

- **Baseline:** `a541f3c23490ec15cd28918213b25ac37cdf1948` `docs: record the independent review of P15-C13-S01-T02 and combined S01`. At `fa3ac7e03bb0187483880fb4ea4907edd4e6e92f` (HEAD = origin, verified), the only pending changes were Luna's plan and register edits. They were inspected, the documentation and diff checks passed, and they were committed unchanged and pushed.
- **Correction:** `9cd22ae3f53f0dffb35873a174ea45fc79d689df` `test(tooling): cover public-profile and revelation manifest evidence (B2)`, pushed. It is test only: no production, loader, rule or access-comparison change.
- **What it adds:** `test_b2_a_public_profile_and_a_revelation_appear_by_campaign_without_their_text` in `tests/database/test_character_authoring_manifest.py`.
  - The production commands write one public-profile draft, its release, and one `campaign_current` revelation for P in campaign C: `save_character_public_profile_draft`, `release_character_public_profile` and `create_character_revelation`, as the campaign owner with pending fixture plans. The test confirms one row of each for (P, C).
  - The real loader (`build_manifest`) then reads them. The test asserts:
    - P's `campaign_records.public_profiles == {C: 1}` and `revelations == {C: 1}`;
    - the other per-campaign sources stay on A (`player_profiles` and `resource_grants == {A: 1}`), so the rows are not misfiled;
    - no other character in the scene is credited with them;
    - the canonical manifest contains none of the profile text, the release note, the revelation reason or the revelation's own id.
- **IDs and associations.** The plan's evidence shape for these sources is a count per campaign for each character (§5.1: "profiles, revelations and resource grants by campaign"). The asserted IDs are therefore the character's ID and the campaign's ID. Row IDs are not part of the shape; the test also confirms the revelation's ID is absent.
- **Cleanup (deviation B2-D1).** Releases and revelation members refuse `DELETE` by trigger, so committed rows could only be removed by disabling triggers. Instead, the rows are written in one transaction, which then executes `SET TRANSACTION READ ONLY`. The loader reads it there: it is still read committed and read-only, and it sees its own uncommitted rows. The transaction is then rolled back. A final check confirms that no public profile, release or revelation remains for P. Nothing was committed, so no unrelated state is touched.
  - Consequence: this test calls `build_manifest` on that connection rather than through `read_only_snapshot`. The loader's own read-only, isolation, revision and drift checks still run.
- **No mocked evidence:** the loader's SQL and Python run unchanged.

**Discrimination probes** (real loader `src/dnd_ai/queries/authoring_manifest.py`; restored byte-identically, SHA-256 `8538f4a1bde76945615656c95046959b742e8b6d3b6c66700152769d01940953` before and after each, and `git diff` empty):

| Probe | Result |
|---|---|
| Omit public-profile evidence (`… FROM campaign.character_public_profiles WHERE false`) | The B2 test failed at `assert records["public_profiles"] == {c: 1}` (`{}`) |
| Omit revelation evidence (`… FROM security.character_revelations WHERE false`) | The B2 test failed at `assert records["revelations"] == {c: 1}` (`{}`) |

The first probe run reported the two failures but did not capture which assertion failed. The script was corrected to show the failing line, and both probes were rerun with the results above; both runs restored the file.

**Commands** (local PostgreSQL 18.4, per-session test database only):

| Command | Result |
|---|---|
| The new B2 test alone | 1 passed (first run) |
| `test_character_authoring_manifest.py`, `test_character_authoring_diff.py`, `test_authoring_responsibility_not_consulted.py`, `test_character_public_profile_structure.py`, `test_player_profiles_structure.py`, `test_revelation_discovery_structure.py` (B1–B10 including the B10 disclosure test, and the purity and reader-allow-list pins) | 194 passed |
| `ruff format --check`, `ruff check` (src, tests, scripts, database) | clean |
| `scripts/check_documentation.py`, `git diff --check` | clean |

No full suite, broad unit rerun, harness work or owner-database access. The environmental `test_config` failure and the recurring, unattributed nested-session probe remain separate history (§10.1 to §10.4); neither was rerun.

**Record-structure note.** Inserting §10.4 had left §10.3's last "Open" bullet ("D-1, before S02 writers.") after §10.4. This commit moves that bullet back into §10.3's list; §10.4's text is unchanged.

**Not addressed here, for the reviewer's disposition.** §10.4 notes that the plan and operations prose should not present the snapshot horizon as a detector of every transaction start or end. This correction is scoped to B2 and leaves that wording unchanged.

**Open:**
- OD-C13-2 to OD-C13-5.
- The [character-manifest](work-register.md#character-manifest) operator run and owner adjudication.
- D-1, before S02 writers.

### 10.6 Independent re-review of the B2 evidence correction and snapshot wording (Codex, 2026-12-03)

**T02 verdict: PASS WITH VERIFICATION LIMITS. Combined S01 verdict: PASS WITH VERIFICATION LIMITS.** The prior T02 CHANGES REQUIRED finding and its Medium 7/10 rubric score remain as history in §10.4; the bounded D-7 correction is confirmed here. T01's §10.2 PASS WITH VERIFICATION LIMITS carries forward; no concrete regression was found. This is a review record, not owner acceptance or authorization to apply a manifest.

**Graph and initial state.** Correction baseline `a541f3c23490ec15cd28918213b25ac37cdf1948` is an ancestor of test-only correction `9cd22ae3f53f0dffb35873a174ea45fc79d689df`, which is an ancestor of records/expected HEAD `b2d45a880269b36a009fd8804dcb0ba6cd9c5cfb`. At review start HEAD and `origin/phase15/completion` both equalled that records SHA; the worktree was clean.

**B2 correction — confirmed.** `test_b2_a_public_profile_and_a_revelation_appear_by_campaign_without_their_text` executes the production profile-draft save, profile release and revelation commands, then calls the real `build_manifest` loader on the same transaction. It verifies one profile and revelation for the intended character/campaign, keeps the other seeded evidence associated with its intended campaign, and verifies no other character is credited. Canonical output excludes profile text, release note, revelation reason and revelation ID. The loader's projection exposes only character/campaign identifiers and aggregate counts for these sources; row IDs are not in the contracted evidence shape, and the exact count-map assertions verify the projected associations. Profile/release IDs consequently have no output path through this loader.

The test performs writes in one transaction, changes it to READ ONLY, runs the loader directly, then rolls back in `finally`; post-rollback queries confirm no profile draft, release or revelation remains. Direct `build_manifest` is sufficient for this evidence assertion because its own isolation/read-only/revision checks execute; the separate wrapper/snapshot evidence remains separate and is not claimed by this test. The public-profile omission probe fails at the intended public-profile count assertion, and the revelation omission probe fails at the intended revelation count assertion; both recorded probes restored the loader byte-identically. The bounded focused run `uv run pytest tests/database/test_character_authoring_manifest.py tests/database/test_character_public_profile_api.py::test_an_owner_release_snapshots_the_draft_and_versions_run_without_gaps tests/database/test_character_revelations.py::test_an_owner_creates_a_member_revelation_with_a_minimal_receipt_and_one_audit_row` passed **12 tests** (26 dependency deprecation warnings). Structural and snapshot evidence is reused unchanged. No full suite, broad unit rerun, harness repair or owner-database access was performed.

**Snapshot wording correction.** Active plan, operations and source docstrings now describe the bounded `xmin:xmax:xip` visibility comparison: under READ COMMITTED it can detect a relevant writer's visibility transition during the multi-statement build; a writer already in progress at both checks remains invisible to each statement until commit. Equality does not establish that every transaction start or end was detected; read-only transactions need not acquire an XID, and unrelated XID activity may cause conservative retries/refusal. The inferred autovacuum cause remains unproven. The original overclaim and its correction trail remain in §10.3–§10.5 as historical record. This wording update changes no implementation behavior.

**Verification limits and pending work.** The environmental `test_config` failure and recurring nested-session probe remain separate unresolved evidence from T01; the probe is not rerun or attributed. OD-C13-2 through OD-C13-5, owner manifest adjudication, and the pre-S02 draft-deletion/`OWNED_CASCADE` decision remain pending. No owner-data manifest run, apply, S02 implementation, delegation grant, authorization switch, PR, deployment or acceptance is authorized.

### 10.7 Owner decision brief and restored-copy handoff (Opus, 2026-12-03)

**Planning only. No decision is recorded.**

- **Baseline:** `8e3855e9db37d09fc8d0e3d8f174f475348ff587` `docs: record the independent re-review of C13-S01 and the snapshot wording`, on `phase15/completion`, equal to `origin`.
  - That commit preserves Luna's §10.6 review together with the snapshot-wording corrections it confirmed.
  - The source and test-support edits in it are docstring-only: the AST without docstrings is unchanged.
- **Added:**
  - [§7.4](#74-owner-decision-brief): proposed choices for OD-C13-2 to OD-C13-5, and **OD-C13-6**, the pre-S02 draft-deletion decision carried from T01's D-1 (§10.2). Each states its access and data effect, alternatives, required changes and whether it changes the accepted ADR 0021 contract.
  - [§7.5](#75-restored-copy-manifest-handoff): what the owner must provide or approve for the [character-manifest](work-register.md#character-manifest) run.
  - The operations guide's concrete procedure:
    - an isolated Compose copy reached on loopback;
    - the copy upgraded to head;
    - verification of the empty responsibility tables and of no connected clients;
    - two reproducible manifest runs and a baseline empty diff;
    - retention and teardown.
- **Not done:**
  - no backup, restore, connection to any owner database, manifest run or disposition;
  - no application suite, because this is documentation-only work under DEVELOPMENT §11.3.
- **S01 status:** stays PASS WITH VERIFICATION LIMITS (§10.6).
- **Still pending:**
  - OD-C13-2 to OD-C13-6;
  - owner items 1–8 of §7.5;
  - acceptance of the character manifest.

  *(All three superseded by §10.8.)*

### 10.8 Replan under ADR 0021 amendment A-1 (Opus, 2026-12-03)

**Owner decision (2026-12-03):** all current application data is disposable test data. No retained-data conversion, historical-access preservation or per-character adjudication is required. It is recorded as [ADR 0021 §4.9](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#49-amendment-a-1-disposable-pre-release-data-owner-decision-2026-12-03).

- **Baseline:** `133581032950bb0f3db9c040b3f91d866587b77a`.
- **Withdrawn as prerequisites:**
  - the restored-copy run;
  - the owner dispositions file;
  - the legacy-access diff;
  - character-manifest acceptance;
  - OD-C13-3, OD-C13-4 and OD-C13-5.
- **S01 history kept:** S01's PASS WITH VERIFICATION LIMITS (§10.6) and every record above are unchanged.
- **Unnecessary S01 pieces:**
  - the legacy-exception table and its lookup, dropped by revision 154;
  - the T02 manifest, dispositions and diff tooling, removed in S02-T01.

  See the [S02 plan §1.2](p15-c13-s02-fresh-authoring-plan.md#12-completed-s01-work-what-stays-what-is-now-unnecessary).
- **New plan:** [p15-c13-s02-fresh-authoring-plan.md](p15-c13-s02-fresh-authoring-plan.md), tasks T01–T03, with reduced decisions OD-C13-2, -6, -7 and -8, and the C14 input OD-C14-1.
- **Reset procedure:** [reset-development-database.md](../operations/reset-development-database.md). Not run.
