# P15-C22 checkpoint plan: integrated GM campaign release validation

**Status: governing revision-2 plan; S01 reviewed; S02 reviewed PASS WITH VERIFICATION LIMITS at records head `e49e95ee` and executable candidate C22-RC31 `bff4a34c` (§11.18). This is not checkpoint or owner acceptance. V-GATE-03, S04 human/accessibility/AT, Q-3 to Q-5 and S05-T01 DR-9 entries remain at their existing gates. Next eligible slice: S03 installation, migration and recovery; S04-T01 retains its planned eligibility.**
- Revision 2 applies the owner's scope clarification of 2026-12-12 (§1.1). C22 validates the integrated P15 release **and** makes focused corrections for demonstrated validation failures. Revision 1's "no code in C22" rule and automatic D/P15-C24 routing are superseded and preserved in §12.
- Every implementation checkpoint C01–C21 is merged (C21: PR #91, `591a19ba4738a17fc29e2ee42d1420b2f99b190c`, [C21 plan §12.14](p15-c21-knowledge-rediscovery-plan.md#1214-merge-verification-and-bookkeeping-opus-2026-12-12)). Merged is not accepted.
- **S01 has passed with verification limits; S02 has been independently reviewed PASS WITH VERIFICATION LIMITS** (§11.18). No checkpoint or owner acceptance is implied. No slice waits on an owner decision; individual checks that depend on an open question are marked blocked and the rest proceed (§6).
- **Decision package (2026-12-13):** §6.6 separates what accepted sources settle from the owner decisions D-1 to D-12, with recommendations; nothing in it is decided.
- This plan grants no acceptance, approves no risk and approves no deferral.

**Baseline:** `phase15/completion` at `0ecc2a86` (revision 1 of this plan, documentation only). Its executable tree equals the C21 merge `591a19ba`. Migration head: `166_self_manageable_conditions`. Preserved ignored items: the `.tmp` scratch-cluster directories. The untracked `portal/probe-review-useKnowledgeItems.ts` that revision 1 preserved was already absent when revision 2 began (the worktree showed no untracked file); this revision did not remove it.

**Register rows:** [P15-C22](work-register.md#p15-c22) and its slices (§7); every record inventoried in §3; [D/P15-C24](work-register.md#p15-c24) (no longer the automatic destination; §12).

**Governing sources:**
- [Roadmap §15.9](roadmap.md#159-phase-15-exit-criteria): the Phase 15 exit criteria.
- [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification): the verification policy and delivery boundaries.
- [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md): [A-1](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#49-amendment-a-1-disposable-pre-release-data-owner-decision-2026-12-03) (disposable pre-release data), [A-2](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#410-amendment-a-2-pre-release-until-phase-17-owner-decision-2026-12-08) (no activation or per-family drill; the consolidated release-schema restore check stays at Phase 17, [restore](work-register.md#restore)) and [§4.11 material timeline history](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#material-timeline-history) (P16's boundary, kept).
- [First Campaign guide](first-campaign-acceptance.md), [acceptance ledger](acceptance-ledger.md), [defect register](defects.md), [grading rubric](grading.md), [test grading](test-grading.md), [coverage ledger](coverage.md), [acceptance environment](acceptance-environment.md).
- [Database recovery](../operations/DATABASE_RECOVERY.md) and `scripts/operations/database_recovery.py`: the supported backup and restore procedure.

## 1. Scope and delivery structure

### 1.1 Owner clarification (2026-12-12)

- C22 validates the integrated P15 release.
- Focused product, migration, portal, test and documentation corrections needed to resolve demonstrated validation failures may be included in C22.
- Such fixes require appropriate regression evidence and independent review.
- Substantial new features or architecture changes require separate scope.
- Corrections are not each routed through a new C24 checkpoint.
- Checkpoint = planning and one PR; slice = independent review; task = commit.

### 1.2 Delivery levels

| Level | Owns | Here |
|---|---|---|
| Checkpoint | Planning and the single PR | This plan; **one C22 PR** after S05's review (§9). It contains validation evidence and any focused corrections made under §5 |
| Slice | Independent review | One review per slice (S01–S04); S05's review is the [release-review](work-register.md#release-review) record. A slice's review covers its validation tasks **and** its correction tasks. CHANGES REQUIRED leads to correction commits and a focused re-review |
| Task | One commit | Validation tasks and correction tasks are each one commit, in order, with no review between them. A records commit after a slice's last task marks it ready for review |

### 1.3 What C22 may change

- **May change**, under §5: production code, migrations, portal source, tests and documentation, when the change restores behavior to an accepted requirement (§4) that a reproducible validation failure showed was not met.
- **May not change**: anything that adds a feature, a new domain concept or route family, changes an accepted contract or ADR, needs an unresolved policy decision, or changes architecture. Such an item is recorded as a finding with a proposed separate destination for the owner (§5.4). C22 does not implement it.
- No activation, drill, deployment, or access to the owner's servers, development database or port 5433's project (A-2; standing rules). Planning and execution authorize no migration of, or restore over, an owner or live database.

### 1.4 Running checks versus recording status

The register's prerequisites gate **status changes** on records (for example, p15-integration cannot be recorded "verified" before p15-scope is approved, and member-time's "verified" waits for actor-s acceptance). They do not stop checks from running. C22 executes every check whose expected result is settled (§4) on the current candidate, records the results against that candidate, and records the status change when the prerequisite is met. If a later owner decision changes the candidate or an expectation, §2.3 decides what reruns.

## 2. Candidates and evidence validity

### 2.1 Path classes

- **Executable change.** Any change under `src/`, `migrations/` or `database/`, `portal/` (except `*.test.*` files and test utilities), `foundry-module/`, `scripts/`, `Dockerfile`, `compose*.yaml`, `pyproject.toml`, `uv.lock`, `portal/package*.json` or `.github/`.
- **Test-only change.** Only `tests/` or portal test files and test utilities.
- **Documentation-only change.** Only `docs/**`, root Markdown or evidence documents.

### 2.2 Candidate log

- A **candidate** is identified as `C22-RC<n>` with the SHA of the commit that produced its executable tree. **C22-RC1** is `591a19ba` (equal in executable tree to the baseline `0ecc2a86`).
- Every commit that changes an executable path creates the next candidate. Test-only and documentation-only commits do not.
- The candidate log lives in the validation record (`docs/delivery/p15-c22-validation-record.md`, created in S01-T03). Each entry names the candidate, its SHA, the findings it corrects, the changed executable files, the migration head and the rerun set derived from §2.3.
- Every result row in the validation record names the candidate and the exact SHA at which it was produced, and its evidence kind (§8.1).

### 2.3 What carries to a new candidate

| Change from the previous candidate | Carries | Reruns |
|---|---|---|
| Documentation-only | Everything | Documentation checker, changed link/table checks, `git diff --check` |
| Test-only | All product evidence | The affected test files and their helpers |
| Executable, local to named files | Every result whose **impact set** (§8.4) is disjoint from the changed files, each with a recorded one-line justification ("changed X; impact set Y; disjoint") | The correction's regression test; the affected test files; every scripted, human or AT row whose impact set intersects the change; S03 install and recovery checks if migrations, models, seeds, recovery tooling, the image or Compose changed |
| Executable, shared (dependencies, lock files, build or CI configuration, the portal shell, router, auth/session, dialog/focus/layout primitives, shared server middleware or authorization helpers) | Human and AT results whose pages or controls do not use the changed primitive, with justification | All scripted browser journeys; S03 if the image, dependencies or migrations changed; human and AT rows on pages that use the changed primitive |

When the impact is unclear, the row reruns. A carried row keeps its original candidate and SHA; it is never re-labelled as produced at the new candidate.

### 2.4 Full-suite automated evidence

CI runs only on pushes to `main` and on pull requests to `main` (`.github/workflows/ci.yml`), so intermediate candidates on `phase15/completion` have no automatic CI.
- **C22-RC1** carries the C21 runs: pre-merge `48928225132` (14/14 on the identical tree) and post-merge `48933446871` (attempt 1 failed in `WorldsPage.filter.test.tsx` F8; attempt 2 passed). Both are recorded as they occurred.
- **Later candidates**, during execution: the affected tests and checks required by §11.3 for each correction. A local shard run (`scripts/run_sharded_tests.py`) is optional and only after naming the risk that warrants it (§11.3).
- **Final candidate:** complete passing CI on the exact final PR head (§9) is the full-suite evidence.

### 2.5 Ending the cycle

1. After S05's review, the head is frozen except for corrections the PR's CI or the owner's decisions require.
2. The C22 PR is opened at that head. CI on the exact final head is recorded **in the PR description**, not in a new commit, so recording it does not move the head.
3. A documentation-only commit after that run (for example, a review record) leaves the executable tree unchanged; CI that runs automatically on the new head is recorded in the PR description the same way. No commit exists only to record CI.
4. If final-head CI fails: §5 applies. An apparent intermittent gets one recorded rerun; a real failure gets a correction task, a focused review, the §2.3 reruns and CI on the new head.
5. Owner acceptance names the merge commit on `main` and records that its executable tree equals the final candidate.

## 3. Obligation inventory

Status is as of the baseline. Historical evidence is never counted as final-candidate evidence, and a merged checkpoint is not proof that its separate acceptance obligations passed. "Check" names the S-task that executes the obligation; "Q-n" is an open owner question (§6.3).

### 3.1 Gates on C22 itself

| Record | Requirement (authority) | Current evidence / status | Check | Status change needs |
|---|---|---|---|---|
| [p15-scope](work-register.md#p15-scope) | Freeze admitted scope; reconcile every admitted or conditional P15 record by destination; record any newly required PR | **Pending.** 17 prerequisites (§3.3) | S01-T01 maps each; S05-T03 assembles the dispositions | Owner approval, after §6.3 questions and §6.5 acceptance decisions |
| [p15-integration](work-register.md#p15-integration) | Final head: clean First Campaign journey, fresh-install migration, backup/restore recovery, automated checks, CI; reconcile guide, defects and coverage | **Pending.** Every checkpoint merged (met) | S01-T03, S02-T04, S03, S05 | p15-scope approved, then "verified" at the final candidate |
| [browser](work-register.md#browser) | Clean GM/player loop, access loss, save recovery, snapshots, DR-1 TC-10/31, DR-3 roster, DR-4/6 cause/explanation at the final head | **Pending.** Only historical scripted runs (C01 `61da59e`, actor-a `f262d5c2`); not final-head or human | S02-T04 (scripted), S04-T02 (human) | p15-integration verified |
| [ax](work-register.md#ax) | Screen-reader output, keyboard/focus, viewport, actual zoom; separate B9/B16/B20/B21 outcomes | **Pending.** No AT result exists | S04 | p15-integration verified; b9, b16, b20 verified; b21 disposition (recorded) |
| [b9](work-register.md#b9) / [b16](work-register.md#b16) / [b20](work-register.md#b20) | Physical Escape and separately backdrop with focus return / actual 200% and 400% zoom plus 320 CSS px / real keyboard activation | **Pending.** P02-era attempts blocked or partial (ledger 2026-11-05/06) | S04-T02 | p15-integration verified |
| [b21](work-register.md#b21) | Deferred browser case | **Owner-deferred, unverified.** Not reopened | Carried in S05-T03 | — |
| [release-review](work-register.md#release-review) | Reviewer, exact range, disposition and limitations at the release head | **Pending** | S05 review | p15-integration verified |
| [p15-owner](work-register.md#p15-owner) | Owner decision at an exact SHA, with fixture and risk dispositions, exceptions, remaining obligations and the interim material-state limitation | **Pending** | §9 | C22 merged and its listed records |

### 3.2 Records the owner gate names

| Record | Authority | Status | Check | Decision needed |
|---|---|---|---|---|
| [restore-reason](work-register.md#restore-reason) | DEF-DOC-01: G6 asks for a restore reason the relationship UI cannot collect. Entity, session and party restores require a reason ([ENTITY_LIFECYCLE](../ENTITY_LIFECYCLE.md)); the relationship command contract is silent | Open | G6 blocked on **Q-2** | Q-2 |
| [encounter-refs](work-register.md#encounter-refs) | DEF-009/S05: sync-state target, A0 `active_encounter_id` fix, dungeon-area World Explorer limitation | Pending; a4 merged (met) | S02-T04 encounter persona | Disposition (§6.5) on the evidence |
| [hover-case](work-register.md#hover-case) | I01/P02: timeline placeholder hover | Unreproduced | S02-T03 reproduction; correction under §5 only if reproduced | Disposition if not reproduced (§6.5) |
| [quest-party](work-register.md#quest-party) | A02: GM quest-party availability | Unreproduced | S02-T03 | As hover-case |
| [fixture](work-register.md#fixture) | DR-8: record actual substitutions and reruns; owner decides operation equivalence | Pending | S02-T04 records substitutions | Equivalence (§6.5) |
| [risk](work-register.md#risk) | DR-9: each remaining Medium gets a fix or an explicit risk decision | Conditional | S01-T01 lists every open Medium as a check row; S05-T01 lists those still open | Risk decision per unfixed Medium (§6.5) |
| [first-history](work-register.md#first-history) | DR-1/CP-7: the approved published-history rule; TC-10/31 on the release head | Pending | S01-T02 amends the guide to the approved rule; S02-T04 runs it | — |
| [roster](work-register.md#roster) | DR-3/CP-8: discoverable participants only; no hidden counts or placeholders | Pending | S02-T04 | — |
| [event-explain](work-register.md#event-explain) | DR-4/6/CP-9a/9b: cause/explanation, full-tier build label, protected reason (member and GM) | Pending | S02-T04 | — |

### 3.3 The p15-scope prerequisites

| Record | Status | Check | Decision needed |
|---|---|---|---|
| [actor-a](work-register.md#actor-a) | **Owner accepted (scoped, 2026-12-02)** | Its human, AT, zoom and responsive limits stay with browser/ax (S04) | — (decided) |
| [actor-b](work-register.md#actor-b) | Pending. C11, C12 and C20 merged (met); [profile-authority](work-register.md#profile-authority) enablement pending | S02-T04 controller operations and revocation; S01-T01 maps the nine-code allow-list | **Q-3**, then acceptance (§6.5) |
| [actor-c](work-register.md#actor-c) | Pending. C13 and C14 merged (met) | S02-T04 fresh-character authoring, build scope, portrayal, adapters | Acceptance (§6.5) |
| [actor-s](work-register.md#actor-s) | Pending. g1-live PASS with limits; C18 and C19 merged; g2/g3 withdrawn (A-2) | S01-T01 maps the existing evidence; S02-T01/T04 isolation rows | Acceptance (§6.5); gates member-time's status only |
| [branch-state](work-register.md#branch-state) | Scope decision, unresolved | S02-T01 contract tests against the accepted ancestry rule | Only if a mismatch's fix is not bounded (§5.4) |
| [deny-matrix](work-register.md#deny-matrix) | Investigation and approved-mismatch implementation, admitted | S02-T02 classification against the A/B/C/S contracts | Only for rows the contracts leave unresolved |
| [group-race](work-register.md#group-race) | Investigation, admitted | S02-T01 both deactivation orders against R03/DEF-017 | Only if the expected behavior proves unspecified |
| [member-time](work-register.md#member-time) | Integrated acceptance, admitted; needs actor-s accepted | S02-T04 runs now; status waits for actor-s | — |
| [travel-delivery](work-register.md#travel-delivery) | Conditional; needs [travel-policy](work-register.md#travel-policy) (unresolved) | None in C22 (a new PR and portal slice: separate scope) | **Q-4** |
| [event-case](work-register.md#event-case) | Reproduction first; needs [event-overview](work-register.md#event-overview) | S02-T03; correction under §5 if reproduced and bounded | Only if not bounded |
| [run-log](work-register.md#run-log) | Browser reproduction first | S02-T03; correction under §5 if reproduced and bounded | Only if not bounded |
| [pilot-encounter](work-register.md#pilot-encounter) / [pilot-item](work-register.md#pilot-item) / [pilot-time](work-register.md#pilot-time) | Pilot implemented; adoption and acceptance pending | S02-T04 consumer workflows; corrections for demonstrated deviations | — |
| [invite-role](work-register.md#invite-role) | Policy unresolved | None in C22 (shared acceptance and portal slices: separate scope) | **Q-4** |
| [duration-work](work-register.md#duration-work) | Conditional; needs [duration-policy](work-register.md#duration-policy) (unresolved) | None in C22 (schema/arithmetic work: separate scope) | **Q-4** |
| [org-clock](work-register.md#org-clock) | Policy unresolved (DEF-008/G7/TC-36) | G7/TC-36 blocked on **Q-1**; the chosen behavior is then a §5 correction if bounded | **Q-1** |

### 3.4 Other P15 records: non-blocking, deferred or outside the release

These keep their register status. S05-T03 lists them in the dossier as carried items; listing them is not a new deferral.
- **R01 residuals, non-blocking:** `def020`, `def021`, `e42`–`e45`, `world-five`, `invite-upgrade`, `f6`, `absent-user`, `two-lookup`, `k9`, `e13`, `t5b`.
- **Disabled until separate enablement:** `transfer`, `disabled-transfer`, `disabled-copy`.
- **Known limits:** `recovery-map`, `router`.
- **Open design or proposals:** `custom-manager` (DEF-012), `invite-token` (DEF-010), `prep-links`, `event-text`, `cause-kind`.
- **Outside the plan:** `other-roster`, `maintenance`.

### 3.5 Gaps already known

| Gap | Evidence | Destination |
|---|---|---|
| G-1. The First Campaign guide predates C11–C21: no tasks for control assignment, the controller profile, the cut-over mechanics, the nine controller operations and their revocation, designated conditions, controller equipment, origin-aware event visibility or Knowledge rediscovery | Guide §4–§K; C11–C21 plans | S01-T01 (checks) and S01-T02 (guide) |
| G-2. The ledger's run header is the CP-11 manual run at `af34a34`; every row is `Unexecuted` | Ledger | S01-T02 opens the C22 run section |
| G-3. The coverage ledger maps TC rows to tests up to the CP-11 era | `coverage.md` | S05-T02 |
| G-4. Policy-dependent behavior: org-clock (Q-1), restore-reason (Q-2) | §3.2, §3.3 | Blocked checks; §5 corrections after the decision if bounded |
| G-5. Post-merge CI on `main` failed once in C06's `WorldsPage.filter.test.tsx` F8 (focus) and passed on rerun | C21 §12.14 | Watch list (§8.5) |

## 4. Accepted requirements as test expectations

1. **Every check states its expected result and the accepted source it comes from.** Accepted sources are: approved ADRs and amendments; the domain, lifecycle, access-control and operation documents; approved plan decisions and owner decisions recorded in a plan or the register; register acceptance criteria. The guide and ledger are accepted sources only where they agree with those.
2. **Characterization records current behavior; it never redefines intended behavior.** Where current behavior differs from the accepted expectation, the difference is a finding (§5), not a new expectation.
3. **Committed tests assert the accepted expectation.** A contract test that fails at the current candidate is committed together with its correction (§5.3). If no correction is made in C22, the reproduction stays in the validation record; committing it as an expected failure (`xfail`) or skip is a quarantine and needs an explicit owner disposition (§11.3).
4. **Guides change to match the implementation only where the implementation agrees with the accepted contract.** Where the guide is wrong and the implementation is right, the guide is corrected with the source cited. Where the implementation is wrong, the guide keeps the accepted expectation and the difference is a finding. Where the contract is silent (for example, restore-reason), neither is changed; the question goes to the owner (§6.3).
5. **An ambiguity found during execution** is recorded as a finding of class "ambiguity" with the conflicting or missing sources, the dependent checks are marked `Blocked: <finding>`, and the remaining checks continue.

## 5. Findings and the correction loop

### 5.1 Finding record

Every reproducible failure, deviation or ambiguity gets one entry in the validation record's findings log, never edited away:

| Field | Content |
|---|---|
| ID | `F-C22-<nnn>`, in discovery order |
| Found | Task, candidate and SHA, evidence kind (§8.1), persona and environment |
| Reproduction | Exact steps or test, with the artifact location (outside the repository for browser artifacts) |
| Expected / actual | The accepted requirement with its source link (§4) and the observed behavior |
| Affected records | Register records and checklist rows |
| Severity | [Grading rubric](grading.md) score and band; a test defect uses [test grading](test-grading.md) |
| Class | Product defect · migration/data defect · test defect · documentation defect · environment · ambiguity · out-of-scope request |
| Disposition | C22 correction (task ID) · owner question · proposed limitation (needs owner decision) · proposed separate scope (needs owner decision) · not a defect (with reason) |
| Reruns | Each rerun separately: candidate, scope, result |
| Remaining uncertainty | What the evidence does not establish |

A failure that does not reproduce is recorded with its attempts as "not reproduced", never as a pass. An environment failure is recorded as such and the check is rerun on a corrected environment; the first result stays recorded.

### 5.2 Severity and what it requires

- **Critical and High** (rubric bands 9–10 and 7–8, merge blockers): corrected in C22 if bounded (§5.4). If not bounded, the release cannot be accepted until the owner admits separate scope and it is delivered.
- **Medium** (4–6): corrected in C22 if bounded, or an explicit owner risk decision (DR-9, [risk](work-register.md#risk)). No Medium is waived by default.
- **Low**: corrected when cheap and bounded, otherwise recorded and carried in the dossier.

### 5.3 Correction tasks

1. A bounded correction is the next task in the **slice where the finding was made** (for example, S02-T05), one commit each. One commit may correct several findings only if they share a cause.
2. The commit contains the fix and its regression evidence: a test that fails before the fix and passes after it, shown by running it against the pre-fix tree or by a recorded revert probe. Where a test cannot express the failure (for example, real browser focus), the regression evidence is the rerun of the failing check in the evidence kind that found it.
3. The task record lists: the findings corrected, the changed files, the new candidate (§2.2) and its rerun set (§2.3). The reruns are performed and recorded before the slice's records commit.
4. A migration correction is a new revision (merged migrations are never edited) and adds the fresh-install and downgrade/upgrade round trip on a disposable cluster to the rerun set.
5. **Review.** The slice review covers every correction task in the slice. A finding made after its slice was reviewed is corrected in the slice that is open at the time. If no slice is open (after S05's review), the correction gets a focused independent review before the PR head moves (§2.5).
6. **No restart.** A correction triggers only its §2.3 reruns. Evidence outside its impact set carries with justification.

### 5.4 When a correction is not bounded

A finding is outside C22 if its correction would add a feature, introduce a new domain concept or route family, change an accepted contract or ADR, require an unresolved policy decision, or change architecture. It is then recorded with a proposed destination (a new provisional checkpoint ID, a limitation, or a later phase) and presented to the owner. Nothing is deferred or limited until the owner decides; until then the affected checks stay failed or blocked.

## 6. Owner decisions

The revision-1 recommendations (OD-1 to OD-8) are not owner decisions. §12.3 maps each to its place below.

### 6.1 Decisions already made

| Decision | Source |
|---|---|
| actor-a accepted, scoped, with recorded limitations and the preview and copy-UI deferrals | [C12 plan §10.12](p15-c12-s01-controller-profile-plan.md#1012-owner-decision-scoped-actor-a-acceptance-2026-12-02) |
| A-1: disposable pre-release data; retained-data recovery withdrawn from p15-integration | ADR 0021 §4.9 |
| A-2: no activation or per-family drill; one consolidated release-schema restore check at Phase 17 | ADR 0021 §4.10 |
| Shared material timeline history is P16; P15 acceptance records the interim material-state limitation | ADR 0021 §4.11 |
| B21 is owner-deferred | [b21](work-register.md#b21) |
| DR-1 published-history rule (first-history), DR-3 roster rule, DR-4/6 explanation rules | Register records and their sources |
| Verification policy and delivery boundaries | DEVELOPMENT §11.3 |
| C22 includes focused corrections; substantial work is separate scope | §1.1 (2026-12-12) |

### 6.2 Verification that proceeds without a decision

Everything in §7 except the checks named under §6.3. In particular: branch-state, group-race and the deny matrix are tested against their accepted contracts; event-overview, run-log, hover-case and quest-party are reproduced; the persona journeys, member-time, pilots, roster, event-explain, first-history and encounter-refs run; installation, migration and recovery run; accessibility preparation runs. Mismatches found are corrected under §5 where bounded.

### 6.3 Open questions for the owner now

| ID | Question | Why it is a real ambiguity | What waits on it |
|---|---|---|---|
| Q-1 | **org-clock (DEF-008/G7/TC-36):** should the organization status shown at "Now" be an effective-time projection, or the latest recorded status with a label saying so? | The register records the policy as unresolved; no accepted source defines it | G7/TC-36 only. Once chosen, the implementation is a §5 correction if bounded |
| Q-2 | **restore-reason (DEF-DOC-01/G6):** must restoring a relationship collect a reason? | Entity, session and party restores require a reason; the relationship command contract is silent; G6 expects one; the UI collects none | G6 only. "No" → the guide is amended; "yes" → a command and UI correction, sized then |
| Q-3 | **actor-b:** does "[profile-authority](work-register.md#profile-authority) enabled" require enabling the profile writer on your host before acceptance, given that A-2 keeps the application pre-release with no activation? | The prerequisite predates A-2; A-2 withdrew activation events but did not address this one | actor-b acceptance and therefore p15-scope. Testing of the controller operations proceeds |
| Q-4 | **travel-delivery, duration-work, invite-role:** each needs an unresolved policy ([travel-policy](work-register.md#travel-policy), [duration-policy](work-register.md#duration-policy), invite-role) and then substantial implementation that is outside C22 (§5.4). For each: decide the policy and admit separate scope before P15 exit, or defer it beyond P15 with a recorded limitation? | p15-scope needs a recorded disposition for each; revision 1 recommended deferral, which is not an owner decision | p15-scope approval only |
| Q-5 | **Human and AT checks:** who performs S04-T02, and when? | b9, b16, b20 and ax need a person; the guide (§5) fixes the tools (current Chrome; NVDA or Narrator, versions recorded) | S04-T02 only. Without a performer those rows stay unexecuted and ax cannot be verified; no waiver is assumed |

**Decided 2026-12-13:** Q-1 as D-3 and Q-2 as D-2 (§6.7). Q-3, Q-4 and Q-5 remain open.

### 6.4 Proposals that are not approved

These are recorded so they are not mistaken for decisions:
- Revision 1 recommended deferring travel-delivery, duration-work and invite-role (now Q-4).
- Revision 1 recommended a "latest recorded" label for org-clock (now Q-1, with both options open).
- Revision 1 recommended amending G6 to the shipped behavior (now Q-2).
- Revision 1 recommended accepting actor-b on shipped evidence with enablement later (now Q-3).
- Any limitation or separate-scope proposal made under §5.4 during execution.

### 6.5 Acceptance decisions (on evidence, when ready)

| Decision | When the evidence is ready |
|---|---|
| actor-s acceptance | Now on existing evidence, or after S02; member-time's "verified" status waits for it, its checks do not |
| actor-b acceptance | After Q-3 and S02-T04's controller-operation evidence |
| actor-c acceptance | After S02-T04's fresh-character run |
| encounter-refs, hover-case, quest-party dispositions | After S02 |
| DR-8 fixture equivalence, per substitution | After S02-T04 |
| DR-9 risk decision, per Medium not corrected | After S05-T01 |
| p15-scope approval | After Q-1 to Q-4 and the actor decisions |
| Final P15 acceptance (p15-owner), at the exact merge SHA | After the C22 PR merges (§9) |

### 6.6 Decision package after S02 (2026-12-13)

Prepared at `738b2cc9` (candidate C22-RC20). The analysis, sources and correction scopes are in [validation record §3.16](p15-c22-validation-record.md#316-owner-decision-package-and-reassessment-opus-2026-12-13). Nothing below is decided; every recommendation needs the owner's answer, and no deferral or limitation exists until the owner records it. §6.3's Q-3 to Q-5 are unchanged; Q-1 and Q-2 now carry recommendations.

**Settled by accepted sources (no owner decision; proceeds under §5 unless the owner objects).**

| Item | Settled by | Next |
|---|---|---|
| F-C22-037 branch campaigns miss inherited narrative events | Lifecycle §8.2, §9, §9.1; access control §3k, §3ae; ADR 0021 §3.3 | Bounded correction S02-T26 to T28. Campaign Home stays the campaign's own events (not a defect) |
| F-C22-022 Run page drops typed input on leaving | Portal behavior, "Unsaved changes" | Correction S02-T25 (reclassified from ambiguity to defect) |
| F2 archiving a place with live children is allowed | ADR 0015 items 5 and 6; lifecycle §12 | Guide correction, S02-T24 |
| F-C22-028 detach has no confirmation | Portal behavior, "Confirmation" | Guide correction, S02-T24 |
| F-C22-034 J5/K8 preview persona | Access control §3r | Guide correction, S02-T24; a GM-refusal check |
| Missing confirmation dialog on relationship restore | Portal behavior, "Confirmation" | Built with the Q-2 answer, so the dialog changes once |
| Edit-and-return forms confirm only after the destination loads | Portal behavior ("Every other caller"; "Focus and announcements") | Recorded limit of V-PIL-02; not a defect |

**Owner decisions.**

| ID | Question | Recommended answer | Consequence of accepting |
|---|---|---|---|
| D-1 (F-C22-025) | Does a guarded editor treat input the server confirmed as saved, as the settings form does? | Yes. Ask only for input newer than the confirmed save; ask with "may not have been saved" when the outcome is unresolved | One new correction task (T22 as reference); five editors' leave probes and M1.g rerun |
| D-2 (Q-2) | Must a relationship restore take a reason? | Yes, required, in the confirmation dialog, audited | One bounded task; G6, V-DEF-10, V-BLD-10 unblock |
| D-3 (Q-1) | What does "Now" show for an organization's status? | The latest recorded status with its effective time, and a "takes effect at …" note when that is after the clock | One bounded task; G7, TC-36, V-DEF-08 unblock; a true projection is later scope |
| D-4 (F-C22-003) | How far does C22 go on invitation recovery? | Say "cannot tell whether issued" on a lost response and ask before leaving with an issue pending or a token shown; duplicates and revoke-and-reissue go to the invite-token design | One bounded portal task; DR-9 risk decision for the rest of DEF-010 |
| D-5 (F-C22-004, DEF-016) | Should a per-character `canon.edit` deny also lower the view tier, inventory and identity authoring? | No, keep the accepted scope for P15 | No code; DEF-016 needs a DR-9 "by design" record; V-DEF-05 runs |
| D-6 (F-C22-019) | Does a whole-character deny reach identity and portrayal authoring? | No; it governs the campaign's discovery, profiles, mechanics and play | No code; one sentence in access control §3v |
| D-7 (F-C22-020) | Which aggregate operations must refuse a caller denied the character? | For P15, a recorded limitation; later rule: a write naming an undiscoverable character is an unknown id | No code in C22; separate scope proposed |
| D-8 (F-C22-015) | Branch typed state at the branch point: in P15? | No; a P15 limitation with destination Phase 16 beside material history | V-REL-01 inheritance part closes as a limitation |
| D-9 (F-C22-036) | Should world record readers link to the replacement? | Yes, when the reader can see it | One bounded portal task; J7, K1 unblock |
| D-10 (F-C22-009) | Is encounter sync state readable by id under `campaign.view`? | Apply the existing encounter member-read rule | One bounded server task |
| D-11 (F-C22-007, F-C22-008) | Dispositions for quest-party and the Run page handoff and focus | Accept both as observed (F-C22-008 subject to S04) | Both records close; no code |
| D-12 (DR-8) | Fixture and persona equivalence | Accept the rows marked equivalent in record §3.16.2 Group E, after the targeted GM reruns | V-GATE-07 closes |
| Q-3, Q-4, Q-5 | As §6.3 | As §6.3 | As §6.3 |

F-C22-006 (hover-case) waits for the S04 human check. The §6.5 acceptance decisions are unchanged.

**Execution order.** Now: S02-T24 (guide corrections), T25 (F-C22-022), T26 to T28 (F-C22-037), T29 evidence (targeted GM reruns, J5/K8 refusal, I9 setup, reruns owed), the S02 records commit and the completed-slice S02 review covering T18 onward. Then S03, S04-T01. Each owner answer that admits a bounded correction becomes a task in the slice open at the time (§5.3 item 5).

*T24 to T29 are done (§11.15). The owner's answers and the remaining order are §6.7; this paragraph is kept as history.*

### 6.7 Owner decisions recorded and the remaining S02 plan (2026-12-13)

**Recorded at** `2a6ef130` (records of S02-T24 to T29; executable candidate C22-RC24, `24eea8ab`). The owner's answers to §6.6 are below. They settle policy only: no finding closes because its policy was decided, and every implementation, rerun and review obligation stays open until its own evidence exists. Earlier proposals, grades, failures, corrections and verdicts stay as recorded. Assessments behind this section are in [record §3.18](p15-c22-validation-record.md#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13).

**Decisions.**

| ID | Owner decision | Already satisfied | Remaining | Task |
|---|---|---|---|---|
| D-1 (F-C22-025) | Input the server confirmed is saved even when the follow-up read fails. Warn about newer unsaved input, or about a write whose outcome is unknown | Settings form; item definition edit and entity sources (no prompt observed); T25's Run page asks for newer input and unresolved attempts | Every leave guard compares with the values the server is known to hold; claim, quest details, quest stage, session details and the public profile draft stop asking for confirmed input; the unknown-outcome prompt says the input "may not have been saved", including the Run page's unresolved log and journey (today "It has not been sent."); portal behavior generalizes the settings rule. T22 (`044346ef`) is a reference only: not restored | T30 |
| D-2 (F-C22-002, Q-2, DEF-DOC-01) | Restoring a relationship requires a reason | Portal behavior already requires a confirmation dialog for restore (missing today) | Command and route accept a required reason and record it in the restore audit; the confirmation dialog collects it; docs | T31 |
| D-3 (F-C22-001, Q-1, DEF-008) | Show "Latest recorded status" with its effective date; when that date is after the campaign clock, add "takes effect at …". Not an effective-time "Now" projection | One current row per timeline and organization with its causal event (migration 076) | Reader returns the status's effective world time and whether it is after the route campaign's clock; the card's label and note; docs | T32 |
| D-4 (F-C22-003, DEF-010) | The bounded invitation safeguards; the remaining recovery risk is recorded | Redemption (access control §3m); Issue again on the same page replays without a duplicate | A lost issue response says it cannot tell whether the invitation was issued and points to the pending list; leaving asks while an issue is unresolved or a token is shown. Not changed, recorded as accepted residual risk: a second invitation after a reload, and revoke-and-reissue (invite-token design) | T33 |
| D-5 (F-C22-004, DEF-016) | Keep the accepted P15 scope of per-character `canon.edit` denies | Behavior matches access control §3v and the deny matrix (A-CANON) | V-DEF-05 runs to the accepted expectation; DEF-016's DR-9 entry says "by design for P15" (S05-T01) | T38; S05-T01 |
| D-6 (F-C22-019) | A whole-character deny does not reach separately authorized identity or portrayal authoring | Reads answer 200 under the deny (S02-T02 probe); access control §3v now states the rule (this commit) | A database test pins reads **and updates** (never driven with a valid body); V-REL-03's authoring rows become preserve | T36; T38 |
| D-7 (F-C22-020) | Moved to Phase 16: aggregate operations that name a denied character | — | P15 limitation recorded (access control §3v, this commit); P16 obligation [p16-deny-aggregate](work-register.md#p16-deny-aggregate). The "404 as an unknown id" rule proposed in §6.6 is a design input, not approved | V-REL-03 aggregate rows in T38 |
| D-8 (F-C22-015) | Moved to Phase 16: the remaining branch-point typed-state inheritance | No leak past the branch point (V-REL-01, committed tests); narrative events inherited since T26 to T28 | P15 limitation recorded (lifecycle §9, this commit); P16 obligation [p16-branch-state](work-register.md#p16-branch-state). The §6.6 suggestion to place it "beside material history" with shared reconstruction is a design input, not approved | V-REL-01 in T38 |
| D-9 (F-C22-036) | World record readers link to a visible replacement, subject to the reader's authorization | The claim page links; the server sends `superseded_by` | Reader link when the reader may open the replacement, nothing otherwise; docs | T34 |
| D-10 (F-C22-009, DEF-009) | Encounter sync-status reads follow the existing encounter-read rule | Hidden encounter ids are not disclosed in character detail (V-ENC-02 at RC16) | The sync-state read applies the member encounter-read rule to `target_encounter_id` for callers without `canon.edit`; docs | T35 |
| D-11a (F-C22-007) | Accept the documented GM quest-party arrangement | Observed and recorded at S02-T03 | None (quest-party disposition recorded) | — |
| D-11b (F-C22-008) | Accept the intended Run-page interaction | H2 passed; leaving corrected by T25 | The S04 human session keeps keyboard, focus, 200% and 400% zoom for the Run page (§7.4) | S04-T01, T02 |
| D-12 (DR-8, V-GATE-07) | Accept the documented equivalent substitutions, subject to the required persona reruns | The rows marked equivalent in record §3.16.2 Group E; the reruns of the rows marked "No" and the J5/K8 refusal ran at RC24 (T29, passed, not yet reviewed) | The S02 review checks the rerun evidence. I9's tracked resource is not a Group E substitution: record §3.18 assesses it separately | S02 review |

**P16 direction recorded with D-7 and D-8.** Flagged canon conflicts need manual GM resolution. A material update whose in-game time is out of order relative to its real-world recording order is flagged for resolution, including D-3's situation (a status recorded after another but effective before it). Routine campaign resource expenditure stays outside material-history conflicts. Ordering inputs are the existing contracts: occurrence by `core.world_times.sort_key` within the world, recording order by the immutable event and revision record. No existing contract orders two events recorded at the same instant, or events of different entities, beyond `created_at`; P16-C04-S01 must define that (roadmap [16F](roadmap.md#16f-material-timeline-history-and-canonization)). The P15 "takes effect at …" note (D-3) is a display warning only, not that workflow.

**Not decided:** Q-3, Q-4 and Q-5 (§6.3) block only their own obligations. Who adjudicates a conflict spanning campaigns is P16 planning (roadmap 16F).

**Two items for the S02 review, not owner decisions** (record §3.18):
- **T28's refused preview request.** No accepted requirement forbids it; "requests no correction preview" was a detail of the §6.6 proposal (record §3.16.1). The request is unnecessary, discloses nothing and leaves no error on the page. No correction task is planned; the reviewer assesses it.
- **I9's tracked resource.** It was set up by the command OD-C18-1 option (a) names, from a one-off administrative script rather than the development-data script or a test. T37 corrects the guide's premise, which predates OD-C18-1. The reviewer decides whether that invocation counts as the supported path; if not, the positive variant stays Blocked as the guide expects. This does not reopen D-12.

**Remaining S02 tasks, in implementation order** (one commit each, §5.3; no review between tasks). Each executable commit is a new candidate from C22-RC25 (§2.2). A task that needs a migration, a new route or capability, or a change to an accepted contract beyond its decision stops and reports (§5.4); S03 would then use the new head.

| Task | Kind | Content | Regression and reruns |
|---|---|---|---|
| <a id="c22-s02-t30"></a>T30 | portal; docs | **D-1**, as in the table | Failing-first tests for each changed editor and for the unknown-outcome wording; the five editors' leave probes, M1.g (V-FEAT-17), V-DEF-01 to 03 samples, H2 and the T25 leave checks; portal suite, lint, build |
| <a id="c22-s02-t31"></a>T31 | server, portal; docs | **D-2** | Database tests (missing reason refused, reason audited, a retry under the route's existing idempotency rule); portal dialog test; G6, V-DEF-10, V-BLD-10 |
| <a id="c22-s02-t32"></a>T32 | server, portal; docs | **D-3** | Tests for before, at and after the clock, an unset clock and a branch fallback clock; G7, TC-36, V-DEF-08, V-BLD-11 |
| <a id="c22-s02-t33"></a>T33 | portal; docs | **D-4** | Failing-first tests for the lost response and both leave holds; V-DEF-04 |
| <a id="c22-s02-t34"></a>T34 | portal; docs | **D-9** | Tests for a readable and an unreadable replacement; J7, K1 |
| <a id="c22-s02-t35"></a>T35 | server; docs | **D-10** | Database tests: member before and after the encounter starts, `canon.edit` holder, Foundry principal unchanged; V-ENC-02 |
| <a id="c22-s02-t36"></a>T36 | test-only | **D-6**: identity and portrayal authoring reads and updates succeed under a whole-character deny for an otherwise authorized author, while the campaign-side removal still applies | Test revision, not a candidate; V-REL-03 authoring rows |
| <a id="c22-s02-t37"></a>T37 | docs | **Guide, ledger and coverage**: G6 (reason), G7 and TC-36 (D-3), J7 and K1 (D-9), V-DEF-04 expectation (D-4), I9 and TC-38's positive variant (OD-C18-1 option (a)), quest-party (D-11a), run-log (D-11b) | Documentation checks |
| <a id="c22-s02-t38"></a>T38 | docs (evidence) | **Reruns at the last candidate**: every rerun above; V-DEF-05 (D-5); V-REL-03 authoring (preserve) and aggregate (P15 limitation) rows; V-REL-01's inheritance part (P15 limitation); I9 per T37; F2 step 3, H4 step 8 and H11 to the guide corrected by T24 (the existing observations may be carried if nothing they exercise changed since, §2.3, with the justification recorded); full portal suite; sharded backend suite | Failed runs and reruns recorded separately |

The planned S02 records commit and completed-slice review covered T18 to T21, the T22/T23 history, T24 to T38, the corrected findings, the two scoped observations, and the records. The review outcome is recorded in §11.18. V-GATE-03 stays at the final-head gate (§2.4, §9); human, accessibility and assistive-technology evidence stays in S04.

## 7. Slices and tasks

Order: **S01 → S02 → S03 → S04 → S05 → C22 PR → owner acceptance.** A slice may start while the previous slice is under review when it does not depend on that review's outcome (S03 and S04-T01 do not depend on S02's). Corrections from a review are attributed to the reviewed slice and get a focused re-review.

**Environment for every task.** A task-owned, loopback-only, throwaway PostgreSQL 18 cluster with every database variable set explicitly (no `.env` fallback); an isolated API and portal stack on ports other than 8000/5173; browser artifacts outside the repository. Never use the owner's servers, the development database or port 5433's project.

### 7.1 <a id="c22-s01"></a>S01: validation checklist and candidate (eligible now)

**Outcome.** An up-to-date checklist of every check C22 must run, each tied to an accepted requirement; the guide and ledger ready for the run; candidate C22-RC1 pinned with its carried automated evidence. Documentation only.

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s01-t01"></a>T01 | docs | **Validation checklist** (`docs/delivery/p15-c22-validation-checklist.md`). One row per check, `V-<area>-<nn>`, covering every §3 obligation and G-1: setup and the GM/player workflow (guide A–K); publication and discovery (C01, C02, C21); access loss and revocation (K6, group-race, member-time, C11, C20); controller operations and their refusals (C12, C20, the nine-code allow-list); hidden information (J8, J9, the deny matrix, DEF-016, roster); branch-state; events (event-overview/event-case, event-explain, first-history); run-log; the pilots; encounter-refs; hover-case; quest-party; every open Medium in `defects.md` (DR-9); fresh install, migrations and recovery; automated checks; B9, B16, B20, AT and TC-55. Each row: expected result and its accepted source (§4); register record; evidence kinds required (§8.1); guide task or TC; impact set (§8.4); dependency (`Q-n` or none); historical evidence, labelled as historical. A row whose expected result no accepted source settles is marked as an ambiguity and listed for the owner, not guessed |
| <a id="c22-s01-t02"></a>T02 | docs | **Guide and ledger reconciliation** (G-1, G-2). Add guide tasks for the C11–C21 behaviors, derived from the T01 rows, in the existing task style with personas, steps and the record each evidences. Amend TC-10/31 to the approved DR-1 rule. Leave G6 as written with a note pointing to Q-2. Open the ledger's C22 run section naming C22-RC1, with every new or changed row `Unexecuted` and separate columns for each evidence kind. Apply §4 rule 4: where the implementation disagrees with the accepted contract, keep the contract and log a finding |
| <a id="c22-s01-t03"></a>T03 | docs | **Candidate C22-RC1 and the validation record** (`docs/delivery/p15-c22-validation-record.md`). Create the record's sections: candidate log, results by checklist row, findings log (§5.1), rerun log, environment manifest. Pin RC1: confirm `git diff --stat 591a19ba..HEAD -- <executable paths>` is empty, record the tree and migration head, and record the carried CI runs `48928225132` and `48933446871` (both attempts). Run the checks CI omits on the head: documentation checker, `uv lock --check`, `git diff --check` (plain and with `cr-at-eol`). `alembic check` runs in S03-T01 |

**Records and review.** A records commit (a dated §11 subsection) ends the range. The S01 review checks that every §3 obligation and every open Medium has a checklist row; that each expected result cites an accepted source and that guide changes follow §4 rule 4; that ambiguities are listed, not resolved by assumption; and the RC1 pin.

### 7.2 <a id="c22-s02"></a>S02: integrated automated and persona checks

**Outcome.** Every checklist row with a database, API or scripted-browser evidence kind has a result at a named candidate, and every bounded failure is corrected and rerun.

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s02-t01"></a>T01 | test-only | **Contract tests: branch-state and group-race.** `tests/database/test_release_branch_state.py`: dungeon and quest readers against the accepted ancestry rule across nested forks, divergence, before/at/after the branch point and audience. `tests/database/test_release_group_race.py`: both access-group deactivation orders, with grant, audit, refusal and receipt, against R03/DEF-017. Passing cases are committed. Failing cases become findings and land with their correction (§4 rule 3) |
| <a id="c22-s02-t02"></a>T02 | docs; test-only where uncovered | **Deny-matrix classification** against the A/B/C/S contracts: each family (narrative/build, mechanics, profile, publication, inventory, explanations, reads) × actor (owner, GM, controller, delegated revealer, member) × timing (post-wait, revocation) classified preserve, fixed, mismatch or unresolved, citing the test that proves it. New contract tests only for rows with none. DEF-016 included. Mismatches are findings; rows the contracts do not settle are ambiguities |
| <a id="c22-s02-t03"></a>T03 | docs (evidence) | **Targeted reproductions** on the isolated stack: event-overview (for event-case), run-log, hover-case and quest-party, each from its register record's steps. Record route, persona, fixture, OS, browser, theme, focus and disabled state, and the observed result |
| <a id="c22-s02-t04"></a>T04 | docs (evidence) | **Scripted real-browser persona journey** (§8.2) on the production build: every checklist row whose evidence kind includes scripted browser, including guide tasks M1–M3 step by step (one ledger row each). Record fixture substitutions (DR-8). Results go to the ledger's scripted-browser column and the validation record |
| T05… | one commit each | **Corrections** for S02 findings under §5.3, each followed by its reruns |
| T24–T29 | one commit each | Decision-package tasks (§6.6), done (§11.15) |
| T30–T38 | one commit each | Owner-decision tasks and reruns ([§6.7](#67-owner-decisions-recorded-and-the-remaining-s02-plan-2026-12-13)), then the S02 records commit and the completed-slice review |

**Records and review.** The S02 review checks that the tests assert accepted expectations (§4), the deny classification is complete and cited, reproductions are classified correctly, every correction has regression evidence and its reruns, and carried results have justifications. It re-runs a sample of each evidence kind on its own disposable resources.

### 7.3 <a id="c22-s03"></a>S03: installation, migration and recovery

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s03-t01"></a>T01 | docs (evidence) | **Fresh install and migrations** at the current candidate, following the supported installation documentation, on an empty disposable database: `alembic upgrade head`, `alembic check`, the downgrade/upgrade round trip CI performs, the seed twice (idempotency), application start, the platform-administrator bootstrap and one sign-in. Record the environment manifest |
| <a id="c22-s03-t02"></a>T02 | docs (evidence) | **Backup and restore** with `DATABASE_RECOVERY.md` on disposable resources only. Back up a copy of the S02 journey database; restore it into a new disposable database; compare each table's row count and content hash; run `alembic current` and `alembic check`; start the API against the restored database and repeat a persona read sample (GM, player, denied member) with identical results. This is p15-integration's recovery check. The consolidated release-schema check stays at Phase 17 (A-2); the owner's data is out of scope (A-1) |
| T03… | one commit each | **Corrections** for S03 findings under §5.3 |

**Records and review.** The S03 review repeats the fresh-install sequence on its own disposable cluster and checks the restore comparison.

### 7.4 <a id="c22-s04"></a>S04: accessibility and human checks

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s04-t01"></a>T01 | docs (evidence) | **Preparation and scripted accessibility evidence.** The human checklist (§8.3) with routes, accounts and exact steps for the performer. Scripted measurements at the current candidate: keyboard reachability and activation events, viewport sizes and reflow at a set window width. Recorded as scripted evidence only. The checklist includes the Run page's handoff, focus, scroll and narrow layout at 200% and 400% zoom (D-11b, F-C22-008) and the open-list hover of the timeline placeholder (F-C22-006) |
| <a id="c22-s04-t02"></a>T02 | docs (ledger) | **Human and AT session**, recorded by the person who performed it (Q-5): B20, B9 (Escape and backdrop separately), B16 actual zoom, the screen-reader checks, human workflow observations. A check that could not be performed stays `Blocked` or `Unexecuted` with its reason |
| T03… | one commit each | **Corrections** for S04 findings under §5.3; the performer reruns the affected human or AT rows |

**Records and review.** The S04 review checks that no DOM, jsdom or scripted result is cited as zoom or AT evidence, that each human row names its performer, tools and versions, and that corrections have reruns in the evidence kind that found them.

### 7.5 <a id="c22-s05"></a>S05: final candidate, dossier and release review

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s05-t01"></a>T01 | docs | **Final candidate reconciliation.** Freeze the final candidate. For every checklist row: its result, the candidate and SHA it ran on, and either its rerun at the final candidate or its §2.3 carry justification. Every finding with its disposition, reruns and remaining uncertainty. The open Medium list for DR-9 |
| <a id="c22-s05-t02"></a>T02 | docs | **Coverage and defect reconciliation** (G-3). `coverage.md` maps every TC, guide task and register acceptance record to its automated test, scripted-browser row or human row, or marks it uncovered. `defects.md` statuses updated with links, never erasing history |
| <a id="c22-s05-t03"></a>T03 | docs | **Release dossier** (a dated §11 subsection plus the ledger's run header): the final candidate and the candidate log; the evidence index by record; every failure, rerun and limitation; the B21 deferral; the §3.4 carried items; fixture substitutions; open owner questions and decisions; the interim material-state limitation (P16); the owner acceptance checklist (§9) |

**Review.** The S05 independent review **is** the [release-review](work-register.md#release-review) record: reviewer, exact range (`0ecc2a86..<dossier head>`), disposition and limitations. It checks every §3 obligation against cited evidence at the final candidate.

## 8. Browser, persona and accessibility plan

### 8.1 Evidence kinds, never substituted for one another

| Kind | Produced by | Can show | Cannot show |
|---|---|---|---|
| Unit / jsdom | CI and test runs | Component logic, DOM focus calls, announcements in jsdom | Real rendering, real focus, zoom, AT output |
| Database / API scenario | `tests/database`, `tests/scenario`, S02-T01/T02 | Server authorization, isolation, read-only behavior | UI workflow |
| Scripted real browser | Playwright on the production build (S02-T03/T04, S04-T01) | Real DOM, routing, network, keyboard events, window sizes and reflow at a set width | Actual browser zoom, screen-reader output, human judgment |
| Real browser, human | The performer (S04-T02) | Workflow usability; physical Escape and backdrop clicks; actual browser zoom | AT output, unless an AT is running |
| Assistive technology | The performer with a screen reader (S04-T02) | Spoken names, roles, states, announcements, focus order | — |
| Owner | §6.5, §9 | Decisions and acceptance | — |

A DOM assertion is never cited as proof of actual zoom or screen-reader output.

### 8.2 Journeys × personas (S02-T04 scripted; S04-T02 human samples)

Personas are the guide's §4 personas (Administrator, GM, two players, observer, campaign-only GM, denied member).

| Journey | Personas | Records evidenced |
|---|---|---|
| Setup A–E (sign-in, accounts, world, campaign, access, time) | Administrator, GM, a player denied platform pages | browser; ledger TC rows |
| Setting and characters F–G, including C13 fresh authoring and C11 control assignment | GM, players | actor-c, C11 |
| Preparation H (quest, Knowledge publication, dungeon, items, encounter) | GM, campaign-only GM, member | browser; pilot-encounter, pilot-item, pilot-time; encounter-refs |
| Session I, plus the controller operations (HP, temporary HP, resources, designated conditions, equipment, attunement) and their revocation | GM, a controlling player, a co-controller, a revoked controller | actor-b; C20 |
| Review J (roster, Knowledge as player and observer, preview, J8 privacy, J9 denial) | Member, observer, denied member | roster, event-explain, first-history |
| Maintenance K (archive, branch, foreign campaign, stale writes, revocation mid-edit, targeted grants), plus C21 rediscovery and return | GM author, campaign-only GM, member, denied member | browser (access loss), member-time |

### 8.3 Human and AT checks (S04-T02)

Tools are those the guide already names (§5: current Chrome with its version recorded; NVDA or Narrator with its version recorded). Expected results come from the record and TC each row cites.

| Check | Concrete human steps | Record |
|---|---|---|
| B20 keyboard activation | Tab to each primary action on the checklist's pages; activate with Enter and with Space; note the result and where focus lands | Per page: pass, fail or blocked |
| B9 Escape and backdrop | Open each dialog family (confirm, form, picker); press the physical Escape key; reopen; click the backdrop; note for each separately whether it closes and where focus returns | Per dialog family, two results |
| B16 actual zoom | Use the browser's own zoom at 200% and at 400%, and a 320 CSS px wide window; check that content reflows without horizontal scrolling and that headings and focus stay visible | Per page and zoom level |
| Screen reader (ax, TC-55) | With the screen reader running: page title and headings, form labels and errors, announcements for saves, refusals and recovery, the Knowledge filters and return focus (C21), the controller controls (C20) | Quoted speech output, reader and browser versions |
| Viewports | The guide's §5 widths: 390, 1280 and 2560 px, plus 360, 768 and 1920 for Knowledge | Scripted (S04-T01) and human spot checks |
| B21 | Not executed; carried as owner-deferred | Ledger note |

Automation may prepare each check and may measure scripted viewports. It never records B9 physical Escape, B16 zoom or AT output as passed. An unavailable check stays unexecuted; no waiver is created.

### 8.4 Impact sets

S01-T01 gives each checklist row an impact set: the routes, portal components and server modules (commands, queries, authorization helpers, migrations) the check exercises. §2.3 compares a correction's changed files with these sets to decide reruns.

### 8.5 Watch list

- **WorldsPage F8 (G-5)** and **the C21 PB4 intermittent:** if either fails in any C22 run, one recorded rerun, then targeted triage as a finding. Failures and reruns are recorded separately.

## 9. The C22 PR and acceptance events

1. **The PR.** After S05's review passes, one draft PR from `phase15/completion` to `main`. It contains the validation evidence and every correction task.
   - CI must pass on its exact final head, recorded in the PR description (§2.5); failures and reruns are recorded separately.
   - The PR description lists the final candidate, the corrections included, the open owner decisions and the remaining limitations.
2. **Owner decisions** in §6.3 and §6.5 are recorded before or at merge. A decision that admits a bounded correction adds a correction task under §5.3 before the merge.
3. **Distinct events.**

| Event | Establishes | Does not establish |
|---|---|---|
| Technical verification (S02 and S03 reviewed) | The candidate installs, migrates, recovers and passes its suites and scripted journeys | Human, AT or owner acceptance |
| Accessibility evidence (S04 reviewed) | The recorded human and AT results, with performers and limits | Acceptance |
| Independent release review (S05) | The evidence covers every §3 obligation, with its limits | Acceptance |
| C22 PR merge (owner) | The validation evidence and corrections are on `main` | P15 acceptance |
| Owner acceptance at the exact merge SHA ([p15-owner](work-register.md#p15-owner)) | P15 accepted, with the recorded exceptions, deferrals, fixture and risk decisions and the interim material-state limitation | P16 consistency |
| P15 completion | The roadmap phase closes; **full P16 delivery becomes eligible** (early P16 slices still follow [p16-overlap](work-register.md#p16-overlap)) | Any Phase 17 release-readiness item, including [restore](work-register.md#restore) |

No activation, drill or deployment is part of C22 (A-2). Shared material timeline history stays P16 (ADR 0021 §4.11).

## 10. Prompts

### 10.1 Sonnet: S01

> Implement **P15-C22-S01** (validation checklist and candidate) in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3 and this plan (all of it; §4, §5 and §7.1 govern this slice). Then read every register row §3 names, the First Campaign guide, the acceptance ledger, `defects.md`, `grading.md`, `coverage.md`, and the C11–C21 plans for the behaviors listed in G-1.
>
> **Gate.** HEAD equals the commit adding plan revision 2 and equals origin; the worktree is clean (ignored `.tmp` directories are preserved; if any untracked file appears, preserve it and report it); no other writer is active.
>
> Do T01, T02, T03 in order, one documentation commit each, then the S01 records commit (a dated §11 subsection of the plan plus the register rows for S01). Push after each commit.
>
> - **T01:** create `docs/delivery/p15-c22-validation-checklist.md`. Every row states the expected result and the accepted source it comes from (§4 rule 1). Never take an expectation from current behavior. Where no accepted source settles a row, mark it an ambiguity and list it; do not resolve it.
> - **T02:** update the guide and ledger as §7.1 says. Change guide text to match the implementation only where you can cite the accepted contract the implementation agrees with; otherwise keep the contract and log a finding. Leave G6 unchanged with a note pointing to Q-2.
> - **T03:** create `docs/delivery/p15-c22-validation-record.md` and pin C22-RC1 as §7.1 says. Run the documentation checker, `uv lock --check` and `git diff --check` (plain and with `cr-at-eol`); record each result.
>
> This slice changes no production, migration, portal or test code and runs no database, browser or migration. Mark nothing tested, accepted or deferred. Do not open a PR, merge, deploy or touch the owner's servers (8000/5173), the development database or port 5433's project. Stop after the records commit for the independent S01 review and report the head SHA, the checklist row count by area, the ambiguities found and any findings logged.

### 10.2 Sonnet: S02 to S05

Use §10.1's gate, environment and stop rules, with the slice's §7 table and §5 for corrections. Each correction commit message names its findings. The slice records commit lists the candidates created, the reruns and the carried rows with their justifications.

### 10.3 Independent slice review (S01–S04; S05 as release-review)

> Review **P15-C22-⟨slice⟩** at the reported records head. Verify ancestry and list every executable path changed in the range (§2.1). For each correction task, confirm it is bounded (§5.4), restores an accepted requirement (§4), has regression evidence that fails before the fix, and that its §2.3 reruns are recorded. Check carried results' justifications. Re-run a sample of each evidence kind on your own disposable resources. Confirm evidence kinds are kept apart (§8.1). Record PASS, PASS WITH VERIFICATION LIMITS or CHANGES REQUIRED with scored findings as a dated §11 subsection, and update the register. Grant no acceptance.

## 11. Records

### 11.1 Planning, revision 1 (Opus, 2026-12-12)

- **Baseline.** `phase15/completion` was at `26a3921b`, clean apart from the untracked probe file and `.tmp`, and equal to origin. It was fast-forwarded to the C21 merge `591a19ba` (C21 plan §12.14).
- **Method.** The inventory in §3 comes from the register's C22 criteria, the 15 attached records, the 50 P15 records and their prerequisites, the acceptance ledger, the defect register, the First Campaign guide, DEVELOPMENT §11.3 and roadmap §15.9.
- **What was not done.** No application suite, browser journey, migration or database access was run for planning.
- Committed as `0ecc2a86`.

### 11.2 Planning, revision 2 (Opus, 2026-12-12)

- **Trigger.** The owner's scope clarification (§1.1).
- **Baseline.** `phase15/completion` at `0ecc2a86`, equal to origin, with no untracked file; the probe file revision 1 preserved was already absent (not removed by this revision).
- **Changes.** C22 now includes focused corrections (§1.3, §5); the "no code" rule and automatic C24 routing are superseded (§12); execution is reorganized into S01–S05 (§7); expectations come from accepted requirements (§4); owner decisions are separated into made, proceeding, open, proposals and acceptance (§6); candidates and evidence carry are tracked (§2).
- **Sources rechecked.** The register rows in §3; `defects.md` DEF-DOC-01; [ENTITY_LIFECYCLE](../ENTITY_LIFECYCLE.md) restore contracts (entity, session, party: reason required; relationship: silent); guide §5 tools and viewports; ADR 0021 A-1, A-2 and §4.11; `.github/workflows/ci.yml` triggers (push to `main`, pull requests to `main`).
- **What was not done.** No validation, test, browser journey, migration or database access. Nothing was marked tested, accepted or deferred.
- **Next eligible action.** S01-T01 (§10.1), from the commit adding this revision.

### 11.3 S01 records: validation checklist and candidate (Sonnet, 2026-12-12)

**Gate.** `phase15/completion` at `347107cf6ce153149c38b6b25af1f6efbf381375`, equal to origin, worktree clean, no untracked file (ignored `.tmp` directories kept).

| Task | Commit | Result |
|---|---|---|
| T01 | `10e92a9ad89d4f4f1ce212812e398fc5d5e624e1` | [Validation checklist](p15-c22-validation-checklist.md): 169 rows (SET 18, BLD 22, RUN 11, REV 9, MNT 8, PUB 6, KNW 5, FEAT 11, CTL 6, AUT 5, MEC 9, ACC 4, EVT 4, REL 8, ENC 3, PIL 3, DEF 11, INS 5, AX 6, GATE 15); nine ambiguities |
| T02 | `67ca32aa1b7bfeb63792c75f99a018dc38451366` | Guide section L (L1 to L12), K3 and K7 corrected, DR-1 cited on K1/K2, Q-2 note on G6; ledger [C22-RC1 run section](acceptance-ledger.md#c22-run-candidate-c22-rc1), every row `Unexecuted` |
| T03 | `8813a763ec30caf40dba2e2e30b455c1f7b7d09b` | [Validation record](p15-c22-validation-record.md); RC1 pinned; findings F-C22-001 to F-C22-011 |

**Checks at `8813a763`**, range `591a19ba..8813a763`: documentation checker **passed**; `uv lock --check` **passed**; `git diff --check` plain and `cr-at-eol` **passed**. The diff over the executable paths and `tests` is empty. This records commit follows that head; it is documentation only.

**Findings.** Nine ambiguities (F-C22-001 to 009) and two guide corrections made in T02 (F-C22-010, 011). No implementation mismatch or product defect is logged. F-C22-003 and F-C22-004 wait on decisions that are not among Q-1 to Q-5.

**Limits for the reviewer.**
- Expectations for C11 to C20 were taken from ADR 0021 and access control, the accepted contracts those checkpoints implement, with targeted searches of the C20 and C21 plans. The C11 to C19 plans were **not read in full**, so a plan-level acceptance case that neither contract restates may have no row.
- Register records were read from targeted extracts of each row, not the whole register.
- C03 to C10 rows use each register criteria entry, not the slice plans.
- Some rows lean on the guide where no separate contract sentence was located (V-SET-02, V-SET-12, V-BLD-13, V-INS-05, V-AX-05); broad sources (an ADR or lifecycle document without a section) on guide A to J rows were not checked sentence by sentence.
- Impact sets name modules by responsibility; they were not derived from an import analysis.
- Source reading only: no application, database, browser or migration was run.

**Status: S01 is ready for independent review.** Nothing is tested, accepted or deferred. No PR, merge or deployment. **Next eligible action:** the [S01 review](#103-independent-slice-review-s01s04-s05-as-release-review); S02 starts after it.

### 11.4 Independent S01 review (Codex, 2026-12-12)

- **Reviewed range:** baseline `347107cf6ce153149c38b6b25af1f6efbf381375`; T01 `10e92a9ad89d4f4f1ce212812e398fc5d5e624e1`; T02 `67ca32aa1b7bfeb63792c75f99a018dc38451366`; T03 `8813a763ec30caf40dba2e2e30b455c1f7b7d09b`; records head `3d2553b77b060fc8e133c27370a8c25b28b09408`. All task commits are ancestors in order. Branch `phase15/completion` was at the records head, tracking `origin/phase15/completion` with zero ahead/behind and a clean worktree; ignored scratch paths were preserved.
- **Scope and disposition:** 169 checklist rows and their admitted scope reviewed, including targeted C03–C10 acceptance-plan sections, accepted C11–C21 contracts, C22/register obligations, guide, ledger, and RC1. **CHANGES REQUIRED**, findings F-C22-012 and F-C22-013 (both 6/10 Medium): V-FEAT-07 omits several C06 plan §3.2/F2–F13 obligations and has an impact set too narrow for its picker guard; V-FEAT-01/02 omit C03 recovery/state-safety cases and do not identify a runnable scripted journey. F-C22-014 (4/10 Low) narrows the invitation question to lost-response handling because its bearer-token authorization boundary is already accepted. Details and other review assessments are in the [validation record §3.2–3.6](p15-c22-validation-record.md#32-documentation-defects). The checklist and guide were not changed by the reviewer. S02 is not eligible; next action is the bounded S01 documentation correction, then focused independent S01 re-review.
- **Other dispositions:** F-C22-010 and F-C22-011 correctly align K3 and K7 with their accepted contracts. P15 branch campaigns start with no parent mechanical state; shared material-history consistency remains P16 under ADR 0021 §4.11. L1–L5 API-only steps are feasible against documented routes and the task-owned loopback environment; no accepted contract requires those screens. F-C22-003's valid-token acceptance boundary is settled; only lost-response recovery/issuer handling remains open. F-C22-004 and F-C22-009 remain narrowly scoped and do not propose or imply broader visibility policy. The ledger remains Unexecuted and historical CI remains separate from C22 validation.
- **RC1 and evidence:** executable baseline `591a19ba4738a17fc29e2ee42d1420b2f99b190c`, tree `fc892dfb0dfcc292ce50fe1ed8008a4178ee2fa3`; reviewed records tree `c3bebae260d7279d19f9246c256ff076879bf0ee`. The reviewed range has no changes in declared executable paths. Historical CI details and the distinction between PR, merge, and synthetic merge heads are in validation record §3.4. No C22 product checks were run.
- **Checks:** documentation checker, `uv lock --check`, plain and `cr-at-eol` whitespace checks, and checklist unique-ID/count inspection passed. No product suite, browser, database or migration was run.
- **CI limitation:** `.github/workflows/ci.yml` runs on pushes to `main` and pull requests targeting `main`, not branch pushes, and has no manual dispatch trigger. C22 has no PR, and this review does not open one. Therefore no new CI run can be obtained on the review records head within the requested boundaries; exact-head CI remains a later checkpoint gate. C21 runs `48928225132` and `48933446871` remain historical evidence only.
- **Preserved history:** the original C21 F-C21-CP-1 score (4/10 Medium), the PR-before-review ordering deviation, and both attempts of run `48933446871` remain unchanged in C21 records. No sequence is retroactively labeled compliant.
- **Not done:** no checklist/guide implementation edits, product validation, suite, database, browser, migration, PR, merge, activation or C22 start. Owner acceptance remains separate.

### 11.5 S01 corrections for F-C22-012/013/014 (Sonnet, 2026-12-12)

- **Range:** baseline `ac83dc007bf24bcc1ff6c4cbeae19d56f52f23d7`; correction `32588e1644dddf28b14e23cd97ce89266ff62de0`; this records commit follows it.
- **Changed:** checklist (169 to 187 rows; FEAT 11 to 29), guide section M (tasks M1–M3), 21 ledger rows, the S02-T04 row in §7, and the F-C22-003 wording. Details: [validation record §3.7](p15-c22-validation-record.md#37-corrections-to-f-c22-012-f-c22-013-and-f-c22-014-sonnet-2026-12-12).
- **Checks on the correction content:** documentation checker, plain and `cr-at-eol` whitespace checks, changed-table column counts, unique checklist IDs and area counts, one-to-one guide, checklist and ledger step mapping, every C22 ledger row `Unexecuted`, every C03-S01 A/B, C03-S02 A and C06 F case cited. `uv lock --check` passed. `git diff --stat 591a19ba..32588e16` over the executable paths and tests is empty.
- **Not done:** no product test, browser journey, database, migration or CI run; no PR, merge or activation; S02 not begun.

**Status: corrections made; S01 is ready for independent re-review.** **Next eligible action:** a focused re-review of F-C22-012, F-C22-013 and F-C22-014 over `ac83dc00..` this records commit.

### 11.6 Independent re-review of F-C22-012/013/014 (Codex, 2026-12-12)

- **Range and checkout:** baseline `ac83dc007bf24bcc1ff6c4cbeae19d56f52f23d7`, correction `32588e1644dddf28b14e23cd97ce89266ff62de0`, records head `dcfe10d3742c6558a1652a9e008c8330c6e42daa`; all are ordered ancestors on `phase15/completion`. HEAD and upstream were both `dcfe10d3742c6558a1652a9e008c8330c6e42daa` (0 ahead/behind). At review start the worktree had an uncommitted draft of validation-record §3.8; it was preserved and completed. No unrelated files were changed.
- **F-C22-012: RESOLVED.** V-FEAT-07 and V-FEAT-23–29 provide expected results for the accepted C06 cases: deduplication/link, address and legacy parameters, Back/Forward, focus and announcements, stale responses, empty/error/expired states, first-100 notice, and picker eligibility. Guide M3.a–h gives actionable setups and outcomes; synthetic statuses and cursor are labeled as such. Picker-related paths are present in the impact sets.
- **F-C22-013: NOT RESOLVED; original 6/10 Medium retained.** V-FEAT-01/02 and V-FEAT-12–22 give substantive C03 coverage, with automated-only cases separated from browser steps. M1.f's GM retains `canon.edit`; server detail reads for that persona use the canonical projection and do not recheck the character's party membership. Ending membership therefore does not itself produce the proposed party-scoped 404 or trigger the UI's session recheck. Smallest correction: describe M1.f's party-change-plus-fulfilled-404 path as simulated client recovery, and keep real authorization/access-loss evidence separate; never claim the simulated status proves the real boundary. M1.e can obtain real denials by removing `canon.edit` while retaining campaign viewing (e.g. a Player role); authoring read then lacks its required capability and an unpublished detail read is hidden/not-found. Removing only `world.canon.read_private` is insufficient while `canon.edit` remains. Also, V-FEAT-16/17 omit `CampaignKnowledgeDetailPage` from impact sets despite its party-revocation address cleanup, perspective synchronization and route handoff; add the path/dependencies or require affected-check reruns. Finally, M2.d covers one overlap order but omits C03-S02 A4's held check for X followed by confirmed save Y and the late X result. The separate A4 automated test is valid J evidence; V-FEAT-20 declares J and S, so add the missing scripted order or scope its S evidence expressly to the order it does cover. Do not conflate simulated UI recovery with real authorization proof.
- **F-C22-014: RESOLVED.** Access control §3m settles bearer-token redemption; V-DEF-04 and F-C22-003 keep only issuer recovery, duplicate handling and revoke/reissue after a lost response open. No recovery policy is implied.
- **Coverage and candidate:** 187 unique checklist IDs, 29 FEAT rows, and 21 M1–M3 steps mapped one-to-one to checklist and ledger. All C22 product-validation rows remain `Unexecuted`; J/D/S/H/A evidence kinds remain distinct. Executable paths/tests match RC1 at C21 merge `591a19ba4738a17fc29e2ee42d1420b2f99b190c`. Impact sets are conservative review judgments, not proven dependency analysis; rerun affected checks when relationships are uncertain. Historical run 48933446871 remains historical CI, not C22 product validation.
- **Disposition and next action:** S01 remains **CHANGES REQUIRED** on F-C22-013. Original grades and prior verdicts remain historical. Make only the bounded guide/checklist/impact-set correction and submit it for focused independent S01 re-review. S02 product validation is not eligible until that re-review passes. Existing owner questions retain their scoped dispositions and do not block unrelated checks. No product suite, browser journey, database, migration or CI run was done for this review.

**Status: S01 remains CHANGES REQUIRED.** **Next eligible action:** bounded documentation correction for F-C22-013, then focused independent re-review. S02 validation has not begun and remains ineligible.

### 11.7 Remaining F-C22-013 correction (Sonnet, 2026-12-12)

- **Range:** baseline `6b21a149d1700b196e3ef6f2241e7542223a341e`; correction `1e0b99c01f6b8906638a01e613035aa65598fcac`; this records commit follows it.
- **Changed:** guide M1.e, M1.f and M2.d, rows V-FEAT-15, 16, 17, 20 and V-ACC-04, and the notes of four ledger rows. Details and evidence boundaries: [validation record §3.9](p15-c22-validation-record.md#39-remaining-f-c22-013-correction-sonnet-2026-12-12). Checklist stays 187 rows, 21 M steps.
- **Checks on the correction content:** documentation checker, `uv lock --check`, `cr-at-eol` whitespace, unique checklist IDs and counts, one-to-one M step mapping, M ledger rows `Unexecuted`.
- **Not done:** no product suite, browser, database, migration or CI run; no PR, merge or activation; S02 not begun.

**Status: F-C22-013 corrected, ready for focused re-review. S01 remains CHANGES REQUIRED until then.** **Next eligible action:** focused independent re-review of F-C22-013 over `6b21a149..` this records commit.

### 11.8 Independent re-review of F-C22-013 (Codex, 2026-12-12)

- **Range and checkout:** baseline `6b21a149d1700b196e3ef6f2241e7542223a341e`, correction `1e0b99c01f6b8906638a01e613035aa65598fcac`, records head `7dc47dca70ac2d3748032cb5392ef1634405936e`; ordered ancestors on `phase15/completion`. HEAD and upstream matched the records head; the worktree was clean. No unrelated files were changed.
- **M1.f / V-ACC-04:** the GM fulfilled 404 is correctly simulation-only and uses `character_id`/`party_id`. The separate Player A/Mara journey is feasible against the actual detail route: Player role gives `campaign.view`; the existing Owner relationship gives `character.view_knowledge`; a published readable claim can return 200; the request rechecks party association and current membership and returns the fixed 404 when that membership is no longer current. The database test cited in the guide does not test detail; the detail request remains unexecuted. **One setup omission remains:** ending membership requires a selected effective world time. Because membership is `[join, leave)` and reads use the campaign clock, specify that the membership end equals the current effective world time and perform the second request at that clock (or advance to the selected end first). Without this, a future end leaves the party current and defeats both the M1.f session recheck and the V-ACC-04 200-to-404 expectation.
- **M1.e:** removing the `gm` role while retaining Player/campaign viewing, with no other `canon.edit` role or grant, is feasible. For the unpublished claim, detail returns 404; authoring and lifecycle reads return 403. The selected journey tests loss of campaign `canon.edit`.
- **Prior source statement corrected:** §3.8's statement about removing only `world.canon.read_private` was too broad for an unpublished Knowledge item. A published item remains readable through the GM's canonical detail route while `canon.edit` remains; an unpublished item is hidden if world private-read authority is missing. Knowledge authoring and lifecycle reads also require world private-read authority. Section 3.8 remains unchanged as history; this correction is recorded in validation record §3.10.
- **Impact sets:** V-FEAT-16/17 now declare `CampaignKnowledgeDetailPage`, `CharacterPerspectiveContext`, `navigationHolds`, and `useSessionBootstrap`; guide and ledger descriptions align on the detail page's cleanup, perspective and route responsibilities. The paths are conservative judgments, not proven dependency analysis; rerun if uncertain.
- **M2.d/A4:** the scripted five-step journey truthfully demonstrates cancellation of X and preservation of confirmed Y; it expressly does not claim that X was delivered after cancellation. The A4 unit test is separate J evidence for a late callback and stale X publication. Both resolve/reject callback outcomes share the source guard. The evidence split is acceptable, with no scripted live-late-response claim. None of this review's evidence ran; L-M2d stays `Unexecuted`.
- **Disposition:** F-C22-013 remains open at its original 6/10 Medium solely for the missing effective-time setup in M1.f and V-ACC-04. F-C22-012 and F-C22-014 remain resolved. Overall S01 remains **CHANGES REQUIRED**, and S02 product validation is not eligible until the bounded setup correction is independently confirmed. Original findings, grades and verdicts remain historical. No product tests, browser, database, migration or CI ran.

**Status: S01 remains CHANGES REQUIRED.** **Next eligible action:** document the membership end time for the current-clock result, then obtain focused independent review. S02 product validation remains unstarted and ineligible.


### 11.9 F-C22-013 membership-time setup (Sonnet, 2026-12-12)

- **Range:** baseline `07afa55b150253d96576db2cc3c89446faa6ae16`; correction `3cfdf94cd97287518b9004b78dca52f4c46642d1`; this records commit follows it.
- **Changed:** guide M1.f and M1 "Membership timing" (shared with V-ACC-04), the V-ACC-04 expected text and the L-M1f note. Details: [validation record §3.11](p15-c22-validation-record.md#311-f-c22-013-membership-time-setup-sonnet-2026-12-12). Checklist stays 187 rows, 21 M steps.
- **Checks on the correction content:** documentation checker, plain and `cr-at-eol` whitespace checks, unique checklist IDs, one-to-one M step mapping, M ledger rows `Unexecuted`.
- **Not done:** no product test, browser, database, migration or CI run; no PR, merge or activation; S02 not begun.

**Status: F-C22-013 corrected, ready for focused re-review. S01 remains CHANGES REQUIRED until then.** **Next eligible action:** focused independent re-review of F-C22-013 over `07afa55b..` this records commit.

### 11.10 Focused re-review of membership timing (Codex, 2026-12-12)

- **Range and checkout:** baseline `07afa55b150253d96576db2cc3c89446faa6ae16`, correction `3cfdf94cd97287518b9004b78dca52f4c46642d1`, records head `58bb95f11017141852f31c3d5f4030133beb43d7`; ordered ancestors on `phase15/completion`. HEAD and upstream matched the records head and the worktree was clean at review start. Detailed evidence is in [validation record §3.12](p15-c22-validation-record.md#312-focused-re-review-of-membership-timing-codex-2026-12-12).
- **F-C22-013: CLOSED** for the remaining membership-time setup. The effective-clock response, explicit J < T precondition, positive reads while membership includes T, leave at T, unchanged clock, refreshed session and detail refusal align with the half-open membership predicate and route contracts. Repeat instructions account for restoration joining at T by choosing a later T. M1.f refresh is simulated client recovery and preserves the completed save; V-ACC-04 remains separate real authorization evidence and may reload. The detail route remains Unexecuted.
- **S01 disposition:** **PASS WITH VERIFICATION LIMITS.** F-C22-012 and F-C22-014 remain resolved. The original F-C22-013 finding, its 6/10 Medium grade, and historical CHANGES REQUIRED verdicts remain unchanged as history. No product-validation row was executed and executable paths/tests remain unchanged from RC1.
- **S02:** eligible to start under the plan; this review did not start it. Owner acceptance, later slice reviews, final-candidate CI, checkpoint PR and owner gates remain separate. No product tests, browser journey, database, migration or CI ran in this review.

**Status: S01 independently reviewed PASS WITH VERIFICATION LIMITS; S02 is eligible.** Next action: Sonnet may begin eligible S02-T01 work; all planned product evidence remains unexecuted until run and recorded.


## 12. Superseded planning decisions (revision 1)

Superseded by the owner clarification of 2026-12-12. Kept as history; nothing in revision 1 was executed.

### 12.1 Superseded rules

- *"It contains documentation and evidence only. No production, migration or portal source change is ever made in C22."* (revision 1 §1)
- *"**Code is never fixed inside C22.** If a C22 task finds a defect or missing product behavior, it is named in the task record with its evidence and goes to the conditional remediation checkpoint D/P15-C24 (§5) once the owner admits it. C24 has its own plan, slice reviews and PR, and merges before the release candidate is pinned."* (revision 1 §1)
- *"D/P15-C24 … is the only destination for product changes found or admitted during release reconciliation. It keeps production changes out of the evidence PR."* (revision 1 §5)
- The owner decision gate between S01 and S02 (revision 1 §4.2), with S02 waiting for p15-scope approval, actor-s and C24. Replaced by §1.4 and §6: checks run on settled expectations; statuses wait for their prerequisites.
- The release candidate as a `main` merge commit (revision 1 §2). Replaced by the candidate log (§2.2).
- Characterization tests asserting current behavior (revision 1 S01-T02). Replaced by §4 rules 2 and 3.
- Kept unchanged from revision 1: the path classes, the evidence-kind separation, the journeys × personas map, the distinct acceptance events, A-1/A-2/§4.11 boundaries, and "planning does not authorize access to owner databases".

### 12.2 Task mapping (revision 1 → revision 2)

| Revision 1 | Revision 2 |
|---|---|
| S01-T01 guide and ledger reconciliation | S01-T01 checklist (new) and S01-T02 guide and ledger |
| S01-T02 characterize branch-state and group-race | S02-T01 contract tests |
| S01-T03 deny-matrix classification | S02-T02 |
| S01-T04 browser reproductions | S02-T03 |
| S01-T05 owner decision packet | §6 of this plan; open Mediums become S01-T01 rows and S05-T01's list |
| Owner gate and D/P15-C24 | §1.4, §5 correction tasks inside C22, §5.4 separate scope |
| S02-T01 RC pin and fresh install | S01-T03 (RC1 pin) and S03-T01 (install) |
| S02-T02 RC CI and omitted checks | S01-T03 and §2.4 |
| S02-T03 coverage and defects | S05-T02 |
| S03-T01 scripted journey | S02-T04 |
| S03-T02 backup and restore | S03-T02 |
| S03-T03 human and AT | S04-T01 (preparation) and S04-T02 |
| S04-T01 dossier and release review | S05-T01 to S05-T03 and the S05 review |

### 12.3 Revision 1 owner-decision recommendations

| Revision 1 | Revision 2 |
|---|---|
| OD-1 scope dispositions | Split: Q-1 (org-clock), Q-4 (travel, duration, invite-role); branch-state, deny-matrix, group-race, event-case and run-log are tested against accepted contracts and corrected under §5 (owner input only for §5.4 cases) |
| OD-2 actor-b and profile-authority | Q-3 |
| OD-3 actor-c and actor-s timing | §6.5 acceptance decisions; no check waits for them |
| OD-4 human and AT performer, with tool choice | Q-5; the tools are the guide's existing ones, not a new requirement |
| OD-5 restore-reason | Q-2 (the contract is silent; the guide is not amended by default) |
| OD-6 DR-9 Mediums | §5.2 and §6.5 |
| OD-7 DR-8 fixtures | §6.5 |
| OD-8 p15-owner | §6.5 and §9 |

### 11.11 S02 execution record (Sonnet, 2026-12-12)

- **Baseline:** `fe24d5b0631f4c44eb23d0f20d73244aceff6b26`, branch `phase15/completion`.
- **Tasks:** T01 `35e410a4`; T02 `f12644aa`; T03 `8c00c14c`; T04 partly, [journeys](p15-c22-s02-journeys.md).
- **Corrections:** T05 `93595d5e` (C22-RC2); T06 `225c1fb9` (C22-RC3); T07 `62dc92a3` (test-only); T08 `d63fc73b` (C22-RC4); T09 `fbb01462` (C22-RC5). Each task's files, candidate and rerun set are in the [candidate log](p15-c22-validation-record.md#1-candidate-log) and [rerun log](p15-c22-validation-record.md#4-rerun-log).
- **Walkthrough (2026-12-13):** guide A to K ran from a fresh disposable instance, and L5, L6, L7, L9 and L11 were completed ([journeys §3.5 and §3.6](p15-c22-s02-journeys.md#35-sections-a-to-k)). Corrections T10 `dc6ab38e` (C22-RC6); T11 `779c9233` (RC7); T12 `28c1a8c4` (RC8); T13 `b97ae6eb` and `efef0bbb` (RC9, RC10); T14 `b29dafd9` (RC11); T15 `7a681faa` (RC12); T16 `82a86dae` (RC13); T17 `738511bd` (RC14). Full backend suite at RC14: **10584 passed, 6 skipped**, 10590 executed, 22m33s (8 shards).
- **State:** **not complete.** The walkthrough and section L have run. No S02 result is recorded for V-PUB-01 to 06, V-FEAT-03 to 06 and 08 to 11, V-EVT-04, V-ENC-01 to 03, V-PIL-01 to 03, V-DEF-01 to 04, 07 to 09, V-GATE-03 and V-GATE-07; some are blocked on a decision and some are touched by the walkthrough or the full suite, but none was assessed against its own expectation. F-C22-037 (a branch campaign does not see the parent's earlier narrative events) is **open** and needs a proposal. No human, accessibility or assistive-technology check ran (S04).
- **Blocked on an owner decision:** F-C22-004 (DEF-016), 006, 007, 008, 015, 019, 020, 022, 025, 028 and 036, restore reason (Q-2), and whether archiving a place with live places should be refused (F2) ([findings](p15-c22-validation-record.md#3-findings-log)).
- **Review:** no independent review has run. No acceptance, PR or merge.

### 11.12 Independent review of S02 work so far (Codex, 2026-12-13)

Reviewed `fe24d5b0631f4c44eb23d0f20d73244aceff6b26..c23eab1963ab5bb23ccf1d435c999c725cd1c012`, including all T05–T17 corrections and associated tests. **Implemented corrections: PASS WITH VERIFICATION LIMITS; whole S02: INCOMPLETE.** This is the requested assessment of unfinished work, not the completed-slice review gate. No new executable defect was found. The [validation record §3.14](p15-c22-validation-record.md#314-independent-review-of-s02-work-so-far-codex-2026-12-13) records source findings, independent checks, setup failures, mutation/restoration evidence and limits.

- Independent checks: 394 portal tests; 74 database tests plus 38 event-origin/explanation tests on a task-owned PostgreSQL 18.1 UTF8 cluster; restored T10 regression 1 passed; TypeScript and targeted ESLint passed. Documentation checker, lockfile and plain/CRLF-aware whitespace checks passed. Cluster stopped; no broad-suite rerun.
- Carry needs completion under §2.3: T09 changes a shared retry/focus primitive; pre-T09 M2/M3 and T03 scripted results retain their old revisions and do not themselves fulfill the shared-change rerun obligation. Complete those selections at the current candidate or obtain an explicit amendment/disposition. RC10 is a historical test-only revision of RC9, not a new executable tree; later candidate labels are retained for reference integrity.
- J5/K8 need `access.manage`; ADMIN exercises that accepted preview boundary but does not establish a canon.edit-only GM result or owner-approved persona equivalence. External browser artifacts were unavailable here; no browser, human, zoom or AT run was repeated.
- F-C22-037 remains an open accepted-contract defect, distinct from campaign-local mechanics/P16 material-state work. A scoped proposal can inventory ancestry-aware readers and correction constraints; nothing is implemented or deferred by this review.
- Next: continue unblocked journeys §5 checks and the pending reruns; leave only policy-dependent checks blocked. S02 completion/review, checkpoint preparation, PR, owner acceptance and merge remain outstanding. No integration, new feature, PR, merge or activation was begun.

### 11.13 S02 completion pass (Sonnet, 2026-12-13)

- **Baseline:** `fa9a9012c3a9b34ea843cf63a93571bcf802db54`, branch `phase15/completion`.
- **Done:** the §2.3 reruns owed for T09 (M2, M3, T03); a result for every row journeys §5 listed except V-GATE-03 and the decision-blocked ones; corrections T18 `126ede63` (RC15), T19 `59195587` (RC16), T20 `00cf6141` (RC17), T21 `2c5cb865` (RC18). T22 `044346ef` (RC19) answered an owner question and was reverted by T23 `13762d4a` (RC20), whose executable tree and tests equal RC18's; it remains a proposal under F-C22-025.
- **Checks at RC20:** portal suite 6298 passed. Backend row selections 709 passed at RC15, later backend changes by their affected files. [Record §3.15](p15-c22-validation-record.md#315-s02-completion-pass-sonnet-2026-12-13).
- **State: not complete.** V-GATE-03 is unexecuted (final head). [F-C22-037](p15-c22-validation-record.md#f-c22-037) is open with a proposal awaiting owner disposition. Owner decisions remain on F-C22-003, 004, 006, 007, 008, 009, 015, 019, 020, 022, 025, 028 and 036, restore reason (Q-2), organization status (Q-1), the F2 archive-parent guard and V-GATE-07 equivalence.
- **Review:** T18 to T23 and these records have had no independent review. No PR, merge, activation or acceptance.

### 11.14 Owner decision package (Opus, 2026-12-13)

- **Baseline:** `738b2cc9ed8c7ba2c34f36b668687b570163b2fe`, equal to origin, clean; `origin/main` `591a19ba` is an ancestor. RC20's executable trees and `tests` equal RC18's (hashes in [record §3.16](p15-c22-validation-record.md#316-owner-decision-package-and-reassessment-opus-2026-12-13)).
- **Done:** read the accepted sources for every open finding; assessed F-C22-037 as a bounded defect with its correction scope (record §3.16.1); reassessed F-C22-022 as a defect, F2, F-C22-028 and F-C22-034 as guide corrections, and the Home part of F-C22-037 as not a defect; consolidated the rest into decisions D-1 to D-12 (§6.6); fixture equivalence per obligation, with the GM reruns that are needed.
- **Not done:** no product test, browser run, database, migration or implementation. No finding was closed, regraded, accepted or deferred; T22 stays reverted and is a reference only.
- **Next eligible action:** S02-T24 (guide corrections), then T25 to T28 and the T29 evidence task (§6.6). The completed-slice S02 review follows the S02 records commit.

### 11.15 S02 tasks T24 to T29 and records (Opus, 2026-12-13)

- **Baseline:** `93534454`, branch `phase15/completion`, equal to origin and clean.
- **Done:** T24 `da5d7d28` (guide corrections, documentation); T25 `e3a1d90a` (C22-RC21, F-C22-022); T26 `b5cf9818` (C22-RC22), T27 `147d595a` (C22-RC23) and T28 `24eea8ab` (C22-RC24) for F-C22-037; T29 evidence outside the repository ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)). Each correction has failing-first tests; details, checks and deviations are in [record §3.17](p15-c22-validation-record.md#317-s02-tasks-t24-to-t29-opus-2026-12-13).
- **Checks at C22-RC24:** full backend suite 10608 passed, 6 skipped (8 shards); full portal suite 6312 passed after one intermittent failure (`WorldsPage.filter.test.tsx` F11; an earlier run at RC21 had one in `CharacterPublicProfilePage.test.tsx` R5), both recorded unexplained; scripted reruns passed.
- **Recorded, not decided:** the A to K GM steps used the guide's GM (`ak.gm`), correcting record §3.16.2 Group E; the I9 resource was tracked by the internal administrative command; the GM event page sends one refused preview request for an inherited event (a deviation from §3.16.1, kept to preserve accepted read recovery). Equivalence (D-12) and every other owner decision remain open.
- **State: S02 not complete.** F-C22-022 and F-C22-037 are corrected but unreviewed. D-1 to D-12 and Q-3 to Q-5 remain open, with the rows that depend on them (record §3.17); F-C22-006 waits for S04; V-GATE-03 is defined at the final head.
- **Next eligible action:** the completed-slice independent S02 review (T18 onward, the T22/T23 history, T24 to T29 and these records). No PR, merge, activation, S03 or S04 work was begun.

### 11.16 Owner decisions and remaining S02 plan (Opus, 2026-12-13)

- **Baseline:** `2a6ef130`, branch `phase15/completion`, equal to origin and clean; `origin/main` is an ancestor. Executable candidate C22-RC24 (`24eea8ab`).
- **Recorded:** the owner's decisions D-1 to D-6 and D-9 to D-12, D-3 as proposed, and D-7 and D-8 moved to Phase 16 with P15 limitations and P16 obligations; the P16 canon-conflict direction (§6.7). Governing text changed for the decisions that need no code: access control §3v (D-5, D-6, D-7), entity lifecycle §9 (D-8), roadmap 16F and 16G and ADR 0021 §4.11 (P16).
- **Planned:** S02-T30 to T38 (§6.7), then the S02 records commit and Luna's completed-slice review. No code, test, browser run, migration, review, PR, merge or activation in this commit.
- **State: S02 not complete.** F-C22-022 and F-C22-037 are corrected and unreviewed; T18 to T21 and the T22/T23 history await the same review. Q-3 to Q-5 remain open.
- **Next eligible action:** S02-T30 (D-1).

### 11.17 S02 tasks T30 to T38 and records (Sonnet, 2026-12-13)

- **Baseline:** `f7409da0`. Commits T30 to T37 and two T32 follow-ups, pushed; executable candidates RC25 to RC31 (`bff4a34c`). Detail: [record §3.19](p15-c22-validation-record.md#319-s02-t30-to-t38-sonnet-2026-12-13), [journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns).
- **State:** S02 implementation and S02 evidence complete, **ready for the completed-slice review**; no finding closed. S02 is not complete until the review passes.
- **Review range:** T18 to T21, the T22/T23 history, T24 to T38 and the records.
- **Not S02's:** V-GATE-03 at the final head; S04 human and assistive-technology evidence; Q-3 to Q-5; DR-9 entries (S05-T01).
- **Next eligible action:** the independent S02 review.

### 11.18 Completed-slice independent review of S02 (Codex, 2026-12-13)

- **Reviewed records head:** `e49e95ee3860f842cd06cb1c19f0877bff144d6f`, branch `phase15/completion`; clean at review start, tracking `origin/phase15/completion` at the same SHA. The remote branch was checked and matched. The review record commit follows this head; it does not change the reviewed baseline.
- **Reviewed executable candidate:** C22-RC31, `bff4a34c310d229d09eabf0e3ce68f9567c63b1e`, an ancestor of the records head. No intervening executable change exists.
- **Scope:** T18–T21 (`126ede63eb53a212c64638538e8a9c66e7d12ba6`, `59195587679c22fcb31f1eef1b632923939082a8`, `00cf6141906a527f78a8a30a5d52b3ba9c4051ef`, `2c5cb865a8fbf0770bd2ce470bc6cd34eb5330b5`); T22/T23 (`044346efc3d53228f20ceb8841dc60bb72fbe135`, reverted by `13762d4aef01095f42fb5821c1d96b15510dd82b`); T24–T38 (`da5d7d28bd3b79f971e2fd1189d344b357853309`, `e3a1d90a97f004614c2389e433c6e285573cc2e8`, `b5cf98187f3ddf7653c36ae9e254e2ec76333731`, `147d595a1a672f3fc3e5773becd5ae2c2380c6e0`, `24eea8abff5bc766612d5b9cab966a365c6e7d37`, `2a6ef130b767201efe9be33d3ff2456a84da6c43`, `f7409da09715d77ec7e1a92226bfe70f8cba4a62`, `e2c691913854d25a03ed7087bc6e540485ffba20`, `b2fdf2f2dda04dd05aab3293a10bd4f51a372827`, `04e8041612c1bbc22f50fa8bd983fa963351e417`, `88b337a91a79dacf71f3d19d349679d70daeb594`, `b3d6849fd619bc6d5a1ba578f9746a90c3695eda`, `d0cefa34cb5e577f50b68667c34f57c78fbdae9e`, `b4ee1d983ce06c933ae5cd64093b82af0a580ec9`, `9670a026b227b2d060dc72c5d34abcea988404da`, `e0bed1f4e9e41b2e6342547844f4de61f6d63927`, `bff4a34c310d229d09eabf0e3ce68f9567c63b1e`); and the final records at `e49e95ee3860f842cd06cb1c19f0877bff144d6f`.
- **Independent assessment:** inspected the scoped source, tests, plan, checklist, findings, ledger, journeys, work register, and the T38 scripts/output in `C:\Users\nemes\dnd_ai_evidence_20261212\c22-s02\t38\`. This review did not rerun product tests or suites. The RC31 full-suite, static, migration, and journey results below remain implementer-reported evidence; RC30/earlier failures and reruns remain separately recorded, not overwritten. Prior independent work in §11.12 covered only its earlier range and is not substituted for this whole-slice review.
- **Verdict: PASS WITH VERIFICATION LIMITS.** S02's reviewed slice contract is met. Finding dispositions are recorded individually in validation record §3.20 and journeys §3.10. This is the slice review only; it is not C22 checkpoint or owner acceptance.
- **Limits:** I9 establishes mechanics after an administrative `track_character_resource` setup, not a portal tracking workflow or an owner-supplied fixture. Replacement-link evidence covers the implemented world-record readers and publication surface. T28's refused inherited-event preview request is nonblocking under the reviewed contract. Organization status is the latest recorded status with its effective-time label, not an as-of-clock projection. The standalone `.env`-dependent configuration unit failure remains distinct from the successful sharded suite. Historical intermittent failures remain unexplained. D7/D8 remain explicit P15 limitations assigned to P16, not passed aggregate-authorization or typed-state-inheritance checks.
- **Still pending at their existing gates:** V-GATE-03 at the final head; S04 human/accessibility/assistive-technology work, including F-C22-008 and then F-C22-006; Q-3 to Q-5; and S05-T01 DR-9 risk records. No human-session result or owner acceptance is implied.
- **Next eligible work:** Sonnet's S03 installation, migration and recovery slice, starting with S03-T01 under §7. S04-T01 retains its planned eligibility under §7 and may proceed when its existing prerequisite is met; no S04-T02 human result is recorded. The duplicated Run-page warning wording is registered as nonblocking F-C22-043 for the existing C22 correction workflow and does not block S03.

### 11.19 S03 execution record (Sonnet, 2026-12-13)

- **Baseline:** `11a14e1e`, clean and equal to its remote; executable tree C22-RC31 (`bff4a34c`).
- **Tasks:** T01 `b433e41c` and T02 `7dcb0810` (evidence); corrections T03 `7cacbd4d` (F-C22-044, C22-RC32), T04 `848f96c5` (F-C22-045), T05 `ab459ea9` (F-C22-046). Migration head `166_self_manageable_conditions`; no migration added.
- **Results:** fresh install, round trip, seed, start, bootstrap and sign-in passed; backup and restore matched rows, content, schema, grants and persona reads. Detail: [S03 evidence](p15-c22-s03-recovery.md) and [record §3.21](p15-c22-validation-record.md#321-s03-installation-migration-and-recovery-sonnet-2026-12-13).
- **Limits:** one rehearsal on one host with test data. Not owner-host, owner-data, existing-cluster, role-bootstrap or Phase 17 release recovery evidence. No human or assistive-technology result.
- **State:** ready for Luna's independent review of `11a14e1e..` the records commit. Not reviewed or accepted. S04 not started; Q-3 to Q-5 undecided; no PR, merge or activation.

### 11.20 Completed-slice independent review of S03 (Codex, 2026-12-13)

- **Reviewed records head:** `03c0e3fd194fec38fd2267392133a5c0c4c1fe49`, branch `phase15/completion`; HEAD, tracking branch and remote ref matched at review. The records commit in this entry follows that head; no intervening commit existed.
- **Reviewed executable candidate:** C22-RC32, `7cacbd4dc81ef2114e868d31c1d02937219158f5`; migration head `166_self_manageable_conditions`. T03 changes a `scripts/` docstring, an executable-path class under §2.1 despite changing usage text only. The bootstrap substep reran at `ab459ea9`; other T01 rows and T02 carry under their disjoint impact sets. T04/T05 add docs/tests only.
- **Scope:** baseline `11a14e1e78f114612528d7d8dd802966e57e7ee9`; T01 `b433e41cdc9e829d92622c6217f97bdc10987b7d`; T02 `7dcb0810444bcd6dabc192b756bdc2a18207e927`; T03 `7cacbd4dc81ef2114e868d31c1d02937219158f5`; T04 `848f96c56aa22d69a084bc237903f280a0f9fa82`; T05 `ab459ea9bfb1e9c389c9f8f18675de43abb08d29`; and records head above.
- **Evidence:** installer and recovery runs, artifact comparisons and regression reruns are implementer-reported and retained as such. Independent review inspected the full S03 evidence bundle, source, tests, rubric, checklist and operator docs; independently ran 8 operator-documentation tests, the clean-working-directory config default test (1 passed), and bootstrap help; checked equality of both 240-table hash artifacts and recursively compared all 93 persona reads, finding only 19 differing error correlation IDs. The dump and disposable environment files were not included; installation and restore were not replayed. The S02 source was read-only for its initial dump/hash; additional deny fixtures were on the copy. Both APIs used `app_read_write`, and the destination was compared before API reads touched it. This is one small-data rehearsal on one machine, not owner-host/deployment, owner-data, existing-cluster, role-bootstrap or Phase 17 release-recovery evidence.
- **T01:** PASS WITH VERIFICATION LIMITS. Disposable native PostgreSQL and fresh Compose evidence covers upgrade/check, downgrade-to-base/re-upgrade, idempotent seed, 165/166 refusal, bootstrap/activation/sign-in and the container API identity. F-C22-044, F-C22-045 and F-C22-046 are individually closed in validation record §3.21; review detail is in §3.22.
- **T02:** PASS WITH VERIFICATION LIMITS. The 240-table, schema/ownership/privilege and ACL comparisons and 93 GM/player/denied-player reads are supported by artifacts; only genuinely nondeterministic `correlation_id` values differ. No source data or authorization/disclosure differences were normalized away.
- **Whole S03 verdict: PASS WITH VERIFICATION LIMITS.** The standalone config failure is caused by the checkout `.env` adding an origin outside the test's default; it reproduces under root conftest and passes with conftest excluded in a clean working directory. It remains separate from the successful sharded run. Historical intermittent failures remain unexplained.
- **Still pending at existing gates:** V-GATE-03; S04 human/accessibility/AT work, including F-C22-008 and then F-C22-006; Q3–Q5; S05-T01 DR-9 entries; and owner acceptance. No result or acceptance is inferred for them.
- **Next eligible work:** Sonnet's S04-T01 preparation and scripted accessibility slice under §7.4. S04-T01 retains its planned eligibility; S04 was not started in this review and no human-session result exists. This slice review is not checkpoint or owner acceptance.

### 11.21 S04-T01 and its corrections (Sonnet, 2026-12-13)

- **Baseline:** `6cd9b59fd3686e6eae54aacf00ba1005b9753ff7`, candidate C22-RC32.
- **T01:** the [human checklist](p15-c22-s04-checklist.md) (every row Unexecuted) and [scripted evidence](p15-c22-s04-scripted.md). Scripted results are not zoom, physical-input, assistive-technology or human evidence.
- **Corrections:** four Medium 5/10 findings from the scripted checks ([record §3.23](p15-c22-validation-record.md#323-s04-scripted-checks-sonnet-2026-12-13)): T03 F-C22-047 (`b48652a5`, RC33), T04 F-C22-048 (`fc7856e6`, RC34), T05 F-C22-049 (`1bb85b0c`, RC35), T06 F-C22-050 (`09249ea6`, RC36). All local under §2.3. Each has a test that failed before the fix; the full portal suite (6362 passed), lint, build and every scripted check ran at RC36.
- **F-C22-043** was not addressed; it keeps Low 2/10.
- **Open:** T02 (Q-5 names no performer or time), F-C22-008, then F-C22-006, and Q-3 to Q-5. S04 is not complete and not ready for its completed-slice review; no task-level review was added. No PR, merge, activation, S05 work or owner acceptance.

### 11.22 Provisional release dossier (S05-T03, 2026-12-14)

**Provisional. No release verdict is given, the S05 independent review has not run, and neither C22 nor P15 is accepted.** S04-T02, the completed-S04 review and the S05 release-review disposition are pending. The human session is last ([§11.23](#1123-owner-sequencing-direction-the-human-review-is-last-2026-12-13)).

#### Candidate

**Intended final executable candidate: C22-RC45, `a127b03d83161df8ebde31a79dcbdc3cc6e516e8`**, migration head `166_self_manageable_conditions`. Candidate history: [candidate log](p15-c22-validation-record.md#1-candidate-log), RC1 `591a19ba` to RC45. Commits after RC45 are test and documentation only. (RC36 `09249ea6` was the candidate at the first preparation; updated 2026-12-14, [§11.24](#1124-s05-completion-of-the-scripted-rows-sonnet-2026-12-14).)

#### Slices and reviews

| Slice | State | Record |
|---|---|---|
| S01 validation checklist | Reviewed: pass with verification limits | Plan §11 |
| S02 integrated validation | Reviewed: pass with verification limits (records `e49e95ee`, RC31) | [§11.18](#1118-completed-slice-independent-review-of-s02-codex-2026-12-13) |
| S03 installation and recovery | Reviewed: pass with verification limits (records `03c0e3fd`, RC32) | [record §3.22](p15-c22-validation-record.md#322-independent-review-of-s03-codex-2026-12-13) |
| S04 accessibility and human checks | S04-T01 and four corrections done. **S04-T02 pending; slice not reviewed** | [§11.21](#1121-s04-t01-and-its-corrections-sonnet-2026-12-13) |
| S05 dossier and release review | S05-T01 to T03 prepared. **Independent review pending** | This section |

#### Evidence index

| Kind | What exists | Where |
|---|---|---|
| Automated (J) | Portal suite at `c46552c9`: 477 files, 6382 passed; type check and lint clean; production build of RC45. Backend shards at RC31: 10630 passed, 6 skipped (server behaviour unchanged since). Changed-module coverage: backend 93.7% of lines (96.6% of changed lines) at RC36 from a test selection; portal 94.7% of lines (99.3% of changed lines, 88.4% of branches) at RC45. One RC44 portal failure is unexplained | [rerun log](p15-c22-validation-record.md#4-rerun-log), [coverage §8](coverage.md#8-c22-mapping-and-changed-module-coverage-s05-t02) |
| API and database (D) | S02 rows, the deny matrix, S03 install and recovery | [record §2](p15-c22-validation-record.md#2-results-by-checklist-row), [deny matrix](p15-c22-deny-matrix.md), [S03 evidence](p15-c22-s03-recovery.md) |
| Scripted browser (S) | S02 journeys at RC3 to RC31; S04 probes at RC36 and again at RC45; the consolidated harness at RC45: the 134 owed rows and V-GATE-03 | [S02 journeys](p15-c22-s02-journeys.md), [S04 scripted](p15-c22-s04-scripted.md), [harness](p15-c22-s02-journeys.md#311-s05-consolidated-harness-at-c22-rc45) |
| Human (H) and assistive technology (A) | **None** | [checklist](p15-c22-s04-checklist.md) |
| Review (R) | S01, S02, S03 slice reviews | Plan §11 |
| Row-by-row state | 187 rows at RC36; the 134 owed rows at RC45 | [S05 reconciliation](p15-c22-s05-reconciliation.md), [section 9](p15-c22-s05-reconciliation.md#9-the-134-rows-at-c22-rc45-2026-12-14) |

Every initial failure, intermittent result and rerun is kept in the [rerun log](p15-c22-validation-record.md#4-rerun-log). Its causes are unexplained unless stated there.

#### Accepted scope, limitations and deferrals

- Owner decisions D-1 to D-12 ([§6.7](#67-owner-decisions-recorded-and-the-remaining-s02-plan-2026-12-13)). D-5 keeps the accepted P15 deny scope (DEF-016). D-12 accepts the documented [fixture substitutions](p15-c22-s02-journeys.md#2-substitutions-dr-8), subject to the persona reruns, which fall in the rerun obligation below.
- Phase 15 limitations assigned to Phase 16: D-7 ([p16-deny-aggregate](work-register.md#p16-deny-aggregate)), D-8 ([p16-branch-state](work-register.md#p16-branch-state)), and the P16 canon-conflict direction.
- **Interim material-state limitation:** shared material timeline history stays Phase 16 (ADR 0021 §4.11). P15 acceptance does not certify P16 consistency.
- **B21 is deferred by the owner.**
- I9's tracked resource uses the administrative `track_character_resource` command (OD-C18-1(a)); there is no portal route, and no owner-supplied fixture.
- Carried items (§3.4), listed and not newly deferred: `def020`, `def021`, `e42`–`e45`, `world-five`, `invite-upgrade`, `f6`, `absent-user`, `two-lookup`, `k9`, `e13`, `t5b`; disabled: `transfer`, `disabled-transfer`, `disabled-copy`; known limits: `recovery-map`, `router`; open design: `custom-manager`, `invite-token`, `prep-links`, `event-text`, `cause-kind`; outside the plan: `other-roster`, `maintenance`.

#### Open findings and questions

- **Corrected, not independently reviewed:** F-C22-047 to 050 (Medium 5 each); F-C22-052, 053, 055 to 058 (Medium 4 each); F-C22-051, 054, 060 (Low); test corrections F-C22-059, 061 ([record §3.24](p15-c22-validation-record.md#324-s05-completion-of-the-scripted-rows-sonnet-2026-12-14)).
- **Owner observations, ungraded:** a database restart under a running API fails one request per pooled connection (no `pool_pre_ping`); a claim-targeted `campaign.view` deny leaves a GM with world authority able to read the statement through the authoring reads.
- **For the reviewer:** the reading of V-BLD-05 ([reconciliation §9](p15-c22-s05-reconciliation.md#9-the-134-rows-at-c22-rc45-2026-12-14), note 1) and the six record rows still carried from RC31 (§9.1).
- **Open, Low 2/10:** F-C22-043.
- **Open until the human session:** F-C22-006, F-C22-008.
- **Unresolved observations:** body focus on direct load, the claim page after its card link, and after an aborted action ([defects §13.3](defects.md#133-unresolved-focus-observations)).
- **Owner questions:** Q-3 (actor-b and enablement), Q-4 (travel, invitation role, duration), Q-5 (performer and time).
- **Risk decisions:** [R-1 to R-5](defects.md#132-dr-9-risk-entries), none recorded.
- The §2.3 rerun obligation was met by running all 134 rows; no amendment was made.

#### Pending human, zoom, keyboard and screen-reader checks

All **Unexecuted**, in the [S04 checklist](p15-c22-s04-checklist.md) on C22-RC45: viewport spot checks H-VP-01 to 04; keyboard activation H-KB-01 to 13 (b20); Escape and backdrop H-DLG-01 to 04 (b9); actual 200% and 400% zoom H-ZM-01 to 08 (b16); Run page H-RUN-01 to 05 (F-C22-008); select hover H-HOV-01 (F-C22-006); screen reader H-SR-01 to 12 (ax, TC-55); and its remaining-pages and reduced-motion section.

#### Still owed at the final head

1. The human session (S04-T02), then the S04 review. **The human session is last** of the execution work.
2. The S05 independent release review, including F-C22-047 to 061 and the points marked for the reviewer above.
3. F-C22-043's explicit nonblocking disposition at that review; risk decisions R-1 to R-5 and questions Q-3 and Q-4 (owner).
4. The checks CI omits, rerun at the PR head, and complete passing CI on that exact head.
5. V-INS-04 and V-INS-05 results at the final head.

#### Owner acceptance checklist (§9)

Nothing below is recorded as done.

| # | To record | When |
|---|---|---|
| 1 | How the rerun obligation is met | Met by the full rerun, 2026-12-14 |
| 2 | Q-3 and Q-4; actor-b, actor-c and actor-s acceptance; member-time | Before or at merge |
| 3 | Performer and time (Q-5) | Before the human session |
| 4 | DR-9 decisions R-1 to R-5, and any Medium the reviews leave open | After the S05 review |
| 5 | Dispositions of encounter-refs, hover-case, restore-reason, fixture | Before p15-scope |
| 6 | p15-scope approval | Before p15-integration can be verified |
| 7 | Merge of the one C22 PR | After the S05 review passes and CI passes on its head |
| 8 | p15-owner: acceptance at the exact merge SHA, with exceptions, deferrals, fixture and risk decisions and the interim limitation | After merge |

### 11.23 Owner sequencing direction: the human review is last (2026-12-13)

The owner said: "We'll do the human review last." Recorded effect:

- S05 preparation (T01 to T03) proceeded before S04-T02 and before the S04 slice review, which §7.5 otherwise places first.
- S04-T02 runs after the other work owed at the final candidate. Q-5 (performer and time) stays open and no longer holds any preparation.
- **It is not a waiver.** Every human, zoom, keyboard and screen-reader row stays Unexecuted and still required. `ax`, b9, b16 and b20 are not verified.
- The completed-S04 review and the S05 release review stay pending. No verdict, acceptance, PR or merge follows from this direction.

Order now: decide how the §2.3 rerun obligation is met → run the reruns and the V-GATE-03 loop at the final candidate → human session → S04 review → S05 release review → PR and CI. A correction at any step creates a new candidate and repeats the reconciliation for the files it changes.

**Preparation record.** Baseline `a180a6ad415e0ffca885ded7bb1f4cdc0cfff397`, clean and equal to origin. Commits: T01 `43518ef5` and `80a115d5` (link fix), T02 `308d4c01`, T03 `82ea3c2b`, then this records commit. Documentation only; the candidate stays C22-RC36.

### 11.24 S05 completion of the scripted rows (Sonnet, 2026-12-14)

Asked to meet the existing obligation for all 134 rows and V-GATE-03, without amending the carry rule. Baseline `2bf1012b`, candidate then C22-RC36.

- **Harness.** A repeatable chain of stages replaces the one-off probes ([journeys 3.11](p15-c22-s02-journeys.md#311-s05-consolidated-harness-at-c22-rc45)).
- **Result.** 133 rows passed at C22-RC45; V-GATE-07 is recorded and awaits the owner's statement. V-GATE-03 passed (43 assertions). V-AX-05 and V-REL-08 were rerun with the S04 probes.
- **Corrections.** T04 `53b60684`, T05 `811da442`, T06 `556a9875`, T07 `2960506a`, T08 `6d2d8fc1`, T09 `815b0887`, T10 `0f4f6203`, T11 `82d7aec8`, T13 `a127b03d` (product); T12 `dab0c057`, T14 `c46552c9` (tests). Each product correction made a new candidate; none is reviewed.
- **Limits.** The database step for V-REV-08 and stage s35 ran after the chain, from its snapshots; the script with both has not run end to end. One portal suite failure at RC44 is unexplained. No human, physical-key, zoom or screen-reader evidence exists.
- **Not done, by instruction.** No PR, merge, activation, owner acceptance, risk decision or release verdict.

Order now: human session → S04 review → S05 release review → PR and CI.

### 11.25 Independent technical review before the human session (Codex, 2026-12-14)

- **Reviewed range:** completed S03 review records head `6cd9b59fd3686e6eae54aacf00ba1005b9753ff7`; executable C22-RC45 `a127b03d83161df8ebde31a79dcbdc3cc6e516e8`; test-only T14 `c46552c905900600262bc32ae1f682f5dbdd6f53`; reported records head `cdf07ed8a85a13f0083be035dc13404b232dc89b`. The branch and origin tracking ref were equal at the records head, all SHAs were ancestor ordered, and the worktree was clean.
- **Technical disposition:** inspected corrections F-C22-047–061 and F-C22-043. No new executable defect was found. The 13 affected portal test files passed independently (672 tests). This is not S04 acceptance, S05 release approval, owner acceptance, or checkpoint acceptance.
- **Evidence boundary:** 133 scripted rows passed; V-GATE-07 is dispositioned by the existing D-12 approval after its required persona reruns. V-GATE-03's 43 assertions, RC45 S04 scripted reruns, privacy stage and s35 remain implementer-reported. The privacy/database check and s35 ran separately from saved snapshots; the revised script containing both has not been run end to end. RC44's unnamed full-suite failure remains unexplained. No 134-row rerun or full suite was repeated.
- **Carry:** V-BLD-10, V-BLD-11, V-REV-07, V-MNT-01, V-DEF-08 and V-DEF-10 carry from RC31 because their server-module impact sets are unchanged; intervening portal corrections do not affect them. Their passing status remains based on the original row evidence, not the later journey stages.
- **Guide contract:** V-BLD-05 requires revelation before discovery by another player; after revelation, the released public profile is available without sheet access. The no-source member must not discover the character. The validation checklist's conflicting ambiguity is corrected in the review records commit.
- **D-12:** existing owner approval covers documented Group E equivalence subject to the required persona reruns. RC24 reruns are recorded and were checked in the completed S02 review. The separately labelled tracked-resource and second-ruleset fixtures are administrative setup outside Group E; they demonstrate mechanics only, not normal portal setup or a new equivalence claim, and do not expand D-12.
- **Human readiness:** the RC45 checklist, start script, fixtures and production portal build identify `a127b03d`. No human checklist row has been run. The checklist wording correction is the only review-record correction needed before the session; application corrections F-C22-047–061 do not require further change before the human checks. Q-5 performer/time must be recorded before starting. The next eligible action is that human session, then the S04 review; S05 review remains later.
- **F-C22-043:** remains open, Low 2/10, nonblocking; it does not prevent the human session.

### 11.26 Owner-reported walkthrough findings routed to C24 and P16 (Opus, 2026-12-30)

- **Findings.** The owner reported seven findings from the human walkthrough at RC45, logged as F-C22-062 to 068 ([record §3.26](p15-c22-validation-record.md#326-owner-reported-walkthrough-findings-and-their-routing-opus-2026-12-30)). No step results were recorded, and every S04-T02 row keeps its state.
- **Routing (§5.4).** These are not C22 corrections: they add features, change contracts or need policy. By owner direction, F-C22-062 to 066 are completed before Phase 15 sign-off as [D/P15-C24](work-register.md#p15-c24) ([plan](p15-c24-walkthrough-followups-plan.md)), and F-C22-067 and 068 go to Phase 16 as [D/P16-C10](work-register.md#p16-c10). F-C22-065's W-23 part is a demonstrated failure; it is corrected in C24-S02 rather than here, to avoid changing the same routes twice, and W-23 stays failed until that retest.
- **Q-4.** Answered for invite-role (admitted as C24-S05). travel-delivery and duration-work remain open.
- **Effect on order.** The §11.24 order (human session → S04 review → S05 release review → PR and CI) stands for C22. The owner decided (2026-12-30, [C24 plan OD-C24-0](p15-c24-walkthrough-followups-plan.md#3-owner-decisions-and-open-implementation-questions)) that C22 merges before C24 is implemented, because both are on `phase15/completion` and C22 may not carry C24's features. [p15-owner](work-register.md#p15-owner) then also needs C24 merged and its retest recorded ([C24 §6](p15-c24-walkthrough-followups-plan.md#6-phase-15-sign-off-criteria-c24s-part)).
- **Not done:** no candidate change, rerun, review verdict or acceptance.
