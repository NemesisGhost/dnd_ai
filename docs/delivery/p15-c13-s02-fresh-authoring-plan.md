# P15-C13-S02 plan: authoring responsibility for freshly created characters

**Current status:** **Merged** with C13 in PR #83 at `4062390804eefdee84e5a32b82eb7ec627367760` (2026-12-03T17:24:07Z), after exact-head CI run `47155780056` ([§8.18](#818-exact-head-ci-and-merge-bookkeeping-opus-2026-12-03)). Merged is not accepted. Actor-c acceptance, the development-database reset and deployment are still pending. The original status line below is kept as history.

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
- **E2. Mapping matrix.** For each operation, a delegation to A allows exactly its mapped actions for A's `canon.edit` holders, and nothing for B. The private read is allowed by any delegation. `supersede` remains stewardship-only. `delete_draft` is stewardship-only except for the origin campaign's never-published draft under OD-C13-7; archive remains stewardship-only.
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

#### P15-C13-S02-T02 (Sonnet implementation, 2026-12-03): ready for Luna

**Ready for Luna; not reviewed or passed.**

**Baseline.** `1376143f4e17b57882e747335acff2e04f351d9f`, `docs: record the independent review of P15-C13-S02-T01`.
- At `77d76fafbb3a2f86fed4f0ada32499f706b8bebd` (HEAD = origin, verified after `git fetch`), the only pending changes were Luna's §8.4 review and the register row.
- They were inspected, the documentation and diff checks passed, and they were committed unchanged and pushed.
- One implementation session worked in this checkout. HEAD and origin were re-verified at the baseline immediately before the implementation commit.

**Implementation.** `e4db68a58c43e270bb8ec7dbfaadb5d0dc5c1619`, `feat(authoring): grant and revoke character authoring delegations`, pushed. No migration.

**What was done.**
- **`domain/authoring_delegations.py`** (pure):
  - the operation-to-world-capability map (`identity_edit`, `lifecycle_submit`, `build_create_campaign_scoped` → `world.canon.edit`; `lifecycle_publish`, `lifecycle_archive_restore` → `world.canon.review`);
  - the delegation authority (`world.canon.review`);
  - the required capabilities in a fixed order (review, then edit when any operation needs it);
  - operation and reason normalization;
  - the errors: 409 `authoring_delegation_requires_player_character`, and a non-disclosing 404 for an unknown delegation.
- **`commands/authoring_delegations.py`:** `grant_character_authoring_delegation` and `revoke_character_authoring_delegation`.
  - Lock order:
    1. `lock_authoring_scope(world_capability=world.canon.review)` (the R01 authoring prefix, with campaign `canon.edit` and review judged and registered);
    2. for a grant, `world.canon.edit` when needed, resolved under the same world `FOR SHARE` and registered;
    3. the character's entity row `FOR UPDATE` (the anchor);
    4. the player-character check;
    5. the character's delegation rows to the route campaign `FOR UPDATE`, in id order, with no join in the locking statement;
    6. the writes.
  - A live triple is a no-op.
  - Revoke keeps the row and sets the revocation pair once; a revoked row is a no-op.
  - Another campaign's delegation, another character's, or an unknown id is the same 404.
- **`queries/authoring_delegations.py`:** the list. Route `canon.edit` holders see the route campaign's delegations; a `world.canon.review` holder sees every campaign's (`scope: world`).
- **`api/authoring_delegations.py`:** `GET`/`POST …/characters/{character_id}/authoring-delegations` and `POST …/{character_authoring_delegation_id}/revoke`.
  - The dependency requires `canon.edit`.
  - The request vocabulary is a closed `Literal`; an unknown operation is 422.
  - Every requirement is registered (`require_authoring_decisions`) before `start_campaign_idempotency(plan=plan)`.
  - Then: the command, one audit row per written row (`created` per delegation; `updated` with `revoked: true` per revocation; the reason in `audit.change_log.reason`), the minimal campaign receipt (ids, flags and the operation codes re-validated against the closed set), and `plan.finalize` as the last statement.
- **R01.** `_C13S02T02_ROUTES` in `tests/r01_manifest.py` (keyed-optional post-write, authoring-scope family). `tests/r01_route_manifest.json` and `src/dnd_ai/api/r01_pending_routes.py` were regenerated with `python -m tests.r01_manifest`. Both routes are finalized and opted in to the reservation deferral.
- **Docs:**
  - catalog section in `docs/api/identity-and-access.md`;
  - ACCESS_CONTROL §3ab;
  - `operations.md` count 86 (it said 82 while the file already held 83 rows);
  - the stale "129" adopter counts in DATABASE_CONVENTIONS §20.3.1 and ACCESS_CONTROL, updated to "129 at O-2, 132 since P15-C12 and P15-C13-S02-T02".
- **No authorization change.** Nothing reads delegations to decide authoring. No origin is read or written. No portal screen, conversion, backfill or inferred delegation.

**Acceptance cases.**
- **D1:** `test_d1_the_grant_authority_matrix`, 11 cases.
  - Refused: a campaign GM without a world role, for their own campaign (403 `world_authority_required`); a world reviewer without route `canon.edit` (403 from the dependency); a reviewer without `world.canon.edit` for each edit-level operation, alone or mixed; a player.
  - Accepted: a reviewer GM (review operations), an editor-and-reviewer GM (all), and the world owner (all).
  - Also `test_d1_revoke_needs_review_and_route_canon_edit`.
- **D2:**
  - an NPC (409);
  - an unknown operation, an empty list or an empty reason (422);
  - a route campaign on another world (the same 404 as an unknown character);
  - authority judged before the character lookup: NPC, PC and unknown id give one refusal.
- **D3:**
  - history: no-op re-grant, revoke kept, revoke twice a no-op, re-grant adds a row;
  - the same 404 for another campaign's or character's delegation;
  - `test_d3_two_concurrent_grants_of_one_triple_leave_one_live_row`: the second grant waits on the entity anchor held by the first, then is a no-op; one live row.
- **D4:** one audit row per written row, with actor, reason, entity, world, campaign and operation. No audit for a no-op.
- **D5:** `test_d5_a_granter_whose_role_lapses_before_the_final_check_is_refused_and_nothing_persists`, the existing S3 harness unchanged (`run_with_role_expiring_before_final`, the guarded one-connection pool).
  - The refusal persists no delegation, audit row or receipt and leaves no idle transaction.
  - The early refusal is the same.
- **Also:**
  - the keyed grant replays its minimal receipt with no second row and no second audit; another body under the same key is a 409; a keyed revoke replays;
  - list scopes, player 403, NPC 409, unknown 404;
  - the request `Literal` equals `AUTHORING_OPERATIONS`;
  - the new route-shape test `tests/unit/test_r01_c13_route_shape.py`;
  - the scenario classification test.

**Commands and results** (per-session and throwaway test databases only):

| Command | Result |
|---|---|
| `tests/database/test_character_authoring_delegations.py` | 20 passed (first run) |
| `tests/database/test_character_authoring_delegation_races.py` | 2 passed (first run) |
| `tests/unit/test_r01_*.py` (all R01 unit files, including the new C13 shape test) | 485 passed |
| `tests/unit/test_authoring_responsibility_not_consulted.py` | 6 passed |
| Route-table pins: `test_api_app`, `test_archived_campaign_route_registry`, `test_cache_control`, `test_cors`, `test_foundry_scope_route_mapping`, `test_privacy_guards`, `test_request_transaction_lifecycle`, `test_world_gate_registry`, the public- and player-profile structure tests, `tests/scenario/test_phase15_acceptance_guards.py` (every guarded sweep), `test_campaign_owner_gate` | 294 passed |
| S01 §2.3 compatibility set (11 database files, `test_entity_lifecycle_policy`, `test_authoring_policy`) plus `test_role_grants`, `test_schema_documentation`, `test_data_classification_schema`, `test_entity_reference_classification`, the 153 and 154 migration tests, the T01 schema and draft-deletion files, `test_persistence_tables_package`, `test_data_classification` | 404 passed in 214.67 s |
| `ruff format --check`, `ruff check` (src, tests, scripts, database) | clean (1038 files formatted) |
| `mypy src` | Success, 313 files |
| `uv lock --check` | clean |
| `alembic check` on a throwaway database at `154_fresh_character_authoring` | "No new upgrade operations detected" |
| `scripts/check_documentation.py`, `git diff --check` | clean |

No local full suite, broad unit rerun or harness change.

**Failures and reruns, kept separate** (all during development, before the recorded runs above):
1. **First registry run: 15 failed.**
   - R01 count pins and route sets: finalized 193 → 195; deferred 130 → 132; authoring-scope family 75 → 77; post-write 157 → 159; reviewed families 132 → 134.
   - The scenario guarded count (256 → 259).
   - The A8 test and the vocabulary-purity test.
   - The S2 route-shape test.

   Each was adapted as listed below.
2. **S2 shape.** The first handlers stored the full response and finalized in a helper. They were rewritten to the C12 pattern (`start_campaign_idempotency`/`finish_campaign_idempotency`, an inline final check), which also adopts the minimal-receipt contract. The S2 test still recognises commands by verb prefix (`grant_` is not among them), so the two routes have their own shape test (T02-D3).
3. **A8 test.**
   - The API module names the delegations table as its audit `table_name`, so it was added to the reader/writer list.
   - A comment naming the vocabulary module was reworded.
   - A regex written through the shell gained a literal backspace character, which made one assertion vacuous. That line was rewritten as a plain substring check and verified free of control characters.
4. **No other failure or rerun.** The environmental `test_config` failure and the recurring nested-session probe were not run and keep their separate history.

**Probes** (each file restored byte-identically, SHA-256 compared before and after):
1. **The matching-capability rule removed at its single source** (`required_world_capabilities` never adds `world.canon.edit`; the route and the command both use it):
   - D1 failed: 4 of 11 cases failed, every reviewer-only edit-level grant answering 201 instead of 403.
   - `domain/authoring_delegations.py` was restored (`0ce41cd5ec6cc0e1cfcdbdbeaea794ce091aad233d466b8eaeb3a2794ac89b47`).
   - Removing only the command's check would not discriminate, because the route registers the requirement for the final check.
2. **The player-character check disabled** (an NPC accepted):
   - D2 failed.
   - `commands/authoring_delegations.py` was restored (`7dc3e089e2ab27bdd2047e4de146fdf583efb72a5c5dae100acab1e01486a26d`).

**Adapted assertions, each with the rule behind it.** T02 lists no permitted adaptations, but its scope requires R01 registration, and these registries pin the route inventory:
- **R01 counts and sets:** `test_r01_e1_route_shape` and `test_r01_e2_route_shape` (deferred 132, finalized 195), `test_r01_e4_route_shape` (195/0/5), `test_r01_pending_routes` (195; the C13 set is subtracted before the S2 suffix check), `test_r01_s5e6_route_shape` (195), `test_r01_o2_structure` (132 deferred, 134 reviewed, authoring-scope 77), `test_r01_authorization_structure` (159 post-write routes), and `test_r01_pending_call_sites` (the two command plan sites). Rule: the plan's "routes … registered in the R01 manifest".
- **`test_r01_s2_route_shape`:** the C13 set is excluded and checked by `test_r01_c13_route_shape.py`, with the same assertions plus "registered before the idempotency start".
- **Scenario:** `phase15_route_manifest.py` classifies the three routes explicitly as Phase 15 GM routes (family "authoring delegation"); `EXPECTED_GUARDED` 256 → 259 and `EXPECTED_PHASE15_GM` 204 → 207, derived from the inventory; a new explicit classification test. Every existing route keeps its classification.
- **`test_authoring_responsibility_not_consulted.py`:** per S02 plan §1.2 ("only the listed readers and writers name the tables"), the delegation API, command and query modules are listed.
  - The vocabulary module's only importer is the pure delegation domain module.
  - A new test pins that the delegation modules never name origins and that only the API imports them.
- No NPC or `item_instance` assertion changed. No assertion was weakened.

**Deviations and interpretations:**
- **T02-D1. "The character's entity anchor taken first"** is read as the first lock after the R01 authoring prefix, before the delegation rows. Taking it before the prefix would break the R01 access-management lock order.
- **T02-D2. Route family.** Keyed-optional post-write authoring-scope plans, like the lifecycle routes, because nothing reads delegations for authority in T02.
- **T02-D3.** Own route-shape test (the verb-prefix limitation above).
- **T02-D4. List visibility.** "Readable by the route campaign's `canon.edit` holders and stewards" is implemented as: route `canon.edit` is always required; a `world.canon.review` holder sees every campaign's delegations, anyone else the route campaign's.
- **T02-D5. Revoke reason.** Required (1–1000 characters) and stored only in the audit row (§2 "Routine").
- **T02-D6. Lifecycle not restricted.** A grant to a draft or archived player character is not refused; the plan states no lifecycle restriction.
- **T02-D7. Documentation counts.** The catalog count (82 → 86) and the adopter counts (129 → 132) were stale or changed and were updated.

