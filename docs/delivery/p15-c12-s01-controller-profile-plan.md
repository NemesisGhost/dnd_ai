# P15-C12-S01 plan: controllers read and edit the campaign player profile

**Status:** **Merged** in PR #82 at `29f76512a5b08dd0561890052c8da7826924ef6e` (2026-12-03), after exact-head CI run `47003332812` ([§10.14](#1014-exact-head-ci-and-merge-bookkeeping-2026-12-03)). Merged is not accepted, and production writer enablement is pending. The plan below is the Opus plan of 2026-12-02, amended the same day for the owner's decisions OD-C12-1, OD-C12-2(a) and OD-C12-3(a) (§1, §3.1); §10 holds the records.

**Register rows:** [P15-C12](work-register.md#p15-c12), [S01](work-register.md#p15-c12-s01), [T01](work-register.md#p15-c12-s01-t01), [T02](work-register.md#p15-c12-s01-t02). Attached gate: [profile-authority](work-register.md#profile-authority).

**Baseline:** `phase15/completion` at `db762e80edf9e2342d4ba82a37b1fdd1df8abf38`, equal to `origin`, with C11 merged and the C23 consolidation and grading rubric in place. The bookkeeping commit `e9f6edd1c979b6628d17a2cdea5bf5a0bbef95cc` sits on top of it. This plan is committed after that.

## 1. Gate

| Entry criterion | State | Evidence |
|---|---|---|
| [P15-C11](work-register.md#p15-c11) merged | **Met** | PR #80 merged at `e3a42de1aec46d9cdded0d4067509163d5b3dc7a`. Exact-head CI run `46786043812` passed ([C11 S01 plan §12.15](p15-c11-s01-assignment-storage-plan.md#1215-checkpoint-pr-final-head-ci-and-merge-bookkeeping-2026-12-02)). |
| [actor-a](work-register.md#actor-a) owner accepted | **Open** | No acceptance is recorded anywhere. The [acceptance ledger](acceptance-ledger.md) has no actor-a entry. The register row reads "Scoped acceptance, pending". The owner has recorded deferrals for optional profile preview and copy-UI implementation in §10.8; corrected Sella/T82/D6.8 persona evidence and the scoped owner decision remain outstanding. |

An instruction to proceed with C12 is not actor-a acceptance, and this plan does not treat it as one.

**Owner decision OD-C12-1 (2026-12-02):** C12 implementation and independent review may proceed on `phase15/completion` before actor-a is accepted. C12 is the only work proceeding there, and no separate branch is created. This decision does not grant actor-a acceptance. actor-a acceptance remains required before the C12 checkpoint merges and before its writer is enabled.

**Eligible now:**

- Sonnet implementation of T01 and T02 on `phase15/completion`. T01's baseline is the commit that records OD-C12-2(a) and OD-C12-3(a), `1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1`.
- Luna's independent review of T01, T02 and the combined S01.

**Owner decisions OD-C12-2(a) and OD-C12-3(a) (2026-12-02):** (a) is approved for both (§3.1). OD-C12-2(a): no profile-specific deny; both codes are refused in role, relationship-type and resource-grant rows for both effects. OD-C12-3(a): the profile-authority record is made on the reviewed C12 head before the merge, merging ships the writer, and deployment stays operational with no runtime setting. These decisions grant no actor-a acceptance.

**Blocked:**

- **Any other work on `phase15/completion`** while C12 is in progress (ended by the merge, §10.14). A checkpoint PR cut from the branch would carry the ungated writer, so nothing else is committed there until C12 merges or the owner decides otherwise.
- **The C12 PR merge.** It needs all of the following:
  - S01 independently reviewed;
  - the [profile-authority](work-register.md#profile-authority) record;
  - actor-a owner accepted;
  - complete passing CI on the final head.
- **Production use of the writer.** It follows the merge, by OD-C12-3(a), and requires actor-a owner accepted. Deployment to the owner's host is a separate operational event.

## 2. Contract

### 2.1 Sources

- [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md):
  - §2.4: in-effect rule and one request clock;
  - §2.5: the matrix, and that profile and narrative capabilities are distinct;
  - §2.8: the player-profile edit row of the lock protocol;
  - §2.9: revocation scope;
  - §2.10: no legacy promotion;
  - §7 and OD-18 with its 2026-11-04 clarification;
  - acceptance scenario T85.
- [Player-profile design](player-profile-design.md):
  - D13 to D18;
  - §6.2: P03-B's writer;
  - §7: lifecycle;
  - §8.2: the read rule as a disjunction;
  - §9.1: the source rule per origin;
  - §10.1: lock orders.
- [C11 S01 plan](p15-c11-s01-assignment-storage-plan.md):
  - §3.2 item 1a: E37, which C12 narrows;
  - R-7: vocabulary rows and display names arrive with C12;
  - R-16: the clock residual.
- [ACCESS_CONTROL](../api/ACCESS_CONTROL.md): §3x, §3y and R01 S6, "Authorization timing and the final check".
- [Test grading rubric](test-grading.md) and [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification).

### 2.2 Who reads and who edits

Route campaign A, character K: canon, active and in A's world. Both GET routes use the read rule. The new POST route uses the edit rule.

| Caller | Read | Edit |
|---|---|---|
| Role `canon.edit` (owner, GM, assistant GM, custom role), no deny on K | 200 (GM branch, unchanged) | 403 `player_profile_edit_denied` |
| Live, in-effect `primary_controller` or `co_controller` assignment of K in A, from any role holding `campaign.view` | 200 (controller branch) | 200, or 201 when the profile is created |
| The same, plus a `canon.edit` deny on K (also a GM) | 200 (controller branch, which is independent) | 200 |
| Dated assignment that is upcoming, ended, or has no campaign clock (undetermined) | 404 | 404 |
| Revoked assignment, or a replaced primary | 404 | 404 |
| Live controller of K in campaign B only, or of another character J in A | 404 | 404 |
| Any caller with a whole-character deny on K (`campaign.view` on `entity_id`) | 404 | 404 |
| Legacy `primary_controller` or `co_controller` relationship row only | 404 | 404 |
| Player, observer, revelation holder, or holder of a raw `allow` grant | 404 | 404 |
| Ended membership, inactive account, archived campaign | The existing gate's refusal | The existing gate's refusal |

- An archived character keeps the GM read. It has no in-effect assignment, because the resolver requires an active character and archiving is refused while an unrevoked assignment exists.
- Every 404 is the existing generic body, byte-identical for a missing profile.

### 2.3 Capability sourcing

- **The controller branch reads only the in-effect assignment.** It reads `AccessContext.control_assignments[K]`, checks that the role's `CONTROL_ASSIGNMENT_CAPABILITIES` entry contains the code, and checks that K has no whole-character deny.
- **What the branch never consults:**
  - `has_capability`, because its baseline includes role capabilities and `allow` grants;
  - `role_capabilities`;
  - `grant_effects` allows;
  - a relationship type, the character's kind, or a world role.
- **Read and edit are two separate codes.** `character.view_player_profile` gates reads and `character.edit_player_profile` gates edits.
- **The edit check is not a controller operation.** It is never checked against `CONTROLLER_OPERATIONS` (OD-3), and it never extends that allow-list (ADR §2.8). C20 owns the allow-list.
- **Nothing else confers either code.** Roles, relationship types and resource grants never carry them. Migration 152 adds database refusals for this (§5).

### 2.4 Fields, versions and conflicts

- **Fields.** The edit may write the eleven D13 fields and nothing else.
  - `boundaries` and `profile_notes` are editable, and remain excluded from copy and publication (D13).
  - Each field is text of at most 4,000 characters, or `null`.
  - Whitespace is stripped, so blank text clears the field (`BaseAuthoringRequest`).
  - The request refuses extra keys.
  - At least one field must be present (422).
- **Token.** `expected_row_version` is required: an integer of at least 1, or `null`, meaning "no profile yet".
  - The token is checked before any comparison.
  - `null` when a profile exists: 409 `stale_write`.
  - An integer when the profile is missing: 409 `player_profile_missing`.
  - A moved head, or a lost insert race: 409 `stale_write`.
- **Merge.** Omitted fields keep their current values, and an explicit `null` clears. If the result equals the current values, nothing is written and the response is 200 with `changed: false`. A missing profile counts as all-null, so a creation that sets nothing writes nothing.
- **Writes, in one transaction:**
  1. head `INSERT … ON CONFLICT (campaign_id, character_id) DO NOTHING`, or head `UPDATE`, where the trigger bumps `row_version`;
  2. one version row at that `row_version`, with `edited_by_campaign_membership_id` set to the editor's membership;
  3. one `audit.change_log` row naming the changed fields and the new `row_version`, never text;
  4. the idempotency receipt.
- **Response and receipt:** `character_player_profile_id`, `character_id`, `row_version`, `created`, `changed` and `changed_fields` (codes only). Status 201 when created, otherwise 200.

### 2.5 Locks and fresh checks

The new scope, `lock_controller_profile_scope`, takes the prefix of `lock_authoring_scope` in the same order:

1. world `FOR SHARE`;
2. the caller's role rows `FOR SHARE`, in id order;
3. the caller's membership `FOR SHARE`;
4. the account `FOR SHARE`;
5. the plan's campaign evidence, when it is owed;
6. the campaign `FOR KEY SHARE` (DEF-014; the ADR's "campaign `FOR SHARE`" refers to this same prefix);
7. lifecycle checks.

It does **not** require `canon.edit`. After the prefix:

1. the character's `core.entities` row `FOR SHARE`, which must be canon, active and in the world, else 404;
2. the caller's live assignment rows for (membership, K) `FOR SHARE`, re-read under lock;
3. `resolve_access_context` again, then the edit rule judged on the fresh context. This is never a cached context (ADR §2.8);
4. the head `FOR UPDATE`, or the insert race.

The route also registers a final-check requirement that re-judges the edit rule from the R01 snapshot after the writes.

Pairwise against C11's writers, which take membership, then campaign `FOR UPDATE`, then account, then entity `FOR UPDATE`, then assignment rows:

- A revocation of the editor's own assignment serializes at the editor's membership.
- Any other revocation or assignment serializes at the campaign row.
- Neither order forms a cycle.
- An edit that holds its locks completes first. A revocation that commits first refuses the edit.
- Against the A5c copy, the copy holds the head `FOR SHARE` and the edit waits for `FOR UPDATE` (design §10.1, already analysed).

### 2.6 Revocation, expiry and clock

- **Revocation, replacement and membership end** refuse the next read or edit. A read is judged at the moment of the read. An edit is judged after its waits and again in the final check.
- **Assignments have no real-time expiry** (CHECK: `expires_at IS NULL`). A role's expiry, account status and denies follow R01's final check.
- **Dated assignments** are judged against the one campaign clock the request resolves (ADR §2.4). The edit takes no clock lock. A clock change committed before the final statement is seen. One committed after it does not retract the edit. This is the R-D1 instant residual, the same as C11 R-16, and is documented, not tested.

### 2.7 Isolation

- Every statement is keyed by the route campaign.
- The head is unique per (campaign, character).
- A version's composite foreign key names its own head.
- An edit in A never writes B's profile, world canon, `character.character_descriptions`, `npc_portrayal_profiles` or mechanical state (T85).
- An account's control in B confers nothing in A.

### 2.8 Legacy and disclosure

- **Legacy relationship rows confer neither code** (ADR §2.5 item 5, §2.10). C12 promotes nothing.
- **The profile survives control changes** (design §7). A later controller reads earlier controllers' text, including `profile_notes`, and their display names. ACCESS_CONTROL states this. The Phase 16A interface must say it too.
- **A controller's response has the same key set as the GM's.**
- **No profile text** reaches an audit row, receipt, log, error body or any response other than an authorized read.

### 2.9 Effect on the A5b and A5c rules

- **Source rule.** `player_profile`-origin draft fields use `may_read_player_profile` as their source rule (design §9.1). That rule now includes the controller branch.
  - The only caller this can affect is a draft reader or releaser who is also a live controller of K. That means an owner or a GM with reveal authority, usually one with a `canon.edit` deny on K.
  - For them, copied text is no longer withheld, and they may release it. They can already read the source.
- **The copy stays a GM operation.** It keeps `may_read_player_profile_as_gm` and the D8 edit rule, so a controller cannot copy.

## 3. Decisions

### 3.1 Owner decisions

| ID | Question | Options | Recommendation |
|---|---|---|---|
| OD-C12-1 | May implementation start before actor-a is accepted? | (a) No: wait for actor-a. (b) Yes, on a dedicated branch. (c) Yes, on `phase15/completion`. | **Decided by the owner, 2026-12-02: implementation and independent review proceed on `phase15/completion` before actor-a acceptance.** C12 is the only work proceeding, and no separate branch is created. actor-a acceptance is still required before the C12 merge and before the writer is enabled. The decision grants no actor-a acceptance. (Opus had recommended (b).) |
| OD-C12-2 | Can a GM deny a controller the profile without revoking control? | (a) No profile-specific deny: both codes are refused in role, relationship-type and resource-grant rows, for both effects, and only the whole-character deny or a revocation removes access. (b) Admit a `deny` resource grant of either code on the character, and refuse `allow`. | **Decided by the owner, 2026-12-02: (a).** It is the strictest choice and the simplest third authority. (b) can be added later. T02 implements (a). |
| OD-C12-3 | When does the writer become usable? | (a) The profile-authority record (§7) is made on the reviewed C12 head before the merge; merging ships the writer, and deployment stays operational. (b) Additionally ship it behind a runtime setting that defaults to off. | **Decided by the owner, 2026-12-02: (a).** No runtime setting is added. (b) would add an untested configuration path, and the register already keeps deployment separate. |

### 3.2 Routine resolutions

| ID | Resolution |
|---|---|
| RC-1 | The controller branch is a pure predicate over `control_assignments`, the matrix and `whole_character_denied` (§2.3). `may_read_player_profile` = GM branch **or** controller-read branch. The GM branch is unchanged. |
| RC-2 | The edit request and merge semantics mirror the public-draft save (§2.4). |
| RC-3 | A caller who fails the edit rule gets 403 `player_profile_edit_denied` if they pass the read rule, otherwise the generic 404. This is the D8 pattern. The new code's message is fixed text. |
| RC-4 | No clock lock. The R-D1 residual is documented (§2.6). |
| RC-5 | Migration 152 inserts the two `security.capabilities` rows, which give the display names the effective-access explanation lacked (C11 R-7). It also adds a refusal trigger in the pattern of migration 151. |
| RC-6 | The source rule follows the full read rule (§2.9). Tests pin the consequence. |
| RC-7 | C12 adds no portal change, no audit-history category and no consumer. The controller interface is Phase 16A. |
| RC-8 | The route is `POST /campaigns/{campaign_id}/characters/{character_id}/player-profile`, keyed and optional. It is a finalized post-write route with the O-2 deferred reservation, like the A5c copy. |
| RC-9 | The scope prefix is factored out of `lock_authoring_scope` into a shared helper. The statements and their order stay unchanged, and C20's controller-operation scope can reuse the helper. |
| RC-10 | `app_read_write` gains `INSERT` on the head and versions and `UPDATE` on the head. `DELETE` and `TRUNCATE` stay revoked. `integration_worker` and `app_read_only` gain nothing. Versions stay immutable through the existing trigger. |

## 4. T01: resolve controller profile access

**Files:**

- `src/dnd_ai/domain/access.py`:
  - Declare two module-level constants beside the matrix: `CONTROLLER_PROFILE_READ` and `CONTROLLER_PROFILE_EDIT`.
  - `_CONTROL_ASSIGNMENT_SET` names them. Its contents are unchanged.
- `src/dnd_ai/domain/player_profiles.py`:
  - Add `may_read_player_profile_as_controller` and `may_edit_player_profile_as_controller` (RC-1).
  - `may_read_player_profile` becomes the disjunction.
  - Update the module docstring.
- `src/dnd_ai/queries/player_profiles.py` and `src/dnd_ai/api/player_profiles.py`: docstrings only. Their logic already calls `may_read_player_profile`.
- No migration, no write path and no portal change.

**Acceptance cases:**

- **A1 (unit).** The controller predicates over a synthetic matrix:
  - no assignment, a primary or a co-controller;
  - an assignment of K or of another character;
  - roles with or without `canon.edit`;
  - a whole-character deny;
  - a `canon.edit` deny.

  Read equals the GM branch, or an assignment of K with no whole-character deny. Edit equals the assignment of K with no whole-character deny.
- **A2 (unit).** Three properties hold:
  - The GM-branch equality with `has_effective_character_canon_edit` still holds.
  - The design 9.3 implication (edit rule ⇒ GM read) still holds. C23 folded it into the line-197 test, where it must survive this relaxation.
  - The combined rule equals GM **or** controller.

  The copy pre-check still refuses a controller who lacks `canon.edit`.
- **A3 (structural).**
  - The read-rule identifier test admits exactly the two branches' identifiers.
  - The controller branch names no `has_capability`, `role_capabilities`, `grant_effects`, `character_capabilities`, kind or relationship type.
- **A4 (database, HTTP, new file `tests/database/test_player_profile_controller_access.py`).** Every read row of §2.2 on both GET routes, with:
  - exact key sets equal to the GM's response;
  - every 404 byte-identical to the missing-profile body.

  Assignments come from `tests/factories.py::make_control_assignment`. The dated rows use a campaign clock.
- **A5.** Campaign isolation: K is controlled in A and B, each with a profile carrying markers. Each route returns only its own campaign's profile.
- **A6.** Revocation and replacement go through the real C11 routes. Afterwards the old controller gets 404, a co-controller is unaffected and the new primary gets 200.
- **A7.** The §2.9 consequence, as one pair:
  - A reveal-holding GM with a `canon.edit` deny on K who is a live controller: the copied field is not withheld, and `source_changed` is computed.
  - The same caller without the assignment: the field is withheld.
- **A8.** A controller's read writes no audit row and stores no receipt. Profile markers appear only in authorized read bodies. Reuse the existing marker sweep for the new callers.

**Test adaptations, each replacing a guard rather than reducing coverage:**

- **E37** (`test_player_profiles_structure.py`) is narrowed so that:
  - quoted codes appear only in the two constants;
  - the constants and the matrix are named only by `domain/access.py`, `domain/player_profiles.py` and, for the matrix, `queries/effective_access.py`;
  - files under `database/` still carry no quoted code.
- **E27** (`test_control_assignment_matrix.py`) keeps guarding the two operation codes, which are reserved for C20.
- The A5a reader matrix's "controller" (`test_player_profile_api.py`) is a legacy `primary_controller` relationship row. It stays 404, unchanged, and becomes A4's legacy case evidence.
- `test_no_controller_profile_capability_exists_yet` stays unchanged in T01.

**Mutation probes** (§6), each restored byte for byte:

- The controller branch requires `canon.edit`: the controller rows of A4 fail.
- The whole-character deny check is dropped: the deny row fails.
- Any assignment is accepted for any character: the other-character row fails.

**Documentation:**

- ACCESS_CONTROL §3x: the controller branch replaces "Reserved, not built", and the survival and disclosure note of §2.8 is added.
- §3y: the profile codes now have a consumer.
- This plan's records section.

## 5. T02: write permitted fields

**Files:**

- **Migration `database/migrations/versions/152_controller_player_profiles.py`** (revision id of 30 characters):
  - the two capability rows, inserted by explicit idempotent INSERT, because seeds are frozen;
  - `security.reject_controller_profile_capability_row()` and its triggers on `role_capabilities`, `character_relationship_type_capabilities` and `resource_grants` for both effects (OD-C12-2(a));
  - the grants of RC-10;
  - comments;
  - a lossless downgrade that revokes the grants, drops the triggers and the function, and deletes the rows. Profile data is kept.
- **`src/dnd_ai/commands/_content.py`:** the prefix helper (RC-9).
- **New `src/dnd_ai/commands/player_profiles.py`:** `lock_controller_profile_scope`, the final-check requirement, and `edit_character_player_profile`. Errors live in `domain/player_profiles.py`.
- **`src/dnd_ai/api/player_profiles.py`:**
  - the request model;
  - a pre-check dependency, which runs before the idempotency lookup (RC-3);
  - the POST endpoint, which writes the audit row and receipt.
- **R01 registration** of RC-8: the finalized and deferred-reservation inventories, following their generation procedure; `tests/r01_manifest.py`; and any scope registry the structural tests require.
- **Documentation:**
  - ACCESS_CONTROL §3x: the edit route and its refusals, locks, receipts and audit;
  - the `docs/api/identity-and-access.md` operation row, which the documentation checker requires;
  - DATABASE_MODEL: grants, capability rows and the writer;
  - one dated line in the [player-profile design](player-profile-design.md) §4.6 recording that P03-B's writer arrived in C12;
  - this plan's records.

**Acceptance cases:**

- **B1 (T85).**
  - The primary creates the profile (201) and a co-controller updates it (200).
  - Each version is attributed to its editor, and the GET shows `edited_by`.
  - Row snapshots before and after show these unchanged: `character.character_descriptions`, K's `core.entities` row and `row_version`, `npc_portrayal_profiles`, K's campaign mechanical state rows, and K's profile in B.
- **B2.** Omitted fields are untouched. An explicit `null` or blank text clears. 4,000 characters are accepted and 4,001 refused (422). An unknown key, an extra key, or a body with no field is 422. All eleven fields are editable.
- **B3.** The §2.4 token outcomes: `stale_write` in both directions and `player_profile_missing`. A no-op is 200 `changed: false` and writes no version and no audit row.
- **B4.** The §2.2 edit column, including the 403 for a GM who is not a controller and acceptance of a controller who has a `canon.edit` deny.
- **B5.** A revocation, a primary replacement or a membership end committed before the edit refuses it, with nothing written.
- **B6.** Idempotency:
  - a keyed replay returns the receipt and writes no second version;
  - a replay after revocation is refused before the lookup and discloses nothing;
  - the same key with a different body gets the idempotency 409;
  - refusals store nothing.
- **B7.** Audit rows hold field codes only. Receipts, error bodies and `caplog` at DEBUG over the edit flow hold no profile marker.
- **B8 (migration 152).**
  - Up, down, up, and `alembic check`.
  - Grants per role, checked as the role: `app_read_write` can insert and update and cannot delete or truncate. A version update is refused by the trigger.
  - The capability rows exist, with their display names in the effective-access explanation.
  - The refusal trigger fires on each of its three tables.
- **B9.** A commit-time failure, forced with P3's deferred-trigger technique, leaves no head, version, audit row or receipt, and answers 5xx.
- **B10 (structural).**
  - Only `commands/player_profiles.py` writes the profile tables.
  - The route manifest and the R01 registries include the route.
  - The scope's statement order matches §2.5, pinned as the copy command's order is pinned.

**Races.** These run over real HTTP using `tests/http_race_support.py` (`StatementGate`, `wait_until_blocked`) and `pg_blocking_pids`, with the existing automatic pre-test settle. Each asserts status codes, rows, audit rows and receipts, and that no deadlock occurred:

- **R1. Revocation of the editor's assignment against an edit, in both orders.**
  - The edit holds its locks first: the revocation waits, the edit commits, then the revocation commits.
  - The revocation holds first: the edit waits, then is refused, and nothing is written.
- **R2. Two controllers with the same token.** The second waits on the head and gets `stale_write`. Exactly one new version exists.
- **R3. A keyed GM copy against an edit.** The copy holds the head `FOR SHARE`, the edit waits, both commit, and the GM read shows `source_changed: true`. This replaces the fixture writer of A5c race C1 with the real route for this one order. C1's fixture-writer cases stay.
- **R4. A role revocation against a keyed edit.** The revocation holds first. The edit is refused and stores no receipt, with no 40P01 (the O-2 serialization).

**Test adaptations, each replacing a guard:**

| Existing test | Change |
|---|---|
| `test_nothing_in_src_writes_the_profile_tables` | Only the new command writes them (B10) |
| `test_only_the_read_query_the_metadata_and_the_registries_name_the_profile_tables` | Adds the command module |
| `test_the_player_profile_routes_are_get_only_and_filtered_by_campaign_view` | Two GETs and one POST, all filtered by `campaign.view` |
| The schema file's grant tests (`…select_only…`, `…every_write_is_refused…`) | The RC-10 grants: `DELETE`, `TRUNCATE` and version updates stay refused |
| `test_no_controller_profile_capability_exists_yet` | Replaced by B8's vocabulary and refusal tests |
| `tests/database/test_role_grants.py` exemption entries for the head and versions | Their stated grants and revision are updated (the schema file still asserts the grants) |
| E37's `database/` clause | Admits migration 152 only |
| Effective-access display tests | Show display names instead of raw codes |

Ending D18's "no production writer" is the transition the owner already approved in D18: "P03-B must deliver the write privileges".

**Mutation probes:**

- Judge the edit from the early context (skip the re-read under lock): R1's revocation-first order fails.
- Omit the final-check requirement: the R01 requirement or structure tests fail.
- Skip the token comparison: B3 fails.

## 6. Testing policy

This applies [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification) and the [rubric](test-grading.md).

- **Implementation.** Run the affected files: everything named above, plus:
  - `test_player_profile_*.py` and `test_character_player_profiles_*.py`;
  - `test_player_profile_copy*.py` and `test_character_public_profile_*.py`;
  - `test_control_assignment_*.py`;
  - the R01 structure and route-shape unit tests, and `test_data_classification_schema.py`;
  - for T02, the migration, role-grant and effective-access tests.

  Run `ruff format --check`, `ruff check`, `mypy src`, `git diff --check` and the documentation checker. Mutation probes are only those listed. No local full suite is required.
- **Each case protects a named rule** (rubric scores of 5 or more). The reader and edit matrices are table-driven unit or HTTP cases, not one database setup per input. The races are one per distinct handoff, not per order, wherever the order adds no new outcome.
- **Harness.** Reuse the existing helpers. Do not add forced collection, freezing, longer deadlines, sleeps, or new arrival or deadline machinery. Report a race failure with its run and keep it on record. One recorded rerun is allowed under §11.3.
- **Checkpoint.** Complete passing CI on the final PR head. CI omits four checks, and each must be run on that head and recorded:
  - the documentation checker;
  - `git diff --check`;
  - `uv lock --check`;
  - coverage measurement. For coverage, record the unit-suite coverage of the changed modules against the rubric's unit target.
- **Separate events.** C12 changes no portal, so no browser, accessibility or zoom check is created. Human review, actor-b, Phase 16A and owner acceptance keep their own gates.

## 7. Commits, review and checkpoint

1. **T01:** one implementation commit, `feat(access): read the player profile through live control (P15-C12-S01-T01)`, then one records commit.
2. **T02:** starts from T01's commit. One implementation commit, `feat(api): controllers edit the campaign player profile (P15-C12-S01-T02)`, then one records commit.
3. **Luna's review:** T01, T02 and the combined S01. The review explicitly includes the four [profile-authority](work-register.md#profile-authority) checks:
   - campaign-bound live assignment;
   - only the eleven D13 fields are writable;
   - a stale version is refused;
   - an edit after revocation is refused.

   The verdict and the profile-authority record go into the register.
4. **The C12 PR**, with S01 only. It waits for the §1 merge conditions. Merged is not accepted. [actor-b](work-register.md#actor-b) additionally needs C20 merged and profile-authority enabled.

## 8. Stop conditions

Stop and report instead of proceeding if any of these occurs:

- Any change is needed to:
  - C11's resolver, matrix contents or assignment storage;
  - the order of the C11 writers' locks;
  - the GM branch;
  - the copy or release rules beyond §2.9;
  - `lock_authoring_scope`'s statements.
- A deadlock (40P01), a lock cycle, or a race outcome outside §5 is observed.
- An existing assertion would have to be removed or weakened beyond the adaptations listed in §4 and §5. That is a coverage reduction and needs owner approval.
- Profile text would reach an audit row, receipt, log, error body or any non-read response.
- The R01 checker requires a new reviewed reader class, or a write to an authority-reader table.
- A portal, seed, or `security.resource_grants` behaviour change appears necessary, or the owner reverses OD-C12-2(a) or OD-C12-3(a).

## 9. Implementation prompts

### 9.1 T01 (Claude Code Sonnet)

> **Implement P15-C12-S01-T01 only: controllers read the campaign player profile.** Plan: `docs/delivery/p15-c12-s01-controller-profile-plan.md` (§1–§4, §6–§8).
>
> **Gate (check first; stop if it fails).** The work register's C12 row must record the owner's decision OD-C12-1 (2026-12-02): implementation on `phase15/completion` before actor-a acceptance. That decision is not actor-a acceptance. Nothing in this task merges, opens a PR or enables the writer.
>
> **Branch and baseline.**
> - Work on `phase15/completion`. Do not create another branch.
> - Fetch `origin`. The baseline is the commit `docs: record OD-C12-2(a) and OD-C12-3(a) for the C12 plan and register` (`1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1`), which follows `docs: record OD-C12-1 and amend the C12 plan and prompts`. Confirm that local HEAD and `origin/phase15/completion` both equal it and the worktree is clean, and record its full SHA. If HEAD differs, stop and report.
> - Preserve every untracked or unrelated file.
>
> **Read** the plan, ADR 0021 (§2.4, §2.5, §2.9, §7), the player-profile design (§8.2, §9.1), ACCESS_CONTROL (§3x, §3y), `docs/delivery/test-grading.md` and DEVELOPMENT §11.3.
>
> **Change, exactly as plan §4 says:**
> - Add `CONTROLLER_PROFILE_READ` and `CONTROLLER_PROFILE_EDIT` in `domain/access.py`. The matrix names them, and its contents are unchanged.
> - Add `may_read_player_profile_as_controller` and `may_edit_player_profile_as_controller` in `domain/player_profiles.py`. They read only `access.control_assignments`, `CONTROL_ASSIGNMENT_CAPABILITIES` and `whole_character_denied`. Never use `has_capability`, role capabilities, grant allows, kinds or relationship types.
> - `may_read_player_profile` becomes GM branch **or** controller-read branch.
> - Update the docstrings in the query, API and domain modules.
> - Do not touch the GM branch, the copy or release rules, the matrix contents, the resolver, migrations, any write path or the portal.
>
> **Tests:**
> - A1 to A8 as plan §4 specifies. Put the database and HTTP cases in `tests/database/test_player_profile_controller_access.py`. Create assignments with `tests/factories.py::make_control_assignment`, and use the real C11 routes for revocation and replacement.
> - Keep the design 9.3 implication assertion that C23 folded into `test_the_gm_branch_is_exactly_effective_character_scoped_canon_edit`. The combined-rule assertion changes from equality to GM **or** controller.
> - Make only the adaptations listed in §4 (E37, E27). If any other existing assertion would have to be removed or weakened, stop: that is a coverage reduction needing owner approval.
>
> **Verify:**
> - Run the affected files named in plan §6 against the local PostgreSQL 18 from `.env`.
> - Run the three §4 mutation probes. Restore each file byte for byte, and confirm it with a hash.
> - Run `ruff format --check`, `ruff check`, `mypy src`, `uv run python scripts/check_documentation.py` and `git diff --check`.
> - No local full suite is required (§11.3). Explain a specific risk before launching one.
> - Reuse the existing race and support helpers. Add no forced collection, freezing, sleeps or deadline changes.
> - Report every failure. One recorded rerun is allowed for an apparent intermittent failure.
>
> **Stop conditions:** plan §8.
>
> **Deliver:**
> - One implementation commit: `feat(access): read the player profile through live control (P15-C12-S01-T01)`.
> - Then one records commit. It adds a T01 entry to plan §10 (SHA, files, each run with its counts, probes, deviations and limits) and sets the register T01 row to "Ready for Luna".
> - Update ACCESS_CONTROL §3x and §3y in the implementation commit.
> - Do not push, open a PR or merge. Report both full SHAs and the parent.

### 9.2 T02 (Claude Code Sonnet)

> **Implement P15-C12-S01-T02 only: controllers edit the campaign player profile.** Plan: `docs/delivery/p15-c12-s01-controller-profile-plan.md` (§1–§3, §5–§8).
>
> **Start conditions.**
> - Work on `phase15/completion`, starting on T01's records commit, under the same OD-C12-1 decision. Verify it again in the register.
> - Record the branch, HEAD (which must contain T01's implementation and records commits) and a clean worktree.
> - OD-C12-2(a) is the owner's decision (2026-12-02): implement (a). Verify it in the register. If the register records anything else, stop and ask for an amended plan.
> - OD-C12-3(a) is the owner's decision (2026-12-02) and adds no runtime setting. Nothing in this task enables the writer.
>
> **Change, exactly as plan §5 says:**
> - **Migration** `152_controller_player_profiles`:
>   - the two capability rows, by idempotent INSERT;
>   - `security.reject_controller_profile_capability_row()`, with triggers on `role_capabilities`, `character_relationship_type_capabilities` and `resource_grants` for both effects;
>   - the RC-10 grants;
>   - comments;
>   - a lossless downgrade that keeps profile data.
> - **Prefix helper** (RC-9) factored out of `lock_authoring_scope`. Its statements and their order must stay unchanged; if they cannot, stop.
> - **New module `commands/player_profiles.py`:**
>   - `lock_controller_profile_scope`, in the §2.5 order: prefix, then character entity `FOR SHARE`, then the caller's live assignment rows `FOR SHARE`, then a fresh `resolve_access_context` and the edit rule, then the head `FOR UPDATE` or the insert race;
>   - the final-check requirement;
>   - `edit_character_player_profile`, with the §2.4 semantics.
> - **Errors** in `domain/player_profiles.py`, including 403 `player_profile_edit_denied`, whose message is fixed text.
> - **API.** `POST …/player-profile`: a request model on `BaseAuthoringRequest` (the eleven fields, `expected_row_version`, at least one field), a pre-check before the idempotency lookup (RC-3), the fingerprint `{"character_id", **body}`, an audit row holding field codes only, and a receipt with no text.
> - **R01 registration** as a finalized, deferred-reservation, keyed-optional post-write route (RC-8). Follow the inventory's generation procedure and update `tests/r01_manifest.py`.
> - **Documentation** as plan §5 lists, including the operation row the documentation checker requires.
>
> **Tests:**
> - B1 to B10 and the races R1 to R4. The races run over real HTTP with `tests/http_race_support.py` (`StatementGate`, `wait_until_blocked`) and `pg_blocking_pids`. Observe each wait before releasing it, and assert rows, audit rows, receipts and no 40P01.
> - Make only the §5 adaptations. Any other weakened assertion is a stop.
>
> **Verify:**
> - Run the affected files named in plan §6 and the migration tests, including up, down and up and `alembic check` against local PostgreSQL 18.
> - Run the three §5 mutation probes, each restored byte for byte.
> - Run `ruff format --check`, `ruff check`, `mypy src`, the documentation checker and `git diff --check`.
> - No local full suite is required. Report every failure, and keep a race failure on record with its run.
>
> **Stop conditions:** plan §8.
>
> **Deliver:**
> - One implementation commit: `feat(api): controllers edit the campaign player profile (P15-C12-S01-T02)`.
> - Then one records commit. It adds a T02 entry to plan §10 and sets the register T02 and S01 rows to "Ready for Luna (T01, T02, combined S01 and the profile-authority checks)".
> - Do not push, open a PR, merge or enable anything. Report the full SHAs and the parent.

## 10. Records

### 10.1 T01: controller read branch (2026-12-02)

- **Baseline:** `1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1` (`docs: record OD-C12-2(a) and OD-C12-3(a) for the C12 plan and register`), equal to `origin/phase15/completion`, clean worktree. Parent of the implementation commit.
- **Implementation commit:** `9bd9b003769977411e1590cc7d541b09342d3d02`, `feat(access): read the player profile through live control (P15-C12-S01-T01)`. Unpushed at the time of writing; pushed with this records commit.
- **Gate:** OD-C12-1, OD-C12-2(a) and OD-C12-3(a) are recorded in the register. actor-a is not accepted, and nothing here grants acceptance. No PR was opened.
- **Files (10, no migration, no write path, no portal):**
  - `domain/access.py`: `CONTROLLER_PROFILE_READ` and `CONTROLLER_PROFILE_EDIT`, named by `_CONTROL_ASSIGNMENT_SET`. The matrix contents are unchanged.
  - `domain/player_profiles.py`: `may_read_player_profile_as_controller`, `may_edit_player_profile_as_controller` and their one helper `_controller_holds`. `may_read_player_profile` is the GM branch **or** the controller branch.
  - Docstrings only: `queries/player_profiles.py`, `api/player_profiles.py`. ACCESS_CONTROL §3x and §3y.
  - Tests: `tests/unit/test_player_profile_controller_branch.py` (A1, A2, and no role, relationship or allow grant confers either code), `tests/database/test_player_profile_controller_access.py` (A4 to A6, A8), `tests/database/test_player_profile_controller_copy_source.py` (A7).
  - Adaptations: `test_player_profiles_structure.py` (E37 narrowed to the two constants; the read-rule identifier test now names each branch's sources; the GM-branch test keeps the design 9.3 implication and asserts combined = GM or controller), `test_control_assignment_matrix.py` (a comment only: E27 still guards all four codes against a literal under `api` and `commands`, which is a superset of the plan's "two operation codes").
- **Verification (PostgreSQL 18 from `.env`, targeted only, no local full suite):**
  - Unit: `test_player_profiles_structure`, `test_player_profile_controller_branch`, `test_control_assignment_*`, `test_data_classification`, `test_r01_*`, `test_api_app`: 722 passed.
  - Database, final tree: `test_player_profile_*`, `test_character_player_profiles_*`, `test_character_public_profile_*`, `test_control_assignment_*`, `test_data_classification_schema`, `test_r01_s2_profile_routes`: 537 passed in 519 s.
  - `ruff format --check` (1,023 files), `ruff check`, `mypy src` (307 files), `scripts/check_documentation.py` and `git diff --check`: clean.
- **A failure, kept on record.** The first two database runs on the pre-fix tree each failed one case, `test_character_player_profiles_schema.py::test_the_runtime_roles_can_read_the_profile_and_every_write_is_refused_by_the_database` (`assert 8 == 1` on `count(*) FROM campaign.character_player_profile_versions`), with 536 others passing. The first run's message was cut off by a `tail`; the second run reproduced it. Cause: my new `test_player_profile_controller_access.py` seeded committed profiles on the `w` fixture stack, which does not remove them, and that schema test counts the whole table. It passed alone (6 s) and with its sibling migration file (29 passed), and failed whenever the new access file ran first in the same database. Fix: an autouse `_tidy_profiles` fixture in the new file deletes its profiles. The final run above is the first run on the fixed tree. This was an isolation defect of the new test, not an intermittent failure, so no §11.3 rerun was spent.
- **Mutation probes (each restored byte for byte; the file hash was identical before and after):**
  - The controller branch also requires `canon.edit`: 9 of the 10 new cases fail (every controller row of A4, A5, A6, A7, A8 and both unit matrices).
  - The whole-character deny check is dropped: the deny row of A4 and the unit matrix fail.
  - Any assignment is accepted for any character: the other-character row of A4 and the unit matrix fail.
- **Deviations and limits:**
  - `whole_character_denied` is also true for a caller without `campaign.view`. The route's `campaign.view` dependency already refuses such a caller, and the unit matrix pins the combined behaviour.
  - A4's dated rows use a clock set with `make_timeline_clock` and three dated windows (live, ended, upcoming) plus the no-clock phase. The half-open boundary itself is C11's tested behaviour and is not repeated here.
  - A7 lives in its own file because its fixtures (the Gate's `m`) collide with the C11 scene's `m`.
  - No reduction of an existing assertion. Nothing enables the writer (OD-C12-3(a)).
- **Luna's review range:** `1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1..9bd9b003769977411e1590cc7d541b09342d3d02` (T01 implementation), plus the records commit that follows it.

### 10.2 T01 independent review (2026-12-02)

- **Verdict: PASS WITH VERIFICATION LIMITS**, for T01 only. This review does not approve combined S01, T02, the profile-authority record, actor-a acceptance, a checkpoint PR or a merge.
- **Scope and ancestry:** reviewed baseline `1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1` through implementation `9bd9b003769977411e1590cc7d541b09342d3d02`; records commit `a0a3cdfa23410e50033cd1d7d197537486fe4fc1` is its child and HEAD on `phase15/completion`. The branch tracks `origin/phase15/completion`; the review began with a clean worktree. Implementation scope is the 10 recorded paths, with no migration, writer, command, portal or other out-of-scope change.
- **Contract review:** the GM read remains exactly effective character-scoped `canon.edit`; controller read is a separate OR branch using only the resolved assignment for this character, the role matrix and whole-character deny. `canon.edit` deny does not remove a controller read, while whole-character deny does. Role, legacy relationship and allow-grant sources do not confer controller access. Primary/co-controller, no-clock and dated windows, revoke/replace, campaign isolation, generic 404s, account/membership/clock resolution and the existing `campaign.view` route gate are covered by the inspected tests and targeted checks. The edit predicate is domain-only and unused by a route or command; E27 remains unchanged in behavior and still rejects all four reserved profile/operation literals in `api` and `commands`, preserving the T01/T02 staging boundary. Copy remains gated by GM authority. Source-profile visibility is evaluated by the combined read rule; the regression test exercises withheld draft content and release eligibility before and after a live controller assignment. Existing GM/profile and assignment code paths remain compatible in the targeted checks.
- **Cleanup review:** `_tidy_profiles` removes both version and head rows for the fresh timeline created by each test's `World` fixture, with replication-role triggers disabled for teardown. Its scope includes the deliberate second campaign/profile in the campaign-isolation case; those rows are also created by that case. Other fixture state is not deleted. This does not mask campaign isolation, which asserts both campaigns' distinct profile markers before teardown. The runtime-role schema count test passed when collected after the new controller-access file.
- **Review checks:** `uv run pytest tests/unit/test_player_profile_controller_branch.py tests/unit/test_player_profiles_structure.py tests/unit/test_control_assignment_matrix.py -q` — 157 passed. `uv run pytest tests/database/test_player_profile_controller_access.py tests/database/test_player_profile_controller_copy_source.py tests/database/test_player_profile_api.py tests/database/test_character_player_profiles_schema.py tests/database/test_character_player_profiles_migration.py tests/database/test_player_profile_provenance_restrictions.py tests/database/test_character_public_profile_restrictions.py -q` — 78 passed. `uv run pytest tests/database/test_control_assignment_resolution.py tests/database/test_api_effective_access.py tests/database/test_control_assignment_clock_routes.py -q` — 60 passed. Each database invocation emitted only the existing Starlette/httpx deprecation warning. No local full suite was run.
- **Prior implementation evidence remains separate:** the first two database attempts each failed `assert 8 == 1` because committed profile test data remained; the first output was truncated and the second reproduced the assertion. The cleanup correction preceded the final 537-pass run. These were test-isolation failures, not intermittent product failures. The recorded mutation probes and exact byte-for-byte restoration were inspected as implementation evidence; they were not rerun in this review.
- **Findings and scoring:** no concrete defect was found, so there is no finding score or correction request. The cleanup's broad timeline predicate was examined against the fixture lifecycle and the campaign-isolation case and found bounded to test-created profile rows. Verification limits are the T01-only scope and the separately retained acceptance/merge gates.

### 10.3 T02: controller edit (2026-12-02)

- **Actual baseline:** `004630162c877a8bc0577bc8ab52afdb5b66a682` (`docs: record Luna's T01 review (PASS WITH VERIFICATION LIMITS) for C12`), equal to `origin/phase15/completion`, with a clean worktree apart from the owner's review edits that this commit recorded. It is T01's reviewed records tip.
- **Implementation commit:** `5b214dd898fa0a910380f214e2e1c587937af342`, `feat(api): controllers edit the campaign player profile (P15-C12-S01-T02)`, parent `004630162c877a8bc0577bc8ab52afdb5b66a682`.
- **Gate:** OD-C12-1, OD-C12-2(a) and OD-C12-3(a) are in the register; implementation proceeded before actor-a acceptance, which is **not granted**. No PR was opened and nothing enables the writer beyond what merging would ship (OD-C12-3(a), no runtime setting).
- **What it does.** `POST /campaigns/{campaign_id}/characters/{character_id}/player-profile`, keyed and optional, filtered by `campaign.view`, in the authoring-scope R01 family with the deferred reservation:
  - the edit rule (`controller_edit_refusal`, plan RC-3) runs in a pre-check before the idempotency lookup, again in the command under the locks (a fresh `resolve_access_context` after the prefix, the character entity `FOR SHARE` and the caller's live assignment rows `FOR SHARE`), and as the plan requirement `player_profile.controller_edit`, judged at the final check;
  - then the head `FOR UPDATE` (or the insert race), the token (`stale_write` both ways, `player_profile_missing`), the merge, a head update that bumps `row_version`, one complete attributed version, one audit row of field codes, the receipt, and `plan.finalize`;
  - a no-op writes nothing (200, `changed: false`); a creation that sets nothing writes nothing.
- **Files (production).** `database/migrations/versions/152_controller_player_profiles.py` (two capability rows, `security.reject_controller_profile_capability_row()` and its triggers on `role_capabilities`, `character_relationship_type_capabilities` and `resource_grants` for both effects, RC-10 grants, comments, lossless downgrade); `commands/_content.py` (`lock_campaign_actor_prefix`, factored out of `lock_authoring_scope` with its statements and order unchanged, RC-9); new `commands/player_profiles.py` (the only writer); `api/player_profiles.py` (request model, pre-check, route); `domain/player_profiles.py` (`PlayerProfileEditDeniedError`); `persistence/tables/campaign.py` (the two table comments, which `alembic check` compares); `commands/membership_end_plans.py` (the pin of the new `resource_grants` trigger in `GRANT_TRIGGERS`, which the R01 declaration catalogue test requires); `api/r01_pending_routes.py` and `tests/r01_manifest.py`, `tests/r01_route_manifest.json` (regenerated: one finalized and one deferred route). Documentation: ACCESS_CONTROL §3x and §3y, `identity-and-access.md` (operation row), DATABASE_MODEL §6.5a, `reference/tables.md` (revision head), the player-profile design §4.6, this plan.
- **Tests added.** `tests/unit/test_player_profile_controller_edit_rule.py` (the decision table and the requirement over constructed snapshots); `tests/database/test_player_profile_controller_edit.py` (B1 to B7, B9 and the requirement-order case); `tests/database/test_player_profile_controller_edit_races.py` (R1a, R1b, R2, R3, R4); `tests/database/test_controller_player_profiles_migration.py` (B8 and the explanation display names); B10 as `test_only_the_controller_edit_command_writes_the_profile_tables` and `test_the_controller_edit_scope_locks_in_the_designed_order_and_uses_no_operation_allow_list` in `test_player_profiles_structure.py`.
- **Adaptations of existing tests.**
  - Listed in plan §5: `test_player_profiles_structure.py` (the one writer; the table-naming set gains `commands/player_profiles.py` and, for the audit row's table name, `api/player_profiles.py`; the two GETs and one POST; E37's `database/` clause admits only migration 152; the module guard admits the route's one command import); `test_character_player_profiles_schema.py` (the RC-10 grants; the capability test replaced by the vocabulary rows' test); `test_role_grants.py` (the two exemption entries).
  - **Not listed in §5, forced by the new route or grants, and flagged for Luna:** the inventory counts in `test_r01_authorization_structure.py` (156 to 157), `test_r01_e1_route_shape.py`, `test_r01_e2_route_shape.py` and `test_r01_o2_structure.py` (129 to 130 deferred, 131 to 132 reviewed, authoring family 74 to 75), `test_r01_e4_route_shape.py`, `test_r01_pending_routes.py`, `test_r01_s5e6_route_shape.py` and `test_r01_e2_route_shape.py` (192 to 193 finalized), and the S2 residual set in `test_r01_pending_routes.py`; the command-name prefix list of `test_r01_s2_route_shape.py` gains `edit_`; `test_r01_o2_structure.py`'s evidence-statement guard now names `lock_campaign_actor_prefix`, the function that holds the unchanged statements; `test_assign_control_delegation_migration.py` checks that revision 151 is in the history, not that it is the head; `test_player_profile_provenance_schema.py` pinned "148 widened no write privilege" and now names RC-10's exact grants (INSERT and UPDATE on the head, INSERT on the versions, nothing else, nothing on the catalog). No assertion was removed; each guard became an exact statement of the new state. E27 is **unchanged**: no route or command passes any of the four codes as a literal.
- **Verification (PostgreSQL 18 from `.env`, targeted; no local full suite).**
  - Static: `ruff format --check` (1,029 files), `ruff check`, `mypy src` (308 files), `uv lock --check`, `scripts/check_documentation.py` and `git diff --check`: clean on the implementation commit.
  - Unit (`tests/unit`, whole directory): 2,053 passed and 1 failed, the known environmental `test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`. The nested-session probe that failed in earlier C23 runs passed in both whole-directory runs here.
  - Database, one invocation: the profile, public-profile, control-assignment, schema, migration, role-grant, effective-access, capability, scope-lock and R01 route files: **1,259 passed, 4 skipped, 1 failed** (see the failure below), 1,018 s. The other 858-test run before it (smaller list): 1 failure, below.
  - The new files after the last fixes: the edit and race files with `test_relationship_capability_defaults.py`: 50 passed.
  - Migration 152: up, down, up and `alembic check` pass, with a populated 151 database; the grants are checked as `app_read_write`; the trigger refuses each code, each effect and each of the three tables.
- **Failures and incomplete runs, kept.**
  1. Before the unit adaptations, a whole-directory unit run failed 16 (14 counted pins and structure guards of this change, plus the two known ones). All 14 were adapted as above.
  2. The first database run of the final file set failed `test_player_profile_provenance_schema.py::test_the_new_columns_are_commented_indexed_and_the_grants_are_unchanged` (it pinned the pre-152 grants; adapted above) and a second batch failed `test_r01_s5e4_access_grants.py::test_the_declarations_hold_against_the_live_catalogue` (the new `resource_grants` trigger was unpinned; the pin was added with the md5 of the function, checked against the live catalogue).
  3. The final database invocation failed `test_relationship_capability_defaults.py::test_revoking_the_relationship_removes_the_perspective_on_the_next_call` (`relationship belongs to world <NULL>`). Cause: my B4 case made a **dated** assignment on the Gate cast, whose `drop_gate` deletes with triggers off and left an orphan row that this test's unscoped `UPDATE` then hit. The new edit and race modules now delete their assignment rows in an autouse fixture. The same two modules plus that test then passed together (50 passed). This was an isolation defect of the new test, not an intermittent failure; no section 11.3 rerun was spent. (The T01 file `test_player_profile_controller_copy_source.py` leaves one **ongoing** assignment row the same way; it is harmless to that test and was left unchanged.)
  4. Test-authoring failures during development (a campaign B without an owner, a receipt query on a missing column, a replay body assertion, a `\x08` that crept into one regular expression and made a probe watcher match nothing) were fixed before any commit; the last one meant the first mutation probe passed when it should have failed, which is why that probe was re-run.
  5. The local full suite was not run.
- **Mutation probes (each restored byte for byte; the file hash was identical before and after):**
  - Judge the edit from the early context (the fresh re-read under lock is skipped): R1b (revocation first, an **unkeyed** edit, which also asserts that no profile statement ran) and R4 fail. A keyed edit waits earlier, on the plan's campaign evidence, so R1b is unkeyed by design.
  - Omit the final-check requirement: the requirement-order case fails (`route.campaign.view` then `player_profile.controller_edit`, fresh and replayed).
  - Skip the token comparison: B3, the keyed B6 case and R2 fail.
- **Deviations and limits.**
  - The acceptance cases were written **after** the first working implementation of the command, not before it, so there is no test-first record; each case was instead shown to fail under a mutation or an assertion check where it guards a rule above.
  - The response carries `changed_fields`; the stored receipt does not, because the shared `replay_body` keeps ids, flags and numbers only. A replay therefore returns the receipt without that list (tested). Plan §2.4 said the receipt would hold it; changing the shared receipt filter was out of scope.
  - A keyed request takes the campaign evidence lock before the command runs; an unkeyed request's first wait is the command's own prefix.
  - The command imports `_character_row` and `_require_canon_and_active` from `commands/character_public_profile.py` instead of duplicating them.
  - No account requirement was added: the account is locked and checked in the prefix, as for the other authoring routes.
  - The clock-ordering contract is unchanged: no clock lock, and the R-D1 instant residual is documented in ACCESS_CONTROL and not tested.
  - The effective-access display check reuses C11's `ContentSetup` scene.
- **Luna's review ranges.** T02 implementation: `004630162c877a8bc0577bc8ab52afdb5b66a682..5b214dd898fa0a910380f214e2e1c587937af342`. Combined S01 (T01 and T02): `1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1..5b214dd898fa0a910380f214e2e1c587937af342`, plus this records commit. T01 is already reviewed (§10.2). The four profile-authority checks (campaign-bound live assignment, only the eleven D13 fields writable, a stale version refused, an edit after revocation refused) and actor-a acceptance remain outstanding.

### 10.4 T02 and combined S01 independent review (2026-12-02)

- **Verdicts:** T02 — **CHANGES REQUIRED**. Combined S01 — **CHANGES REQUIRED**, because T02 does not yet satisfy the receipt contract and has an account-status gap on keyed replays. T01's §10.2 **PASS WITH VERIFICATION LIMITS** carries forward; no T01 regression was found. These verdicts are not actor-a acceptance, the profile-authority record, checkpoint approval or merge approval.
- **Ancestry, branch and scope:** T02 baseline `004630162c877a8bc0577bc8ab52afdb5b66a682` is the parent of implementation `5b214dd898fa0a910380f214e2e1c587937af342`; records `67a76b3aba37f88850260674f28696dbc75b0604` follows it and was HEAD on `phase15/completion`. Combined baseline `1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1` is an ancestor. The review began with a clean worktree tracking `origin/phase15/completion`. T02 changed the planned writer, migration, shared lock-prefix, API and documented/tested surfaces; it adds no portal, consumer, runtime switch or unrelated feature. The temporary review probes were removed; only this plan and the work register are being updated.
- **Four profile-authority checks:** (1) **PASS** — campaign-bound live assignment, requested-character binding and whole-character deny are enforced in the request pre-check and fresh command check; the assignment-resolution and edit cases cover primary/co-controller and foreign scope. (2) **PASS** — only the eleven D13 fields are requestable and writable; extra fields are refused, and state-diff tests cover the profile separately from character identity and mechanical state. (3) **PASS** — stale tokens are refused in both directions and lost insert races; the token tests and same-token race assert only one version wins. (4) **PASS** — a committed assignment revocation, replacement or membership end refuses the next edit, and R1b tests a revocation that wins while an unkeyed edit waits. The profile-authority checks pass as bounded behavioral checks; this does not close the separate R01 account-on-replay finding below.
- **Other contract review:** role, relationship-type and generic resource-grant paths cannot supply either profile capability; the edit is separate from `canon.edit` and `CONTROLLER_OPERATIONS`. The controller write cannot change the other campaign's profile, canon, descriptions, NPC portrayal or mechanical state. Version snapshots are complete and attributed; omitted fields merge, null/blank clears, identical results create no version/audit row, and audit/log/error text does not expose profile content. Copy remains a GM operation. Source visibility uses the combined profile-read rule. No discrepancy was found in lock-prefix statement order, transaction handling or R01 evidence placement for existing `lock_authoring_scope` callers; the selected S3 authoring routes and the R01 structural checks passed.
- **Finding F1 — replay receipt omits `changed_fields` (score 6: exposure 2, consequence 1, additional evidence 3).** A fresh response returns `changed_fields` codes, while `finish_campaign_idempotency` stores `replay_body(payload)`, which drops the list. The existing B6 assertion explicitly expects the replay response to omit it. Plan §2.4 names `changed_fields` as part of the receipt, so the stored receipt and replay do not meet the task contract. This is an incomplete response on a retry, recoverable by refetch, but it is a directly specified and independently asserted field. The shared helper's filter does not waive the route contract. **Bounded correction:** persist and replay this route's `changed_fields` only when it is a list of codes from `PLAYER_PROFILE_FIELDS` (or extend the shared filter with an equally closed, validated rule); update B6 to assert the promised fresh/replay receipt shape while retaining the no-profile-text assertion.
- **Finding F2 — inactive account is not checked on a keyed replay (score 7: exposure 1, consequence 2, additional evidence 4).** A new write takes `lock_campaign_actor_prefix`, which locks the caller's account `FOR SHARE`, checks its active status after preceding lock waits and holds the row through finalization. A keyed replay returns before the command and never takes that prefix. Neither `route.campaign.view` nor `player_profile.controller_edit` declares `account=True`, and `resolve_access_context` alone does not reject an account disabled after authentication. A temporary probe disabled the account in a separate committed transaction immediately before the replay's final snapshot; the replay still returned 201 with the stored receipt. **Bounded correction:** register `active_account_requirement()` on this route's plan before the idempotency lookup, so both a fresh write and replay receive the R01 account check; retain the prefix lock for fresh command execution. Add a replay test that disables the account after the pre-check/key wait and asserts the established 404 and no receipt disclosure.
- **Finding F3 — final controller check lacks behavioral regression evidence (score 8: exposure 1, consequence 3, additional evidence 4).** The existing requirement-order test spies on the names/order in `AuthorizationPlan.finalize`; it detects omission structurally, but the committed behavioral suite does not prove a changed authority state at that final point. A temporary targeted mutation probe advanced the campaign clock to end a dated assignment after the command's fresh authorization and immediately before `finalize`: the real final requirement refused and rolled back; when the probe omitted only `player_profile.controller_edit`, the same flow wrote successfully. Thus the final requirement is effective and necessary, and the implementation currently includes it, but the structural assertion is the only retained check for omission. **Bounded correction:** keep a database regression that advances the clock after the fresh lock-time decision but before the final snapshot, asserts 404 and no profile/version/audit/receipt writes, and fails under omission of the controller requirement. This directly protects the documented rule that a clock change committed before the final statement is seen.
- **Account and finalization trace:** for fresh writes, the shared prefix takes role rows, live membership and account locks before campaign `FOR KEY SHARE`; it checks the account after any wait. The command then locks the character, locks/re-reads the caller's assignment, resolves a fresh context, checks the edit rule, and only then waits on the head. The plan finalizes after write/audit/receipt; the final snapshot sees current role capability, campaign access, assignment, deny and clock state. The account lock prevents a disable from committing between prefix validation and that finalizer. A replay has no command scope or account lock, which is why F2 applies. The explicit final controller requirement covers clock changes during the later head wait; no clock lock is taken, preserving the documented R-D1 instant residual. The lack of an account requirement is acceptable for the fresh authoring scope, but not for its replay branch.
- **Migration and adaptations:** migration 152 inserts the two vocabulary rows, rejects either code on INSERT/UPDATE in role, relationship-type and resource-grant tables for either effect, grants `app_read_write` only head INSERT/UPDATE and version INSERT, leaves read-only/integration roles unchanged, and downgrades grants/triggers/rows while retaining profile data. The populated upgrade/down/up test, exact role grants, all three trigger tables/effects/codes, `alembic check`, live trigger declaration pin, migration predecessor/history, provenance grants and role grants passed. Inventory and route-shape count changes admit the one finalized/deferred POST; the evidence guard now inspects the extracted prefix; the `resource_grants` trigger is pinned live. These adaptations preserve the prior checks at the updated contract boundary; none was found to erase an unrelated guard. E27 remains unchanged and still forbids all four profile/operation literals under `api` and `commands`.
- **Cleanup:** `_tidy_assignments` removes only `membership_character_relationships` for the fresh Gate campaign fixture used by the edit/race modules. The edit and race cases run before the previously failing relationship-perspective test in the review invocation; that test passed. The fixture cleanup leaves other campaigns and worlds untouched. The failed `1,259 passed, 4 skipped, 1 failed` implementation invocation remains a separate historical run; its orphan-assignment isolation failure and correction are retained in §10.3.
- **Process and historical evidence kept distinct:** acceptance tests were authored after the first working command; there is no test-first claim or requested chronology reenactment. Early unit pin failures and adaptations, migration/provenance-grant and live-trigger-pin failures and corrections, the 1,259-pass isolation failure, and the post-cleanup 50-pass run are implementation evidence, not results of this review. The malformed-regex mutation attempt was invalid because its watcher matched nothing; its corrected probe result is separate. The recorded corrected implementation probes report early-context omission failing R1b/R4, requirement omission failing the order assertion, and token-check omission failing B3/B6/R2, with exact source restoration. The two review probes were also temporary, used a monkeypatched plan (no production edit), and their files were removed: the account replay probe returned 201 after the committed disable; the clock probe showed 404 with the final requirement and a 201 mutation when it was omitted. Initial probe setup errors (missing fixture import and then direct fixture invocation) were corrected before those results.
- **Review runs:** 252 unit/structural tests passed (`test_player_profile_controller_edit_rule`, `test_player_profiles_structure`, selected R01 authorization, O2, pending-call-site and route-shape tests). 84 database tests passed across edit, races, migration, the relationship cleanup case and R01 S3 authoring routes. A further 54 passed across the live R01 declaration pin, migration-history, provenance-schema and role-grant tests. The temporary account replay probe and clock-finalization probe each passed their expected mutation assertions (one test each). Database runs emitted only the existing Starlette/httpx deprecation warning. No whole-unit suite, broad database run or local full suite was run.
- **Bounded follow-up:** correct the receipt allowlist/expectation; add the account-active requirement before idempotency and preserve replay refusal after account disable; retain behavioral tests for account-on-replay and controller final-check clock lapse. Re-review those corrections and rerun their targeted tests before changing these verdicts. actor-a acceptance remains a separate merge prerequisite.

### 10.5 Corrections for review F1, F2 and F3 (2026-12-02)

- **Status:** F1, F2 and F3 are each **corrected, pending independent confirmation**. T02 and combined S01 remain **CHANGES REQUIRED** (§10.4) until Luna re-reviews; nothing here passes them. T01's PASS WITH VERIFICATION LIMITS (§10.2) and the four bounded profile-authority passes (§10.4) carry forward: the corrections touch only the receipt, the replay's requirements and tests, and the targeted runs below found no regression. actor-a remains unaccepted and a merge prerequisite; no PR, consumer, browser or AX check was started.
- **Commits.** Baseline `67a76b3aba37f88850260674f28696dbc75b0604` (HEAD and `origin/phase15/completion` agreed). Luna's review edits (§10.4 and the three register rows) were committed unchanged first: `3f7aea834f2d8d1a5cefc86d1f9281afa4200eb1`. F1: `05a5b7b2666abd9744bfcb5196a5478cf3a52b05`. F2 and F3 together: `9a8b2777d6d252e0c5ad64f78cc677dcf9cc1199` (they share the new gated module and one ACCESS_CONTROL paragraph). Then this records commit.
- **F1 (receipt).** `domain/player_profiles.py::player_profile_receipt_codes` returns a list only when every item is a distinct code from `PLAYER_PROFILE_FIELDS`, otherwise `None`. The route passes `changed_fields` to `finish_campaign_idempotency` through a new optional `validated_codes` argument, which is added after `replay_body`; no other caller passes it, and `replay_body` itself is unchanged. This is the one shared change: the helper owns the receipt write, and the route-specific alternative was to bypass it, which the R01 route-shape tests forbid. B6 now asserts the replay equals the fresh receipt including `changed_fields`, that the stored receipt is exactly that body, and that no profile marker is in the receipt or the replay. New unit test `tests/unit/test_player_profile_receipt_codes.py`.
- **F2 (account on replay).** `_edit_precheck` registers `active_account_requirement()` before the controller edit rule, so before the idempotency lookup. Order: `route.campaign.view`, `account.active`, `player_profile.controller_edit` (the existing two keep their order; a disabled account therefore gets the non-disclosing 404 before the 403 branch is judged). The fresh path is unchanged and still takes the prefix's account lock. Regression: a keyed replay parked by a strict `StatementGate` at the plan's final statement while the account is disabled in a committed transaction: 404, no string of the first receipt in the body, head/versions/audit unchanged, the stored receipt unchanged.
- **F3 (final controller check).** The same gate on a fresh keyed edit by a dated co-controller (10 to 20, campaign clock at 15): while parked at the final statement, the test checks the version insert has already run (so the command's fresh lock-time judgement passed and it wrote), then commits a clock advance to 25. Result: 404, no head, version, audit row or receipt. No clock lock is added; the documented contract (a clock change committed before the final statement is seen, one after it is not) is unchanged and ACCESS_CONTROL §3x now states the first half. The structural requirement-order test is kept.
- **Controls.** Each gated case has an unchanged-gate control: a gated replay with nothing changed returns the full receipt (201), and a gated dated-controller edit with the clock unchanged commits (201, one version, one audit row, one completed receipt).
- **Regressions written before the production change, and their results at `3f7aea834f2d8d1a5cefc86d1f9281afa4200eb1`** (production code unchanged): the unit module failed to collect (`ImportError`, the function did not exist); B6 failed (the replay lacked `changed_fields`); the requirement-order test failed (no `account.active`); the F2 regression failed **201 instead of 404**; the F2 control failed on the F1 gap (the replay body lacked `changed_fields`); the F3 regression and the F3 control **passed**, as expected, because the final requirement was already present (F3 asked for retained behavioral evidence, not a code fix; its necessity is shown by mutation M3). The first run of the new module errored at setup (`fixture 'm' not found`, a missing import) and is recorded separately from the rerun above. This is correction test-first only; there is still no test-first record for the original T02 implementation.
- **Runs after the corrections** (targeted only; no local full suite): unit + database regressions 25 passed. Whole `tests/unit`: 2,063 passed, 1 failed (the known environmental `test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`). Database, one invocation, 24 files (the edit, final, races, migration, read, copy and copy-race, provenance, schema, role-grant and relationship-default modules, the R01 S2 profile and S3 authoring routes, S5-E4 access grants, the actor-idempotency, key-lock and scrub-replay tests, and the C11 delegation-final, expired-recipient and local-auth account cases): **619 passed, 4 skipped**. F1 alone (F2/F3 stashed): ruff and mypy clean, the unit module and the edit module 19 passed. Static: `ruff format --check` (1,031 files), `ruff check`, `mypy src` (308 files), `uv lock --check`, the documentation checker and `git diff --check` clean. One `ruff format` reformat of the new module was applied before the database run. No schema change, so no migration or `alembic check` rerun.
- **Mutation probes** (three production files; each restored byte for byte, SHA-256 equal after every probe), over the unit receipt module, the edit module and the final module: **M1a** validation skipped (any list stored): 6 failed, the unit cases for text, a non-field key, a wrong case, a duplicate, a number and `None`. **M1b** validated codes not passed to the receipt: 2 failed, B6 and the F2 control (replay lacks `changed_fields`). **M2** account requirement not registered: 2 failed, the order test and the F2 regression (201). **M3** `player_profile.controller_edit` not registered: 2 failed, the order test and the F3 regression at its 404 assertion (the edit committed 201 after the clock advance) — the intended reason.
- **Luna's re-review range:** `3f7aea834f2d8d1a5cefc86d1f9281afa4200eb1..9a8b2777d6d252e0c5ad64f78cc677dcf9cc1199` (the corrections), plus this records commit. Combined S01 for context: `1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1..9a8b2777d6d252e0c5ad64f78cc677dcf9cc1199`.

### 10.6 Independent re-review of F1–F3 and combined S01 (2026-12-02)

- **Revision and checkout:** baseline `3f7aea834f2d8d1a5cefc86d1f9281afa4200eb1`, F1 `05a5b7b2666abd9744bfcb5196a5478cf3a52b05`, F2/F3 `9a8b2777d6d252e0c5ad64f78cc677dcf9cc1199`, records `5d5eeb041da60d16960728e8a284d34c5d94a7a9`; combined baseline `1f63e8d68e4887d29d4ad3e885fb61d2cf2639a1`. Ancestry is linear in that order and the combined baseline is an ancestor. Reviewed on `phase15/completion`; HEAD and origin agreed at records before this documentation edit; the initial worktree was clean. Scope is the two correction commits. No application file changed during this review.
- **Verdicts:** F1 **PASS WITH VERIFICATION LIMITS**; F2 **PASS**; F3 **PASS**. T02 and combined S01 **PASS WITH VERIFICATION LIMITS**. T01's PASS WITH VERIFICATION LIMITS carries forward; no regression was demonstrated. These are independent code-review verdicts, not actor-a acceptance, profile-authority enablement or merge approval.
- **Finding scores:** preserve the original F1 score 6 (exposure 2, consequence 1, additional evidence 3), F2 score 7 (1/2/4) and F3 score 8 (1/3/4) from §10.4. F1 is resolved for the supported command path with the bounded malformed-internal-code limitation below; F2 and F3 are resolved. No original score or finding text is rewritten.
- **F1 — receipt contract and validation.** For the command's produced result, the validator admits only a distinct ordered list drawn from `PLAYER_PROFILE_FIELDS`; the profile route passes that fixed `changed_fields` key to the helper. The fresh body, completed receipt and replay now agree, with codes only and no profile values. The optional helper argument is absent for every existing caller, preserving their behavior. Its current call cannot overwrite another kept receipt field: the sole supplemental key is fixed to `changed_fields`, while the route validates its value. The helper itself does not enforce collision-free keys or a vocabulary, so this guarantee is caller-dependent. Invalid hashable or unhashable code input returns `None` or can raise during `set`; the route treats `None` as “omit from receipt” while leaving the fresh response intact. This does not affect the current supported command, whose changed-field codes come from the closed field set, but a future broken producer could make fresh and replay responses differ. Keep as a limit: any future caller must validate and fail the write closed on invalid codes, and the shared helper should reject supplemental-key collisions rather than permit overwrite.
- **F2 — active account on replay.** The account requirement is registered before lookup and rejudged by finalization for replay. The keyed replay test disables the account during the final-statement wait and observes a non-disclosing 404, no new durable effects and no receipt disclosure; the unchanged-account control returns the exact receipt. Requirement order and fresh-write behavior remain covered. The unchanged-pause control was reviewed independently of the F1 change.
- **F3 — final authorization after a clock change.** The retained real-HTTP test gates after the write has occurred but before final authorization, advances the campaign clock past the dated assignment, and observes refusal with the head/version, audit and receipt rolled back. The unchanged-clock control commits. The mutation omitting the controller requirement produces the demonstrated unauthorized commit. The F3 test passed before correction because production final judgment already existed; this re-review treats it as retained behavioral evidence, not a production fix. No clock lock or stronger serialization guarantee was added.
- **Lock-prefix compatibility and races.** Compared the extracted prefix statements and order with the pre-extraction helper and checked all existing callers, including transaction ownership and authorization-plan evidence; no statement/order or caller behavior change was found. Keyed and unkeyed paths, requirement-order assertion, F2 account mutation, and F3 post-write clock mutation are covered. The omission mutation is behaviorally discriminated; structural evidence alone is not being treated as proof.
- **Migration 152 and existing-test adaptations.** Reused recorded migration evidence because the correction commits make no schema change: restrictive INSERT/UPDATE capability triggers cover role, relationship-type and resource-grant rows for both codes/effects; runtime grants remain exact; populated upgrade/downgrade retains profile data; live declaration pins and history/provenance checks passed. Inventory, shape, evidence-guard, migration-head/history and provenance-grant adaptations retain the prior protection at the updated one-route boundary. E27 remains intact.
- **Profile-authority dispositions:** (1) only the eleven permitted fields are editable — PASS; (2) live assignment plus campaign/character scope and whole-character deny — PASS; (3) profile authority stays separate from `canon.edit`, generic grants and mechanical operations — PASS; (4) source-version conflict, merge/no-op, audit disclosure and refusal after revocation — PASS. These are bounded code/test dispositions, not the separate profile-authority record required before merge.
- **Cleanup and chronology.** The corrected assignment cleanup removes only the new fixtures' relationship rows; the previously failing relationship-perspective test passed after the edit/race fixtures, with unrelated campaigns/worlds preserved. Original T02 tests were written after implementation; no test-first evidence is claimed. Correction-test results at the pre-correction revision, F3's expected pre-correction pass, missing-function collection error, missing-fixture setup error and invalid malformed-regex attempt remain distinct. The corrected mutation results are the behavioral evidence.
- **Review checks:** unit/security/compatibility set: 193 passed. Targeted database replay/finalization/shared-prefix set: 9 passed. No whole-unit, broad-database or local full-suite run was launched for this review. Historical results remain separate: F1-only 19 passed; correction/edit set 25 passed; affected DB set 619 passed, 4 skipped; whole-unit 2,063 passed with one environmental config failure; the 1,259-passed/4-skipped DB invocation had an isolation failure; post-cleanup combined DB run 50 passed. Earlier unit failures/adaptations and migration/trigger-pin failures/corrections are preserved in §§10.3–10.5.
- **Evidence / acceptance boundary:** actor-a acceptance remains a merge prerequisite. No fix, push, PR, consumer, browser/AX check or acceptance occurred. Only this plan and the owning register are updated; edits remain uncommitted.

### 10.7 Formal profile-authority record and actor-a handoff (2026-12-02)

- **Formal profile-authority verification:** the gate's four checks are satisfied by the reviewed implementation and evidence already recorded; no repeat tests were needed. (1) Campaign-bound live assignment, requested-character binding and whole-character denial: T01 review §10.2 and this review's §10.6, supported by the controller-access/read matrix. (2) The eleven-field allow-list: T02 B2 and §10.6, including extra-key rejection and separate profile/mechanical state checks. (3) Stale version: T02 B3 and §10.4/§10.6, covering stale tokens in both directions and same-token race behavior. (4) Refusal after revocation: T02 B5/R1b and §10.4/§10.6, including assignment revocation, replacement or membership end and the revocation-first wait. The review record is made at implementation SHA `9a8b2777d6d252e0c5ad64f78cc677dcf9cc1199`; documentation recording this decision follows separately. This is independent verification of the profile-authority gate, not owner acceptance, production enablement or permission to merge. OD-C12-3(a) makes the record a pre-merge condition; actor-a owner acceptance and final-head CI remain distinct merge conditions.
- **Actor-a status and prerequisites:** actor-a remains **pending**. P15-C01 and P15-C02 are merged, and A5c has an independent PASS. Two dispositions are still required and are not assumed here: the owner must decide whether the optional character-profile preview is included or deferred, and state the permitted preview audience if included; the copy-UI placeholder needs an explicit disposition (and, if pursued, scope against the reviewed copy API, covering eligible field, version, attribution and restriction). A6 integration and the A7 disposition remain prerequisites to actor-a. The acceptance ledger has no actor-a result; its human/manual field, not automated tests, is required for a UI pass.
- **Evidence reusable:** the C12 independent T01/T02/S01 review and its targeted security, authorization, replay, race, migration and compatibility evidence; the C01/C02 merged implementation records; and A5c's independent review and correction re-review. These satisfy neither the missing preview/copy-UI dispositions nor the Sella persona acceptance.
- **Still missing:** a reconciled A6/A7 behavior description for the selected preview/copy-UI dispositions; the corrected Sella persona run in a namespaced fixture campaign with scoped browser evidence for the accepted revelation and public-profile journeys; and the owner's written scoped actor-a decision. No browser, AX or human check is claimed. The corrected run must follow the recorded T82/D6.8 acceptance procedure and not use the owner's campaign. The separate integrated P15 browser/AX and final Phase 15 owner gates are outside actor-a and are not discharged by it.
- **Minimum handoff:** (1) record the owner's preview inclusion/deferral and audience decision; (2) record the copy-UI disposition and scope/delivery decision; (3) reconcile docs with the selected contracts and confirm A6 integration and A7 disposition; (4) run and record the corrected namespaced Sella/T82/D6.8 browser scenario; (5) have the owner record scoped actor-a acceptance or a specific exception. Only then is actor-a a satisfied C12 merge prerequisite; final-head CI and the other checkpoint conditions still apply. This is not final Phase 15 acceptance.

### 10.8 Owner deferrals and Sella acceptance handoff (2026-12-02)

- **Owner dispositions.** The owner defers the optional character-profile audience preview (A7/D6.3) and defers implementation of the copy-UI (A5c–A6). No preview or copy-UI implementation work is admitted. The reviewed A5c copy API remains unchanged and available under its existing contract. These decisions close the two actor-a disposition prerequisites; they do not imply actor-a acceptance.
- **A6/A7 reconciliation.** The required A6 integration is present in the merged C01 public-profile consumer and C02 draft/release, reveal/revoke and delegation portal. The copy-UI was a separate placeholder and is explicitly deferred; it is not an unimplemented requirement for this C12 handoff. A7's profile preview was optional and is explicitly deferred, so there is no A7 preview UI gap. This record reconciles the documentation with those choices. The C01/C02 independent reviews and merges are unchanged. Separate C02 persona/browser evidence remains as recorded in C02 plan §7.3 and the integrated `browser` gate; it is not claimed by this record or substituted for actor-a.
- **Remaining actor-a gap.** The manual corrected Sella/T82/D6.8 persona run and scoped owner acceptance have not occurred. The general acceptance ledger has no actor-a row/result; all scripted or automated evidence remains separate from human browser evidence. Do not use the owner's campaign or treat this as final Phase 15 acceptance.
- **Executable checklist (run only after the owner schedules acceptance; no browser run is claimed here):**
  1. **Environment and fixtures.** Use a disposable acceptance database with the current schema and an integrated C01/C02 plus reviewed C12 checkout. Create a unique fixture namespace for this run, never the owner's campaign. In campaign A create Archivist Sella as a namespaced character, publish a reviewed public appearance such as `Blue coat with a brass lantern`, and retain a distinct protected legacy/GM-only marker such as `GM-NPC-ONLY` plus a protected briefing/portrayal value. Create campaign B on the same world and timeline. Create separate accounts/personas: campaign-A owner/authorized author; built-in GM/revealer; P1 (member of group G); P2 (campaign member outside G); O (observer); L (joins after the revelation); X (leaves and rejoins via invitation reopen); and R (campaign-B GM/member). Seed only the explicit assignments needed by each step. Record fixture IDs and role/membership states without credentials.
  2. **Publication and session attachment do not reveal.** As the owner/GM publish Sella's public appearance without a revelation. Sign in as an otherwise unauthorized player and observer: Sella is absent from discovery/search and cannot be opened. Attach Sella to a session without a revelation and repeat; attachment alone still does not make Sella discoverable or grant profile access. The authorized GM still sees the protected marker/briefing; player-facing bodies, DOM, URLs and cached reads do not.
  3. **Explicit reveal and T82 matrix.** Use the supported reveal workflow to create each audience kind for Sella, one at a time, and inspect the world-search/list result and detail for every persona. Expected visible/hidden discovery (Y/N): `member(P1)` => P1 Y; P2/O/L/X/R N. `access_group(G)` => P1 Y; P2/O/R N; L Y only after being added to G; X N until re-added. `campaign_current` => P1/P2/O Y; L/X/R N. `campaign_current_and_future` => P1/P2/O/L/X Y; R N. Where discovery is authorized, the permitted released appearance is visible; `GM-NPC-ONLY`, protected briefing/portrayal text, unreleased text and mechanical/canonical fields remain absent. Revealing does not grant control, knowledge perspective, inventory/mechanical access or canon editing. A session attachment does not change the matrix.
  4. **Lifecycle, independent sources and refusals.** For the group case, remove/deactivate G and confirm its discovery source disappears; reactivate/re-add only where the contract says access returns. Revoke each revelation and confirm subsequent list/detail and indirect references lose only that source; test an independent view/control source separately and confirm it survives revelation revocation without widening other authority. Exercise a whole-character deny separately from an operation-specific deny. Archive/restore Sella and verify the documented lifecycle result. In an already-open tab, reload after revocation/deny: protected and now-inaccessible content is cleared, not left as stale UI.
  5. **Disclosure sweep.** In browser DOM and redacted DevTools Network responses, check lists/search/counts, detail, sheet/inventory refusals, relationship/organization references, session/encounter reads, quest/Knowledge references, existing preview adapters and backlinks. For unauthorized personas, Sella, its IDs/URLs and both markers stay absent where discovery is denied. Existing preview adapters do not return profile content; do not expect or build a profile-preview UI. The GM's authorized private read continues to show the protected value.
  6. **Owner-to-GM reveal flow.** As the campaign owner, grant reveal delegation to the specific live built-in GM assignment. In the GM session, perform the next reveal and verify success for the selected audience. Have the owner revoke the delegation; the GM's next reveal is refused. Revoke the GM role and verify the delegation is no longer usable/available. A custom manager may read the applicable management information but does not gain reveal authority. This covers the separate C02 §7.3 persona obligation if run in the same fixture; retain its result under the browser gate as well.
  7. **Evidence.** Retain the exact served code SHA and schema revision, browser/version/viewport, fixture namespace and sanitized persona IDs, step-by-step outcomes against the T82 matrix, screenshots of positive and negative states, and redacted response/body evidence for marker/ID disclosure and revocation. Record owner, date and the separate scoped actor-a decision only after the run. Do not put credentials or real campaign data in evidence. This is not screen-reader/zoom/AX or final integrated Phase 15 evidence.
- **Environment setup to arrange before the run:** owner-provisioned disposable database and API/portal stack at the chosen integrated head; synthetic accounts and memberships above; no production/owner campaign access. The acceptance ledger requires the code SHA, schema revision, tester/date, browser, viewport, and separate human/scripted/accessibility evidence fields. No environment was started for this documentation task.

### 10.9 Scripted Sella/T82/D6.8 persona run (2026-12-02)

- **What ran:** the §10.8 checklist, steps 1 to 6, at `f262d5c2c3d319756f2144b42e14b02c095ebcec`, schema `152_controller_player_profiles`. The run used a disposable database and stack (since dropped), namespaced synthetic personas, and headless Chrome 158 driven by Playwright through the production portal build. It is **scripted, agent-driven browser evidence, not a human run**. Record: [actor-a Sella browser evidence](p15-actor-a-sella-browser-evidence.md).
- **Results (scripted):** publication/session attachment, all four T82 audiences, the exercised group and membership lifecycles, revocation, independent-source survival, deny boundaries, archived visibility/restore, open-tab reload, and owner-to-GM delegation were observed as recorded in the evidence document. The disclosure sweep is bounded to the listed surfaces and personas; it is not an all-surfaces pass. The campaign-B R results and the authorized X matrix cases are useful; X's step-5 reference sweep is vacuous because X had no role. Quest and Knowledge references, encounter, and additional backlinks were not exercised. O-1 to O-9 must be read with the dispositions below, not summarized as uniformly harmless observations.
- **Observations O-1 to O-9** are for the owner's decision; none is recorded as a defect. For example: a custom manager's access overview names Sella; a controller sees the canonical summary; private reads of shared-world NPCs need a world role; a delegated GM can reveal campaign-wide only.
- **Harness defects** were corrected mid-run, and every attempt is kept in the evidence folder's run log. No production code changed.
- **C02 browser gate:** the C02 §7.3 persona checks the same fixture supplied pass as **scripted** evidence. They are recorded separately in the evidence record §5 and under [browser](work-register.md#browser). They are not AT or final-integrated-head evidence.
- **Not done and not claimed:**
  - actor-a acceptance (owner decision pending);
  - a human run;
  - AT, zoom or responsive checks;
  - a C12 merge or enablement, a PR, consumers;
  - final Phase 15 acceptance.

### 10.10 Independent review of scripted actor-a Sella evidence and proposed owner decision (2026-12-02)

- **Boundary verified.** Evidence commit `b602f6b42f78490ce90cb748d23448d55fb1a088` is a child of served-code SHA `f262d5c2c3d319756f2144b42e14b02c095ebcec` on `phase15/completion`; it adds the evidence record and updates this plan/register only. The evidence run used the disposable schema/database and production portal build recorded in the Sella evidence. It is real-browser execution driven by Playwright, not human interaction or AX/zoom/responsive evidence.
- **Requirement-to-evidence disposition:**

| Requirement | Disposition | Evidence / limit |
|---|---|---|
| Publication and session attachment do not grant discovery | **Satisfied (scripted)** | Evidence §3 step 2; owner release action in portal and persona reads/screenshots/response bodies. Fixture was corrected from draft to published canon before the judged run. |
| T82 audience kinds and lifecycle | **Satisfied (scripted)** | Evidence §3 steps 3–4; all four matrices include P1/P2/O/L/X/R as applicable; group membership changes, deactivation/reactivation, leave/rejoin and late join are observed. X's step-5 sweep remains separate and vacuous. |
| Profile tier, revocation and independent authority | **Satisfied with bounded limits** | Evidence §§3–4; only public-profile tier on revelation; co-controller survives revelation revoke and loses access when control ends. O-2 is a canonical-summary marker exposure on a non-revelation source, as D5-c specifies; it is not evidence that withheld profile fields leaked. The seeded marker makes the blanket “no protected marker” conclusion invalid for this authorized summary path. |
| Whole-character deny and `canon.edit` deny | **Satisfied (scripted), scoped** | Evidence §3 step 4.3. Whole deny removes access; `canon.edit` deny leaves the public tier and bars profile drafting. O-8 (`can_edit` for NPC world authoring) is outside the documented deny scope and is expected. |
| Archive/restore | **Satisfied for visibility; bounded limitation for revoke** | Evidence §3 step 4.4 shows archived invisibility, create refusal and restored visibility. It does not click revoke while archived. The C02 page test at `portal/src/pages/CharacterPublicProfilePage.revelations.test.tsx` offers the control and tests create refusal, while DB test `tests/database/test_character_revelations.py::test_can_reveal_ignores_the_release_and_the_archive_and_a_deny_is_still_404` checks authority state; neither is an archived live-revocation end-to-end assertion. |
| O-1: manager sees Sella name/ID in `assignable_characters` | **Expected management disclosure** | `access.manage` catalog metadata; no profile detail/revelation read or marker. Not a general search result and not profile authority. |
| O-2: co-controller search contains `GM-NPC-ONLY` | **Fixture mistake; bounded evidence, no demonstrated product defect** | D5-c and `queries/world_explorer.py` give the canonical summary to this non-revelation source. The marker was incorrectly treated as private after being seeded in canonical summary. Keep the observed response; do not claim a blanket marker-free result. A corrected fixture must put the private marker only in actually withheld fields. |
| O-3: campaign GM without world role cannot read shared-world private side | **Expected contract behavior** | 403 `world_authority_required`; rerun gave the GM `world_editor`. Campaign GM status alone does not authorize shared-world private reads. |
| O-4: delegated GM has campaign-wide audiences only | **Expected** | C02 §7.3; member/group targeting requires `access.manage`. |
| O-5: existing revelation survives delegation revoke | **Expected lifecycle behavior** | Delegation controls future reveal authority; owner can separately revoke the extant revelation. Both were exercised. |
| O-6: invitation reopen restores no role | **Expected lifecycle behavior** | Contract says role/resource/group assignments are not restored. Later T82 cases explicitly reassigned role; X's unroled step-5 checks do not establish reference isolation for an authorized X. |
| O-7: revoked GM absent from live/lapsed list | **Expected** | Role revocation closes the bound delegation (`gm_role_revoked`); lapsed list is for open delegations without a live GM assignment. This matches the C02 §7.3 criterion that the delegation is no longer usable/offered. |
| O-8: NPC world `can_edit` remains true under `canon.edit` deny | **Expected scope** | The character deny applies to public-profile drafting, not world-authoring capability. The run rechecked the documented profile-draft refusal. |
| O-9: live reveal hides during archive and returns on restore | **Satisfied (scripted)** | Evidence §3 step 4.4; no access during archive and same live revelation works on restore. This does not prove archived revoke. |
| Quest, Knowledge and encounter references; additional backlinks | **Bounded limitation; reused test evidence** | The Sella run did not exercise them. Existing HTTP/database regressions cover adjacent behavior: `test_character_revelations_surfaces_http.py::test_an_encounter_shows_a_revealed_participant_and_its_turns_only`, `::test_a_knowledge_claim_carries_a_revealed_subject_and_only_while_revealed`, and `test_api_knowledge_browse.py::test_quest_subjects_follow_the_quest_visibility_contract`; organization roster/member and event subject coverage is in `test_character_revelations_surfaces.py`. These tests are implementation-level HTTP evidence, not this persona's browser evidence; they do not establish every backlink surface on Sella. |
| X's step-5 roleless results | **Not evidence (vacuous)** | The run log states X had no role and got 403 everywhere. Existing T82 cases do exercise X after role reassignment; they do not repair this separate sweep's lack of authorization. |
| Human usability, AX, zoom and responsive behavior | **Missing** | Scripted headless Chrome only; no human, AT, zoom or responsive checks. Keep these pending. |

- **Mixed UI/API setup.** Portal interaction evidence covers profile draft save/release, revelation create/revoke (except cleanup), and owner delegation grant/revoke. Membership/invitation changes, group changes, denies/control assignment, archive/restore, canon publication, GM-role changes/reassignment were in-page API mutations using persona sessions. They establish observed server/session behavior but are not UI interaction coverage. Custom manager role and bootstrap fixtures were test-factory/command setup. Keep this distinction in any acceptance record.
- **Attempts, cleanup and credentials.** RUNLOG retains aborted and invalid attempts. The invalid C02-a attempt 2 returned 201 while the GM was still delegated; it is explicitly marked invalid and excluded from the C02 pass. `cleanup6.mjs` revokes only the live Sella revelations returned by the namespaced fixture's owner-authorized read and verifies zero live rows; the disposable database was then dropped. The recorded secret/session deletion and redaction scan are supported by the evidence record and absence of credentials in inspected selected artifacts, but the scratch deletion/scan are not independently reproducible from a retained scan log. Preserve that verification limit.
- **Smallest supplemental check for material gaps.** If the owner requires direct actor-a coverage for the missing paths, use one short, namespaced scripted follow-up: give X an active player role; use a valid published quest, player-visible Knowledge item, active encounter and one backlink; capture unauthorized list/detail/search response bodies before reveal, while revealed, and after revoke; and separately revoke an existing revelation while the character is archived, then confirm the audience remains hidden after restore. Keep it to these missed discriminators, not a repeat of the T82 checklist. Existing HTTP regressions may be accepted for the reference paths if the owner accepts implementation evidence there; archived revoke is the clearest uncovered contract behavior. No such supplemental check was run in this review.
- **Proposed bounded owner exception (not decided or recorded as acceptance):** “For actor-a functional evidence only, accept the scripted Playwright production-build run served from `f262d5c2c3d319756f2144b42e14b02c095ebcec` as the corrected Sella/T82/D6.8 persona run for the journeys and surfaces actually exercised, subject to the retained O-1–O-9 dispositions, canonical-summary fixture correction, roleless-X sweep limit, omitted reference surfaces, and untested archived-revoke path recorded in this review. This exception accepts scripted browser evidence in place of human execution only for functional actor-a checks. It does not mark human usability, keyboard/AT, zoom or responsive checks passed; those remain pending under their own gates. It does not grant final Phase 15 acceptance or authorize C12 merge by itself.”** The owner should either approve this exact bounded exception or require the one supplemental check above before recording scoped actor-a acceptance.
- **Recommendation.** Do not record actor-a acceptance from the present evidence alone. Recommend owner approval of the bounded scripted-evidence exception after the archived-revoke discriminator is checked (or the owner explicitly accepts it as a retained limitation); retain implementation-level reference tests as supporting, not persona, evidence. Human usability/AX/zoom checks remain pending regardless. No product defect is demonstrated by O-1–O-9; O-2 is the one fixture/data-classification correction, not a product correction.
- **Decision remains open.** This review proposes the wording and scope only. It does not grant acceptance, merge/enable C12, change the API, run browser checks, or discharge the separate final Phase 15 integration/owner gates.

### 10.11 Supplemental archived-revoke discriminator (2026-12-02)

- **What ran:** only the §10.10 archived-revoke discriminator, as scripted Playwright evidence (Chrome 158 headless, production portal build). The served worktree was HEAD `716a9de4`, whose executable code is identical to `f262d5c2`. The run used schema `152_controller_player_profiles`, disposable DB `dnd_ai_actor_a_ar_20261202` (dropped) and namespace `AR-20261202`. Private markers were only in withheld fields (GM notes, portrayal briefing), not in the canonical summary. Record: [Sella evidence §8](p15-actor-a-sella-browser-evidence.md#8-supplemental-check-archived-revelation-revoke-through-the-portal-2026-12-02).
- **Result (scripted):** all five steps pass:
  - P1 saw the released `public_profile` tier through a live member revelation;
  - archiving removed P1's access;
  - the portal's own **Revoke** control on the archived character sent one revoke (200, `revoked: true`) and moved the row to Ended: Revoked;
  - P1 stayed denied;
  - after restore, P1 still had no discovery or detail access and no independent authority source.

  Step 1's printed FAIL was a harness criterion error (it expected the editor read `…/public-profile` to answer the audience); it was re-judged from the retained detail body. Archive, restore and fixture creation were API setup, not UI coverage. No production code changed.
- **Effect on §10.10:** the "untested archived-revoke path" limit is now covered by scripted browser evidence. The evidence record's §6 description of it as a "known C02 limitation" was an error: that was the rejected Option B. These remain unchanged:
  - the omitted reference surfaces (quest, Knowledge, encounter, additional backlinks);
  - the roleless-X sweep;
  - the O-2 fixture classification;
  - the human, AT/keyboard, zoom and responsive gaps;
  - the main run's unretained credential-scan log.
- **Decision remains open.** The owner still decides on the §10.10 bounded exception. Nothing here accepts actor-a, merges or enables C12, opens a PR or starts consumers.

### 10.12 Owner decision: scoped actor-a acceptance (2026-12-02)

- **Decision (owner, 2026-12-02):** the owner approves the §10.10 bounded scripted-evidence exception, including the §10.11 archived-revoke supplement. The owner grants **scoped actor-a acceptance with the recorded limitations**.
- **Evidence accepted:**
  - the scripted Playwright production-build Sella/T82/D6.8 run served from `f262d5c2c3d319756f2144b42e14b02c095ebcec` ([evidence §1–7](p15-actor-a-sella-browser-evidence.md));
  - the archived-revoke supplement served from `716a9de4`, which is executable-identical to `f262d5c2` ([evidence §8](p15-actor-a-sella-browser-evidence.md#8-supplemental-check-archived-revelation-revoke-through-the-portal-2026-12-02)).

  Both are accepted as functional actor-a evidence for the journeys and surfaces actually exercised, read with the §10.10 dispositions.
- **Recorded limitations carried with the acceptance:**
  - O-1 to O-9 as dispositioned in §10.10;
  - O-2, a canonical-summary fixture classification issue and not a blanket no-marker result;
  - X's step-5 sweep is vacuous (X had no role);
  - quest, Knowledge, encounter and additional backlink references were not exercised in a persona run; the implementation-level HTTP and database tests named in §10.10 are supporting evidence only;
  - mixed UI and API setup as recorded;
  - the main run has no retained credential-scan log.
- **Not covered by this acceptance:**
  - human usability, keyboard/AT, zoom and responsive checks remain pending under [browser](work-register.md#browser) and [ax](work-register.md#ax);
  - final Phase 15 acceptance ([p15-owner](work-register.md#p15-owner)) is not granted;
  - [profile-authority](work-register.md#profile-authority) production writer enablement is not granted.
- **Effect on C12:** this satisfies C12's actor-a merge prerequisite. It does not authorize the C12 merge: that still needs exact-head CI and the normal owner merge decision. No PR has been opened.

### 10.13 Checkpoint PR, first CI and the scenario-classification correction (2026-12-02)

**PR.** Draft [PR #82](https://github.com/NemesisGhost/dnd_ai/pull/82), `phase15/completion` into `main`:
- head `1b1ab9f619a1f226638963c3d30b5a63bbe2f8bc`, base and merge base `339ec5cb0014cc033e0d18f782799ee57bcf383a`;
- 24 commits, 46 files;
- checks CI omits, run on that head: `uv lock --check`, the documentation checker and `git diff --check origin/main...HEAD` were clean.

**CI run `46994772070`, attempt 1.** It tested synthetic merge `f498ad6`. 12 jobs succeeded and 2 failed.

- **Tests, shard 4/8: deterministic failure.** `1304 passed, 2 failed`, both in `tests/scenario/test_phase15_acceptance_guards.py`:
  - `test_the_manifest_covers_every_phase15_family_and_its_size_is_pinned`: `assert 256 == 255`;
  - `test_players_are_refused_every_gm_route`: `POST …/characters/{character_id}/player-profile` returned 404 to a player, but the test expected 403.

  Both reproduced locally at the head (2 failed, 13 passed). The cause is in the tests, not the product:
  - the shared route manifest classified T02's controller edit route as a `gm` route in the generic `characters` family (`phase15` false), where a member without authority is expected to get 403;
  - C12's contract (§2.2 row 77, RC-3) requires the generic 404 for a non-controller;
  - T02's affected-test selection (§6) did not include `tests/scenario`, so implementation and review missed it.

  Shard 4 was not rerun.
- **Portal tests, lint and build: intermittent failure, kept as separate history.**
  - 1 of 6,054 tests failed: `ItemDefinitionPages.save.test.tsx`, "shows a persistent saved status…". Focus was on the page heading instead of the name input.
  - This is the recurring focus failure already recorded in the C02 checkpoint, C02-S04 and C03-S01 records. The PR changes no portal files.
  - **One recorded rerun** (attempt 2, portal job only) **succeeded**: 466 files, 6,054 tests. The other jobs in attempt 2, including the failed shard 4, were carried over and not re-executed.

**Correction (test-only, this commit series).** `tests/scenario/phase15_route_manifest.py` adds a `controller` class:
- it contains only the exact route `POST /campaigns/{campaign_id}/characters/{character_id}/player-profile`;
- its authority is a live control assignment (`character.edit_player_profile`);
- a member without that authority gets the generic 404.

In `test_phase15_acceptance_guards.py`:
- `guarded()` now includes `controller`, so the route stays in the player, anonymous, outsider, Foundry-device and machine-principal sweeps;
- the outsider sweep's same-as-a-missing-campaign comparison covers `controller` as it does `gm`;
- a new test asserts the classification, the 404 refusal, sweep membership, that it is not Foundry-permitted, and that the two neighbouring player-profile GET routes stay member reads.

Counts were derived from the OpenAPI inventory (358 routes, all classified, no route dropped):
- guarded is 256 (253 `gm` + 2 `world` + 1 `controller`);
- Phase 15 GM is unchanged at 204, because the route was never counted there;
- member reads are 35;
- `EXPECTED_CONTROLLER = 1` is a new pinned count.

**Targeted verification.**
- Guard file: 16 passed (the 13 that passed before, the 2 that failed, and the new test).
- Mutation probe: making the `controller` class expect 403 failed the new test and the player sweep (2 failed). The file was restored byte-identical.
- `ruff format` and `ruff check` were clean. No local full suite or portal rerun was run.

**Coverage disposition.**
- **Authoritative instructions.**
  - §6 requires recording unit-suite coverage of the changed modules against the rubric's unit target. The [rubric](test-grading.md) defers to [DEVELOPMENT §11.1](../DEVELOPMENT.md#111-coverage-targets), which sets no numeric threshold.
  - Register item 7 records that no coverage gate exists.
  - The owner's standing >85%-floor intention is not written in these documents. It is read against combined coverage, not `tests/unit` alone.
  - So no documented threshold binds this merge. The measured values are recorded for the owner rather than waived or claimed as a pass.
- **Unit suite only** (as §6 asks): **48%** across the ten changed modules (2,063 passed, 1 failed). It does not show combined coverage.
- **Combined, without a local full suite:** the unit suite, 36 C12-relevant database files (§6's list, plus effective-access, membership-end, migration and role-grant tests) and the scenario guard file. The run had 2,620 passed and 1 failed. It reached **91%** across the ten changed modules (statements and branches):
  - 100% for `api/player_profiles`, `queries/player_profiles`, `persistence/tables/campaign` and `r01_pending_routes`;
  - 93% for `commands/player_profiles`;
  - 90% for `domain/player_profiles`;
  - 89% for `domain/access` and `api/_authoring`;
  - 87% for `commands/_content`;
  - 83% for `commands/membership_end_plans`. C12 added only seven lines to that module; its other gaps are pre-existing.

  **Changed-statement coverage is 165 of 171 (96.5%).** The six uncovered lines are defensive branches: two not-authorized raises, an unknown-field `ValueError`, a duplicate-create `StaleWriteError`, and two `None` returns in the domain helper. That metric counts only lines where a statement starts.
- In both runs the 1 failure is the known environmental `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`.
- Tooling was a transient `uv run --with coverage` overlay; no lockfile or environment change.

**Status.** The new PR head needs complete CI before the owner's merge decision. Production writer enablement, consumers and broader acceptance stay pending.

### 10.14 Exact-head CI and merge (bookkeeping, 2026-12-03)

**Exact-head CI run `47003332812`** (`pull_request`) tested reviewed head `d7b3fb475d788d1063dee50a37820c58bfa6408c` through synthetic merge `5ba304923c9f034188a2977da074a4e0cd52bfd6` (parents `339ec5cb` and the head). That head carries the §10.13 test-only scenario correction (`6f358515`) and its records.

- **Attempt 1:** 13 of 14 jobs passed, including all eight backend shards; the slowest shard took 20.3 minutes. Shard 4, which failed deterministically in run `46994772070`, passed.
- **Portal tests, lint and build failed on attempt 1** (job `143901651615`): 1 of 6,054 tests, `src/pages/WorldsPage.filter.test.tsx` › "F8: counts the deduplicated worlds actually displayed, campaign-visible ones included, and says 1 world", `AssertionError: expected "vi.fn()" to be called 1 times, but got 0 times` (466 files: 1 failed, 465 passed). The PR changes no portal file. This is a different test from the `ItemDefinitionPages.save` focus failure in run `46994772070`; it is recorded as an intermittent portal failure, not diagnosed here.
- **One recorded rerun** (attempt 2, portal job only) passed. The run concluded `success`. The other 13 jobs were carried over from attempt 1, not re-executed.

**Merge.** The owner merged [PR #82](https://github.com/NemesisGhost/dnd_ai/pull/82) as `29f76512a5b08dd0561890052c8da7826924ef6e` at 2026-12-03T02:09:03Z. Parents: `339ec5cb0014cc033e0d18f782799ee57bcf383a` (the C23 merge on `main`) and the reviewed head. The merge tree and the reviewed head's tree are both `219167ed2329ed2fdeb9e1889effdb1fe9114fef`, so `main` contains exactly what CI and review covered. `phase15/completion` was fast-forwarded to the merge with no history rewritten. The `main` push run `47017384646` was still in progress when this was recorded; its result is not claimed here.

**History kept.** The first PR run `46994772070` (shard 4 deterministic failure; portal `ItemDefinitionPages.save` failure and its rerun), the §10.13 coverage measurements (unit-only 48%, combined targeted 91%, changed statements 165/171), the review limitations in §10.2–§10.6, and the scoped actor-a acceptance with its limitations (§10.12) stand unchanged.

**What the merge does not do.**

- **Writer enablement.** Under OD-C12-3(a) the merge ships the writer with no runtime setting, but [profile-authority](work-register.md#profile-authority) production enablement, meaning deployment to the owner's host as an operational event, is still pending.
- **Acceptance.** Merged is not accepted. [actor-b](work-register.md#actor-b) waits for C20 and profile-authority enablement. Human usability, keyboard/AT, zoom and responsive checks stay under [browser](work-register.md#browser) and [ax](work-register.md#ax). [p15-owner](work-register.md#p15-owner) is not granted.
- **Branch rule.** The §1 rule that nothing else is committed to `phase15/completion` while C12 is in progress ends with this merge.
