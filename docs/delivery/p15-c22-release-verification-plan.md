# P15-C22 checkpoint plan: integrated GM campaign release verification

**Status (2026-12-12): governing plan for the whole checkpoint (Opus). Nothing has been executed.**
- Every implementation checkpoint C01–C21 is merged (C21: PR #91, `591a19ba4738a17fc29e2ee42d1420b2f99b190c`, [C21 plan §12.14](p15-c21-knowledge-rediscovery-plan.md#1214-merge-verification-and-bookkeeping-opus-2026-12-12)).
- **S01 (release-scope reconciliation) can start now.** S02–S04 wait on the owner's scope decisions (§6) and on any remediation those decisions require (§5).
- This plan grants no acceptance and approves no risk.

**Baseline:** `phase15/completion` at `591a19ba…`, fast-forwarded from `26a3921b` and equal to `origin/main`. Migration head: `166_self_manageable_conditions`. Preserved untracked items: `portal/probe-review-useKnowledgeItems.ts` and the `.tmp` scratch-cluster directories.

**Register rows:**
- [P15-C22](work-register.md#p15-c22) and its slices (§4);
- the conditional remediation checkpoint [D/P15-C24](work-register.md#p15-c24);
- every record inventoried in §3.

**Governing sources:**
- [Roadmap §15.9](roadmap.md#159-phase-15-exit-criteria): the Phase 15 exit criteria.
- [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification): the verification policy and delivery boundaries.
- [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md):
  - A-1 and **A-2** (pre-release: no activation or drill; the consolidated backup/restore check stays at Phase 17, [restore](work-register.md#restore));
  - [§4.11 material timeline history](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#material-timeline-history): P16's boundary, kept.
- [First Campaign guide](first-campaign-acceptance.md), [acceptance ledger](acceptance-ledger.md), [defect register](defects.md), [coverage ledger](coverage.md), [acceptance environment](acceptance-environment.md).
- [Database recovery](../operations/DATABASE_RECOVERY.md) and `scripts/operations/database_recovery.py`: the supported backup and restore procedure.

## 1. Delivery structure

| Level | Owns | Here |
|---|---|---|
| Checkpoint | Planning and the single PR | This plan; **one C22 evidence PR** after S04 (§8). It contains documentation and evidence only. No production, migration or portal source change is ever made in C22 |
| Slice | Independent review | One review per slice (S01–S03); S04's review is the [release-review](work-register.md#release-review) record. CHANGES REQUIRED leads to corrections and a focused re-review before dependent evidence proceeds |
| Task | One commit | Tasks commit in order with no review between them. A records commit after each slice's last task marks it ready for review |

**Code is never fixed inside C22.** If a C22 task finds a defect or missing product behavior, it is named in the task record with its evidence and goes to the conditional remediation checkpoint D/P15-C24 (§5) once the owner admits it. C24 has its own plan, slice reviews and PR, and merges before the release candidate is pinned.

**The C22 row's prerequisites apply to its evidence PR, not to this plan.** This removes the former circular gate, where planning waited for results that only the plan organizes.

## 2. What "release" means here

- **Release candidate (RC).** One commit on `main`: the last implementation merge, which is C21's `591a19ba` unless C24 or another admitted checkpoint merges later. It is pinned in S02-T01.
- **Executable change.** Any change under `src/`, `migrations/` or `database/`, `portal/` (except `*.test.*` files and test utilities), `foundry-module/`, `scripts/`, `Dockerfile`, `compose*.yaml`, `pyproject.toml`, `uv.lock`, `portal/package*.json` or `.github/`.
- **Test-only change.** Only `tests/` or portal test files.
- **Documentation-only change.** Only `docs/**`, root Markdown or evidence documents.

### 2.1 Evidence validity across head changes

| Change after the RC | What stays valid | What must be repeated |
|---|---|---|
| Documentation-only (all C22 commits) | All RC evidence | The documentation checker, link/table checks and `git diff --check`; CI on the evidence PR's final head (recorded in the PR description, not in another commit, so the head stops moving) |
| Test-only | Product evidence (browser, human, AT, restore, migration) | CI on the new head; the affected test files |
| Executable | Nothing that the change affects | A new RC, then: CI; the S02 fresh-install and restore checks if migrations, models, recovery tooling or the image changed; every S03 journey and AT row the §7.4 impact map ties to a changed path; a new code-change-log line in the ledger |

**Ending the cycle.** Tree equality decides which evidence carries.
- A record names the RC. `git diff --stat <RC>..<head> -- <executable paths>` must be empty for RC evidence to carry; anything else is a new RC.
- After the last records commit, the final-head CI run is written into the PR description.
- Owner acceptance names the RC SHA and, separately, the merged evidence commit whose executable tree equals it.

## 3. Obligation inventory

Status is as of the baseline. "Exec" means executable work; "Ev" means evidence only; "Rev" means independent review; "OD" means an owner decision. Historical evidence is never counted as final-head evidence. A merged checkpoint is not proof that its separate acceptance obligations passed.

### 3.1 Gates on C22 itself

| Record | Requirement (authority) | Current evidence / status | Kind | Prerequisite → next action |
|---|---|---|---|---|
| [p15-scope](work-register.md#p15-scope) | Freeze admitted scope; reconcile every admitted or conditional P15 record by destination; record any newly required PR | **Pending.** 17 listed prerequisites, most unresolved (§3.2, §3.3) | OD + Ev | S01 produces the decision packet → owner decides OD-1 to OD-8 (§6) |
| [p15-integration](work-register.md#p15-integration) | Pinned final head: a clean First Campaign journey, fresh-install migration, backup/restore recovery, automated checks, CI; reconcile the guide, defects and coverage | **Pending.** Every checkpoint is merged (met); p15-scope is not approved | Ev (+Rev) | p15-scope approved, and C24 merged if admitted → S02 |
| [browser](work-register.md#browser) | Clean GM/player loop, access loss, save recovery, snapshots, DR-1 TC-10/31, DR-3 roster, DR-4/6 cause/explanation at the final head | **Pending.** Only historical scripted runs (C01 `61da59e`, actor-a `f262d5c2`); not final-head or human | Ev | p15-integration verified → S03 |
| [ax](work-register.md#ax) | Screen-reader output, keyboard/focus, viewport, actual zoom; separate B9/B16/B20/B21 outcomes | **Pending.** No AT result exists | Ev (human) | p15-integration verified and B9/B16/B20 verified → S03-T03 |
| [b9](work-register.md#b9) / [b16](work-register.md#b16) / [b20](work-register.md#b20) | Physical Escape and separately backdrop with focus return / actual 200% and 400% zoom plus 320 CSS px / real keyboard activation | **Pending.** P02-era attempts blocked or partial (ledger 2026-11-05/06) | Ev (human or real browser) | p15-integration verified → S03-T03 |
| [b21](work-register.md#b21) | Deferred browser case | **Owner-deferred, unverified.** Not reopened | Carry | Carry the deferral and its evidence boundary in the ledger (S04-T01) |
| [release-review](work-register.md#release-review) | Reviewer, exact range, disposition and limitations at the release head | **Pending** | Rev | S01–S03 reviewed → S04 review |
| [p15-owner](work-register.md#p15-owner) | Owner decision at an exact SHA, with fixture and risk dispositions, exceptions, remaining obligations and the interim material-state limitation | **Pending** | OD | C22 merged and all of its listed records → §8 |

### 3.2 Records the owner gate and p15-owner name

| Record | Authority | Status | Kind | Next action (C22 task) |
|---|---|---|---|---|
| [restore-reason](work-register.md#restore-reason) | DEF-DOC-01: G6 asks for a restore reason the relationship UI cannot collect | Open | OD + doc | OD-5; S01-T01 drafts the G6 amendment, which takes effect only on approval |
| [encounter-refs](work-register.md#encounter-refs) | DEF-009/S05: sync-state target, A0 `active_encounter_id` fix, dungeon-area World Explorer limitation | Pending; a4 merged (met) | Ev + OD | S01-T05 drafts the disposition; S03-T01 runs the encounter persona |
| [hover-case](work-register.md#hover-case) | I01/P02: timeline placeholder hover | Unreproduced | Ev | S01-T04 reproduction attempt; size a fix only after reproduction |
| [quest-party](work-register.md#quest-party) | A02: GM quest-party availability | Unreproduced | Ev | S01-T04 reproduction attempt |
| [fixture](work-register.md#fixture) | DR-8: record actual substitutions and reruns; owner decides operation equivalence | Pending | Ev + OD | S03 records the substitutions → OD-7 |
| [risk](work-register.md#risk) | DR-9: for each remaining Medium, a fix or an explicit risk decision | Conditional | Ev + OD | S01-T05 triage table → OD-6 |
| [first-history](work-register.md#first-history) | DR-1/CP-7: amend the expectation to the published-history rule; run TC-10/31 on the release head | Pending | doc + Ev | S01-T01 amends the guide; S03-T01 runs it |
| [roster](work-register.md#roster) | DR-3/CP-8: discoverable participants only; no hidden counts or placeholders | Pending | Ev | S03-T01 |
| [event-explain](work-register.md#event-explain) | DR-4/6/CP-9a/9b: cause/explanation, full-tier build label, protected reason (member and GM) | Pending | Ev | S03-T01 |

### 3.3 The p15-scope prerequisites

| Record | Status | What closes it | Proposed destination |
|---|---|---|---|
| [actor-a](work-register.md#actor-a) | **Owner accepted (scoped, 2026-12-02)** | Met; its human, AT, zoom and responsive limits stay with browser/ax | S03 carries its limits |
| [actor-b](work-register.md#actor-b) | Pending. C11, C12 and C20 merged (met); **[profile-authority](work-register.md#profile-authority) enablement pending** (an operational deployment to the owner's host) | Owner acceptance; how "enabled" applies under A-2 is OD-2 | OD-2, with S01-T05's evidence summary of the nine-code allow-list |
| [actor-c](work-register.md#actor-c) | Pending. C13 and C14 merged (met) | Owner verifies per-character responsibility on fresh characters, build scope, portrayal and adapters | OD-3; S03-T01 exercises fresh-character authoring |
| [actor-s](work-register.md#actor-s) | Pending. g1-live PASS with limits; C18 and C19 merged; g2/g3 withdrawn (A-2) | Owner review of isolation, attribution and the interim material-state limitation | OD-3; **it gates member-time** |
| [branch-state](work-register.md#branch-state) | Scope decision, unresolved | Characterize the readers against the ancestry rule, then a fix or a limitation | S01-T02 → OD-1 |
| [deny-matrix](work-register.md#deny-matrix) | Investigation admitted (adr21 and a4 met) | Classify every family as preserve/fixed/mismatch/unresolved | S01-T03 → OD-1 |
| [group-race](work-register.md#group-race) | Investigation admitted (r01 met) | Characterize both deactivation orders | S01-T02 → OD-1 |
| [member-time](work-register.md#member-time) | Integrated acceptance; **needs actor-s owner accepted** | Join-inclusive/leave-exclusive, branch non-inheritance, the undetermined clock, across reads | S03-T01 after OD-3 |
| [travel-delivery](work-register.md#travel-delivery) | Conditional; needs [travel-policy](work-register.md#travel-policy) (unresolved) and member-time | Policy, then possibly one PR | OD-1 (recommend deferral, §6) |
| [event-case](work-register.md#event-case) | Reproduction first; needs [event-overview](work-register.md#event-overview) (browser investigation, pending) | Reproduce, then size | S01-T04 → OD-1 |
| [run-log](work-register.md#run-log) | Browser reproduction first | Reproduce, then size | S01-T04 → OD-1 |
| [pilot-encounter](work-register.md#pilot-encounter) / [pilot-item](work-register.md#pilot-item) / [pilot-time](work-register.md#pilot-time) | Pilot implemented; adoption and acceptance pending (C03, and C09 for time, met) | Verify each consumer workflow, then browser evidence | S03-T01; a C24 slice only for a demonstrated gap |
| [invite-role](work-register.md#invite-role) | Policy unresolved | Owner decides eligible custom/owner roles | OD-1 (recommend deferral) |
| [duration-work](work-register.md#duration-work) | Conditional; needs [duration-policy](work-register.md#duration-policy) (unresolved) | Policy, then possibly one PR | OD-1 (recommend deferral) |
| [org-clock](work-register.md#org-clock) | Policy unresolved (DEF-008/G7/TC-36) | Owner chooses effective-time projection or a latest-recorded label | OD-1 (recommend the label; a C24 slice) |

### 3.4 Other P15 records: non-blocking, deferred or outside the release

These keep their register status, and S01-T05 lists them in the scope packet for confirmation:
- **R01 residuals, non-blocking:** `def020`, `def021`, `e42`–`e45`, `world-five`, `invite-upgrade`, `f6`, `absent-user`, `two-lookup`, `k9`, `e13`, `t5b`.
- **Disabled until separate enablement:** `transfer`, `disabled-transfer`, `disabled-copy`.
- **Known limits:** `recovery-map`, `router`.
- **Open design or proposals:** `custom-manager` (DEF-012), `invite-token` (DEF-010), `prep-links`, `event-text`, `cause-kind`.
- **Outside the plan:** `other-roster`, `maintenance`.

None of them is a p15-scope prerequisite. Recommendation: carry each as a recorded non-blocking item at p15-owner (part of OD-1).

### 3.5 Gaps already known to need work before final evidence

| Gap | Evidence | Kind | Destination |
|---|---|---|---|
| G-1. The First Campaign guide predates C11–C21: no tasks for control assignment, the controller profile, the cut-over mechanics, the nine controller operations and their revocation, designated conditions, controller equipment, origin-aware event visibility or Knowledge rediscovery | Guide §4–§K; C11–C21 plans | Doc | S01-T01 |
| G-2. The ledger's run header is the CP-11 manual run at `af34a34`; every row is `Unexecuted` | Ledger | Doc | S02-T01 opens a new release run header and code-change-log line |
| G-3. The coverage ledger maps TC rows to tests up to the CP-11 era | `coverage.md` | Doc | S02-T03 |
| G-4. Policy-dependent product changes (org-clock; possibly branch-state, deny-matrix and group-race mismatches; event-case and run-log after reproduction) | §3.3 | Exec | D/P15-C24 after OD-1 |
| G-5. Post-merge CI on `main` failed once in C06's `WorldsPage.filter.test.tsx` F8 (focus) and passed on rerun | C21 §12.14 | Watch | A repeat triggers targeted triage (§7.5); it is not a release blocker unless it repeats unexplained |

## 4. Slices and tasks

The order is S01 → (owner decisions, then C24 if admitted) → S02 → S03 → S04 → evidence PR. Only S01 is eligible now.

### 4.1 <a id="c22-s01"></a>S01: release-scope reconciliation (eligible now)

**Outcome.** The owner receives one evidence-backed decision packet for p15-scope, actor acceptance, residual risk and the open dispositions, plus the guide and ledger amendments the release run needs. No production code changes.

**Environment.** Characterization runs only on a task-owned, loopback-only, throwaway PostgreSQL 18 cluster.
- Every database variable is set explicitly; no `.env` fallback.
- The scripted browser uses an isolated stack on ports other than 8000/5173.
- Never use the owner's servers, the development database or port 5433's project.

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s01-t01"></a>T01 | docs | **Guide and ledger reconciliation (G-1).** Add First Campaign tasks for the C11–C21 behaviors listed in G-1. Each task names its personas, its steps and the register record it evidences, written as the existing tasks are. Amend TC-10/31 to the DR-1 published-history rule (first-history). Draft the G6 restore-reason amendment as a *proposal* marked "pending OD-5". Map every new task to ledger rows, starting `Unexecuted` |
| <a id="c22-s01-t02"></a>T02 | test-only | **Characterize branch-state and group-race.** `tests/database/test_release_branch_state.py`: dungeon and quest readers against the accepted ancestry rule across nested forks, divergence, before/at/after the branch point and audience. `tests/database/test_release_group_race.py`: both access-group deactivation orders, with grant, audit, refusal and receipt. Assert **current** behavior and mark each case's agreement or mismatch with the rule in the record. No production change |
| <a id="c22-s01-t03"></a>T03 | docs, plus test-only where coverage is missing | **Classify the deny matrix.** For each family (narrative/build, mechanics, profile, publication, inventory, explanations, reads) × actor (owner, GM, controller, delegated revealer, member) × timing (post-wait, revocation): preserve, fixed, mismatch or unresolved. Cite the existing test proving each row; add characterization tests only for rows with none. Include DEF-016 |
| <a id="c22-s01-t04"></a>T04 | docs (evidence document) | **Browser reproductions** on the isolated stack at the baseline: event-overview (feeding event-case), run-log, hover-case and quest-party. Record route, persona, fixture, OS, browser, theme, focus and disabled state, and the observed result. "Not reproduced" is recorded with its exact steps, never as a pass. Artifacts outside the repository; `docs/delivery/p15-c22-reproduction-evidence.md` in the repository |
| <a id="c22-s01-t05"></a>T05 | docs | **Owner decision packet**, a dated §10 subsection of this plan. For each item in §6: evidence, options, recommendation and consequence. It includes: the DR-9 Medium triage across the defect register and every recorded finding still open (fix, risk decision or not Medium); the encounter-refs disposition draft; the actor-b allow-list summary; the §3.4 carry list; and the proposed C24 scope with its slices |

**Records and review.** A records commit (a dated §10 subsection) ends the range. The independent S01 review checks: that characterization asserts current behavior without changing it; that the deny classification is complete and cites tests; that reproduction evidence is classified correctly; and that the packet's recommendations follow from the evidence. Then the packet goes to the owner.

### 4.2 Owner decision gate and conditional remediation (between S01 and S02)

The owner decides OD-1 to OD-5 (§6) with the reviewed packet. These are recorded at [p15-scope](work-register.md#p15-scope) and at the actor rows by the owner or as the owner directs.
- **If any decision admits code:** Opus plans [D/P15-C24](work-register.md#p15-c24) as one checkpoint, under the delivery boundaries, with its own plan, reviews and PR. C24 merges before S02.
- **If none does:** C24 is closed as not required.
- **S02 starts when:** p15-scope is recorded as approved, actor-s is decided (member-time depends on it), and C24 is merged or closed.

### 4.3 <a id="c22-s02"></a>S02: release candidate and integrated technical verification (p15-integration)

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s02-t01"></a>T01 | docs | **Pin the RC and verify a fresh installation.** Record the RC SHA (a `main` merge), its tree, the migration head and the environment manifest (disposable PG 18 cluster, ports, explicit URLs). On an empty database: `alembic upgrade head`, `alembic check`, the seed twice (idempotency), application start, the platform-administrator bootstrap and one sign-in. Open the ledger's release run header and code-change-log line (G-2) |
| <a id="c22-s02-t02"></a>T02 | docs | **Automated verification at the RC.** The post-merge CI run on the RC (all 14 jobs, attempts kept separate), and the checks CI omits on the RC tree: the documentation checker, `uv lock --check`, `git diff --check` over the release range (plain and with `cr-at-eol`), plus `alembic check` already in T01. A local shard run only if a named risk warrants one (§11.3) |
| <a id="c22-s02-t03"></a>T03 | docs | **Coverage and defect reconciliation (G-3).** Update `coverage.md` so every TC, guide task and register acceptance record maps to its automated test(s), scripted-browser row or human row, or is marked uncovered. Update `defects.md` statuses from S01 and C24 with links, never erasing history |

**Records and review.** A records commit ends the range. The independent S02 review verifies the RC pin, tree equality and the CI attempt record; repeats the fresh-install sequence on its own disposable cluster; and checks that the coverage map claims nothing it cannot cite. On PASS, p15-integration's technical part is "verified" (the browser and restore parts follow in S03).

### 4.4 <a id="c22-s03"></a>S03: integrated persona, browser, recovery and accessibility evidence

All S03 evidence is at the RC, on disposable resources.

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s03-t01"></a>T01 | docs (evidence document) | **Scripted real-browser journey.** Playwright against the production build on the isolated stack: the complete guide A–K plus the S01-T01 tasks, as the personas of guide §4 (Administrator, GM, two players, observer, campaign-only GM, denied member). Cover:<br>• setup;<br>• Session 1 and Session 2 workflows;<br>• publication and discovery (C02, C21);<br>• access loss mid-edit (K6) and revocation of control (C11, C20);<br>• hidden-information sweeps (J8, J9);<br>• the controller operations and their refusals;<br>• the pilot workflows;<br>• member-time;<br>• roster (DR-3), event-explain (DR-4/6), first-history (TC-10/31) and the encounter-refs persona.<br>Record substitutions (DR-8). Artifacts outside the repository; result rows go to the ledger's **Scripted browser** column only |
| <a id="c22-s03-t02"></a>T02 | docs | **Backup and restore recovery** with the supported procedure (`DATABASE_RECOVERY.md`). Back up the journey database copy; restore it into a new disposable database. Compare every table's row count and content hash. Run `alembic current` and `alembic check`. Start the API against the restored database and repeat a persona read sample (GM, player, denied member) with identical results. Recovery of the owner's data is not in scope (A-1); the consolidated release-schema check stays at Phase 17 (A-2) |
| <a id="c22-s03-t03"></a>T03 | docs (ledger) | **Human, keyboard, zoom and screen-reader evidence** (§7), recorded by the person who performed it. Sonnet prepares the stack and the checklist; the owner or a tester the owner designates executes and records it in the ledger's **Human/manual** and **Accessibility** columns. A check that could not be performed stays `Blocked` or `Unexecuted` with the reason. No waiver is invented |

**Records and review.** A records commit ends the range. The independent S03 review re-runs a sample of scripted steps, checks the separation of evidence kinds, and confirms that no DOM or jsdom result is cited as zoom or AT evidence.

### 4.5 <a id="c22-s04"></a>S04: release dossier and independent release review

| Task | Commit | Content |
|---|---|---|
| <a id="c22-s04-t01"></a>T01 | docs | **Release dossier** (a dated §10 subsection of this plan, plus the ledger's run header): the RC and evidence head, the evidence index by record, every limitation and failure, the B21 deferral carried, fixture substitutions, residual risks with their OD outcome, the interim material-state limitation (P16), and the owner acceptance checklist (§8) |

**Review.** The S04 independent review **is** the [release-review](work-register.md#release-review) record. It covers the reviewer, the exact range `591a19ba..<dossier head>` (or `<new RC>..`), the disposition and its limitations. It checks every §3 obligation against cited evidence at the RC. Corrections are documentation commits with a focused re-review.

## 5. Conditional remediation: D/P15-C24

**Purpose.** It is the only destination for product changes found or admitted during release reconciliation. It keeps production changes out of the evidence PR.

**Candidate scope** (none admitted yet):
- the org-clock label or projection (OD-1);
- branch-state, deny-matrix or group-race mismatches the owner chooses to fix;
- event-case or run-log fixes after reproduction;
- any Medium defect the owner chooses to fix (OD-6).

**Not candidates:** travel-delivery, duration-work and invite-role if the owner accepts the deferral recommendation. Shared material history is never a candidate (P16).

**Process.** Opus plans C24 once from the owner's decisions. It gets slice reviews and one PR with exact-head CI. Its merge produces the RC.

## 6. Owner decisions

The S01-T05 packet (§10) completes the evidence for each decision. These are recommendations only.

| ID | Decision | Recommendation | Consequence |
|---|---|---|---|
| OD-1 | p15-scope dispositions per record (§3.3, §3.4) | Defer `travel-delivery`, `duration-work` and `invite-role` beyond P15, each with a recorded limitation (the guide's I4 travel works as today). Fix `org-clock` with a "latest recorded status" label (the smallest honest change). Decide branch-state, deny-matrix mismatches, group-race, event-case and run-log only on S01 evidence. Carry §3.4 as non-blocking | Deferrals keep P15 finite but are listed at p15-owner. Fixes go to C24 and add one PR before the RC |
| OD-2 | Whether actor-b's "profile-authority enabled" means production deployment under A-2 | Accept actor-b on the shipped evidence (C11/C12/C20 and the nine-code allow-list), recording enablement on the owner's host as a separate operational event after release, as A-2 treats activation | Without it, actor-b (and so p15-scope) waits for a deployment that A-2 otherwise defers |
| OD-3 | actor-c and actor-s acceptance timing | Decide actor-s on the current evidence (g1-live, C18–C20) before S02, so member-time can run in S03. Decide actor-c after S03's fresh-character run | actor-s gates member-time; actor-c can wait for the release evidence |
| OD-4 | Who performs the human and assistive-technology checks, with which screen reader and browser | The owner, or a named tester. NVDA with Chrome on Windows plus Narrator as the second reader; the S03-T03 checklist | Without a person, b9/b16/b20/ax stay unexecuted and the release cannot be accepted. No waiver is assumed |
| OD-5 | restore-reason: amend G6 or collect a reason | Amend G6 to the shipped behavior (documentation only) | Collecting a reason would be C24 product work |
| OD-6 | DR-9 residual Medium items (S01-T05 list) | A per-item fix or an explicit risk decision | Fixes go to C24 |
| OD-7 | DR-8 fixture substitutions (after S03) | Decide equivalence per substitution | A rejected substitution needs a rerun with the original fixture |
| OD-8 | p15-owner: acceptance at an exact RC SHA | The owner's own decision after S04 and the PR merge | Completes P15; full P16 delivery becomes eligible |

## 7. Browser, persona and accessibility plan

### 7.1 Evidence kinds, never substituted for one another

| Kind | Produced by | Can show | Cannot show |
|---|---|---|---|
| Unit / jsdom | CI and test runs | Component logic, DOM focus calls, announcements in jsdom | Real rendering, real focus, zoom, AT output |
| Database / API scenario | `tests/scenario` and S01 characterization | Server authorization, isolation, read-only behavior | UI workflow |
| Scripted real browser | Playwright on the production build (S03-T01) | Real DOM, routing, network, keyboard events, viewport sizes via the window size, CSS reflow at a set width | Actual browser zoom, screen-reader output, human judgment |
| Real browser, human | The person in OD-4 (S03-T03) | Workflow usability; physical Escape and backdrop clicks; actual Ctrl +/− zoom | AT output, unless an AT is running |
| Assistive technology | The person with NVDA or Narrator (S03-T03) | Spoken names, roles, states, announcements, focus order | — |
| Owner | OD-8 | Acceptance | — |

### 7.2 Journeys × personas (S03-T01, plus S03-T03 for human and AT rows)

| Journey | Personas | Records evidenced |
|---|---|---|
| Setup A–E (sign-in, accounts, world, campaign, access, time) | Administrator, GM, a player denied platform pages | browser; ledger TC rows |
| Setting and characters F–G, including C13 fresh authoring and C11 control assignment | GM, players | actor-c (for OD-3), C11 |
| Preparation H (quest, Knowledge publication, dungeon, items, encounter) | GM, campaign-only GM, member | browser; pilot-encounter, pilot-item, pilot-time |
| Session I, plus the controller operations (HP, temporary HP, resources, designated conditions, equipment, attunement) and their revocation | GM, a controlling player, a co-controller, a revoked controller | actor-b evidence summary; C20 |
| Review J (roster, Knowledge as player and observer, preview, J8 privacy, J9 denial) | Member, observer, denied member | roster, event-explain, first-history |
| Maintenance K (archive, branch, foreign campaign, stale writes, revocation mid-edit, targeted grants), plus C21 rediscovery and return | GM author, campaign-only GM, member, denied member | browser (author/member/deny proof), member-time |

### 7.3 Accessibility checks (S03-T03; human or AT only)

| Check | Steps | Record |
|---|---|---|
| B20 keyboard activation | Tab to each primary action on the guide's pages; activate with Enter and Space; observe the result and where focus goes | Per page: pass, fail or blocked |
| B9 Escape and backdrop | Open each dialog family (confirm, form, picker); press physical Escape; reopen; click the backdrop; record whether it closes and where focus returns, separately for each | Per dialog family, two results |
| B16 actual zoom | Chrome at 1280 px with Ctrl+ to 200% and 400%; a 320 CSS px window; check reflow without horizontal scrolling, a covered heading or a hidden focus | Per page and zoom level |
| Screen reader (ax) | NVDA and Chrome (and Narrator): page title and headings, form labels and errors, live announcements for saves, refusals and recovery, the Knowledge filters and return focus (C21), the controller controls (C20) | The quoted speech output |
| Viewports | 360, 768, 1280 and 1920 px (the existing practice) | Scripted (S03-T01) and spot human checks |
| B21 | Not executed; carried as owner-deferred | Ledger note |

Automation may *prepare* each check (the stack, accounts, the exact route list) and may measure scripted viewports. It never records B9 physical Escape, B16 zoom or AT output as passed.

### 7.4 Impact map for a new RC

If C24 or any later change produces a new RC, S03-T01's journeys and §7.3's rows are repeated only where the change's files touch them, using the route and component map S01-T01 records with each guide task. Everything else carries (§2.1).

### 7.5 Watch list

- **WorldsPage F8 (G-5):** if it fails in any C22 CI run, apply the one allowed rerun and then targeted triage. The result is recorded separately.
- **The C21 PB4 intermittent:** the same rule.

## 8. Evidence PR and acceptance events

1. **The evidence PR.** After S04's review passes, one draft PR from `phase15/completion` to `main` contains only C22 documentation commits (C24, if any, merged earlier).
   - Its executable tree must equal the RC (checked by `git diff --stat` and recorded).
   - CI must pass on its exact final head, with the run recorded in the PR description.
   - Failures and reruns are recorded separately.
2. **Distinct events.**

| Event | Establishes | Does not establish |
|---|---|---|
| Technical verification (S02, S03-T01 and S03-T02 reviewed) | The RC installs, migrates, recovers and passes its suites and scripted journeys | Human, AT or owner acceptance |
| Independent release review (S04) | The evidence covers every §3 obligation, with its limits | Acceptance |
| Evidence PR merge (owner) | The release records are on `main` | P15 acceptance |
| Owner acceptance at the exact RC SHA ([p15-owner](work-register.md#p15-owner)) | P15 accepted, with the recorded exceptions, deferrals, fixture and risk decisions and the interim material-state limitation | P16 consistency |
| P15 completion | The roadmap phase closes; **full P16 delivery becomes eligible** (early P16 slices still follow [p16-overlap](work-register.md#p16-overlap)) | Any Phase 17 release-readiness item, including [restore](work-register.md#restore) |

No activation, drill or deployment is part of C22 (A-2). Shared material timeline history stays P16 (ADR 0021 §4.11).

## 9. Prompts

### 9.1 Sonnet: S01

> Implement **P15-C22-S01** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3 and this plan (§1–§7, §9 and §10). Then read the register rows §3 names, the First Campaign guide, the acceptance ledger, `defects.md` and `coverage.md`.
>
> **Gate.** HEAD equals the commit adding this plan and equals origin; the worktree is clean apart from the preserved untracked probe file and `.tmp` directories; no other writer is active.
>
> Do T01–T05 in order, one commit each. **Never change production, migration or portal source.** Characterization tests assert current behavior.
>
> **Environment.** A task-owned loopback PostgreSQL 18 cluster with every database URL explicit. The isolated stack is on ports other than 8000/5173. Never use the owner's servers, the development database or port 5433's project.
>
> Browser artifacts go outside the repository. Push after each commit. Finish with the S01 records commit (a dated §10 subsection) and stop for the independent S01 review. Do not open a PR, merge, deploy or contact the owner's systems.

### 9.2 Independent slice review (S01–S03; S04 as release-review)

> Review **P15-C22-⟨slice⟩** at the records head reported. Verify ancestry and that no executable path changed (§2). Check the slice's content against §3 and §4. Re-run a sample of each evidence kind on your own disposable resources. Confirm that evidence kinds are kept apart (§7.1). Record PASS, PASS WITH VERIFICATION LIMITS or CHANGES REQUIRED with scored findings as a dated §10 subsection, and update the register. Grant no acceptance.

## 10. Records

### 10.1 Planning (Opus, 2026-12-12)

- **Baseline.** `phase15/completion` was at `26a3921b`, clean apart from the untracked probe file and `.tmp`, and equal to origin. It was fast-forwarded to the C21 merge `591a19ba` (C21 plan §12.14).
- **Method.** The inventory in §3 comes from the register's C22 criteria, the 15 attached records, the 50 P15 records and their prerequisites, the acceptance ledger, the defect register, the First Campaign guide, DEVELOPMENT §11.3 and roadmap §15.9.
- **What was not done.** No application suite, browser journey, migration or database access was run for planning.
- **Next eligible action.** S01-T01, from the commit that adds this plan.