**Open items:**
- **T03:** once delegations become an input to authorization, reassess whether grant and revoke must become pre-write access-management routes (as revision 151's delegations are) and whether the authority statement reads them.
- **OD-C13-8:** the portal follow-up for actor-c (no screens in C13).
- **Unchanged:** the table comments still say "not consulted until the P15-C13-S02 cutover" (accurate until T03).
- **Data access:** no development database, owner server or non-test database was used.
- **Not started:** T03.

#### P15-C13-S02-T03 (Sonnet implementation, 2026-12-03): ready for Luna

**T03 and combined S02: ready for Luna; not reviewed or passed.**

**Baseline.** `2ac1e2559ca3d3cef27de947eaa913e87fdd2867`, `docs: record the independent review of P15-C13-S02-T02`.
- At `b85f82c525fa06fe634e01ae99a8aac1069a71e2` (HEAD = origin after `git fetch`), the only pending changes were Luna's §8.5 review and the register row. They were inspected, the documentation checker and `git diff --check` passed, and they were committed unchanged and pushed.
- One implementation session worked in this checkout.

**Commits** (pushed):
1. `cc1013852e5fe6fe1e0b9d8c683a019658d9f343` `feat(authoring): origin records for new campaign player characters`.
2. `2a74e3a81e33744afcb9766a5e5f83606c04b478` `feat(authoring): per-character authoring responsibility`.
3. This records commit.

No migration. No conversion, backfill, inference or manifest.

**What was done.**
- **Origin (commit 1).** `create_character_identity` for a player character resolves the caller's world authority under the scope's world `FOR SHARE`. Without `world.canon.edit` it inserts the origin (route campaign, caller) in the same transaction; a steward records nothing.
- **Rule** (`domain/authoring_responsibility.py`, pure): the OD-C13-2 mapping (`OPERATION_ACTIONS`), the origin set (`ORIGIN_ACTIONS`; `update` only while `draft`), the never-published statuses and `decide_player_character_action` (ALLOW / DENY / HIDDEN). `decide_across` judges several statuses and allows only if every one allows.
  - A player character with an origin and a never-published status: the origin campaign holds the origin set, and stewardship through it holds the rest.
  - Through another campaign it is hidden until submitted; then a world private reader sees it and a world reviewer approves, rejects or publishes it. A delegation is inert.
  - Otherwise: stewardship, or a live delegation to the route campaign covering the action; any live delegation allows the private read.
- **Facts** (`queries/character_authoring.py`): type and origin (immutable), canon status, live delegations; the delete-draft replay uses the origin snapshot its audit row recorded (OD-C13-6).
- **Commands** (`commands/character_authoring.py`): `require_character_action` decides under the character's `FOR UPDATE` lock (`update_character_identity`, every lifecycle action through `_prepare`, `supersede_entity`) and registers `character.authoring.<action>.locked`, judged at the locked and the final status. Routes register `character.authoring.<action>` before the idempotency lookup (PC update; every lifecycle route, beside the unchanged `require_authoring_decisions`), judged at the final status. Refusals: DENY → 403 `world_authority_required`, HIDDEN → the not-found 404.
- **R01 snapshot** (`domain/access.py`): the authoring-subject component reads the live delegations to the plan's campaign (with the operations lookup) and the subject's canon status in the one final statement. `AUTHORITY_READER_TABLES` gains `character.character_authoring_delegations` and `character.authoring_operations`; `REVIEWED_POST_WRITE_TABLES` is unchanged. `Requirement.authoring_subject` (one per plan).
- **Grant and revoke reclassified** (`commands/authoring_delegation_plans.py`, replacing `commands/authoring_delegations.py`): **unkeyed pre-write** plans registered in `R01_UNKEYED_PRE_WRITE_ROUTES`. Locks: authoring prefix; character anchor `FOR UPDATE`; `character.characters` `FOR KEY SHARE`; live delegations `FOR UPDATE` and one operation-lookup row per owed operation (`PerEvidenceRow` INSERT, `PerConfirmedRow` audit), or the named live delegation (`EachLockedRow(complete=True)` UPDATE, `PerEvidence` audit); campaign `FOR KEY SHARE`. Triggers pinned by function-source hash; `UniqueWait` on the live index for both steps, each naming its race test. The R01 manifest classifies them `access_management`.
- **Reads.** `lifecycle_hidden_entity_ids` takes the route campaign (all 16 callers pass it) and applies the per-character visibility to player characters. The lifecycle panel, its replacement candidates and the PC authoring view check the per-character private read (hidden → 404). `resolve_record_authoring` resolves player-character flags per character (`RecordAuthoring.actions`).
- **Docs:** ACCESS_CONTROL (rule, §3ab, final check, adopter count), the identity catalog, ENTITY_LIFECYCLE §3.2a/§3.3, DATABASE_MODEL §7.5, DATABASE_CONVENTIONS §20.3.1 count, ADR 0020 amendment notes.

**Activation inventory (step 4).**

| Route or surface | Reads | Writes | R01 classification and proof |
|---|---|---|---|
| Grant, revoke | delegations (locked), origin no | delegations, audit | Unkeyed pre-write: they write a final-check source, so `finalize` precedes every write. Their requirements (route `canon.edit`, world review, plus edit when needed) read no delegation or origin: a grant never authorizes its own request; a revocation never removes the authority its own final check needs. |
| PC create | world authority | entity, origin | Post-write authoring scope, unchanged: origins are not a snapshot source (immutable; cascade only with the draft). |
| PC update; 9 lifecycle routes on a PC | origin, status, delegations | `core.entities` (reviewed class), revisions, audit | Post-write, unchanged family: they write no delegation. The final snapshot reads delegations fresh (a revocation during the request or before a replay refuses); the subject's status only narrows (`decide_across`), so the request's own write cannot authorize it. |
| Lifecycle GET, replacement candidates, PC authoring GET, character detail, hidden-ID callers | origin, status, delegations | none | Reads; fresh resolution per request. |

**Commands and counts** (per-session or throwaway databases only).

| Run | Result |
|---|---|
| Early targeted run after the core cutover (5 database, 4 unit files) | 263 passed, 3 failed: the three pinned-rule assertions adapted below |
| `test_api_player_character_authoring.py` | 11 passed |
| An attempted run including the whole `tests/unit` directory | Refused by the session's permission policy (no broad unit rerun); not executed |
| Race file, first run | 2 passed, 2 failed (the catalogue check with placeholder hashes); then a missing revoke `UniqueWait`; fixed |
| T02 HTTP file, first run | 14 passed, 6 failed (the plan's step cursor: inserts must precede audits); fixed; then 1 failed (the keyed-receipt test), adapted |
| Cutover file, first runs | 3 failed then 1 (test-side: invalid search parameters, the restore reason, the supersede body); fixed in the test |
| R01 unit registries and A8, first run | 467 passed, 27 failed (counts, shapes, the read helpers' module, A8); fixed or adapted below |
| Compatibility set (S01 §2.3's 27 existing files, including §5's grant, schema-documentation, classification and 153/154 migration tests) | 641 passed, 2 failed: `test_config` (environmental: the local `.env` adds an origin) and `test_gate_arrival_deadline::test_a_nested_session_leaves_its_outer_sessions_hooks_in_place`. **One recorded rerun of the two: both failed again.** Triage: `test_config` is the known environmental failure; the nested-session case is the known intermittent probe of S01 §10 and the C12 records ("passed once and failed once when run alone"), exercising only test-harness GC and session hooks, none of T03's code. No harness repair. |
| Read surfaces using the hidden-ID query (13 API files) | 309 passed |
| Commit 1's tree: origins, A8, PC API, reference classification, scoped roles, S3 | 108 passed; ruff and `mypy src` (313 files) clean |
| **Final tree** (70 files: T03 files, adapted files, every `test_r01_*` unit file, scenario guards, owner gate, compatibility set) | **1,417 passed, 2 failed** (the same two, as above) |
| `ruff format --check`, `ruff check`, `mypy src` (315 files), `uv lock --check`, documentation checker, `git diff --check` | Clean |
| `alembic upgrade head` + `alembic check` on a throwaway database (created and dropped) | Head 154, no drift (the long-standing table-sort `SAWarning` only) |

No local full suite, broad unit rerun or harness change.

**Acceptance.** E1 (T81 in full), E2 (each operation's actions, wired; supersede and delete-draft stewardship only), E3 (revocation: next command, private read, a keyed replay; and a race: an edit queued on the anchor a revocation holds at its final check is refused once it commits), E4 (no revival through archive, restore or a later delegation; withdraw and delete for the origin campaign only; a delegation inert before publication; the creator's loss of `canon.edit`; the private read needs the caller's campaign authority), E5, E7, E8 in `test_character_authoring_cutover.py` (11 cases) and `test_character_authoring_delegation_races.py`; the rule's full matrix in `tests/unit/test_character_authoring_rule.py`. E6: NPC and item-instance tests pass unchanged.

**Probes** (restored byte-identical; SHA-256 compared):
1. `player_character` left in `CAMPAIGN_ORIGINATED_TYPES`: E1 failed (B's GM found Q in the search). Restored `40bab7a0…`.
2. A delegation covering every action: E2 failed (an undelegated archive was allowed). Restored `9822118b…`. Its first attempt stopped on the CRLF anchor before writing anything; rerun.
3. Origin rights kept after publication: E4 failed. Restored `9822118b…`.
4. The final check ignoring the snapshot's live delegations: the keyed replay after revocation was served. Restored `375d4777…`.

**Adaptations** (each with the rule that replaces it):
- `test_scoped_roles_current_surfaces.py`: the campaign-only GM's flags become `(True, True, True, False)` and the test is renamed: ADR §4.4, publication is stewardship.
- `test_world_gate_registry.py`: `CAMPAIGN_ORIGINATED_TYPES == {"item_instance"}`, `PER_CHARACTER_TYPES == {"player_character"}`: ADR §4.6.
- `test_r01_s3_authoring_routes.py`: the deleted-replay case keeps `item_instance`; the `player_character` case becomes a stewardship case (refused once the world role ends): ADR §4.2, §4.9 A-1 (no origin, so stewardship only).
- Outside §4.3's permitted list, required by the step-4 reclassification: `test_character_authoring_delegations.py` (the keyed-receipt test becomes "a key is ignored; idempotent by state") and `test_character_authoring_delegation_races.py` (D3 through the pre-write plan path on a two-connection guarded pool; D5's pause point moved from the idempotency key lock, which an unkeyed route does not take, to the authoring prefix's first statement).
- Registries: deferred-reservation adopters 132 → 130 (`test_r01_e1/e2_route_shape`, `test_r01_o2_structure`; reviewed 134 → 132, authoring scope 77 → 75); `test_r01_pending_routes` access management 37 → 39; `test_r01_pending_call_sites` names `prepare_grant`/`prepare_revoke`; `test_r01_s5e2_unkeyed_registry` adds the two routes; `test_r01_o1_authorization_structure` re-pins `require` (the one-authoring-subject guard); `test_r01_authorization_structure` includes the new component in the reader-table equality and post-write families 159 → 157; `test_r01_c13_route_shape` rewritten for the pre-write shape; A8 rewritten as the reader and writer inventory (§1.2). `test_r01_s3_route_shape` is unchanged (the lifecycle opener keeps `require_authoring_decisions`). No reviewed-table exemption was added; `REVIEWED_POST_WRITE_TABLES` is unchanged.

**Deviations and interpretations** (for Luna):
- **T03-D1.** Grant and revoke became unkeyed pre-write routes; T02's keyed receipts are withdrawn (the C11 delegation precedent).
- **T03-D2.** Origins are not a snapshot source: they are immutable facts captured unlocked at the route and under the character lock in the command (adding them would make PC creation, a post-write route, write a reader table). The subject's `core.entities` canon status is read by the snapshot only to narrow.
- **T03-D3 (interpretation).** A delegation is inert only while the origin rule governs (an originated, never-published character). For a never-published character with **no** origin (a steward's draft), delegations apply, so OD-C13-2's `lifecycle_submit` and `lifecycle_publish` mappings have effect; after the first publication no submit or publish transition exists.
- **T03-D4 (interpretation of ADR §4.4).** Through another campaign, a submitted originated character is visible to a world private reader and a world reviewer may approve, reject or publish it. Withdraw, archive and delete stay with the origin campaign (or stewards acting through it). A draft is hidden: 404 for a caller holding the action's capability, 403 otherwise, exactly as for an unknown id.
- **T03-D5.** On the PC update route an id that is not a player character now gets 403 (no `world.canon.edit`) or 404 (with it), as an unknown id; formerly 404 for all.
- **T03-D6.** The sources, revisions, provenance and review-queue routes, which already require `world.canon.read_private` for every type, are unchanged: player characters there are stewardship-only, narrower than the rule.
- **T03-D7.** Commit 1 carries its own origin test; E1 repeats the origin assertion.

**Open items and limits.**
- Luna: review T03 and combined S02.
- A replay of a non-delete action on a since-deleted player character falls to the strict world capability (only a delete-draft's audit row keeps the origin).
- The table comments of revision 153 still say "stored, not consulted"; correcting them needs a later revision.
- `build_create_campaign_scoped` allows nothing until P15-C14 (OD-C14-1 there); the actor-c portal follow-up (OD-C13-8) remains.
- The C13 PR needs complete CI on its final head plus the four checks CI omits (§5). The development-database reset is a separate owner event.

### 8.4 Independent review of P15-C13-S02-T01 (Codex, 2026-12-03)

**T01 verdict: PASS WITH VERIFICATION LIMITS.** No implementation defect was found in the final tree. Migration 154, draft-deletion behavior, the writer grants, and manifest-removal structure satisfy the reviewed T01 contract. This verdict covers T01 only; it is not owner acceptance, database reset, or authorization to begin T02.

**Graph and initial state.** Baseline `5d10d622200e3739cb20a8b9c944e7d91b3ffb6f` is an ancestor of implementation commit `65c28dfd44200aef1ee57e2233c96730cc22c002`, which is an ancestor of `af5ba77ef7811b076457d4bf77524901cc312674`, which is an ancestor of records/expected HEAD `77d76fafbb3a2f86fed4f0ada32499f706b8bebd`. At review start HEAD and `origin/phase15/completion` both equalled the records SHA and the worktree was clean. The process check found no other process whose command line referenced this checkout; only the inspection shell matched. No review probe or record edit began until that check and the clean-state confirmation were complete.

**Migration, schema and grants.** Revision 154 follows 153 and has one upgrade/downgrade path. Upgrade refuses with SQLSTATE `23000` before dropping anything if the legacy-exception table is nonempty; then removes only the withdrawn exception table/function and disposition lookup, changes the delegation character FK to `ON DELETE RESTRICT`, and grants `app_read_write` only `INSERT` on origins and `INSERT` plus column-level `UPDATE (revoked_by_user_id, revoked_at)` on delegations. It grants nothing to `app_read_only` or `integration_worker`. The downgrade restores the empty 153 exception objects and seeded lookup, original cascade FK and grant state; it leaves delegation and origin rows intact. Metadata, migration `alembic check`, and the 153/154 upgrade, refusal and downgrade path agree. Existing delegation immutability, revocation-pair, live-uniqueness and same-world checks remain in 153 and are covered by the affected schema tests.

**Draft deletion.** Delegations are now `BLOCKING` in the lifecycle registry, including revoked rows, and the RESTRICT FK is the database backstop. The real endpoint returns 409 `entity_referenced` before deletion and leaves the character, delegation, origin and audit state intact. For an otherwise eligible origin-only draft, the command selects only the origin campaign, creator and timestamp, records that snapshot in the deletion result, then deletes the entity and cascades the origin. The route writes the audit row in the same transaction; the integration test verifies the entity and origin are gone and the audit has the exact origin snapshot. A draft without an origin records no origin snapshot. No partial state was observed.

**Manifest removal and deviations.** The removed CLI, loader, operations page and obsolete manifest/diff/support tests are no longer active modules. C6 and the affected structure tests verify their removal and the retained authorization/compatibility modules remain outside those allowlists. The four recorded deviations are accepted: (1) deletion files landed in implementation commit 1, leaving four structure tests failing at that intermediate commit; the final implementation tree passes the affected structure checks, and history rewriting solely for commit organization is not required; (2) the S01 history link now targets the baseline commit's copy of the deleted guide, preserving the historical record; (3) C1 also seeds one origin and delegation at 153 to prove their rows survive the migration unchanged; (4) refusal uses a SQL `DO` block, which keeps the guard within the migration and supports offline execution. None changes the final contract.

**Verification.** Independent focused command: `uv run pytest tests/database/test_fresh_character_authoring_migration.py tests/database/test_character_authoring_draft_deletion.py tests/database/test_character_authoring_responsibility_schema.py tests/database/test_entity_reference_classification.py tests/unit/test_authoring_responsibility_not_consulted.py tests/unit/test_persistence_tables_package.py tests/unit/test_character_public_profile_structure.py tests/unit/test_player_profiles_structure.py tests/unit/test_revelation_discovery_structure.py tests/database/test_role_grants.py::test_application_roles_hold_the_expected_grants_on_every_managed_table tests/database/test_role_grants.py::test_read_only_role_holds_no_write_privilege_on_any_managed_table` — **213 passed, 1 deprecation warning**. `scripts/check_documentation.py` and `git diff --check` passed. The two retained mutation-probe source hashes match their recorded restored values: `src/dnd_ai/commands/entity_lifecycle.py` `6b90d1489fdc06f96f8aea8aafc926a792ed1e4aeb68125d313ffb931b99dd84`; revision 154 `43f3772f5fbb1b741d5bd61e45d93aa9ada6ea4b9fc3d7fa1308c7ffc5e73cd0`.

The implementation-reported 273-test and 340-test runs are retained as implementation evidence, not independent review. The unchanged S01 compatibility evidence is reused; the 11-database/3-unit 340-test compatibility set was not rerun in this review. No full suite, broad unit rerun or harness work was performed. No non-test database was used. Commit 1's intermediate structure failures remain an explicit history limitation, not a final-tree finding.

**T02 gate.** T02 remains stopped until this review record and the register update are committed. Its baseline is the commit that preserves this review. No T02/T03 work, database reset, PR, deployment or acceptance is authorized by this review.

### 8.5 Independent review of P15-C13-S02-T02 (Codex, 2026-12-03)

**T02 verdict: PASS WITH VERIFICATION LIMITS.** No concrete defect was found in the reviewed implementation. Grant, revoke and list routes satisfy the approved storage-only delegation contract, including operation-specific authority, route-campaign authority, target boundaries, keyed replay and audit behavior. T01's pass carries forward; no T01 regression was found. This is not T03 authorization, owner acceptance or deployment approval.

**Graph and initial state.** Baseline `1376143f4e17b57882e747335acff2e04f351d9f` is an ancestor of implementation `e4db68a58c43e270bb8ec7dbfaadb5d0dc5c1619`, which is an ancestor of records/expected HEAD `b85f82c525fa06fe634e01ae99a8aac1069a71e2`. HEAD and `origin/phase15/completion` agreed at the expected SHA. The starting worktree was clean. A process check found no other active implementation session modifying this checkout; review used one session. No implementation changes were made.

**Authority, precedence and target boundaries.** Every route requires route-campaign `canon.edit`. Grant and revoke register world requirements before idempotency lookup; grant operations require world review, with world edit additionally required for identity edit, lifecycle submit and campaign-scoped build creation. The command resolves world authority before target lookup, holds the R01 authoring prefix before entity/delegation locks, and checks that the target is a player character in the same world and receiving campaign. Unknown and cross-world targets share the approved not-found behavior; NPC and invalid target cases retain their distinct validation response after authority. The command serializes grants and revokes through the character anchor and retained delegation rows, rechecks authority after lock waits and performs a final authorization check before committing writes.

**Grant/revoke, receipts and history.** The live uniqueness rule and anchor lock make concurrent duplicate grants converge on one live grant; an already-live grant is a no-op. Revocation preserves the row, records the actor and audit reason once, and is a no-op after the first revocation. Regrant after revocation creates a new history row. Grant/revoke audit records carry the acting user and reason; revocation reason is audit-only and is not included in the row or receipt. Receipts disclose only the authorized grant data and use keyed replay. Required authority is registered before replay lookup and `plan.finalize` rechecks it when an existing receipt is returned. Existing R01 replay controls for authority expiry and idempotency-lock waits passed; the new route's replay registration and successful replay were also checked. No receipt contains a reason.

**List scope and private metadata.** Listing always requires route-campaign `canon.edit`. Campaign authority is filtered to that route campaign. A world-review holder with the route capability can list all campaigns in the world. This agrees with the approved two-key/private-read boundary in ADR 0020 and the actual closed role capability map: review roles also have private-read, while private-read alone does not grant world review. The response includes grant reason and revocation actor/time, but not a revocation reason; the grant reason is classified GM-only. Player and invalid target cases are refused. The dedicated route tests verify campaign filtering and reviewer world scope. No broader list visibility is introduced by a role outside the approved capability mapping.

**Lifecycle and cutover boundary.** Delegations remain storage-only in T02: no origin read/write or authorization-reader registration was introduced. Accordingly, post-write finalization is valid in this task because delegation writes cannot change any current authorization result; it must not be carried into a cutover without a new proof. Before T03 activates delegations as authority readers, T03 must register the table in the authority-source registry, define its exact operation and campaign semantics, and reclassify or separately prove every post-write route. Final checks must not let a just-created grant authorize the same request. Any delegation-based revocation path must define self-revocation and final-check behavior so a caller cannot revoke the authority needed to pass its own final check or leave a write accepted on stale authority. T03 must also enforce the approved pre-first-publication rule: an origin remains limited to its origin campaign; a stored delegation is inert for a draft and cannot supersede that rule; after publication, lifecycle eligibility and current route-campaign authority apply; revocation never restores origin authority. Archived targets may be stored in T02 but their actions must obey the cutover lifecycle policy. These are explicit T03 activation gates, not current T02 defects.

**Deviation dispositions.** T02-D1 (anchor lock follows the R01 prefix) is accepted: this preserves the established lock order while serializing per-character delegation state. T02-D2 (keyed optional post-write authoring-scope family) is accepted only for storage-only T02, subject to the mandatory T03 reclassification/proof above. T02-D3 (dedicated route-shape test) is accepted: it retains the shared shape guarantees for the excluded grant-prefixed commands and additionally verifies requirements are registered before idempotency. T02-D4 (world-review list scope) is accepted on the approved ADR capability boundary and tested route filtering, not merely on implementation documentation. T02-D5 (required revocation reason retained only in audit) is accepted and preserves audit history without receipt disclosure. T02-D6 (no lifecycle restriction on stored delegation rows) is accepted only while those rows are not authority inputs; T03 must enforce publication and lifecycle semantics before activation. T02-D7 (updated operation/adopter counts) is a documentation bookkeeping adaptation; the recorded operation-family and adopter counts match the implementation record. Registry adaptations are accepted within this same storage-only scope; none grants a new database privilege or changes authorization.

**Verification.** Independently run focused routes/races/shape/storage-only tests: `uv run pytest tests/database/test_character_authoring_delegations.py tests/database/test_character_authoring_delegation_races.py tests/unit/test_r01_c13_route_shape.py tests/unit/test_authoring_responsibility_not_consulted.py` — **31 passed, 1 deprecation warning**. Reused R01 replay controls: `uv run pytest 'tests/database/test_r01_s3_authoring_routes.py::test_a_replay_and_a_fresh_request_are_refused_once_the_required_world_role_is_gone[lifecycle_submit-editor]' 'tests/database/test_r01_s3_authoring_routes.py::test_a_lapse_during_a_replays_key_lock_wait_refuses_it_and_returns_nothing_from_the_receipt[lifecycle_submit]' 'tests/database/test_r01_s3_authoring_routes.py::test_a_write_and_its_replay_are_observed_separately_per_route[lifecycle_submit]'` — **3 passed, 1 warning**. An initial attempt used a nonexistent node selector and collected no tests; the corrected exact selectors above passed. Structural, migration/grant and compatibility evidence from the unchanged T01 range was reused. No local full suite, broad unit rerun, harness work, development database or owner data was used. The GET reviewer-without-route-capability denial is supported by the shared `_Access` dependency used by GET and POST and the route authorization matrix; no separate GET-only denial probe was run. The new route's successful replay and registration order were checked, while authority-loss and key-lock-wait replay refusal were reused from R01 controls rather than repeated for every new route.

**T03 gate.** T03 remains stopped until this review and register entry are committed. Its baseline is the commit preserving these records. The activation changes listed above are mandatory before delegations become authority inputs. No database reset, owner-data run, PR, deployment or acceptance is authorized.

### 8.6 Independent review of P15-C13-S02-T03 and combined S02 (Codex, 2026-12-03)

**T03 verdict: CHANGES REQUIRED. Combined S02 verdict: CHANGES REQUIRED.** T01 and T02 passes carry forward; no regression to their reviewed migration, grants, deletion guard, delegation storage, or route authority was found. T03 does not meet the approved end-to-end contract because grant/revoke retries no longer preserve keyed receipts, and delegated private-read coverage is incomplete and lacks a final authorization check at disclosure. These findings require correction before S02 integration. This is not owner acceptance or deployment approval.

**Graph and initial state.** Baseline `2ac1e2559ca3d3cef27de947eaa913e87fdd2867` is an ancestor of implementation `cc1013852e5fe6fe1e0b9d8c683a019658d9f343`, which is an ancestor of `2a74e3a81e33744afcb9766a5e5f83606c04b478`, which is an ancestor of records/expected HEAD `cf13c9a9e1eacdf310e072c5b6c254f90fe97de4`. HEAD equalled `origin/phase15/completion`; the starting worktree was clean. The process check found no other process modifying this checkout; review used one active session. No implementation files were changed.

**F-1 — grant/revoke keyed receipt contract withdrawn (6/10, Medium; CHANGES REQUIRED for T03).** T03 correctly reclassifies both writers as pre-write because the R01 final snapshot reads the delegation table; the reader inventory and route-classification checks pass. The implementation also removes the previously supported keyed receipt and silently ignores `Idempotency-Key`. Those are separable choices: R01 has keyed pre-write plans, so moving `finalize` before writes does not itself require removing replay. A credible sequence is: a grant with key K commits but its response is lost; another steward revokes that row; the caller retries the same request with K. The current route ignores K and creates a new live row plus a new audit event, restoring access instead of returning the original receipt. State-based no-op is safe only while state has not changed; it is not equivalent to the approved T02 keyed replay/conflict contract. The C11 pattern alone does not reconcile this route's prior keyed API contract or this retry consequence. Atomicity itself remains intact: business rows and audits share the request transaction, and a failure rolls them back. Score: exposure 1 (authorized API use; no portal writer is admitted), impact 3 (unexpected restoration of a privileged delegation), triggerability 1 (ambiguous response followed by an intervening revoke), detection/recovery 1 (the retry can silently succeed and requires a later access review to detect), blast radius 0 (one character/campaign). Keep the route pre-write, restore keyed reservation/replay and same-key/different-body conflict behavior, and retain final authorization before returning a receipt. Revoke's already-revoked no-op and audit transaction behavior otherwise pass.

**F-2 — delegated private-read coverage is narrower than the approved per-character rule (5/10, Medium; CHANGES REQUIRED for T03).** The owner-approved OD-C13-2 and §2 clarification grant private read to any live delegation when the caller has current route-campaign authority. The character authoring view, lifecycle panel and per-character eligibility use `character_allowed_actions`, but revisions/compare and entity provenance still use `_PrivateRead`, which requires world `world.canon.read_private`; a campaign with `canon.edit` and a live delegation but no world role is refused. Those endpoints expose per-character private history/provenance, unlike the world-wide sources index or unfiltered review queue. The broad sources listing and global review queue must remain behind world private-read authority unless separately narrowed and filtered; do not turn a per-character grant into world-wide source/queue visibility. The current blanket T03-D6 adaptation does not implement the promised row-scoped access for revisions and provenance. Score: exposure 1 (delegated API caller), impact 2 (promised review/history workflow is blocked), triggerability 2 (routine GET), detection/recovery 0 (visible refusal), blast radius 0 (the delegated character). No separate delegate-specific revisions/provenance HTTP case exists in the retained suite; this is confirmed by the route dependencies and data scopes.

**F-3 — character private-read authorization is not final at disclosure (6/10, Medium; CHANGES REQUIRED for T03).** The owner clarification requires current campaign authority and the R01 final check. `require_character_private_read` first loads character origin/status, then resolves world authority and live delegations in separate statements, while the route campaign capability was resolved earlier by the dependency; the handler loads the private view, lifecycle panel, or detail afterward. There is no shared final snapshot, lock, or final authorization read tied to that disclosure. Unlike `read_authority_snapshot`, which reads declared inputs in one statement and raises unless the transaction isolation reported by that statement is `read committed`, these read handlers do not invoke the snapshot resolver. Under the request's READ COMMITTED behavior, a revocation, route-authority lapse, or first publication can commit after the access check and before the protected data query. In the publication race, an origin caller can pass using pre-publication origin rights and then read the definition after publication has ended those rights; in the delegation race, a revoked delegate can receive the private data after the revoke commits. Score: exposure 1 (authenticated, scoped API read), impact 3 (private character information after its approved authority ended), triggerability 1 (requires a concurrent change in the check-to-read window), detection/recovery 1 (the disclosure is not rolled back or surfaced as an error), blast radius 0 (one character/request). The focused tests verify refusal after a completed revocation but do not establish this concurrent ordering. Bind the decision to the protected read's final authorization instant, including route campaign/account/membership and origin/status/delegation state.

**T03-D1–D7 and adaptations.** D1 is **partially accepted**: pre-write classification is required and verified, but withdrawal of keyed receipts is rejected for F-1; the C11 precedent does not establish equivalence or safe retry for this API. D2 is accepted: origin is immutable while the character exists, is captured by the command under the entity anchor, and need not become an R01 snapshot reader; status and live delegations are read in the final authority statement. Creation writes the origin, subtype and entity in one transaction, and the world lock serializes origin choice against a world-role change. D3 is accepted with its stated boundary: an origin rule controls a never-published originated character; delegations cannot bypass §4.4 publication stewardship or reveal another campaign's draft. A never-published steward-created character with no origin follows delegation mapping. D4's draft hiding and submitted-review behavior are consistent with §4.4 and the role mapping. Its sentence grouping withdraw, archive and delete as origin-campaign actions is inaccurate: OD-C13-7 grants origin only `return_to_draft` and `delete_draft`; archive is stewardship-only. D5's non-PC/unknown response distinction is accepted: an unprivileged caller receives the same 403, and a steward receives the same not-found response. D6 is **not accepted as written**: retain global world-private restrictions for the unfiltered sources list and review queue, but implement the approved per-character rule for revisions/compare and provenance, with final authorization at disclosure (F-2/F-3). D7's duplicate origin assertion is harmless and accepted. The reader inventory, post-write disjointness checks, route shapes and unkeyed registry are internally consistent; the latter proves classification, not preservation of API retry semantics.

**Origin, operation mapping and lifecycle.** `decide_player_character_action` implements the closed operation map, and `decide_across` permits only actions allowed at both the locked and final statuses. Origin `return_to_draft` and `delete_draft` are present before first publication; archive/restore, supersede and publication are not origin rights. Origin rights never return once status is `canon`. A live delegation is inert while an origin governs, so a delegated `lifecycle_publish` cannot publish an originated pending character contrary to §4.4; a reviewer acting through stewardship publishes after submission. Post-publication delegations govern their mapped operations. Character-anchor locking serializes identity, lifecycle, grant and revoke writers; the locked facts and final subject snapshot prevent a request from authorizing itself or relying on revoked delegation after a wait. The deletion replay uses actor-, world- and command-bound audit origin evidence, still requires current campaign authority, performs no new effects, and permits the origin exception only for the original campaign; steward-created/deleted records retain world-capability fallback. NPC and item-instance paths are unchanged.

**Stale contract text.** The implementation record's E2 sentence that `delete_draft` is always steward-only contradicted OD-C13-7. The active §4.3 E2 criterion is corrected above; the former wording remains visible in the T03 implementation record and is preserved here as review history. D4's archive wording is likewise adjudicated above. Revision 153's "stored, not consulted" comments are stale following this cutover and are a documentation follow-up; they did not alter observed behavior.

**Verification and limits.** Focused route, cutover, lifecycle, private-read surface, replay, delegation race and unchanged NPC/concurrency tests: **185 passed, 1 deprecation warning**. Exact run: `uv run pytest tests/database/test_character_authoring_cutover.py tests/database/test_character_authoring_delegations.py tests/database/test_character_authoring_delegation_races.py tests/database/test_api_player_character_authoring.py tests/database/test_api_entity_lifecycle.py tests/database/test_entity_lifecycle_commands.py tests/database/test_api_sources.py tests/database/test_api_review_queue.py tests/database/test_entity_revisions.py tests/unit/test_character_authoring_rule.py tests/unit/test_r01_c13_route_shape.py tests/unit/test_authoring_responsibility_not_consulted.py`. NPC and player-character concurrency checks: **31 passed, 1 warning** (`test_api_npc_authoring.py`, `test_player_character_concurrency.py`). R01 route-classification/reader-inventory checks: **75 passed** (`test_r01_authorization_structure.py`, `test_r01_o1_authorization_structure.py`, `test_r01_pending_routes.py`, `test_r01_pending_call_sites.py`, `test_r01_s5e2_unkeyed_registry.py`, `test_world_gate_registry.py`, `test_r01_e1_route_shape.py`, `test_r01_e2_route_shape.py`). T01 migration/grant/schema evidence and other unchanged compatibility checks are reused. No full suite, broad unit rerun, harness repair or non-test database access occurred.

The implementation reported two compatibility failures and a rerun in which **both recurred**: `tests/unit/test_config.py` (local environment adds an origin) and `test_gate_arrival_deadline::test_a_nested_session_leaves_its_outer_sessions_hooks_in_place`. They remain separate unresolved evidence. The nested-session failure is not attributed as unrelated or explained by this review; neither test was rerun here. The focused tests do not exercise a controlled check-to-disclosure race or the intervening-revoke same-key grant retry. Those limits do not erase the contract/code evidence for F-1 and F-3.

**Combined S02 disposition.** T01 and T02 pass with their existing verification limits. T03 is CHANGES REQUIRED for F-1 through F-3, so combined S02 is CHANGES REQUIRED. Keep PR, deployment, reset and acceptance stopped until corrections receive their own review and records. No implementation correction was made in this review.

### 8.7 Corrections of the T03 review findings (Sonnet, 2026-12-03): pending independent confirmation

**Status.** F-1, F-2 and F-3 are **corrected, pending Luna's confirmation**. Their findings, scores (F-1 6/10, F-2 5/10, F-3 6/10) and the §8.6 verdicts stand: **T03 and combined S02 remain CHANGES REQUIRED** until Luna confirms. The T01 and T02 passes carry forward.

**Baseline and commits** (pushed; HEAD = origin verified before each):
- Correction baseline `106bc2c99d750a0e74bcf5acede022f7e260415e` `docs: record the independent review of P15-C13-S02-T03`. At `cf13c9a9e1eacdf310e072c5b6c254f90fe97de4` the only pending changes were Luna's §8.6 record, its correction of the §4.3 E2 criterion and the register row. They were committed unchanged after the documentation checker and `git diff --check`.
- F-1: `4543880b3f217994385b0d00ac7500535fb44942` `fix(authoring): keep keyed receipts for authoring-delegation grant and revoke`.
- F-2 and F-3, which share one read implementation: `996c51e56b268db7e52e4933025493629764b3d5` `fix(authoring): one-statement per-character private reads`.
- This records commit.

No migration or schema change. Only per-session and throwaway test databases were used.

**F-1 correction.** Grant and revoke stay **pre-write**, and are now **keyed-optional** (`R01_KEYED_PRE_WRITE_ROUTES`, `GRANT_DECLARATIONS`/`REVOKE_DECLARATIONS`).
- **Declarations.** The reserved declaration is the T03 declaration plus the reservation row lock and the `Exactly(1)` receipt step. The unkeyed declaration is unchanged.
- **Requirements first.** The handler registers every authority requirement (`require_authoring_decisions`: campaign `canon.edit`, `world.canon.review`, plus `world.canon.edit` when needed) **before** the key is reserved.
- **Reservation.** It then defers the reservation's campaign foreign key, reserves and binds the outcome (the S5-E1 helper).
- **Replay.** A replay is finalized, so it is judged against the caller's current authority at a fresh instant. It then returns the stored receipt **before any lock or effect**.
- **Reserved request.** The receipt keeps T02's minimal body: `replay_body` plus the validated operation codes. The same key with another body is the existing idempotency conflict.

**F-2 correction.**
- **Per-character surfaces.** The revisions, compare and provenance routes now require campaign `canon.edit` at the route. For a player character they use the per-character private read (below); any other record still needs `world.canon.read_private` (403), now checked in the handler.
- **Stays world-scoped:** the unfiltered sources index and review queue (`world.canon.read_private`), and a player character's replacement candidates, which list other records (see C-2).
- **Non-disclosure.** A refused read answers as an unknown id would for that caller. A caller without world private read gets 403 `world_authority_required` for both a hidden player character and an unknown id; a holder gets 404 for both.

**F-3 correction.**
- **One gated statement.** `queries/character_private_read.gated_private_read` runs one statement:
  - the R01 authority statement (`build_authority_statement`: the caller's access to the route campaign, world authority, live delegations to the campaign and canon status) as a materialized CTE;
  - the character's origin;
  - every protected part of the surface.
- **Disclosure.** The parts are returned only when that statement's own snapshot allows the private read (`decide_player_character_action`, `READ_PRIVATE`, with the snapshot's campaign `canon.edit`).
- **Surfaces.** Lifecycle panel (head row), authoring view (head row), revisions (head and rows), compare (head, rows and both authored snapshots), provenance (head, links, transitions, replaced).
- **Later statements.** Statements a surface runs after the gated statement read only the action previews' precondition reasons and other records' references.
- **Shared SQL.** The content SQL is shared with the world-scoped path (`Part`/`run_parts`), so other records keep identical queries.
- **Removed:** the separate check-then-read helper `require_character_private_read`.

**Regressions, demonstrated against the pre-correction source** (each pre-correction file temporarily restored from the baseline, then restored byte-identically; SHA-256 compared):

| Test | Pre-correction | Corrected |
|---|---|---|
| F-1 regression: grant under K, another steward revokes, retry K returns the original receipt, no new delegation or audit row | failed (the retry re-granted) | passes |
| T02's restored keyed-receipt test (replay, conflict, revoke receipt) | failed | passes |
| A replay by a caller whose world role ended is refused, and no receipt leaks | passed (a control: the unkeyed baseline refused any fresh call) | passes |
| F-2: a live delegation plus campaign authority reads revisions, compare and provenance; B isolated; refused after revocation | failed (403) | passes |
| F-2: the origin campaign reads history until first publication | failed (403) | passes |
| F-2: world isolation and non-disclosure; sources and review queue stay world-scoped | passed (controls) | passes |
| F-3: revocation committed before the disclosing statement → 404 | failed (200: disclosed after the revocation) | passes |
| F-3: first publication committed before it ends origin access → 404 | failed (200) | passes |
| F-3: unchanged authority, delegation and origin (controls) | passed | passes |
| F-3: a revocation committed after the disclosing statement does not retract the read | failed (404: on the old code the gated point was its separate check) | passes |

**Omission probes** (restored byte-identically; hashes compared):
1. Grant key omitted (no reservation, so no replay): the F-1 regression failed (re-grant). Restored `6f6fa97e…`.
2. Pre-reservation authority registration omitted: the replay leaked the stored 201 receipt to a caller whose world role had ended. Restored `6f6fa97e…`.
3. Disclosure gate omitted: both F-3 "before" races and the F-2 delegation case failed. Restored `3d258533…`.

**Verification.**
- **Correction tree** (55 files: the delegation, race, private-read, private-read race, cutover and origin files; lifecycle, sources, review queue, revisions, PC and NPC authoring; PC concurrency; S3 routes; scoped roles; owner gate; scenario guards; every `test_r01_*` unit file; A8, world-gate, rule and route-registry unit files; every test file naming the refactored queries or routes): **860 passed**.
- **F-1 commit's own tree:** 541 passed (delegations, races, cutover, R01 units, A8, world gate).
- **Static and lock checks:** `ruff format --check`, `ruff check`, `mypy src` (316 files), `uv lock --check`, documentation checker and `git diff --check` clean.
- **Manifest:** the R01 manifest was regenerated; F-2/F-3 left it unchanged.
- **Not run:** no local full suite, broad unit rerun or harness change. The known `test_config` and nested-session failures were not rerun.

**Development failures** (kept separate):
- The first registry run after F-1 had 10 failures (pins of the unkeyed classification, the keyed adopters and registries, A8 and the world gate), all adapted below.
- After F-1, D3 failed deterministically: a keyed route's plan must be bound (`bind_unkeyed`) before it locks.
- Test-side fixes: a wrong table name in the new replay test; the CRLF anchors of the probe script.

**Adaptations** (each with its rule):
- `test_r01_c13_route_shape.py`: rewritten for the keyed-optional pre-write shape (F-1).
- `test_r01_s5c_no_route_opt_in.py`: adds the reviewed `ReservationDeclarations` adopter.
- `test_r01_s5d_route_shape.py` and `test_r01_s5e1_route_shape.py`: add the two routes to the keyed registry.
- `test_r01_s5e2_unkeyed_registry.py`: returns to its pre-T03 set and asserts the routes are absent.
- `test_character_authoring_delegation_races.py`: D3's direct plan path binds the unkeyed declaration first; the catalogue check also covers both reserved declarations.
- `test_character_authoring_delegations.py`: T02's keyed-receipt test restored verbatim; T03's "a key is ignored" test replaced by the two F-1 regressions and an unkeyed state-idempotency case.
- `test_world_gate_registry.py`: revisions, compare and provenance leave the dependency-gated set (F-2); they stay gated in the handler for other records.
- A8: adds `queries/character_private_read.py` as an origin reader.

**Deviations** (for Luna):
- **C-1.** The lifecycle panel's and authoring view's action previews (precondition reasons) and the origin location reference are read after the gated statement. They are derived from records other than the character's private fields.
- **C-2.** A player character's replacement candidates (other records, used only by steward-only supersede) now need `world.canon.read_private`, narrower than T03.
- **C-3.** The per-character portal eligibility flags and the hidden-ID visibility of character detail and lists remain separate previews and visibility reads, not protected private-side disclosure; they are unchanged.

**Open items.**
- Luna: bounded re-review recorded in §8.8; F-1/F-2 pass and F-3 remains open as recorded there.
- Carried forward from §8.6: the stale revision-153 table comments, and the actor-c portal follow-up.

<a id="c13-s02-t03-rereview"></a>

### 8.8 Bounded re-review of T03 corrections F-1-F-3 (Codex, 2026-12-03)

**Review basis.** Baseline `106bc2c99d750a0e74bcf5acede022f7e260415e`; F-1 `4543880b3f217994385b0d00ac7500535fb44942`; F-2/F-3 `996c51e56b268db7e52e4933025493629764b3d5`; records HEAD `59ada87213093e19692e3d222f7c9467d56a1b22`. All commits are in order on `phase15/completion`; at review start HEAD equaled origin and the worktree was clean. T01 and T02 passes carry forward. Historical F-1/F-2/F-3 scores remain **6/10, 5/10 and 6/10**; §8.6–§8.7 preserve the initial findings and correction history.

**Verdict: T03 CHANGES REQUIRED; combined S02 CHANGES REQUIRED.** F-1 and F-2 are corrected and pass this bounded re-review. F-3's one-statement implementation works on the explicitly gated private-content surfaces, but two other disclosure paths remain outside it and fail the approved per-character visibility contract. They are concrete residuals under F-3; the original score remains 6/10. The 860-test set is reused implementation evidence, not independently rerun.

**F-1 — corrected (6/10 historical score).** Grant/revoke remain pre-write and keyed-optional. Requirements register before reservation; same-key replay finalizes under current authority and returns the original receipt before locks or effects. A controlled regression grants with K, another steward revokes, and retry K returns the original receipt without restoring access or adding row/audit effects. Lost-authority replay refuses without disclosing the receipt. Same-key/different-body conflict, keyed revoke replay and unkeyed state-idempotency pass. Targeted delegation/replay tests and route-shape guards passed.

**F-2 — corrected (5/10 historical score).** Revisions, compare and provenance use the per-character rule with route-campaign `canon.edit`, live same-world delegation or eligible origin rights as specified, and current world authority. Scope is bound to the same character; origin access ends at first publication. Refusals remain non-disclosing. Replacement candidates remain world-private because they enumerate other records; `supersede` still requires stewardship (`world.canon.review`), so the read confers no write authority. Sources index and review queue retain their world-scoped rule. Targeted private-read, history, provenance and scope tests passed.

**F-3 — not fully corrected (6/10 historical score; remains blocking).** `gated_private_read` correctly combines the authority snapshot, origin/status and protected parts for the authoring view, lifecycle panel, revisions, compare and provenance. Controlled checks confirm revocation/publication committed before that statement refuses, while a change committed after it does not retroactively invalidate the response. This is a bounded READ COMMITTED statement-visibility guarantee, not proof that no transaction started or ended.

Two residual paths contradict the broad F-3 coverage claim:

1. **C-1: linked origin-location metadata leaks through the authoring response.** The gated PC read is followed by `_reference` for the linked location. A controlled throwaway-database probe created a draft location and a steward-owned draft PC referencing it, then read the PC as a campaign-B delegate lacking world-private-read authority. The location detail endpoint returned 404, but the PC authoring response included the location ID, canonical name and draft status. This is independently protected data, not harmless because it belongs to another record. Action-preview reasons are also not categorically exempt; fields derived from protected referenced state must be gated or omitted. The probe observed one linked record's name/status, not its body.
2. **C-3: hidden-ID visibility can go stale before list content is disclosed.** `lifecycle_hidden_entity_ids` reads origin/status/delegation separately from consumers' subsequent entity-content query. In a controlled race, a live delegated draft passed the helper; revocation committed before the `search_world_entities` content statement; the response still returned the private draft card. The hidden-ID set is a disclosure gate, not a harmless preview. The same helper pattern is used by detail/list/count paths; every consumer returning protected PC identity/content must make the visibility decision coherent with returned data. Per-character portal eligibility flags remain advisory previews; commands still authorize writes independently.

The pre-correction probes retain their original before/after pause boundaries. Corrected race tests gate at the actual private-content statement, so their post-statement revocation control establishes the statement boundary only for those named surfaces; it does not establish coherence for helper-filtered list/detail queries. The two residual probes used separate helper/content boundaries and intentionally asserted the observed disclosures. They were temporary, removed after the run, and were not part of the 860 set.

**C-2 disposition: accepted with scope distinction.** Replacement candidates disclose other records and stay under world-private-read. Supersede remains stewardship-only and command-authorized. This matches the approved mutation contract; no broader per-character list privilege is implied.

**Verification.** Focused set: 73 passed across delegation/replay, private-read/lifecycle/race and affected R01 route-shape/classification guards (one Starlette deprecation warning). Two temporary throwaway-database discriminating probes passed their intentional leak assertions for C-1 and C-3; this is evidence of residual defects, not a passing security result. No full suite, broad unit rerun, harness work or known-failure rerun. Reused the recorded 860-test set. The reported `test_config` and nested-session failures remain separate unresolved evidence; neither was rerun and no cause is attributed. No development or owner database was accessed.

**Required before T03 can pass.** Gate every linked-record field/reason disclosed to a delegated private reader under that record's applicable visibility policy. Replace separate hidden-ID authorization followed by protected-content reads with a coherent per-statement disclosure decision on every affected PC detail/list/count surface, while preserving world-scoped behavior for other records. Add omission/race controls at each actual disclosure boundary. No implementation was changed in this review.

### 8.9 Completion of the F-3 correction: C-1 and C-3 (Sonnet, 2026-12-03): pending independent confirmation

**Status.** F-1 and F-2 stay **corrected and confirmed** (§8.8). **F-3 (6/10) is corrected, pending Luna's confirmation**: both reproduced paths (C-1, C-3) and the consumer inventory below are addressed, with the deviations listed. **T03 and combined S02 remain CHANGES REQUIRED** until Luna confirms. The T01 and T02 passes carry forward; §8.6–§8.8 are unchanged.

**Baseline and commits** (pushed; HEAD = origin verified before each):
- Correction baseline `71fa89c29bf4e9254d9964ab32822abca147349a` `docs: record the bounded re-review of the P15-C13-S02-T03 corrections`. At `59ada87213093e19692e3d222f7c9467d56a1b22` the only pending changes were Luna's §8.8 record (and its §8.7 open-item edit) and the register row. They were committed unchanged after the documentation checker and `git diff --check`.
- Implementation `26f6fa66064947aa1a6ada9dcc78e2fdff457142` `fix(authoring): decide player-character visibility inside the disclosing statement`.
- This records commit.

No migration or schema change; only per-session and throwaway test databases.

**C-1 correction (linked metadata).** The PC authoring view's and lifecycle panel's gated statements also read the character's origin location, with a `hidden` flag from that location's own reference visibility.
- **One rule.** The flag uses `reference_hidden_sql`: the `lifecycle_hidden_entity_ids` rule for world definitions, with the viewer's campaign capability and world private read taken from the statement's own authority CTE.
- **Grant denies.** The location's `campaign.view` resource-grant deny is checked on the same statement's snapshot.
- **Hidden location.** A hidden location yields no `origin` (no id, name or status). The publish preview is omitted, because its block reason (`reference_not_published`) is derived from the location's state.
- **Controls.** A steward and a reader of a published location keep the link.

**C-3 correction (visibility and content coherence).** `queries/pc_visibility.py` is a SQL boolean that a disclosing statement embeds.
- **Viewer.** Campaign capability and world private read come from the established authority statement (`build_authority_statement`), embedded as uncorrelated subqueries.
- **Row.** Origin, canon and lifecycle status, and live delegations come from correlated subqueries.
- **One text.** The rule text (`character_ok_sql`, `hidden_sql`) is shared with `lifecycle_hidden_entity_ids`, now refactored onto it.
- **One policy.** The world role sets are derived from `capabilities_for_roles`/`capabilities_for_system_roles`; `tests/unit/test_pc_visibility_policy.py` pins exact equivalence over every role combination.
- **Ordering.** No lock and no checker change; READ COMMITTED statement ordering is kept. A precomputed hidden-ID set can still add hiding but never authorizes a player character on its own.

**Consumer inventory** (every `lifecycle_hidden_entity_ids` use and every equivalent split check reached by the new PC rule):

| Consumer | Player characters? | Classification | Correction |
|---|---|---|---|
| World search cards (`search_world_entities`) | yes | disclosure | gate in the content statement |
| World search counts (`count_world_entities`) | yes | disclosure (count) | gate in the count statement |
| Discovery fragment (`_entity_discoverable_expr`): `discoverable_entity_ids`, relationship list, character relationship list | yes | disclosure | gate in the same statement |
| Event detail participants (`get_event_view`) | yes | disclosure | gate in the participant statement |
| Event explanation character names, session travel names | yes | disclosure: checked first, names read afterwards | names come from the gated statement (`discoverable_entity_names`) |
| Organization member names (reader), party roster names (reader and controller branches) | yes | disclosure: content first, decision afterwards | names come from the gated statement (`discoverable_entity_names` / `gated_entity_names`) |
| Encounter participants, relationship detail, knowledge related-id redaction, detail encounter reader | yes (as ids or the record's own labels) | disclosure: content first, gated decision last | the gated statement re-reads and validates every disclosed id (D-1) |
| Character detail and its parties, relationships, inventory and sheet routes | yes | disclosure: early check, then content | early check kept for refusal precedence, plus one gated statement immediately before each response (`_confirm_visible_character`; D-2) |
| Knowledge subject summaries | yes | disclosure: checked first, summaries read afterwards | one gated re-decision after the summaries are read; subjects no longer discoverable are dropped (D-2) |
| Session member roster | yes | not affected: used only for callers without `canon.edit`, who see published characters only, and publication never reverses | unchanged |
| `world_canon` search (no campaign) | yes | not affected: no campaign, so no unpublished PC shows; the decision depends on no authority | unchanged (gate bound off) |
| Dungeon, area, quest, knowledge-item, organization and religion id checks; campaign clock (events); location, religion, organization and item detail views (no character disclosed) | no | not affected by the PC rule | unchanged |
| Per-character portal eligibility flags | n/a | advisory preview; commands re-authorize | unchanged |

**Regressions, demonstrated against the pre-correction source.** Each changed file was temporarily replaced by its `71fa89c2` version, then restored byte-identically with SHA-256 compared (14 files):
- **Failed on the old code, pass now:**
  - C-1: the delegated reader received the draft location's id, name and status;
  - C-3: a delegation revoked before the search statement left the draft card in the response;
  - C-3: a delegation revoked before the count statement left the count at 1 (expected 0);
  - C-3: a delegation revoked before the detail content returned 200 (expected 404);
  - C-3: a submitted originated draft returned to draft before the search statement still showed its card to another campaign's world reviewer.
- **Controls, pass on both:**
  - unchanged authority (card, count and detail);
  - first publication committed before the search statement (the card stays visible);
  - a revocation committed after the detail's disclosing statement does not retract the response;
  - C-1 controls: a steward, and a published location for the delegate;
  - the F-2 tests.

**Omission probes** (restored byte-identically; hashes compared):
1. Search/count gate removed: the three search and count races failed. Restored `cb223f2c…`.
2. The detail's final decision removed: the detail race failed (200). Restored `e20b6103…`.
3. The linked location's own rule removed: the C-1 regression failed. Restored `1cc1e9cd…`.

**Verification.**
- **Corrected tree:** 993 passed. The set covers:
  - the C-3 visibility races (7), the F-2 and C-1 private reads (6) and the F-3 private-read races (5);
  - the cutover and delegation files (F-1/F-2 smoke);
  - every API surface consuming the changed queries: characters, events, event explanations, knowledge and knowledge browse, organization members, parties and roster, session travel and sessions, world explorer, relationships, PC authoring, entity lifecycle, dungeon, quests, encounters and the world canon boundary;
  - the scenario guards;
  - the policy-equivalence, A8, world-gate and rule unit tests, and every `test_r01_*` unit file.
- **Earlier run:** before the C-1 preview change, the affected-surface smoke run had 180 passed.
- **Static and lock checks:** `ruff format --check`, `ruff check`, `mypy src` (317 files), `uv lock --check`, documentation checker and `git diff --check` are clean.
- **Manifest:** the R01 manifest is unchanged.
- **Not run:** no local full suite, broad unit rerun, harness change or known-failure rerun.

**Development failures** (kept separate, all test-side):
- the second campaign's access-manager invariant (fixed by giving it an owner);
- the counts category key;
- a pause pattern that also matched the early visibility check (narrowed to the eligibility-facts statement);
- a pin order in A8;
- the probe script's escaped newlines.

**Adaptations.** A8 lists `queries/pc_visibility.py` as an origin and delegation reader and as an importer of the rule module. No production assertion changed.

**Deviations (for Luna):**
- **D-1.** Encounter participants, relationship detail, knowledge related-id redaction and the detail's encounter-reader check read their content first. The disclosure decision is then made by a gated statement that re-reads every id to be disclosed; the encounter labels are the encounter's own records.
- **D-2.** Character detail, its sub-resources and knowledge subjects read their content in earlier statements. Disclosure is decided by one gated statement immediately before the response, with the early check kept so refusal precedence does not change. This meets the "no stale authority at disclosure" property; it is not literally the content statement.
- **D-3.** When a linked location is hidden, the publish preview is omitted rather than shown with a masked reason. Publication is impossible in that state, and a published location is visible.
- **D-4.** The member session roster is unchanged: it is used only for callers without `canon.edit`, whom no player-character-specific change can narrow.
- **D-5.** The gate's authority instant is the statement default (`now()`), as the established read default; row facts are the statement's snapshot.

**Open items.**
- Luna: F-3 bounded re-review recorded in section 8.10; D-5 remains open because expiry after transaction start still discloses.
- Carried forward: the stale revision-153 table comments; the actor-c portal follow-up.

<a id="c13-s02-t03-f3-rereview"></a>

### 8.10 Bounded re-review of F-3 correction C-1/C-3 (Codex, 2026-12-03)

**Review basis.** Baseline `71fa89c29bf4e9254d9964ab32822abca147349a`; correction `26f6fa66064947aa1a6ada9dcc78e2fdff457142`; records HEAD `8eb46574eb22d13415d23abbed86a4476703cc48`. Ancestry is confirmed in that order. At review start `HEAD` equaled `origin/phase15/completion`, the worktree was clean, and no other implementation process was modifying the checkout. F-1/F-2 remain closed; no shared regression appeared. T01/T02 pass with prior limits. F-3's historical score remains 6/10; all original findings and history are retained.

**Verdict: T03 CHANGES REQUIRED; combined S02 CHANGES REQUIRED.** C-1/C-3 content and row-snapshot gaps are corrected on the reviewed surfaces, and D-1 through D-4 are accepted with the scope notes below. D-5 is not accepted: a controlled expiry probe shows the PC visibility gate can disclose a delegated draft after required campaign authority has expired but before the gate statement. This violates OD-C13-2's current route-campaign authority requirement at private disclosure. The F-3 correction therefore does not yet pass.

**C-1 accepted.** The origin-location part is read with the PC private-read statement. Its own lifecycle/reference visibility is evaluated from that statement's authority row; the same snapshot's resource-grant targets are then applied before constructing the response. A hidden or campaign.view-denied location yields no id, name or status, and the publish preview (whose reason depends on the location status) is removed. Targeted private-read and lifecycle tests pass. Recorded controls retain the reference for stewards and for a reader when the linked location is published and otherwise visible. No production changes were made in this review.

**C-3 accepted for row-snapshot coherence.** `queries/pc_visibility.py` is the shared SQL policy used by `lifecycle_hidden_entity_ids` and embedded into the disclosing search/count, discovery, and name/participant queries. Campaign capability, world-private authority, account/membership inputs, resource-deny sets, and PC origin/status/live-delegation facts are evaluated by the query's statement. Role-derived world policy is generated from the shared capability functions and the unit test exhaustively pins equivalence across role combinations. Old hidden-ID sets can only add filtering: the PC gate is an outer conjunct before character `force_visible` alternatives, and dependent detail/name projections recheck their PC IDs. No old set grants visibility. Targeted linked-metadata, search/count, detail, relationship, encounter, knowledge redaction, name-projection and policy checks passed.

**D-1 accepted with scope clarification.** Encounter participant/reference projection, relationship detail, and knowledge related-ID redaction revalidate candidate IDs through the common discoverability statement before returning them; names for PC projections come from the same gated name statement. Detail's active-encounter ID is limited to the same campaign's active encounter containing the visible character and is returned under the same `campaign.view` route contract; opening the encounter independently applies its audience projection. The final PC-only gate in character detail does not by itself authorize unrelated records, so those continue to rely on their own existing discovery/reference rules. A PC's already-loaded fields may be returned when the final statement finds that same PC visible; status/authority changes that make it hidden before the gate refuse the response. The gate follows protected loads and precedes response construction/serialization. This is request-level, multi-statement content with a final authorization decision, not a promise that every field is read from one MVCC snapshot. Existing targeted omission evidence shows removing the search/count gate, detail gate, or linked-location rule reintroduces the respective disclosure.

**D-2 accepted with same boundary.** Character detail and its parties, relationships, inventory and sheet subresources load content first, then run `_confirm_visible_character` before constructing/returning the response. Knowledge subjects are rechecked after summary reads and hidden subjects are dropped. The final predicate is bound to the requested PC and re-reads its current type, origin, canon/lifecycle status and authority; it does not reuse the earlier hidden set as authorization. The remaining post-gate authoring fields are advisory eligibility flags, and command handlers reauthorize writes. Current PC visibility permits its PC payload; when the current predicate withholds it, serialization is not reached. This accepts the documented READ COMMITTED request boundary and does not claim a single coherent snapshot for unrelated response data.

**D-3 accepted.** If the origin location is hidden under its own rule, the publish preview is omitted rather than returning a derived `reference_not_published` reason. The actual publish command still checks its own preconditions and authority. Steward-visible and published-location controls pass.

**D-4 accepted.** The member session roster is used only on the non-`canon.edit` branch and includes published characters only. First publication is irreversible, so this branch cannot regain an unpublished PC through the omitted per-character gate. No broader roster visibility or access was added. Existing session-roster compatibility evidence is reused.

**D-5 rejected; concrete expiry gap (F-3 remains open).** `PcGate` embeds `build_authority_statement` with its default read instant `now()`, which PostgreSQL fixes at transaction start. That gives one statement MVCC row snapshot, but its expiry comparison is not elapsed-time fresh at the disclosure statement. A controlled throwaway-database HTTP probe paused world search at the actual content statement, set the delegate GM role's expiry to that request transaction's `xact_start + 1 second`, waited until `expires_at <= clock_timestamp()`, then released the statement. The search still returned the private draft PC card. Thus a live delegation alone is insufficient once the required campaign authority has expired; the current gate observed the role at transaction start and disclosed after expiry. This conflicts with the approved requirement for current `canon.edit` at private disclosure and with the fresh-instant behavior used by the gated private-read query. Row-snapshot coherence remains demonstrated, but the expiry-time boundary is not satisfied. Use a single in-statement fresh time for expiry-sensitive authority or obtain an owner-approved contract change; then add a controlled expiry-before-disclosure regression and a positive unexpired control. Historical F-3 score remains 6/10.

**Verification.** Independently run targeted suites: 201 passed across visibility races, private reads, detail, parties, relationship readers, search, event explanations, organization-member names, session travel and visibility-policy/reader-inventory units; 93 passed across knowledge, encounter, relationship, party, lifecycle and canon-visibility routes; 9 passed for the member session roster (one Starlette deprecation warning in each run). Reused the recorded 993-test implementation set, not independent evidence. The expiry probe passed its intentional assertion that the expired role still disclosed the card; this is a reproduced policy gap, not a security pass. Two earlier probe attempts failed only in temporary probe setup (wrong fixture schema name; then the gate was not released); both were corrected before the discriminating run. No local full suite, broad unit rerun, harness work, known-failure rerun, development/owner database access or reset.

**Open item.** Correct the expiry instant at the PC disclosure gate and independently review the targeted correction before T03 or combined S02 can pass. No implementation was changed in this review.

### 8.11 Correction of the F-3 expiry gap (D-5) (Sonnet, 2026-12-03): pending independent confirmation

**Status.** The D-5 expiry gap is **corrected, pending Luna's confirmation**. F-3's historical score (6/10) and every earlier verdict stand. C-1, C-3 and D-1 to D-4 stay as accepted in §8.10, and F-1/F-2 stay confirmed. **T03 and combined S02 remain CHANGES REQUIRED** until Luna confirms.

**Baseline and commits** (pushed; HEAD = origin verified before each):
- Correction baseline `ef4a37878fcf039994058c9e7d21ffe6d6961239` `docs: record the bounded re-review of the P15-C13-S02-T03 F-3 completion`. At `8eb46574eb22d13415d23abbed86a4476703cc48` the only pending changes were Luna's §8.10 record (with its §8.9 open-item edit) and the register row. They were committed unchanged after the documentation checker and `git diff --check`.
- Implementation `502bedb0aa7811e81b5ad390cacb35ef438ef747` `fix(authoring): judge the player-character gate's expiry at the disclosing statement`.
- This records commit.

No migration or schema change; only per-session and throwaway test databases.

**Chosen time semantics.**
- **New instant.** The R01 snapshot's supported instants (`now()` at transaction start, explicit, and `FRESH_INSTANT` `clock_timestamp()`) gain `STATEMENT_INSTANT`, which is `statement_timestamp()`.
- **The gate** (`queries/pc_visibility.build_pc_gate`) now uses it.
- **Why not `FRESH_INSTANT`.** The gate embeds the authority statement once per viewer fact (campaign capability, world private read), several times in one disclosing statement. A per-copy `clock_timestamp()` would judge expiry at slightly different instants within one decision.
- **Why this instant.** `statement_timestamp()` is the disclosing statement's start: after everything the request did or paused for before it. It is a single value for every embedded copy and every row, so one instant governs each disclosure decision, and the row facts are that statement's MVCC snapshot.
- **Locks.** Reads take no row locks, so the instant precedes only the statement's own relation-lock acquisition.
- **Unchanged:** every other read keeps its instant. The gated private read keeps `FRESH_INSTANT`, because it embeds the statement once.

**Expiry-bearing inputs of the gate.** The only one is campaign role assignment expiry (`security.membership_roles.expires_at`), which feeds the caller's campaign capability.
- World memberships, world use grants and system roles carry no expiry in the authority statement.
- Character relationships and resource grants are not inputs of the gate's SQL. The C-1 location deny is applied on the gated private read's own `FRESH_INSTANT` snapshot.

**Regressions** (Luna's ordering). The request's transaction begins while the delegate's campaign role is live, and the request pauses before its disclosing statement. The role's expiry is then set to that transaction's start plus one second, so every earlier statement judged it live. The test waits until the database clock has passed it (the existing `wait_lapsed`), then releases. Covered, each with an unchanged-authority control (expiry an hour later):
- the search card;
- the count;
- character detail, decided by its final gated statement (`_confirm_visible_character`, the shared gate).

The discovery fragments, event participants and name projections use the same `build_pc_gate`.

| Case | Pre-correction (`ef4a3787` versions of `domain/access.py`, `queries/pc_visibility.py`; restored, hashes `a43b68a4…`, `c2375685…` match) | Expiry correction reverted (`as_of=None`; restored, hash `c2375685…` matches) | Corrected |
|---|---|---|---|
| Search, role expired before the statement | failed (card disclosed) | failed | passes (no card) |
| Count, role expired | failed (count 1) | failed | passes (count 0) |
| Detail final gate, role expired | failed (200) | failed | passes (404) |
| The three unchanged-authority controls | pass | pass | pass |

**Verification.**
- **Targeted run:** 99 passed. It covered the visibility races (13, including the six D-5 cases), the private reads and their races, the snapshot differential and recipient-final snapshot tests, the policy unit test, the R01 authorization-structure units and A8.
- **New unit pin:** every embedded copy judges expiry at `statement_timestamp()`; no transaction-start `now()` and no per-copy `clock_timestamp()`.
- **Static and lock checks:** `ruff format --check`, `ruff check`, `mypy src` (317 files), `uv lock --check`, documentation checker and `git diff --check` are clean.
- **Reused evidence:** the unchanged C-1/C-3 and F-1/F-2 evidence.
- **Not run:** no full suite, broad rerun, known-failure rerun or harness change.

**Deviations.**
- **D5-1.** A supported instant (`STATEMENT_INSTANT`) was added to the snapshot mechanism instead of reusing `FRESH_INSTANT`, for the single-instant reason above. Existing callers are unaffected.
- **D5-2.** No test discriminates `statement_timestamp()` from `clock_timestamp()` within one statement (sub-millisecond). The single-instant property is pinned structurally by the unit test.

**Open items.**
- Luna: bounded re-review recorded in section 8.12; D5-1 and D5-2 accepted.
- Carried forward: the stale revision-153 table comments; the actor-c portal follow-up.

<a id="c13-s02-t03-f3-expiry-rereview"></a>

### 8.12 Bounded re-review of the F-3 expiry correction (Codex, 2026-12-03)

**Review basis.** Baseline `ef4a37878fcf039994058c9e7d21ffe6d6961239`; correction `502bedb0aa7811e81b5ad390cacb35ef438ef747`; records HEAD `47a04b80957d09b5afe5bdfd31a8114083459682`. The baseline, correction and records commits are ancestors in order. At review start `HEAD` equaled `origin/phase15/completion`; the worktree was clean and no other implementation process was modifying the checkout. The baseline source blobs for `domain/access.py` and `queries/pc_visibility.py` match the correction's parent. No implementation changes were made.

**Verdict: F-3 corrected; T03 PASS WITH VERIFICATION LIMITS; combined S02 PASS WITH VERIFICATION LIMITS.** D5-1 and D5-2 are accepted. F-3 retains its historical 6/10 score and original finding/history. C-1/C-3 and D-1 to D-4 remain accepted as recorded in section 8.10. F-1/F-2 and T01/T02 passes carry forward; no concrete shared regression was found.

**Precise guarantee.** `STATEMENT_INSTANT` selects PostgreSQL `statement_timestamp()` for the player-character disclosure gate. Expiry is evaluated at receipt/start of the disclosing SQL statement, after waits and work completed before that statement begins. The one selected time is shared by every embedded authority-statement copy and every row judged by the statement. This differs from `now()`/transaction start and from `clock_timestamp()`/a value that can change within a statement. PostgreSQL documents these respective semantics in its [date/time function reference](https://www.postgresql.org/docs/18/functions-datetime.html).

The retained controlled ordering begins the request transaction while the role is live, pauses before the disclosure query is sent, expires the role, waits until database time passes `expires_at`, then releases the query. Since the statement begins after expiry, it filters the search card, returns a zero count, or refuses detail. The statement's start instant—not the older transaction start—governs. In each of the three unchanged-authority controls, expiry is set an hour after transaction start and the expected card/count/detail remains available.

**D5-1: accepted.** The selected instant matches the disclosure contract: authority expiry is judged at the disclosing statement's start. Work or waits completed before PostgreSQL receives that query advance the selected instant. A delay after statement start, including time spent executing the statement or waiting on a relation lock acquired by it, does not advance `statement_timestamp()`; if expiry passes during that already-started statement, the decision remains based on its start. The contract and correction make no commit-time or response-delivery freshness guarantee. This bounded behavior is explicit and is not a remaining mismatch with the approved statement-boundary read contract.

**D5-2: accepted.** `statement_timestamp()` is stable for the statement, so every repeated embedded authority subquery uses the same instant; `clock_timestamp()` would vary. The new unit pin confirms the generated gate contains repeated copies of the authority statement, selects `statement_timestamp()`, and contains neither transaction-start `now()` nor per-evaluation `clock_timestamp()`. PostgreSQL's documented semantics supply the within-statement guarantee; a sub-millisecond differential test is unnecessary. Existing callers retain their old defaults, and the separate `character_private_read` path still opts into `FRESH_INSTANT` (`clock_timestamp()`).

**Regression and mutation evidence.** The six retained D-5 cases passed: expiry-before-search, expiry-before-count, and expiry-before-detail all refuse/filter, with one unchanged-authority control for each. The plan's baseline and reverted-instant mutation evidence was inspected: these same three regressions fail at the baseline and with `as_of=None`, and pass with the correction; the controls pass in all versions. No mutation was rerun. The shared `PcGate` consumer inventory and accepted C-1/C-3 evidence are reused from sections 8.9–8.10.

**Verification.** Ran only `uv run pytest tests/database/test_character_visibility_races.py tests/unit/test_pc_visibility_policy.py -k 'd5_ or the_gate_judges_expiry'`: **7 passed, 13 deselected, 1 Starlette deprecation warning**. This is six database race/control cases and the instant-selection unit pin. Reused the previously recorded 993-test set and prior C-1/C-3/F-1/F-2 evidence. No full suite, broad rerun, known-failure rerun, harness change, development-database access or reset.

**Open item.** No further F-3 code correction is required by this bounded review. This review is not owner acceptance, deployment approval or authorization to access/reset a development or owner database; those remain separate gates.

### 8.13 C13 checkpoint readiness and the checks CI omits (Sonnet, 2026-12-03)

**Readiness.** No remaining current requirement blocks opening the C13 checkpoint PR.
- **S01** is PASS WITH VERIFICATION LIMITS ([S01 plan §10.6](p15-c13-s01-authoring-responsibility-plan.md#106-independent-re-review-of-the-b2-evidence-correction-and-snapshot-wording-codex-2026-12-03)). Its manifest and diff tooling were later removed by S02-T01 under ADR 0021 A-1; the history stays.
- **S02** is PASS WITH VERIFICATION LIMITS: T01 (§8.4), T02 (§8.5) and T03 (§8.12).
- **T03 findings.** F-1 (6/10), F-2 (5/10) and F-3 (6/10) are all confirmed corrected (§8.8, §8.10, §8.12). The original findings, scores and correction history in §8.6–§8.12 are unchanged.
- **Policy.** The approved disposable-data policy (ADR 0021 §4.9, A-1) applies: no retained-data conversion or inference.
- **Withdrawn gates.** The manifest gates (the restored-copy run, the dispositions, the legacy-access diff and [character-manifest](work-register.md#character-manifest)) are withdrawn, not satisfied. The register's S02 criteria row still names `character-manifest` as an entry gate; that entry is superseded by the same A-1 withdrawal recorded in the C13 criteria row. This is a register wording carry-over, not a new gate.
- **Separate later events, not PR gates:** owner acceptance (actor-c) and the development-database reset.

**Disclosure-time guarantee.** A player character's private read and visibility are decided inside the statement that discloses them (§8.7, §8.9). For the visibility gate, expiry is evaluated at the start of the disclosing SQL statement (`statement_timestamp()`, §8.11–§8.12). The one-statement private read judges expiry at that statement's in-statement `clock_timestamp()`. Neither claims freshness at commit time or at response delivery.

**Checks CI omits** (§5; [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification)), at records HEAD `6650c08aa08aced2b7049705ed7e1f4764bee9a6` (code identical to `502bedb0`):
- **Documentation checker:** clean.
- **`uv lock --check`:** clean (54 packages).
- **`git diff --check` over the PR range** (merge base `29f76512a5b08dd0561890052c8da7826924ef6e`, 37 commits, 103 files): clean.
- **Coverage of changed modules.** Measured over targeted evidence only: no unit-suite or full-suite rerun. It used a transient `uv run --with coverage` overlay, with no lockfile or environment change, and the coverage data kept outside the repository.
  - **The run:** branch coverage over 75 files, the union of the reviewed targeted sets (C13 cutover, delegations and races, origins, private reads and races, visibility races, every API surface that consumes the changed queries, lifecycle, sources, review queue and revisions, PC and NPC authoring, PC concurrency, S3 routes, scoped roles, owner gate, snapshot differential, the 153/154 migration, schema, grant and reference-classification tests, scenario guards, every `test_r01_*` unit file and the C13 unit files). **1,272 passed**, none failed.
  - **The 44 changed `src` modules: 89% combined.** Every C13-specific module is at 94–100% (`commands/authoring_delegation_plans`, `api/authoring_delegations`, `domain/authoring_responsibility`, `queries/authoring_delegations`, `queries/character_authoring`, `queries/npc_authoring`, `queries/organization_members` 100%; `queries/pc_visibility` 95%; `queries/character_private_read` and `commands/character_authoring` 94%). The low figures are shared modules C13 touched only lightly, measured with a targeted set: `domain/authorization` 72%, `api/world_canon` 55% and `api/dungeon_authoring` 76%.
  - **Changed-statement coverage: 808 of 828 (97.6%).** The 20 uncovered lines are of three kinds:
    - defensive refusals and guards (the authoring-subject `RuntimeError`, the one-subject `ValueError`, the bind-collision and template `ValueError`s, the unknown-operation `KeyError`, the reason-length error, a non-PC `world_authority_required` raise, several `None`/empty returns, and a `__repr__`);
    - the two now-unused wrappers `get_revision_history`/`compare_revisions`;
    - the final-gate call on four character routes the targeted set does not exercise: the public-profile tier of detail, and the parties, relationships and inventory sub-routes. The shared `_confirm_visible_character` path is covered through detail and sheet, and CI runs those routes' own tests.
  - No numeric threshold binds this merge (DEVELOPMENT §11.1 sets none; the rubric defers to it). The values are recorded for the owner, not claimed as a pass.

**Unresolved evidence carried forward.** The `tests/unit/test_config.py` environmental failure (the local `.env` adds an origin) and the `test_gate_arrival_deadline` nested-session case recurred in the T03 runs (§8.3), including their one recorded rerun. They stay unresolved and unattributed, and were not rerun here. The intermediate T01 commit's four structure failures remain history (§8.4).

**Not done:** no development-database access or reset, no deployment, no owner acceptance. The PR is opened as a draft; merging needs complete passing CI on its exact head and the owner's merge.

### 8.14 Test-only correction of the PR #83 CI failures (Sonnet, 2026-12-03): pending independent review

**Failed run (kept as failed).** Draft PR [#83](https://github.com/NemesisGhost/dnd_ai/pull/83): base `29f76512a5b08dd0561890052c8da7826924ef6e`, head `585779c7950f47c20849a9c4b46c48014ab5628e`. CI run `47127053511`, attempt 1, tested synthetic merge `e798391123eb63b756960c89c58a7b064125c0d8`, conclusion **failure**.
- **Passed:** shards 1–4, 7 and 8; lint and type check; migrations; portal; Foundry; image smoke; named volume.
- **Failed:** shard 5 (4 failed, 1,358 passed) and shard 6 (3 failed, 1,067 passed).
- **Not rerun:** all seven failures are deterministic. The old run was not rerun.

**The seven failures and their causes.** None of the three files was in the T03 targeted sets: a verification gap of the implementation, now closed.
1. `test_public_profile_identity_races.py`, four `player_character` cases (edit-first stale token; release-first snapshot; the two HTTP variants). The editor is a campaign GM with no world role, editing a published player character with no origin and no delegation. Since C13 that edit is stewardship-only (ADR 0021 §4.2, §4.9), so it got `world_authority_required`.
2. `test_player_profile_copy_races.py`, the two C7 archive cases. The archiver is the campaign owner, with no world role. Archiving a published player character now needs stewardship or a `lifecycle_archive_restore` delegation. Archive-first was refused (so the archive never reached the gated statement); copy-first returned `world_authority_required` for the archive.
3. `test_s02_r2_recipient_requirement.py::test_the_subject_assistant_source_reads_no_new_table_and_is_the_gm_predicate`. Its exact pin compared the full authority statement *without* T03's authoring-subject component against `AUTHORITY_READER_TABLES`, which now includes `character.character_authoring_delegations` and `character.authoring_operations`.

**Correction** (`bc55df20783ed3a9c8bd855ef02605a66c093723`, test-only, no production change). Each actor gets exactly the C13 authority its action needs:
- **Identity races.** The `subject` fixture gives the player-character cases' editor a live `identity_edit` delegation of the published character to the race's campaign. Origin rights end at first publication, and `pc` is canon, so an origin could not authorize this edit. No world role is added. The NPC cases keep their existing `world_editor` stewardship (from the `npc` fixture).
- **Copy races.** A new `archivable_pc` fixture gives the archiver a live `lifecycle_archive_restore` delegation (archive is not an origin right). The copy's own authority is unchanged.
- **Cleanup.** Both fixtures delete their delegations at teardown: the key is `RESTRICT`, and `drop_gate` neither knows the table nor enforces foreign keys under replica mode.
- **Authority-table pin.** The test now compares the full statement *with* the authoring-subject component (exact-set equality kept, as `test_r01_authorization_structure.py` does). It also checks that the statement without the subject-assistant source names the same set, so that source still adds no table.
- **Unchanged:** race purposes, orderings, gates and every assertion (refusal, rollback, audit, receipt, deadlock counter).

**Verification.**
- **The three files:** 40 passed, including every NPC and control case. Both C7 orderings reach their gated statement and keep their distinct outcomes (409 not-active against 201 plus 200); the identity races keep stale-token against snapshot ordering.
- **Authority-minimality probes** (restored byte-identically, hashes compared):
  - delegating `lifecycle_archive_restore` instead of `identity_edit` fails all four player-character identity races (`e02b2050…`);
  - delegating `identity_edit` instead of `lifecycle_archive_restore` fails both C7 races (`42cbb028…`).
- **Static checks:** `ruff format --check`, `ruff check` and `git diff --check` are clean.
- **Not run:** no production change, local full suite, broad rerun or harness change.

**Register.** The current S02 criteria row's stale `character-manifest` gate is struck through and marked withdrawn by A-1; its historical record stays.

**Next.** Luna's bounded test-only review, then complete passing CI on the exact new head. The push of `bc55df20` triggers the PR's CI by itself; the old run was not rerun. No merge, reset, deployment or acceptance.

### 8.15 Bounded independent review of the C13 CI compatibility correction (Codex, 2026-12-03)

**Checkout and scope.** On `phase15/completion`, verified ancestry `585779c7950f47c20849a9c4b46c48014ab5628e` (baseline) → `bc55df20783ed3a9c8bd855ef02605a66c093723` (test-only correction) → `4f1c89848caeefb98fe046a9bcd0be76c707bebd` (records/expected HEAD). HEAD and `origin/phase15/completion` agreed at that records HEAD; the starting worktree was clean. The correction changed only the three named test files. The review ran only those files, not a broader suite, and did not access owner data, modify production code, rerun CI, or alter the harness.

**Disposition: PASS WITH VERIFICATION LIMITS.** Both database race files and the unit file passed (40 passed, two existing dependency warnings). The exact authority-table pin compares the full statement, including `with_authoring_subject=True`, against `AUTHORITY_READER_TABLES`. The second query omits `with_subject_assistant_gm`, whose helper default is `False`; it therefore genuinely disables the source, and its equal table-set assertion discriminates the component-specific claim. The source-shape assertion remains alongside it. No test defect was established.

**Race and mutation evidence.** The PC identity fixture supplies only a live `identity_edit` delegation to the race campaign; the actor has no world role. The NPC cases retain their existing `world_editor` setup. The C7 archive fixture supplies `lifecycle_archive_restore`; its copy-authority setup is unchanged. Fixture finalizers delete only delegation rows keyed to their generated character, before the character fixtures are removed; this avoids the FK `RESTRICT` leak without touching unrelated state. The correction's diff is confined to fixture setup/cleanup and the authority-table pin. Race ordering, gate placement and existing refusal, rollback, audit, receipt, deadlock and control assertions remain unchanged. The recorded wrong-operation mutations remain useful discrimination evidence: substituting the archive operation breaks all four PC identity race variants, and substituting `identity_edit` breaks both C7 archive cases. The rerun's 40 passing cases include the NPC/control paths.

**Finding and bounded verdict.** No implementation or test finding requiring correction was established. All requested fixture adaptations preserve test purpose and targeted path authority, the cleanup is scoped to fixture-owned rows, and the authority-table comparison is genuinely component-specific because the helper defaults that flag to `False`. The recorded CI run `47127053511` remains failed; this local bounded review does not replace the user's requested later complete CI on the final head, and CI was not rerun here.

**Prerequisite record.** The stale `character-manifest` prerequisite remains withdrawn by ADR 0021 A-1, with its historical record preserved (§8.14 and the register row). It is not restored or satisfied by this review.

**Next.** Obtain complete CI on the exact final head. This review authorizes no merge, owner-data action, apply, delegation grant, authorization switch, deployment, or acceptance.

### 8.16 Portal CI verification blocker on PR #83: investigation and test-only correction (Sonnet, 2026-12-03): pending focused review

Separate from C13 application behavior: no portal or application production file changed.

**Failed runs, kept as failed.** Final head `e161081830ae734455738e75be906d059ba86ab2`, base `29f76512a5b08dd0561890052c8da7826924ef6e`. CI run `47140744319` tested the synthetic merge `8e9c628325cb927d753f23ef0ad2e1804d97621a`. In both attempts every backend shard and every other job passed; only `Portal tests, lint, and build` failed.

| Attempt | Portal result | Failing test (duration) | Missing condition |
|---|---|---|---|
| 1 | 1 of 466 files failed; duration 372.66 s | `QuestProgressPanel.receipts.test.tsx` "C12 keeps this visit's receipts…" (8,533 ms) | "Quests list page" not found after `router.navigate("/app/c1/quests")`. The DOM still showed the quest workspace (truncated dump, so a guard dialog could be neither confirmed nor excluded). |
| 2 (the one recorded failed-job rerun) | 2 of 466 failed; duration 299.53 s | `App.knowledgeClaim.test.tsx` "reports a confirmed save … saved but behind" (**211 ms**); `App.knowledgeMemberPreview.test.tsx` "resets the character, party and page…" (8,255 ms) | The announcer live region was empty right after the visible notice appeared; "Tom can see this." never appeared. |

Controls: the same portal code passed in runs `47127053511` (377.6 s) and `47133876028` (378.6 s), with the same command (`npm test` → `vitest run`), Node 24 and Vitest 4.1.11. No worker, concurrency or isolation setting differs; they are the Vitest defaults, with `testTimeout` 15 s and `asyncUtilTimeout` 8 s (already raised twice before, in `c73ee20b` and `a14ce9dd`). The failing attempts were not slower overall: attempt 2 was the fastest run. So aggregate resource contention is not supported as the cause. The 211 ms failure is not a timeout at all.

**Cause (evidence-supported).** Each test acts on a DOM condition rendered by one commit, before a **passive effect** of that commit, which the next step depends on, has run:
- **Knowledge claim:** the "Claim saved. The latest claim could not be loaded" notice renders from the save's state. The live-region text is set by `useKnowledgeSaveReads`' `useEffect` (`announce(SAVED_BUT)`) after that render. The test read the region synchronously.
- **Member preview:** Tom's list request is sent by an effect after the "Loading what Tom can see" render. The test called `release()`, which the handler assigns only when the request arrives. Called before arrival, it is the initial no-op and the request is never released, giving the 8 s timeout.
- **Quest receipts:** the "Suspend" button is enabled in the commit that settles the request. The page's departure guard is released only by the effects that follow: the panel's `useUnsavedReport` effect, then the page's re-render, then `useUnsavedChangesGuard`'s layout effect. The test navigated as soon as the button was enabled.

A minimal temporary diagnostic (run then deleted; not committed) confirmed the mechanism. Over 200 iterations, Testing Library's `waitFor` resolved once before the passive effect of the commit that satisfied it. In every iteration, `await act(async () => {})` had flushed the outstanding effect. This is load-sensitive scheduling, not leaked state or a genuine unmet UI condition.

A first diagnostic that delayed `setImmediate` was invalid, recorded as such: React's scheduler runs outside the jsdom VM context, so the patch never applied (0 calls). Two other diagnostic runs from Git Bash failed only through Vitest's known path issue (it needs a `C:\` working directory); they are not evidence.

**Correction** (`b5c854abbf25348047f8b106e9bcae4ee4e6f98c`, test-only, synchronization only: no timeout, assertion, skip, retry, worker-configuration or harness change):
- `App.knowledgeClaim`: `await waitFor(...)` on the live region's same text, instead of a synchronous read; the negative assertion follows.
- `App.knowledgeMemberPreview`: a flag set when the request reaches the handler; `release()` only after `waitFor` sees it.
- `QuestProgressPanel.receipts`: `await act(async () => {})` before the navigation, flushing the effects that release the guard.

**Verification.**
- The three files: 207 passed. Lint on them is clean, and `tsc -b` is clean.
- Worker configuration is unchanged, so no complete local portal run was required, and none was made.
- No backend suite was run.

**Limit.** The load-dependent interleaving cannot be forced deterministically in this environment without harness work, so the fix is supported by the mechanism evidence and the code paths, not by a red-to-green reproduction of the CI timing. Other portal tests may share the pattern; this correction covers the three observed ones only.

**Next.** A focused review of this correction. Then complete CI on the new exact head (the push triggers it). The unchanged failed run is not rerun a third time. No waiver, merge, reset, deployment or acceptance.

### 8.17 Bounded review of the portal CI synchronization correction (Codex, 2026-12-03)

**Checkout and scope.** On `phase15/completion`, verified ancestry `e161081830ae734455738e75be906d059ba86ab2` (baseline) → `b5c854abbf25348047f8b106e9bcae4ee4e6f98c` (test-only correction) → `240097fa0215f2848c0d8a4458ae63f564eec1d3` (records/expected HEAD). HEAD equaled `origin/phase15/completion`; the starting worktree was clean. The correction changes exactly three portal test files and no application code, timeout, retry, skip, worker configuration or shared harness.

**Verdict: PASS WITH VERIFICATION LIMITS.** The three affected files passed (207 tests); targeted ESLint and `tsc -b` passed. Each new wait/flush follows the scenario's actual prerequisite:
- **Knowledge claim:** the test waits for the live region's expected “Saved, but the latest data could not be loaded.” announcement, set by the post-render effect, then retains the negative “Knowledge claim saved” assertion. This remains tied to the expected saved-but-behind action and is not vacuous.
- **Member preview:** `arrived` becomes true only inside the registered handler for `listPath("m2")`; the test first selects Tom (`m2`) and verifies his preview banner and that Mira's content is gone. It releases the held response only after that handler starts, then requires Tom's content and checks the request excludes character, party and cursor filters. The flag therefore identifies the intended Tom list request and cannot be satisfied by the loading render alone.
- **Quest receipts:** after the button is enabled, an empty async `act` flushes the effects that release the page's departure guard. The test then navigates through the real router and requires the quest-list page, returns through the router, and confirms the receipt history is gone after remount. It does not manipulate or bypass the production guard; a blocked navigation would fail the list-page assertion. The test still covers successful navigation after settlement.

No original scenario assertions were removed or weakened. The knowledge announcement assertion remains exact and paired with its negative assertion; the member preview still verifies content reset and request scope; the quest test still verifies receipt ordering, navigation and remount clearing.

**Cause and limits.** PR #83 CI run `47140744319` remains failed on both recorded portal attempts: attempt 1 failed the quest-receipts test; attempt 2 failed the knowledge-claim and member-preview tests. The plan's local diagnostic supports the effect-order mechanism, including an observed early `waitFor` resolution in 1/200 iterations and successful effect flushes under `act`. Code inspection supports that each correction waits for the prerequisite described above. However, the original hosted failures were not reproduced red-to-green locally; this review confirms the correction is properly synchronized and its targeted cases pass, not that it proves the hosted failures' unique cause. No CI was rerun. Existing C13 implementation reviews carry forward; no concrete regression was found.

**Next.** The CI already running on these reviewed bytes may supply final-head evidence. If the review records are committed, require CI on that resulting final head. No merge, database reset, deployment or acceptance is authorized by this review.

### 8.18 Exact-head CI and merge (bookkeeping, Opus, 2026-12-03)

**Exact-head CI run `47155780056`** (`pull_request`) tested reviewed head `dde67393f1dfa8b343c11fe77b13bcfc41a13239`, the §8.17 review record, through synthetic merge `12378d3da326a83c7ceffbaab86b213e86e2d4b9`. The job log shows the checkout `HEAD is now at 12378d3 Merge dde67393… into 29f76512…`.

- **Attempt 1** (2026-12-03, 16:52–17:10 UTC): 13 of 14 jobs passed, including all eight backend shards, migrations, lint and type check, Foundry, image smoke and named volume.
- **Portal tests, lint and build failed on attempt 1** (job `144429276441`): 1 of 6,054 tests, in 1 of 466 files. The test was `src/pages/CharacterPublicProfilePage.test.tsx` › "CharacterPublicProfilePage: F2, focus survives a write or a refusal › Cancel still returns focus to Release". The error was `expect(element).toHaveFocus()`: focus was on `h1#public-profile-heading` instead of `button#public-profile-release`. Duration 501.03 s.
  - This is the **known, still-undiagnosed C02 portal focus symptom**. It was first recorded at CI run `44951144761` ([C02 S04 plan](p15-c02-s04-character-denies-plan.md)) and recurred in local full portal runs during C03 ([C03 S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md), [C03 S02 plan](p15-c03-s02-startup-preference-plan.md)).
  - The §8.16 synchronization correction did not cover this test, and nothing here diagnoses it. Its cause stays unresolved. It is not counted as one of the three §8.16 failures, nor as evidence for or against their correction.
- **One recorded rerun** (attempt 2, portal job only, job `144442798615`, 17:11–17:19 UTC) passed: 466 of 466 files, 6,054 of 6,054 tests, duration 363.52 s. The run concluded `success`. The other 13 jobs carried over from attempt 1 and were not re-executed.

**Merge.** The owner merged [PR #83](https://github.com/NemesisGhost/dnd_ai/pull/83) as `4062390804eefdee84e5a32b82eb7ec627367760` at 2026-12-03T17:24:07Z.
- **Parents:** `29f76512a5b08dd0561890052c8da7826924ef6e` (the C12 merge on `main`) and the reviewed head `dde67393`. The tested synthetic merge `12378d3d` has the same two parents.
- **Trees:** the reviewed head, the tested merge and the actual merge all have tree `9500ee30c2b64ae43b7f47ad36bc1985e882a651`. `main` therefore contains exactly the bytes that CI tested and the reviews covered.
- **Branch:** `phase15/completion` was fast-forwarded to the merge. No history was rewritten.
- **`main` push CI run `47161957655`** on `40623908` passed 14 of 14 jobs (17:24–17:43 UTC).

**History kept.** The following stand unchanged:
- the failed runs `47127053511` (§8.14) and `47140744319` (both attempts, §8.16), and the attempt-1 failure above;
- every review verdict, with its verification limits (§8.4–§8.6, §8.8, §8.10, §8.12, §8.15, §8.17) and its historical scores;
- the coverage measurements in §8.13;
- the unresolved `test_config` and nested-session evidence (§8.13).

§8.16's limit still holds: the hosted portal failures were never reproduced red-to-green.

**What the merge does not do.**
- **Acceptance.** Merged is not accepted. [actor-c](work-register.md#actor-c) still waits for P15-C14 to merge and for the owner's verification on freshly created characters.
- **Database reset.** The [development-database reset](../operations/reset-development-database.md) has not been run. It needs the owner's explicit approval of a named database.
- **Deployment.** There is no deployment to the owner's host.
- **Branch rule.** OD-C13-1 (b) ends with this merge: nothing else on `phase15/completion` had to wait for C13. P15-C14, whose entry criterion is "P15-C13 merged", may now be planned on this branch.
