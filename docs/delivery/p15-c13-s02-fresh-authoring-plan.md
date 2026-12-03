# P15-C13-S02 plan: authoring responsibility for freshly created characters

**Status:** Opus replan, 2026-12-03. Planning only. No code, schema or data change, deletion, PR or acceptance.

**Governing owner decision (2026-12-03), recorded as [ADR 0021 amendment A-1](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#49-amendment-a-1-disposable-pre-release-data-owner-decision-2026-12-03):**
- All current application data is disposable test data.
- No retained-data conversion, historical-access preservation or per-character adjudication is required.

**Baseline:** `phase15/completion` at `133581032950bb0f3db9c040b3f91d866587b77a`, equal to `origin`. Migration head: `153_authoring_responsibility`. OD-C13-1 (b) still applies: C13 proceeds on this branch, and nothing else proceeds there until C13 merges.

**Register rows:** [P15-C13](work-register.md#p15-c13), [S02](work-register.md#p15-c13-s02). History: [S01 plan](p15-c13-s01-authoring-responsibility-plan.md) (S01 PASS WITH VERIFICATION LIMITS, §10.6). Downstream: [P15-C14](work-register.md#p15-c14), [actor-c](work-register.md#actor-c).

## 1. What changes and what does not

### 1.1 Removed as delivery prerequisites

- The restored-copy manifest run.
- The owner dispositions file.
- The legacy-access comparison (effective-access diff).
- [character-manifest](work-register.md#character-manifest) acceptance. The record is withdrawn, not satisfied.
- Owner decisions OD-C13-3 (`steward_only`), OD-C13-4 (OD-19 record) and OD-C13-5 (apply authority). All three concerned only retained legacy access.
- S01 plan gaps G3, G4, G6, G9, G10 and G11, and T26.

S01 plan §5, §7 and §7.4–§7.5 stay as history. §2.2's inventory of today's rule remains accurate.

### 1.2 Completed S01 work: what stays, what is now unnecessary

| S01 artifact | Disposition |
|---|---|
| Migration 153: `character.authoring_operations` lookup, `character_authoring_delegations`, `character_authoring_origins`, the same-world trigger, immutability and revocation-once triggers | **Kept, used by S02.** Merged-branch history is not rewritten. |
| Migration 153: `character.authoring_exception_dispositions` lookup, `character_authoring_legacy_exceptions`, its rules function and triggers | **Unnecessary.** Dropped by revision 154 (§3). |
| `domain/authoring_responsibility.py`: operation codes | **Kept**, extended with the decided mapping (§4). |
| `domain/authoring_responsibility.py`: disposition codes, legacy basis, dispositions validation, prior/new principals, diff, canonical digest | **Unnecessary.** Removed in T01. |
| `queries/authoring_manifest.py`, `scripts/character_authoring_manifest.py`, `docs/operations/character-authoring-manifest.md` (and its hub link and ACCESS_CONTROL pointer) | **Unnecessary.** Removed in T01. |
| `tests/database/test_character_authoring_manifest.py`, `tests/database/test_character_authoring_diff.py`, `tests/authoring_manifest_support.py`, and the loader allow-list entries in the three structure tests (T02-D3) | **Unnecessary.** Removed in T01. |
| `test_character_authoring_responsibility_migration.py`, `test_character_authoring_responsibility_schema.py`, `test_authoring_responsibility_not_consulted.py` | **Kept and adapted.** The exception cases are removed. A8 becomes "only the listed readers and writers name the tables". |
| S01 records §10.0–§10.7 and all review verdicts | **Kept unchanged as history.** |

### 1.3 Genuine authorization rules (unchanged by A-1; already decided)

- **Stewardship** (ADR §4.2 item 1): world capability plus route-campaign `canon.edit`, the ADR 0020 two-key rule.
- **Delegation authority** (§4.3, OD-5):
  - granting or revoking needs world `world.canon.review` on W plus `canon.edit` on the route campaign;
  - delegating an operation also needs the matching world capability;
  - no self-grant of world rights;
  - delegations are never created by campaign creation, hosting, control, character creation, subtype, first campaign or audit.
- **New PCs** (§4.4, T81):
  - creation through a campaign route by a caller without the world capability writes an immutable origin;
  - before first publication, only the origin campaign reads, edits and submits;
  - publication needs stewardship;
  - afterwards, stewardship and delegations govern.
- **Unchanged rules:** NPCs keep stewardship, and `item_instance` stays campaign-originated.

### 1.4 Consequence of A-1 for existing rows

S02 converts nothing. At the cutover, a pre-release PC without an origin or delegation becomes stewardship-only. That is acceptable for disposable data. The [development-database reset](../operations/reset-development-database.md) recreates a clean database instead (§8).

## 2. Reduced owner decisions

**Decided by the owner, 2026-12-03:** OD-C13-6, OD-C13-8, OD-C13-2, OD-C13-7 and OD-C14-1 are approved as recommended below. The record is §8.2. The owner also set four binding clarifications:

1. **Private read from a delegation** needs a **live** delegation (P, C), and the caller must meet that delegation's campaign authority: current `canon.edit` on C, with C, the world and the account active, an open membership and the R01 final check. A revoked delegation, or a caller without C's authority, gets no private read through it.
2. **Origin-campaign rights end at first publication**, the first transition to `canon`. A later withdrawal (`return_to_draft` cannot leave `canon`), archive, restore or supersede never recreates them.
3. **T01 includes the draft-deletion and audit behavior changes:**
   - a delegation row blocks `delete_draft`, and the delegations FK is `RESTRICT`;
   - an origin cascades, and `delete_draft`'s audit row records the origin snapshot.
4. **Task baselines:** each task after T01 starts from the commit recording **Luna's review** of the preceding task.

The table below keeps the recommendations as approved.

| ID | Question | Recommendation | Access effect | Alternatives | Contract | Needed by |
|---|---|---|---|---|---|---|
| **OD-C13-2** | Which actions each delegated operation allows for the delegated campaign's `canon.edit` holders. | `identity_edit` → `update`; `lifecycle_submit` → `submit_for_review`, `return_to_draft`; `lifecycle_publish` → `approve`, `reject`, `publish`; `lifecycle_archive_restore` → `archive`, `restore`; `build_create_campaign_scoped` → nothing until C14. **Any** live delegation to the campaign also allows the private read. `supersede` and `delete_draft` are stewardship only. | A delegated campaign can act only on the mapped actions, and sees the private side it acts on. Undelegated campaigns have no access to a published PC. | Private read only with `identity_edit` (a publish-only delegate publishes blind). Add `supersede` to `lifecycle_publish` (wider). | Interprets §4.2's operation names. | T03 |
| **OD-C13-6** | What a draft deletion does to responsibility rows. | Delegations are **BLOCKING**: any row, live or revoked, blocks `delete_draft`. Their character FK becomes `ON DELETE RESTRICT`, so a character that ever had a delegation is archived instead. Origins are **OWNED_CASCADE**, with `delete_draft`'s audit row snapshotting the origin campaign and creator. | Never-published drafts stay deletable. Delegation history is never physically lost. | All OWNED with the audit snapshot (simplest, but delegation history then lives only in audit JSON). All BLOCKING (a mistaken new draft becomes undeletable). | No ADR change; it sets the reviewed reference classification. | T01 |
| **OD-C13-7** | Origin-campaign rights before first publication, beyond read, edit and submit. | Add `return_to_draft` (withdraw) and `delete_draft` of the never-published draft. Origin rights hold only while the canon status has never been `canon` (`draft`, `proposed`, `approved`, `rejected`; the lifecycle never returns `canon` to `draft`). The lifecycle's own status preconditions still apply. | The only campaign that can see a pending draft can withdraw or delete its own mistake without a steward. | Strict §4.4 text: withdraw and delete go to stewards only. | Adds to §4.4 (amendment). | T03 |
| **OD-C13-8** | Delivery scope of delegation management. | Commands plus API routes. **Player characters only** (NPCs stay stewardship-only). No portal screens in C13; record a portal follow-up for actor-c. | No change to NPC authoring. Delegations are managed through the API until a portal slice exists. | Add a portal panel in C13 (larger slice, browser/AX evidence). Allow NPC delegation (widens NPC authoring beyond today). | Within the ADR (§4.2 says "character"; restricting to PCs is narrower). | T02 |

**C14 input, not a C13 decision (approved 2026-12-03).** **OD-C14-1:** may the origin campaign create `campaign`-scoped builds of its own character without a delegation? The withdrawn legacy exception used to cover this for existing PCs. Without it, a campaign GM with no world role cannot build their own new PC until a reviewer delegates.
- Recommendation for C14 planning: yes, `campaign` scope only, for the origin campaign. The build stays visible only in that campaign.
- This is an ADR §4.4/§5 amendment.

**Routine (not owner decisions):** names, the revision ID, column-level grants, lock order (R01 regime), idempotency, route paths, error codes, classification and tests. Each revocation reason goes in `audit.change_log.reason`; no schema change.

## 3. Revision 154 (T01)

File `154_fresh_character_authoring.py`, revision ID `154_fresh_character_authoring` (29 characters), down-revision `153_authoring_responsibility`.

- **Upgrade.**
  - Refuse if `character.character_authoring_legacy_exceptions` holds a row. None can exist: no writer was ever shipped.
  - Drop its rules trigger and function `character.enforce_authoring_legacy_exception_rules()`, its immutability trigger, the table and the `character.authoring_exception_dispositions` lookup. Shared trigger functions are not dropped.
  - Replace the delegations' `character_id` FK with `ON DELETE RESTRICT` (OD-C13-6).
  - Grants to `app_read_write`, following the revision-151/152 pattern:
    - `INSERT` on `character_authoring_origins`;
    - `INSERT` plus column-level `UPDATE (revoked_by_user_id, revoked_at)` on `character_authoring_delegations`;
    - nothing for `app_read_only` or `integration_worker` (RC-6 as reconciled).
  - No row of any existing table is read, written or converted.
- **Downgrade.** Recreate the lookup with its three seeds and the empty exception table with 153's constraints and triggers. Restore the CASCADE FK and revoke the grants. It is lossless: the dropped objects were empty, and delegations and origins are untouched.

## 4. Tasks

Each task gets an independent Luna review before the next starts. Every acceptance case protects a named rule.

### 4.1 T01: fresh schema and tooling removal (behavior-neutral)

**Needs:** OD-C13-6.

**Scope:**
- revision 154 and its persistence metadata;
- remove the §1.2 "unnecessary" code, tests, documentation, hub link and pointers;
- `domain/authoring_responsibility.py` keeps only the operation codes;
- reference classification: delegations BLOCKING, exception entry removed, origins OWNED_CASCADE;
- `delete_draft_entity` records the origin snapshot (`changed_fields`) in its audit row;
- DATABASE_MODEL §7.5, the tables reference and ACCESS_CONTROL note updated.

Still no production reader of delegations or origins beyond the lifecycle classification. No authorization change.

**Acceptance:**
- **C1. Upgrade.** Upgrading a seeded 153 database to 154 changes no existing row (counts and UUIDs of `core.entities` and `character.*`). The exception table and lookup are gone.
- **C2. Downgrade.** Downgrade to 153 and upgrade again; `alembic check` is clean.
- **C3. Upgrade refusal.** The upgrade refuses when an exception row was inserted directly into a 153 database.
- **C4. Draft deletion.**
  - A draft with a delegation row (live or revoked) is refused with `entity_referenced`.
  - A draft with only an origin is deleted, and its audit row holds the origin snapshot.
- **C5. Grants.** `app_read_write` may insert origins and delegations and update only the revocation pair. Every other column update is refused by privilege, before the trigger.
- **C6. Removal.** A structure test confirms that no module names the manifest loader, the CLI or the dropped table.
- **C7. Compatibility.** S01 §2.3's compatibility files pass unchanged.

**Probes** (each restored byte-identical):
1. Classify delegations OWNED: C4 must fail.
2. Drop the column restriction on the UPDATE grant: C5 must fail.

**Commits:**
1. `feat(db): drop legacy authoring exceptions and stage writer grants (revision 154)`;
2. `chore(tooling): remove the legacy authoring manifest`;
3. `docs: record P15-C13-S02-T01`.

### 4.2 T02: delegation grant and revoke

**Needs:** OD-C13-8.

**Scope:**
- **Grant.** `grant_character_authoring_delegation(character, route campaign, operations, reason)` writes one row per operation. The delegated campaign is the route campaign. Authority follows §4.3:
  - `world.canon.review` on W, plus `canon.edit` on the route campaign;
  - plus, per operation, the matching world capability:
    - `identity_edit`, `lifecycle_submit`, `build_create_campaign_scoped` → `world.canon.edit`;
    - `lifecycle_publish`, `lifecycle_archive_restore` → `world.canon.review`.

  It applies to player characters only. An existing live row for the same triple is an idempotent no-op.
- **Revoke.**
  - Authority: `world.canon.review` plus route-campaign `canon.edit`.
  - Sets the revocation pair. The reason goes in the audit row.
  - Revoking an already-revoked row is a no-op.
- **Mechanics.**
  - Locks follow the R01 regime, with the character's entity anchor taken first.
  - Each write produces one audit row.
  - API routes for grant, revoke and list are registered in the R01 manifest. List is readable by the route campaign's `canon.edit` holders and stewards.
  - Update `docs/api/operations.md` and ACCESS_CONTROL.
- **No effect on authorization.** Nothing reads delegations for authorization until T03.

**Acceptance:**
- **D1. Grant authority matrix.**
  - Refused: a campaign GM without a world role, including for their own campaign; a reviewer without route `canon.edit`; an operation whose matching capability the granter lacks.
  - Accepted: a qualifying granter.
- **D2. Scope.** An NPC is refused, and so are an unknown operation and a campaign on another world.
- **D3. History.**
  - A revoke keeps the row.
  - A re-grant after revoke adds a new row.
  - The live-uniqueness backstop holds under two concurrent grants: one row, and the other call is a no-op or a conflict, never a second live row.
- **D4. Audit.** Each grant and revoke has one audit row with actor and reason.
- **D5. R01.** The routes are registered, and the final check refuses after the granter's role is revoked mid-request (existing R01 harness pattern; no new harness work).

**Probes:**
1. Drop the matching-capability check: D1 must fail.
2. Accept an NPC: D2 must fail.

**Commits:**
1. `feat(authoring): grant and revoke character authoring delegations`;
2. `docs: record P15-C13-S02-T02`.

### 4.3 T03: per-character authoring cutover

**Needs:** OD-C13-2 and OD-C13-7.

**Scope:**
- **Domain.** `domain/authoring_responsibility.py` holds the decided mapping (no "provisional" label) and the pure rule.

  A caller may perform action *a* on character P through route campaign C when they hold `canon.edit` on C and one of these holds:
  - **stewardship:** the world capability for *a*;
  - **delegation:** a live delegation (P, C, op) whose operation covers *a*. The private read is allowed by any live delegation (P, C);
  - **origin:** P's origin campaign is C, P has never been `canon`, and *a* is in the origin set.

  The origin set is private read, `update` while `draft`, `submit_for_review`, and, per OD-C13-7, `return_to_draft` and `delete_draft`.
- **Creation** (`commands/player_characters.py` → `create_character_identity`):
  - A caller without `world.canon.edit` on W writes the origin row in the same transaction (origin campaign = route campaign, creator = caller), and the character starts in `draft`.
  - A caller with it creates under stewardship, with no origin row.
- **Remove `player_character` from `CAMPAIGN_ORIGINATED_TYPES`.** Route every consumer through the per-character rule:
  - `_identity_world_capability`;
  - `update_character_identity`;
  - `lifecycle_world_capability_of` / `lifecycle_world_capability`;
  - `api/entity_lifecycle._require_private_read`;
  - the `queries/entity_lifecycle.py` hidden-ID query (T81: other campaigns neither see nor edit a pending draft; world reviewers see it once submitted, under the existing review rules);
  - `api/access.resolve_record_authoring` (portal eligibility flags become per character).
- **Unchanged:** `item_instance`, NPCs, and build creation and activation (C14).
- **Adapters:** `/player-characters` and `/npcs` re-check the same authority, since both use the shared commands.

**Acceptance:**
- **E1. T81 in full.**
  - A's GM without a world role creates Q: Q is `draft`, with origin A.
  - B's GM cannot see Q in lists, detail or the private read, and cannot edit it.
  - A's GM cannot publish Q or grant a delegation.
  - A reviewer with route `canon.edit` publishes Q after submission.
  - Afterwards, A's GM edits only under a delegation.
- **E2. Mapping matrix.** For each operation, a delegation to A allows exactly its mapped actions for A's `canon.edit` holders, and nothing for B. The private read is allowed by any delegation. `supersede` and `delete_draft` remain steward-only.
- **E3. Revocation.** After revocation, the next command is refused.
- **E4. Origin limits.**
  - Origin rights end at publication. Archive, restore or supersede afterwards does not recreate them (clarification 2).
  - The private read through a revoked delegation, or by a caller without C's current authority, is refused (clarification 1).
  - Withdraw and delete work for the origin campaign only (OD-C13-7).
  - The creator's later loss of `canon.edit` removes their access.
- **E5. Steward creation.** A steward-created PC has no origin, and only stewards edit it.
- **E6. Unchanged rules.** NPC and `item_instance` authoring are unchanged (existing tests pass unchanged).
- **E7. Portal eligibility.** Flags differ per character for the same type.
- **E8. Pre-release rows.** A PC row with no origin or delegation is stewardship-only. This documents A-1.

**Permitted adaptations.** Assertions in `test_api_player_character_authoring.py`, `test_player_character_concurrency.py`, `test_r01_s3_authoring_routes.py`, `test_scoped_roles_current_surfaces.py`, the entity-lifecycle tests and the `record_authoring` unit tests that pin "any campaign `canon.edit` on the world authors a PC" may change to the §4.2 rule. Each change is listed with the ADR rule that replaces it. No NPC or `item_instance` assertion changes.

**Probes:**
1. Leave `player_character` in `CAMPAIGN_ORIGINATED_TYPES`: E1 must fail.
2. Let a delegation cover all actions: E2 must fail.
3. Keep origin rights after publication: E4 must fail.

**Commits:**
1. `feat(authoring): origin records for new campaign player characters`;
2. `feat(authoring): per-character authoring responsibility`;
3. `docs: record P15-C13-S02-T03`.

## 5. Testing policy

This applies [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification) and the [rubric](test-grading.md).
- **Per task:**
  - the new and adapted files;
  - the S01 §2.3 compatibility files;
  - `test_role_grants.py`, `test_schema_documentation.py`, `test_data_classification_schema.py`, `test_entity_reference_classification.py` and the 153/154 migration tests;
  - `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, `alembic check`, `git diff --check` and the documentation checker;
  - only the listed probes.
- **Not in a task:** no local full suite, no harness work and no concurrency test beyond D3.
- **Checkpoint.** The C13 PR follows T03. It needs complete CI on its final head, plus the four checks CI omits (documentation checker, `git diff --check`, `uv lock --check`, coverage of changed modules), recorded.
- **Separate events.** No browser or AX check (no portal change, OD-C13-8). actor-c acceptance and the development-database reset are separate events.

## 6. Stop conditions

Stop and report, changing nothing further, if:
- HEAD is not the task baseline;
- a needed owner decision is not recorded in the register;
- the work would need data conversion, a backfill, a restored copy or a manifest;
- revision 154 would need to modify or convert an existing row other than dropping the empty exception objects;
- an NPC or `item_instance` assertion would change;
- a delegation or origin would be inferred from creator, kind, first campaign, `player_user_id` or audit;
- another revision 154 appears on the branch (renumber only with owner consent);
- the work would touch the development database, the owner's servers or any non-test database.

## 7. Sonnet implementation prompt (run once per task)

> You are implementing **P15-C13-S02-T0⟨n⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md` and `docs/delivery/p15-c13-s02-fresh-authoring-plan.md`: §1, §2, the §4 subsection for your task, and §3 for T01, §5, §6 and §8. Also read ADR 0021 §4.2–§4.4, §4.9 (amendment A-1) and §5, DATABASE_CONVENTIONS sections for the mechanisms you touch (grants, triggers, FKs, migrations), ENTITY_LIFECYCLE §14, and the S01 plan §2.2 inventory and §10.1–§10.2 (T01 deviations D-1 to D-4).
>
> **Gate.**
> - The register must record the owner decisions your task needs:
>   - T01: OD-C13-6;
>   - T02: OD-C13-8;
>   - T03: OD-C13-2 and OD-C13-7.
> - HEAD must equal your baseline:
>   - T01: the commit recording those decisions (§8.2);
>   - T02: the commit recording Luna's T01 review;
>   - T03: the commit recording Luna's T02 review.
> - Apply the §2 clarifications 1–4.
> - Verify that the worktree is clean and HEAD equals `origin/phase15/completion`, or stop.
> - Preserve untracked files. Never run `uv run --python X` in the main checkout.
>
> **Implement your §4 task exactly as decided**, with the recorded decisions in place of the recommendations.
> - **Data and databases.** All pre-release data is disposable (A-1): write no conversion, backfill, manifest, restored-copy step or inference. Do not modify merged migrations: schema changes go in revision 154 (T01). Run tests only on per-session or throwaway databases. Never touch the development database, the owner's servers or any other database.
> - **Tests.** Implement your task's acceptance cases and only the permitted adaptations, listing each adapted assertion with the rule that replaces it. Run §5's checks and your task's probes, restoring each file byte-identical and recording the result. No local full suite, no harness, sleep or deadline machinery.
> - **Commits.** Make the commits listed for your task and push each to `origin/phase15/completion`. Never open a PR or merge. In the records commit:
>   - add a dated record to §8.3 of this plan with: the baseline and implementation SHAs; every command with pass/fail counts; each probe result; every failure and rerun, kept separately; deviations; open items;
>   - set the register S02 row to "T0⟨n⟩ ready for Luna".
>
> Stop on any §6 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items.

**Luna's review scope (each task):**
- the gate and baseline ancestry;
- decisions implemented as recorded, with no inference and no conversion;
- the schema against §3, and migration up/down;
- the authority matrices against ADR §4.3/§4.4 and the decided mapping;
- R01 registration (T02);
- the T81 read path (T03);
- adaptations justified one by one;
- probes discriminating;
- the verification-policy fit.

The verdict scale is as in earlier slices.

## 8. C14 reconciliation and records

### 8.1 Dependent C14 requirements under A-1

| C14 item | Before | Under A-1 |
|---|---|---|
| S01 slice "Preserve existing builds and the shared command family" | Preserve retained builds | Keep the shared command family. There are no retained builds to preserve. |
| S01-T02 "explicit build scope … with retained-build proof" | `legacy_unscoped` backfill and proof | **No `legacy_unscoped` value and no backfill.** The scope columns are added `NOT NULL` with no default. The revision refuses, with a message pointing at the reset procedure, on a database that still holds builds. Decide OD-C14-1 (§2) before planning. |
| S02 "Re-key portrayal and preserve legacy routes … Compare access before and after" | Backfill verification, backup gate, before/after access comparison | Re-key without the retained-row backfill verification or the access comparison. **Keep the legacy `/npcs` and `/player-characters` route adapters:** they are client API compatibility, not data. |
| S03 "Preserve participant semantics … preserve historical roles" | — | Unchanged: a control change must not rewrite the historical participant roles of new data. |
| [actor-c](work-register.md#actor-c) | "Owner verifies per-character access …" | Verifies per-character responsibility on freshly created characters, plus build scope, portrayal, roles and adapters. No legacy-access evidence. |
| [retire-subtypes](work-register.md#retire-subtypes) (deferred) | "Restored-copy compatibility" | Consumer compatibility and a separate retirement decision; no restored copy. |

**Not reconciled here; the owner may wish to apply A-1 to them:**
- C15's §3.8 timeline-row migration;
- p15-integration's "supported retained-data recovery";
- §2.10 legacy controller rows.

### 8.2 Owner decisions and Phase 15 policy (2026-12-03)

- **Decisions.** The owner approved OD-C13-6, OD-C13-8, OD-C13-2, OD-C13-7 and OD-C14-1 as recommended in §2, with the four §2 clarifications.
  - ADR §4.4 now includes the origin-campaign withdraw and delete rights, and the OD-C14-1 origin-campaign `campaign`-scoped builds. Both are recorded in ADR 0021 §4.9.
  - T01 is unblocked. T02 and T03 follow Luna's reviews.
- **Policy.** Disposable pre-release data applies across the remaining Phase 15 plans (ADR 0021 §4.9, "Phase 15-wide application").
  - Nothing is preserved, converted, inferred or backfilled for existing data.
  - Required API and client compatibility is kept.
  - Fresh-schema, authorization, atomicity and recovery checks are kept.
  - Historical records stay intact, and superseded requirements are marked.
- **Not authorized:** no database deletion or reset, no T02 or T03 implementation, no PR, deployment or acceptance.

### 8.3 Task records

#### P15-C13-S02-T01 (Sonnet implementation, 2026-12-03): ready for Luna

**Baseline.** `5d10d622200e3739cb20a8b9c944e7d91b3ffb6f`, equal to `origin/phase15/completion` after `git fetch`, clean worktree (`git status --short` empty), no other revision 154.

**Implementation commits (pushed to `origin/phase15/completion`).**
- `65c28dfd44200aef1ee57e2233c96730cc22c002`: `feat(db): drop legacy authoring exceptions and stage writer grants (revision 154)`.
- `af5ba77ef7811b076457d4bf77524901cc312674`: `chore(tooling): remove the legacy authoring manifest`.
- This record is the third commit.

**What was done.**
- Revision `154_fresh_character_authoring` (down-revision `153_authoring_responsibility`):
  - Upgrade refuses (`DO` block, SQLSTATE `23000`, "Refusing to drop ...") while `character.character_authoring_legacy_exceptions` holds a row.
  - Upgrade drops that table (with its triggers), `character.enforce_authoring_legacy_exception_rules()` and the `character.authoring_exception_dispositions` lookup. Shared functions are untouched.
  - Replaces `character_authoring_delegations_character_id_fkey` with `ON DELETE RESTRICT`.
  - Grants `app_read_write` INSERT on origins, INSERT plus `UPDATE (revoked_by_user_id, revoked_at)` on delegations. Nothing for `app_read_only` or `integration_worker`.
  - Reads, writes and converts no existing row.
  - The downgrade recreates the lookup with its three seeds, the empty exception table, its function and triggers exactly as 153 defined them, restores the CASCADE key, and revokes the grants.
- Persistence metadata (exception table and lookup removed, delegations key `RESTRICT`), `COLUMN_CLASSES` entries removed, `tests/unit/test_persistence_tables_package.py` inventory updated. `alembic check`: "No new upgrade operations detected."
- `ENTITY_REFERENCE_CLASSIFICATION`: delegations `BLOCKING`, exception entry removed, origins `OWNED_CASCADE`. `delete_draft_entity` reads the origin row (one `SELECT`, before the delete) and records `authoring_origin` (`origin_campaign_id`, `created_by_user_id`, `created_at`) in the audit `changed_fields`.
- Removed: `queries/authoring_manifest.py`, `scripts/character_authoring_manifest.py`, `docs/operations/character-authoring-manifest.md` (hub row and ACCESS_CONTROL pointer rewritten), `tests/database/test_character_authoring_manifest.py`, `tests/database/test_character_authoring_diff.py`, `tests/authoring_manifest_support.py`, the T02-D3 allow-list entries in the three structure tests.
- `domain/authoring_responsibility.py` now holds only the five operation codes and `AUTHORING_OPERATIONS` (no disposition codes, basis, mapping, principals, diff or digest).
- Docs: DATABASE_MODEL §7.5, tables reference (232 tables, head 154), ACCESS_CONTROL note.
- No authorization change; no production reader of delegations or origins beyond the classification and the audit snapshot; no data conversion, backfill, manifest or restored copy.

**Acceptance cases.**
- C1 (upgrade preserves rows, exception objects gone, FK `RESTRICT`, grants) and C2 (downgrade round trip, re-upgrade, `alembic check` clean) and C3 (refusal with a directly inserted exception row; nothing changed, version stays 153): `tests/database/test_fresh_character_authoring_migration.py`.
- C4 (live or revoked delegation refused with `entity_referenced` and nothing removed; origin-only draft deleted with the snapshot; no snapshot without an origin): `tests/database/test_character_authoring_draft_deletion.py`, plus the pinned classification in `test_entity_reference_classification.py` and `test_authoring_responsibility_not_consulted.py`.
- C5 (grant matrix by `has_table_privilege` / `has_column_privilege`, and as `SET LOCAL ROLE app_read_write`: the writers' own INSERT/UPDATE succeed, every other delegation column, any origin UPDATE, DELETE and TRUNCATE are refused with SQLSTATE 42501 before the trigger): `tests/database/test_character_authoring_responsibility_schema.py`.
- C6 (no module under `src`, `scripts`, `tests` or `database` names the manifest loader, the CLI or the dropped tables, except the named history files): `test_authoring_responsibility_not_consulted.py`.
- C7: the S01 §2.3 compatibility files, unchanged.

**Commands and results (first runs).** `DATABASE_URL` from the gitignored `.env` (ephemeral per-session and throwaway databases only).

| Command | Result |
|---|---|
| `pytest` the five unit structure files (not-consulted, three structure tests, persistence package) | 186 passed (before the final format) |
| `pytest` schema, fresh migration, 153 migration, entity-reference classification | 21 passed |
| `pytest tests/database/test_character_authoring_draft_deletion.py` | 4 passed |
| `pytest` role grants, schema documentation, data classification, classification, schema, draft deletion | 39 passed |
| `pytest` S01 §2.3 compatibility set (11 database files, 3 unit files) | 340 passed in 243.82 s |
| `ruff format` (applied once, 4 files reformatted), then `ruff format --check src tests scripts database` | 1031 files already formatted |
| `ruff check src tests scripts database` | All checks passed |
| `mypy src` | Success, 309 source files |
| `uv lock --check` | Resolved 54 packages |
| `alembic` on a throwaway `dnd_ai_t01_check_*` database: `upgrade head`, `check`, `downgrade 153`, `upgrade head`, `check` | all exit 0, "No new upgrade operations detected." twice; database dropped |
| `scripts/check_documentation.py` | links, operation coverage and table names agree |
| `git diff --check` | clean (only LF/CRLF notices) |

**Final run after all edits (single run, no failures).** The 13 files above plus the 152 migration (`test_controller_player_profiles_migration.py`) and `test_character_player_profiles_schema.py`: 229 passed, then 29 passed.

**Failures and reruns.** None. No first-run failure occurred apart from one within-development correction made before the recorded runs: the C6 test's first version flagged `tests/database/test_entity_reference_classification.py` (a legitimate absence assertion), which was added to its allow-list. The two known unrelated failures (`test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`, the nested-session probe in `test_gate_arrival_deadline.py`) were not run and did not appear.

**Probes (each file restored byte-identical).**
1. `commands/entity_lifecycle.py` classified delegations `OWNED_CASCADE`: C4 fails (`test_c4_a_delegation_row_blocks_the_delete_and_nothing_is_removed[live]` and `[revoked]`: the `RESTRICT` key refuses the delete, so the route answers 400 `validation_failed` instead of 409 `entity_referenced`), plus the pinned classification tests (`test_delegations_block_and_origins_cascade`, `test_only_the_reviewed_owned_rows_are_cascade_deleted`, `test_a8_delegations_block_and_origins_cascade_in_the_lifecycle_registry`): 5 failed, 9 passed. SHA-256 before and after: `6b90d1489fdc06f96f8aea8aafc926a792ed1e4aeb68125d313ffb931b99dd84` (identical).
2. Revision 154 granted table-level `UPDATE` on delegations instead of the column pair: C5 fails (`test_c5_grant_matrix`, `test_c5_the_application_role_updates_only_the_revocation_pair_by_privilege`) and the migration round trip (`test_c1_c2_c3_...`): 3 failed, 12 passed. SHA-256 before and after: `43f3772f5fbb1b741d5bd61e45d93aa9ada6ea4b9fc3d7fa1308c7ffc5e73cd0` (identical).

**Adapted or removed assertions (rule replacing each).**
- `test_character_authoring_responsibility_schema.py`: the exception lookup and exception cases (A2 disposition seeds, A6 three tests, helpers) are removed with their tables (S02 plan §1.2); A2 now pins the five operations only. The delete test is split: an origin goes with its character and both tables block a campaign or user delete (unchanged rule), while a delegation, live or revoked, now restricts the character delete (OD-C13-6). The "application reads and nobody writes" test becomes the C5 grant matrix (OD-C13-6, plan §3). New: exception objects are gone.
- `test_character_authoring_responsibility_migration.py`: the final upgrade targets 153, not head, and the `alembic check` moved to the 154 migration test (at head the exception tables no longer exist; the 153 revision itself is unchanged).
- `test_entity_reference_classification.py`: the owned set drops delegations and exceptions (origins stay); new pinned test for delegations `BLOCKING`, origins `OWNED_CASCADE`, no exception entry.
- `test_authoring_responsibility_not_consulted.py`: three tables, not five; registry mention counts 2 and 3 (the third is the one reviewed origin read in `delete_draft_entity`); the pure-module pin now requires only `typing`, no definitions and no importers; the vocabulary pin drops dispositions and basis; new C6 test.
- `test_role_grants.py`: two exclusion entries removed, two reworded for the new grants.
- `test_persistence_tables_package.py`, `test_character_public_profile_structure.py`, `test_player_profiles_structure.py`, `test_revelation_discovery_structure.py`: the dropped tables and the T02-D3 `queries/authoring_manifest.py` allow-list entries are removed.
- No NPC or `item_instance` assertion changed.

**Deviations.**
- Commit boundary: the manifest and diff files were staged with `git rm` before commit 1, so the deletions of the loader, CLI, operations guide and the two manifest test files and their support module landed in commit 1 (`65c28dfd`) rather than commit 2. Commit 2 (`af5ba77e`) holds the vocabulary-module trimming, the not-consulted test, the three structure-test entries, the hub row and ACCESS_CONTROL pointer, and one link repoint. History was not rewritten. At commit 1 the (old) `test_authoring_responsibility_not_consulted.py` and the three structure tests are not yet adapted, so they fail at that commit; at commit 2 and at HEAD they pass.
- `scripts/check_documentation.py` repointed one dead link in the S01 plan (§7.5, now a permalink to the baseline commit's copy of the removed guide) because the guide was removed. No record text was rewritten.
- A C1 test also seeds one delegation and one origin at 153 so that their rows are shown unchanged by 154 (extends C1 slightly).
- Revision 154's refusal is a SQL `DO` block rather than a Python check (the revision runs the same way offline).

**Open items.** None blocking. The delegation and origin table comments still say "Stored, not consulted until the P15-C13-S02 cutover", which is accurate until T03 (revision 154 does not alter comments). No database other than per-session ephemeral and uniquely named throwaway test databases (`dnd_ai_t01_check_*` and the migration tests' `dnd_ai_phase8_upgrade_*`, all dropped) was touched. The development database, the owner's servers and ports 8000/5173 were not used. T02 and T03 were not started.

### 8.4 Independent review of P15-C13-S02-T01 (Codex, 2026-12-03)

**T01 verdict: PASS WITH VERIFICATION LIMITS.** No implementation defect was found in the final tree. Migration 154, draft-deletion behavior, the writer grants, and manifest-removal structure satisfy the reviewed T01 contract. This verdict covers T01 only; it is not owner acceptance, database reset, or authorization to begin T02.

**Graph and initial state.** Baseline `5d10d622200e3739cb20a8b9c944e7d91b3ffb6f` is an ancestor of implementation commit `65c28dfd44200aef1ee57e2233c96730cc22c002`, which is an ancestor of `af5ba77ef7811b076457d4bf77524901cc312674`, which is an ancestor of records/expected HEAD `77d76fafbb3a2f86fed4f0ada32499f706b8bebd`. At review start HEAD and `origin/phase15/completion` both equalled the records SHA and the worktree was clean. The process check found no other process whose command line referenced this checkout; only the inspection shell matched. No review probe or record edit began until that check and the clean-state confirmation were complete.

**Migration, schema and grants.** Revision 154 follows 153 and has one upgrade/downgrade path. Upgrade refuses with SQLSTATE `23000` before dropping anything if the legacy-exception table is nonempty; then removes only the withdrawn exception table/function and disposition lookup, changes the delegation character FK to `ON DELETE RESTRICT`, and grants `app_read_write` only `INSERT` on origins and `INSERT` plus column-level `UPDATE (revoked_by_user_id, revoked_at)` on delegations. It grants nothing to `app_read_only` or `integration_worker`. The downgrade restores the empty 153 exception objects and seeded lookup, original cascade FK and grant state; it leaves delegation and origin rows intact. Metadata, migration `alembic check`, and the 153/154 upgrade, refusal and downgrade path agree. Existing delegation immutability, revocation-pair, live-uniqueness and same-world checks remain in 153 and are covered by the affected schema tests.

**Draft deletion.** Delegations are now `BLOCKING` in the lifecycle registry, including revoked rows, and the RESTRICT FK is the database backstop. The real endpoint returns 409 `entity_referenced` before deletion and leaves the character, delegation, origin and audit state intact. For an otherwise eligible origin-only draft, the command selects only the origin campaign, creator and timestamp, records that snapshot in the deletion result, then deletes the entity and cascades the origin. The route writes the audit row in the same transaction; the integration test verifies the entity and origin are gone and the audit has the exact origin snapshot. A draft without an origin records no origin snapshot. No partial state was observed.

**Manifest removal and deviations.** The removed CLI, loader, operations page and obsolete manifest/diff/support tests are no longer active modules. C6 and the affected structure tests verify their removal and the retained authorization/compatibility modules remain outside those allowlists. The four recorded deviations are accepted: (1) deletion files landed in implementation commit 1, leaving four structure tests failing at that intermediate commit; the final implementation tree passes the affected structure checks, and history rewriting solely for commit organization is not required; (2) the S01 history link now targets the baseline commit's copy of the deleted guide, preserving the historical record; (3) C1 also seeds one origin and delegation at 153 to prove their rows survive the migration unchanged; (4) refusal uses a SQL `DO` block, which keeps the guard within the migration and supports offline execution. None changes the final contract.

**Verification.** Independent focused command: `uv run pytest tests/database/test_fresh_character_authoring_migration.py tests/database/test_character_authoring_draft_deletion.py tests/database/test_character_authoring_responsibility_schema.py tests/database/test_entity_reference_classification.py tests/unit/test_authoring_responsibility_not_consulted.py tests/unit/test_persistence_tables_package.py tests/unit/test_character_public_profile_structure.py tests/unit/test_player_profiles_structure.py tests/unit/test_revelation_discovery_structure.py tests/database/test_role_grants.py::test_application_roles_hold_the_expected_grants_on_every_managed_table tests/database/test_role_grants.py::test_read_only_role_holds_no_write_privilege_on_any_managed_table` — **213 passed, 1 deprecation warning**. `scripts/check_documentation.py` and `git diff --check` passed. The two retained mutation-probe source hashes match their recorded restored values: `src/dnd_ai/commands/entity_lifecycle.py` `6b90d1489fdc06f96f8aea8aafc926a792ed1e4aeb68125d313ffb931b99dd84`; revision 154 `43f3772f5fbb1b741d5bd61e45d93aa9ada6ea4b9fc3d7fa1308c7ffc5e73cd0`.

The implementation-reported 273-test and 340-test runs are retained as implementation evidence, not independent review. The unchanged S01 compatibility evidence is reused; the 11-database/3-unit 340-test compatibility set was not rerun in this review. No full suite, broad unit rerun or harness work was performed. No non-test database was used. Commit 1's intermediate structure failures remain an explicit history limitation, not a final-tree finding.

**T02 gate.** T02 remains stopped until this review record and the register update are committed. Its baseline is the commit that preserves this review. No T02/T03 work, database reset, PR, deployment or acceptance is authorized by this review.
