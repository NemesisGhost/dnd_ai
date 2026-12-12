# P15-C22 validation record

**Opened by P15-C22-S01-T03 (Sonnet, 2026-12-12)** under the [C22 plan](p15-c22-release-verification-plan.md). Written for: the slice reviewers and whoever runs S02 to S05.

This record holds C22 candidates, results, findings, reruns and environments. Entries are added, never rewritten. **No product check has been run, and nothing is tested, accepted or deferred.** The [checklist](p15-c22-validation-checklist.md) lists the checks; the [ledger](acceptance-ledger.md#c22-run-candidate-c22-rc1) holds guide-task results.

## 1. Candidate log

| Candidate | Executable commit | Corrects | Changed executable files | Migration head | Rerun set |
|---|---|---|---|---|---|
| **C22-RC1** | `591a19ba4738a17fc29e2ee42d1420b2f99b190c` (the C21 merge) | — (first candidate) | — | `166_self_manageable_conditions` (file `database/migrations/versions/166_self_manageable_conditions.py`; no revision follows it) | — |

### 1.1 The RC1 pin

Checked at `67ca32aa1b7bfeb63792c75f99a018dc38451366` (the S01-T02 commit, equal to `origin/phase15/completion`).

- **Executable paths are unchanged.** `git diff --stat 591a19ba..HEAD` over `src`, `database`, `portal`, `foundry-module`, `scripts`, `Dockerfile`, `compose*.yaml`, `pyproject.toml`, `uv.lock`, `portal/package*.json` and `.github` is empty. `tests` is also unchanged. The plan's path class names `migrations/`; this repository has no such top-level directory, and migrations are under `database/`.
- **The whole tree differs, and that is expected.** Documentation commits change the Git tree:

| Object | RC1 (`591a19ba`) | Checked commit (`67ca32aa`) |
|---|---|---|
| Root tree | `fc892dfb0dfcc292ce50fe1ed8008a4178ee2fa3` | `6f19335dc9ead9e1d69d9ad58a1726f8fe1704b3` |
| `src` | `a1ccc22b7d080601fd86ef7ce774831fcc6bf038` | same |
| `portal` | `c30acf33e11159a747f7fc8e7a25f18303a94f1f` | same |
| `database` | `fd7c4345bef0338bf018af7dd34df7b0313e4de8` | same |
| `tests` | `777765b05a944c69155687f69944fff82be222eb` | same |
| `foundry-module` | `315cd0ac157d55f1cf9ac9c0deb43a5f251a7e3f` | same |
| `scripts` | `fcab788788e680ba7719328c607a68d292374118` | same |

### 1.2 Carried automated evidence

These runs belong to the C21 checkpoint and are carried as RC1's full-suite evidence ([plan section 2.4](p15-c22-release-verification-plan.md#24-full-suite-automated-evidence)). Their job results were read from the GitHub API on 2026-12-12; S01 ran no suite.

| Run | Event | Head | Attempt | Result |
|---|---|---|---|---|
| [48928225132](https://github.com/NemesisGhost/dnd_ai/actions/runs/48928225132) | `pull_request` | `26a3921bab5a65baea7f4214409adf9fdcd7eb55` (pre-merge; tree identical to the merge, [C21 plan §12.14](p15-c21-knowledge-rediscovery-plan.md#1214-merge-verification-and-bookkeeping-opus-2026-12-12)) | 1 | success, 14 of 14 jobs |
| [48933446871](https://github.com/NemesisGhost/dnd_ai/actions/runs/48933446871) | `push` to `main` | `591a19ba4738a17fc29e2ee42d1420b2f99b190c` | 1 | **failure**, 13 of 14: "Portal tests, lint, and build" failed (`WorldsPage.filter.test.tsx` F8, focus, per C21 plan §12.14) |
| same run | | | 2 | success, 14 of 14 jobs |

The F8 failure is on the [watch list](p15-c22-release-verification-plan.md#85-watch-list).

### 1.3 Checks CI omits

Run at `67ca32aa`, range `591a19ba..67ca32aa`, on 2026-12-12.

| Check | Command | Result |
|---|---|---|
| Documentation checker | `uv run python scripts/check_documentation.py` | **passed** (links, operation coverage and table names agree) |
| Lock file | `uv lock --check` | **passed** (54 packages resolved) |
| Whitespace, plain | `git diff --check 591a19ba..HEAD` | **passed** |
| Whitespace, `cr-at-eol` | `git -c core.whitespace=cr-at-eol diff --check 591a19ba..HEAD` | **passed** |

`alembic check` needs a database and runs in S03-T01. The same four checks on the S01 records head are reported in plan section 11.

## 2. Results by checklist row

No rows yet. Each entry names the checklist ID, candidate, exact SHA, evidence kind, persona and environment, result and artifact location.

| Row | Candidate | SHA | Evidence kind | Persona, environment | Result | Artifacts |
|---|---|---|---|---|---|---|
| — | | | | | | |

## 3. Findings log

Format per [plan section 5.1](p15-c22-release-verification-plan.md#51-finding-record). Found in S01 by reading documents against accepted contracts and source; no product behavior was exercised. **No implementation mismatch and no product defect is logged.** Already-known open defects stay in the [defect register](defects.md) and are checklist rows V-DEF-01 to V-DEF-11.

### 3.1 Ambiguities

For each: found in S01-T01, C22-RC1, document review; no reproduction; severity not graded (no demonstrated defect); reruns none. The named checklist parts are `Blocked` on the decision; the rest of each row runs.

| ID | Expected (what is missing) | Sources read | Affected records and rows | Disposition | Remaining uncertainty |
|---|---|---|---|---|---|
| F-C22-001 | Organization status at Now for a future-dated status | DEF-008; register org-clock | org-clock; V-DEF-08, V-BLD-11 | owner question Q-1 | Current behavior not exercised |
| F-C22-002 | Restore reason for a relationship | DEF-DOC-01; entity lifecycle restore contracts (silent for relationships) | restore-reason; V-DEF-10, V-BLD-10 | owner question Q-2 | — |
| F-C22-003 | One-time invitation token recovery and its authorization boundary | DEF-010 (5, Medium, proposed) | invite-token, risk; V-DEF-04 | owner question (not among Q-1 to Q-5) | Recovery design needs the decisions DEF-010 names |
| F-C22-004 | Whether a per-character `canon.edit` deny narrows view tier and inventory | DEF-016 (4, Medium, proposed); access control §3v; ADR 0021 §2.9 | risk, deny-matrix; V-DEF-05, V-REL-03 | owner question (not among Q-1 to Q-5) | S02-T02 may narrow it |
| F-C22-005 | Party travel membership instant and preview mismatch behavior | register travel-policy; DEF-007 follow-up U1 | travel-policy, travel-delivery; V-REL-07, V-RUN-04 | owner question Q-4 | Party travel is known to use the open-end rule; not rerun |
| F-C22-006 | Intended timeline placeholder hover | register hover-case | hover-case; V-REL-05 | owner disposition after S02-T03 | Never reproduced |
| F-C22-007 | Intended GM quest-party availability | register quest-party | quest-party; V-REL-06 | owner disposition after S02-T03 | Never reproduced |
| F-C22-008 | Run Session log handoff, focus, scroll, narrow layout | register run-log; guide H2 settles draft retention only | run-log; V-REL-08 | owner disposition after S02-T03 | Never reproduced |
| F-C22-009 | Whether encounter sync status is readable under `campaign.view` | DEF-009 follow-up; register encounter-refs | encounter-refs; V-ENC-02 | owner disposition | Behavior not exercised |

### 3.2 Documentation defects

| ID | Found | Expected / actual | Severity | Disposition | Remaining uncertainty |
|---|---|---|---|---|---|
| F-C22-010 | S01-T02, C22-RC1, document review | Guide K3 expected a branch campaign's build and state to obey the branch point. ADR 0021 §3.4 and access control §3ac: a branch campaign starts with no mechanical state and reads none from the parent. | Not graded (guide text, no product behavior) | C22 correction, S01-T02 | The application's branch behavior is verified only by earlier slice reviews until V-MNT-03 and V-REL-04 run |
| F-C22-011 | S01-T02, C22-RC1, portal source | Guide K7 and ground rule 1 said the Access UI cannot create a character deny. `portal/src/components/CharacterDenyFields.tsx` (C02 S04) offers it; access control §3v defines the deny. | Not graded (guide text) | C22 correction, S01-T02 | The screen was read in source, not exercised |

### 3.3 Observations that are not findings

- The portal has no screen for control assignment, assign-control delegation, the player profile, authoring delegations, build scope or character portrayal (searched `portal/src` by route path). No accepted source read in S01 requires those screens for C22, so guide tasks L1 to L5 mark the steps API-ONLY. The owner's deferrals and C14's portal follow-ups are recorded at [actor-a](work-register.md#actor-a) and [actor-c](work-register.md#actor-c).
- Guide K1 and K2 and ledger rows 10.* and 31.* already carried the DR-1 amendment before S01; T02 added the source citation only.
- DEF-001, DEF-005 and DEF-006 have implemented fixes whose closure the defect register does not record. They stay open Mediums here.

## 4. Rerun log

| Candidate | Trigger | Scope | Result |
|---|---|---|---|
| — | | | |

Historical reruns of carried evidence are in section 1.2.

## 5. Environment manifest

S01 used no application stack, database or browser.

| Item | S01 (documentation checks) |
|---|---|
| Host | Windows 11; the repository checkout |
| Tools | Python 3.12.13; uv 0.11.32; git 2.53.0.windows.1 |
| Database, API, portal, browser, assistive technology | none started or contacted |

For S02 onwards, record per run: PostgreSQL version and cluster (task-owned, loopback, disposable, every database variable set explicitly), API and portal ports (never 8000 or 5173), portal build, browser and AT versions, fixtures and substitutions (DR-8), and the artifact directory outside the repository ([plan section 7](p15-c22-release-verification-plan.md#7-slices-and-tasks)).
