# P15-C22 validation record

**Opened by P15-C22-S01-T03 (Sonnet, 2026-12-12)** under the [C22 plan](p15-c22-release-verification-plan.md). Written for: the slice reviewers and whoever runs S02 to S05.

This record holds C22 candidates, results, findings, reruns and environments. Entries are added, never rewritten. **At opening, no product check had run. S02 results and the bounded review below now record executed checks; S02 remains incomplete and no release acceptance or deferral is implied.** The [checklist](p15-c22-validation-checklist.md) lists the checks; the [ledger](acceptance-ledger.md#c22-run-candidate-c22-rc1) holds guide-task results.

## 1. Candidate log

| Candidate | Executable commit | Corrects | Changed executable files | Migration head | Rerun set |
|---|---|---|---|---|---|
| **C22-RC1** | `591a19ba4738a17fc29e2ee42d1420b2f99b190c` (the C21 merge) | — (first candidate) | — | `166_self_manageable_conditions` (file `database/migrations/versions/166_self_manageable_conditions.py`; no revision follows it) | — |
| **C22-RC2** | `93595d5e7741277f1edc58d8f4f5544db038bc63` | [F-C22-017](#f-c22-017), [F-C22-018](#f-c22-018) (T05) | `src/dnd_ai/domain/access.py`, `api/access.py`, `api/character_state.py`, `api/movement.py`, `api/character_builds.py`, `api/knowledge.py`, `api/ai_npc.py`, `commands/ai_perspective.py`, `queries/bootstrap.py` | unchanged (`166_self_manageable_conditions`) | V-REL-03, affected database tests; full sharded suite at RC3 |
| **C22-RC3** | `225c1fb971c4873243faa37686b32d21c8f5fa38` | [F-C22-016](#f-c22-016) (T06) | `src/dnd_ai/commands/access_groups.py`, `commands/access_grants.py` | unchanged | V-REL-02, affected database tests; full sharded suite |
| **C22-RC4** | `d63fc73bc6cd5db2e1791e84e1dc7db2040f6e94` | [F-C22-023](#f-c22-023) (T08) | `portal/src/components/CampaignStartupForm.tsx` | unchanged | portal suite, lint, build; M2.a to M2.f |
| **C22-RC5** | `fbb0146221ca8ab512421f8b500efed6453c3922` | [F-C22-024](#f-c22-024) (T09) | `portal/src/components/authoring/feedback.tsx` | unchanged | portal suite, lint, build; M1.a to M1.g |
| **C22-RC6** | `dc6ab38e` | F-C22-026 (T10) | `portal/src/components/AddCharacterRelationship.tsx` and its test | unchanged | portal suite; G2 |
| **C22-RC7** | `779c9233` | F-C22-029 (T11) | `queries/event_authoring.py`, `portal/src/pages/EventPages.tsx`, `types/eventAuthoring.ts`, tests | unchanged | affected tests; I2 |
| **C22-RC8** | `28c1a8c4` | F-C22-030 (T12) | `KnowledgeRoster.tsx`, `KnowledgeClaimPage.tsx`, test | unchanged | affected tests; I6 |
| **C22-RC9** | `b97ae6eb` | F-C22-031 (T13) | `queries/event_authoring.py`, `EventPages.tsx`, tests | unchanged | affected tests; I8 wording |
| **C22-RC10** | `efef0bbb` | — (T13 test) | `tests/database/test_api_event_corrections.py` | unchanged | that file |
| **C22-RC11** | `b29dafd9` | F-C22-032 (T14) | `NpcRuntimePanel.tsx` and its test | unchanged | affected tests; I9 |
| **C22-RC12** | `7a681faa` | F-C22-033 (T15) | session pages, `utils/sessionStatus.ts`, test | unchanged | affected tests; I11 status |
| **C22-RC13** | `82a86dae` | F-C22-035 (T16) | `ReviewPages.tsx` and its test | unchanged | portal suite; J6 |
| **C22-RC14** | `738511bd` | F-C22-038 (T17) | `HomePage.tsx`, `utils/sessionStatus.ts`, test | unchanged | affected portal tests; Home as GM and PLAYER-A; full backend suite |
| **C22-RC15** | `126ede63` | [F-C22-039](#f-c22-039) (T18) | `queries/event_authoring.py`, `portal/src/pages/EventPages.tsx`, tests | unchanged | affected database and portal tests; condition events; T03 event pages |
| **C22-RC16** | `59195587` | [F-C22-040](#f-c22-040) (T19) | `api/local_auth.py`, test | unchanged | affected database tests; V-FEAT-04 |
| **C22-RC17** | `00cf6141` | [F-C22-041](#f-c22-041) (T20) | `portal/src/pages/EncounterPages.tsx`, test | unchanged | affected portal tests; V-PIL-01 |
| **C22-RC18** | `2c5cb865` | [F-C22-042](#f-c22-042) (T21) | `portal/src/components/RelationshipsPanel.tsx`, test | unchanged | affected portal tests; relationship add |
| **C22-RC19** | `044346ef` | none accepted (T22, reverted) | five portal editors and tests ([F-C22-025](#f-c22-025-t22)) | unchanged | portal suite; see the next row |
| **C22-RC20** | `13762d4a` | revert of T22 (T23) | the same five portal editors and tests; `src`, `portal` and `tests` equal RC18 | unchanged | portal suite; save-recovery probes |


**Candidate identity clarification (independent review, 2026-12-13).** The historical label RC10 identifies test-only commit `efef0bbb`, not a new executable candidate under plan §2.2: its `src` and `portal` trees equal RC9 (`b97ae6eb`), and its only change is the event-wording test. Treat RC10 as a test revision of RC9. Later RC11–RC14 identifiers are retained to avoid rewriting existing evidence references; their executable commits remain authoritative. No executable change occurred between RC14 `738511bd` and reviewed head `c23eab19`.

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

### 1.4 Carried results across S02 candidates

| Result | Run at | Carried to | Reason |
|---|---|---|---|
| Full backend suite | RC3 | RC4, RC5 | RC4 and RC5 change portal files only |
| V-FEAT-07, 23 to 29 (M3) | RC3 | RC5 | `WorldsPage` and `CampaignSetupPage` render neither `CampaignStartupForm` nor `SavedRefreshFailedNotice`; `WorldsPage` imports only the unchanged `LifecycleBadge` from `feedback.tsx` |
| V-FEAT-02, 18 to 22 (M2) | RC4 | RC5 | T09 changes no file the settings page renders |
| T03 reproductions | RC3 | RC5 | None of the reproduced pages' behavior under test uses the two changed components. The Run page renders `SavedRefreshFailedNotice` only after a failed read-back, which those reproductions did not produce |

A to K and L results keep the candidate they ran on. They are carried to RC14 because each later correction touches only the page or view it names, and the checks that use it were rerun at that candidate (the rerun set in the candidate log). T17 changes one line of Campaign Home, which was read again as GM and PLAYER-A; T11 and T13 change how event effects are worded, and no earlier result depends on that wording.

`SavedRefreshFailedNotice` is also used by the Run page, campaign settings, archived campaigns and the participant form. Its T09 change has unit evidence there and no scripted recovery journey.

**Review limit on carry (2026-12-13).** The disjoint-file reasons explain why the unchanged Worlds and startup-preference behaviors are plausible, but do not waive plan §2.3's shared-primitive rule. T09 changes a shared retry/focus primitive. M1 and A–K/L were exercised after it; M2, M3 and the T03 reproductions retain their earlier candidate results. Their blanket carry to RC14 is not accepted as satisfying that rule: rerun those earlier scripted selections at the current candidate, or obtain an explicit amendment/disposition, before claiming the shared-change rerun obligation complete. Unit tests and full-suite passes do not substitute for the required scripted evidence. This is a pending verification obligation, not a demonstrated application defect or a reason to stop unrelated validation.

## 2. Results by checklist row

Each entry names the checklist ID, candidate, exact SHA, evidence kind, persona and environment, result and artifact location. `35e410a4` is `35e410a4007e75425cb6666ef2735d1840adf654`; its executable paths equal RC1. A row with no entry is unexecuted. Rows still without an S02 result are listed in [journeys §5](p15-c22-s02-journeys.md#5-not-run).

| Row | Candidate | SHA | Evidence kind | Persona, environment | Result | Artifacts |
|---|---|---|---|---|---|---|
| V-REL-01 | C22-RC1 | `35e410a4` | D | no persona (service and command level); task cluster, [section 5](#5-environment-manifest) | **Passed** for no leak past the branch point; **blocked** for state inherited at the branch point ([F-C22-015](#f-c22-015)) | `tests/database/test_release_branch_state.py` (2 passed); probe P-BRANCH |
| V-REL-02 | C22-RC1 | `35e410a4` | D | no persona (service and command level); task cluster, [section 5](#5-environment-manifest) | **Failed** on five direct commands ([F-C22-016](#f-c22-016)); the route command paths **passed** in both orders | `tests/database/test_release_group_race.py` (9 passed); probe P-DEF017 |
| V-REL-03 | C22-RC1 | `35e410a4` | D | no persona (service and command level); task cluster, [section 5](#5-environment-manifest) | **Failed**: classified, with two mismatches ([F-C22-017](#f-c22-017), [F-C22-018](#f-c22-018)) and unresolved cases | [deny matrix](p15-c22-deny-matrix.md); cited tests: 411 passed, 1 failed in the combined run ([F-C22-021](#f-c22-021); the file passed alone, [rerun log](#4-rerun-log)) |
| V-REL-04 | C22-RC1 | `35e410a4` | D | no persona (service and command level); task cluster, [section 5](#5-environment-manifest) | **Passed** | `test_character_core_campaign_isolation.py` (`test_s3_a_branch_campaign_starts_uninitialized_and_never_sees_a_later_change`), in the cited run |
| V-EVT-02 | C22-RC3 | `225c1fb9` | S | GM and PLAYER-A, isolated stack ([reproductions](p15-c22-s02-reproductions.md#1-environment)) | **Passed**: the blank overview was not reproduced ([§2](p15-c22-s02-reproductions.md#2-event-overview-v-evt-02-event-overview)) | `dnd_ai_evidence_20261212/c22-s02/t03` |
| V-EVT-03 | C22-RC3 | `225c1fb9` | S | GM and PLAYER-A, isolated stack ([reproductions](p15-c22-s02-reproductions.md#1-environment)) | **Partly run**: audience-safe on the seeded events; correction history and real-command explanations unexecuted | `dnd_ai_evidence_20261212/c22-s02/t03` |
| V-REL-05 | C22-RC3 | `225c1fb9` | S | GM and PLAYER-A, isolated stack ([reproductions](p15-c22-s02-reproductions.md#1-environment)) | **Blocked** (F-C22-006): closed selects show no hover change; the open list is unexecuted | `dnd_ai_evidence_20261212/c22-s02/t03` |
| V-REL-06 | C22-RC3 | `225c1fb9` | S | GM and PLAYER-A, isolated stack ([reproductions](p15-c22-s02-reproductions.md#1-environment)) | **Blocked** (F-C22-007): observed, owner disposition needed | `dnd_ai_evidence_20261212/c22-s02/t03` |
| V-REL-08 | C22-RC3 | `225c1fb9` | S | GM and PLAYER-A, isolated stack ([reproductions](p15-c22-s02-reproductions.md#1-environment)) | **Blocked** in part (F-C22-008, F-C22-022): input survives sections; lost on leaving the page | `dnd_ai_evidence_20261212/c22-s02/t03` |
| V-REL-02 | C22-RC3 | `225c1fb9` | D | no persona (service and command level); task cluster | **Passed** after T06, both command paths; the RC1 failure stands | `tests/database/test_release_group_race.py` |
| V-REL-03 | C22-RC3 | `225c1fb9` | D | no persona (service and command level); task cluster | **Partly passed**: the two mismatches are corrected (T05); unresolved cases stay blocked (F-C22-019, F-C22-020, DEF-016) | `tests/database/test_release_deny_matrix.py`; [deny matrix](p15-c22-deny-matrix.md) |
| V-FEAT-01 | C22-RC5 | `fbb01462` | S | GM, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M1.a) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-12 | C22-RC5 | `fbb01462` | S | GM, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M1.b) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-13 | C22-RC5 | `fbb01462` | S | GM, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Failed** at RC4 ([F-C22-024](#f-c22-024)), **passed** at RC5 (M1.c) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-14 | C22-RC5 | `fbb01462` | S | GM, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M1.d) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-15 | C22-RC5 | `fbb01462` | S | GM with a removable editor role, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M1.e), real removal and simulated 403/404 | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-16 | C22-RC5 | `fbb01462` | S | GM, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** for simulated client recovery only (M1.f) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-17 | C22-RC5 | `fbb01462` | S | GM, second account, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M1.g); observation [F-C22-025](#f-c22-025) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-02 | C22-RC4 | `d63fc73b` | S | PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M2.a) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-18 | C22-RC4 | `d63fc73b` | S | PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M2.b) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-19 | C22-RC4 | `d63fc73b` | S | PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M2.c), except the another-screen case, not reachable in a browser | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-20 | C22-RC4 | `d63fc73b` | S | PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M2.d), both orders | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-21 | C22-RC4 | `d63fc73b` | S | PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M2.e) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-22 | C22-RC4 | `d63fc73b` | S | PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Failed** at RC3 ([F-C22-023](#f-c22-023)), **passed** at RC4 (M2.f) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-07 | C22-RC3 | `225c1fb9` | S | OBSERVER, ADMIN, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M3); paging cursor, 403, 404 and 401 simulated | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-23 | C22-RC3 | `225c1fb9` | S | OBSERVER, ADMIN, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M3); paging cursor, 403, 404 and 401 simulated | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-24 | C22-RC3 | `225c1fb9` | S | OBSERVER, ADMIN, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M3); paging cursor, 403, 404 and 401 simulated | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-25 | C22-RC3 | `225c1fb9` | S | OBSERVER, ADMIN, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M3); paging cursor, 403, 404 and 401 simulated | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-26 | C22-RC3 | `225c1fb9` | S | OBSERVER, ADMIN, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M3); paging cursor, 403, 404 and 401 simulated | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-27 | C22-RC3 | `225c1fb9` | S | OBSERVER, ADMIN, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M3); paging cursor, 403, 404 and 401 simulated | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-28 | C22-RC3 | `225c1fb9` | S | OBSERVER, ADMIN, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M3); paging cursor, 403, 404 and 401 simulated | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-FEAT-29 | C22-RC3 | `225c1fb9` | S | OBSERVER, ADMIN, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (M3); paging cursor, 403, 404 and 401 simulated | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-ACC-04 | C22-RC5 | `fbb01462` | S | PLAYER-A, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** for the detail read: 200 before the leave time, 404 from it. Other reads in the row were not exercised here | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-CTL-01 | C22-RC5 | `fbb01462` | D (HTTP) | GM, PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L1) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-CTL-02 | C22-RC5 | `fbb01462` | D (HTTP) | GM, PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L1) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-CTL-03 | C22-RC5 | `fbb01462` | D (HTTP) | GM, PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L1) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-CTL-04 | C22-RC5 | `fbb01462` | D (HTTP) | GM, assistant GM, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L2) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-CTL-05 | C22-RC5 | `fbb01462` | D (HTTP) | PLAYER-A, PLAYER-B, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L3) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-AUT-01 | C22-RC5 | `fbb01462` | D (HTTP) | GM, delegate, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L4) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-AUT-02 | C22-RC5 | `fbb01462` | D (HTTP) | GM, delegate, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L4) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-AUT-03 | C22-RC13 | `82a86dae` | D (HTTP), S | ADMIN, GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L5). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-AUT-04 | C22-RC13 | `82a86dae` | D (HTTP), S | ADMIN, GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L5). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-AUT-05 | C22-RC13 | `82a86dae` | D (HTTP) | ADMIN, GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L5). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MEC-01 | C22-RC13 | `82a86dae` | D (HTTP), S | ADMIN, GM, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L6). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MEC-02 | C22-RC13 | `82a86dae` | D (HTTP), S | ADMIN, GM, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L6). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MEC-08 | C22-RC13 | `82a86dae` | D (HTTP) | ADMIN, GM, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed for what exists: no seeding or copy operation is exposed; no dedicated test asserts it** (L6). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MEC-03 | C22-RC13 | `82a86dae` | S | PLAYER-A, GM, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L7). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MEC-04 | C22-RC5 | `fbb01462` | S | PLAYER-A, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L8) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-MEC-05 | C22-RC5 | `fbb01462` | S | PLAYER-A, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L8) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-MEC-06 | C22-RC14 | `738511bd` | S | PLAYER-A, GM, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L9). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MEC-07 | C22-RC14 | `738511bd` | S | PLAYER-A, GM, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L7 and L9). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-ACC-01 | C22-RC5 | `fbb01462` | S | PLAYER-A, GM, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L10) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-ACC-02 | C22-RC5 | `fbb01462` | S | PLAYER-A, GM, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L10) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-EVT-01 | C22-RC13 | `82a86dae` | D (HTTP), S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#36-section-l-completion)) | **Passed** (L11). Partly run at RC5 | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-KNW-01 | C22-RC5 | `fbb01462` | S | GM, player, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L12) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-KNW-02 | C22-RC5 | `fbb01462` | S | GM, player, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L12) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-KNW-03 | C22-RC5 | `fbb01462` | S | GM, player, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L12) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-KNW-04 | C22-RC5 | `fbb01462` | S | GM, player, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L12) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-KNW-05 | C22-RC5 | `fbb01462` | S | GM, player, isolated stack ([journeys](p15-c22-s02-journeys.md#1-environment)) | **Passed** (L12) | `dnd_ai_evidence_20261212/c22-s02/t04` |
| V-SET-01 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (A1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-02 | C22-RC5 | `fbb01462` | S | signed out, ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (A2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-03 | C22-RC5 | `fbb01462` | S | disabled account, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (A3) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-04 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (B1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-05 | C22-RC5 | `fbb01462` | S | GM, PLAYER-A, PLAYER-B, OBSERVER, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (B2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-06 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (C1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-07 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (C2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-08 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (C3) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-09 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (C4) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-10 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (D1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-11 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (D2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-12 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (E1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-13 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (E2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-14 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (E3) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-15 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (E4) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-16 | C22-RC5 | `fbb01462` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (E5) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-17 | C22-RC5 | `fbb01462` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (E6) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-SET-18 | C22-RC5 | `fbb01462` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (E7) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-01 | C22-RC5 | `fbb01462` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (F1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-02 | C22-RC5 | `fbb01462` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed except archive-parent step (Blocked)** (F2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-03 | C22-RC5 | `fbb01462` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (F3) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-04 | C22-RC5 | `fbb01462` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (F4) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-05 | C22-RC5 | `fbb01462` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (G1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-06 | C22-RC6 | `dc6ab38e` | S | ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Failed at RC5, passed at RC6** (G2); [F-C22-026](#f-c22-026) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-07 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (G3) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-08 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (G4) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-09 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, OBSERVER, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (G5) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-10 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed except restore-reason step (Blocked, Q-2)** (G6) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-11 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (G7) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-12 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-13 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-14 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H3) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-15 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H4); [F-C22-028](#f-c22-028) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-16 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H5) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-17 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H6) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-18 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H7) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-19 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H8) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-20 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H9) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-21 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H10) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-BLD-22 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (H11); [F-C22-028](#f-c22-028) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-01 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (I1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-02 | C22-RC7 | `779c9233` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Failed at RC6, passed at RC7** (I2); [F-C22-029](#f-c22-029) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-03 | C22-RC7 | `779c9233` | S | GM, PLAYER-A, OBSERVER, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (I3) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-04 | C22-RC7 | `779c9233` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (I4) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-05 | C22-RC7 | `779c9233` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (I5) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-06 | C22-RC8 | `28c1a8c4` | S | GM, PLAYER-A, PLAYER-B, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed (steps 1–3 at RC7, 4–6 at RC8)** (I6); [F-C22-030](#f-c22-030) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-07 | C22-RC8 | `28c1a8c4` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (I7) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-08 | C22-RC9 | `b97ae6eb` | S | GM, PLAYER-A, PLAYER-B, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed (steps at RC8, event wording at RC9)** (I8); [F-C22-031](#f-c22-031) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-09 | C22-RC11 | `b29dafd9` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed; tracked-resource step Blocked** (I9); [F-C22-032](#f-c22-032) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-10 | C22-RC11 | `b29dafd9` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (I10) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-RUN-11 | C22-RC12 | `7a681faa` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed (walk at RC11, status at RC12)** (I11); [F-C22-033](#f-c22-033) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-01 | C22-RC12 | `7a681faa` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (J1) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-02 | C22-RC12 | `7a681faa` | S | PLAYER-A, PLAYER-B, OBSERVER, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (J2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-03 | C22-RC12 | `7a681faa` | S | PLAYER-A, PLAYER-B, OBSERVER, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (J3) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-04 | C22-RC12 | `7a681faa` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (J4) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-05 | C22-RC12 | `7a681faa` | S | ADMIN (guide says GM), PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed with a substitution** (J5); [F-C22-034](#f-c22-034) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-06 | C22-RC13 | `82a86dae` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Failed at RC12, passed at RC13** (J6); [F-C22-035](#f-c22-035) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-07 | C22-RC13 | `82a86dae` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed except replacement link (Blocked)** (J7); [F-C22-036](#f-c22-036) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-08 | C22-RC13 | `82a86dae` | S | PLAYER-A, PLAYER-B, OBSERVER, ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (J8) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REV-09 | C22-RC13 | `82a86dae` | S | PLAYER-A, OBSERVER, signed out, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (J9) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MNT-01 | C22-RC13 | `82a86dae` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed except replacement link (Blocked)** (K1); [F-C22-036](#f-c22-036) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MNT-02 | C22-RC13 | `82a86dae` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (K2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MNT-03 | C22-RC13 | `82a86dae` | S | ADMIN, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Failed for inherited events; other checks passed** (K3); [F-C22-037](#f-c22-037) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MNT-04 | C22-RC13 | `82a86dae` | S | ADMIN, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (K4) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MNT-05 | C22-RC13 | `82a86dae` | S | GM, ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (K5) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MNT-06 | C22-RC13 | `82a86dae` | S | GM, ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (K6) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MNT-07 | C22-RC13 | `82a86dae` | S | GM, ADMIN, PLAYER-A, PLAYER-B, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (K7) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-MNT-08 | C22-RC13 | `82a86dae` | S | ADMIN (guide says GM), OBSERVER, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed with a substitution** (K8); [F-C22-034](#f-c22-034) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-ACC-03 | C22-RC13 | `82a86dae` | S | GM, ADMIN, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (K6) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REL-04 | C22-RC13 | `82a86dae` | S | ADMIN, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed for mechanical state** (K3); [F-C22-037](#f-c22-037) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-REL-08 | C22-RC6 | `dc6ab38e` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Partly passed: unsaved input survives section changes; handoff, focus and layout Blocked (F-C22-008)** (H2) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-DEF-06 | C22-RC13 | `82a86dae` | S | GM, ADMIN, PLAYER-A, PLAYER-B, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (K7) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-DEF-10 | C22-RC6 | `dc6ab38e` | S | GM, PLAYER-A, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Blocked (Q-2)** (G6) | `dnd_ai_evidence_20261212/c22-s02/ak` |
| V-PUB-01 | C22-RC15 | `126ede63` | S | GM, OBSERVER, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: without a revelation the character is unavailable, including on direct entry; after one, only the released public fields; removal takes them away | `dnd_ai_evidence_20261212/c22-s02/rr`, 001a to 016a |
| V-PUB-02 | C22-RC15 | `126ede63` | S | GM, OBSERVER, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: public, summary, public, unavailable; no source label or hidden-source count shown to the observer | `dnd_ai_evidence_20261212/c22-s02/rr`, 009a, 010a |
| V-PUB-03 | C22-RC15 | `126ede63` | S | GM, second GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: a save keeps a draft; a release creates a numbered version and no revelation; edit and release refusals are separate | `dnd_ai_evidence_20261212/c22-s02/rr`, 004a to 006a, 011a, 015a |
| V-PUB-04 | C22-RC15 | `126ede63` | S | GM, second GM, OBSERVER, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: a stale form after lost delegation is refused and keeps the typed reason; other sources survive a revocation | `dnd_ai_evidence_20261212/c22-s02/rr`, 008a, 013a to 015a |
| V-PUB-05 | C22-RC15 | `126ede63` | S | GM, second GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: owner to GM only; the delegate cannot delegate; ends with the bound role and does not return with it | `dnd_ai_evidence_20261212/c22-s02/rr`, 012a to 014a |
| V-PUB-06 | C22-RC15 | `126ede63` | S | GM, OBSERVER, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: a view deny blocks a revealed observer and the owner; an edit deny blocks drafting only and release still works | `dnd_ai_evidence_20261212/c22-s02/rr`, 015a |
| V-FEAT-03 | C22-RC15 | `126ede63` | S | ADMIN, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: list state retained; the activation link's secret is in neither the address, storage, history nor cookies and is not shown again | `dnd_ai_evidence_20261212/c22-s02/rr`, 017a to 020a |
| V-FEAT-04 | C22-RC16 | `59195587` | S | ADMIN, second account, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Failed** at RC15 with the in-app Administrator grant on ([F-C22-040](#f-c22-040)), **passed** at RC16: partial results stated, self-role loss handled, last-administrator removal refused | `dnd_ai_evidence_20261212/c22-s02/rr`, 021a to 027a |
| V-FEAT-05 | C22-RC16 | `59195587` | S | GM, second account, OBSERVER, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: panels follow current permission; an unknown and a disabled login give one message; typing sends nothing | `dnd_ai_evidence_20261212/c22-s02/rr`, 028a to 034a |
| V-FEAT-06 | C22-RC16 | `59195587` | S | GM, second account, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: the last owner cannot be removed; a lost response is stated as unknown and retried with the same key; a confirmed transfer is not sent again. [Observation](#315-s02-completion-pass-sonnet-2026-12-13) | `dnd_ai_evidence_20261212/c22-s02/rr`, 034a to 036a |
| V-FEAT-08 | C22-RC16 | `59195587` | S | GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: planned start by default, stable across ties; the user's sort is respected and remembered | `dnd_ai_evidence_20261212/c22-s02/rr`, 037a, 038a |
| V-FEAT-09 | C22-RC16 | `59195587` | S | GM, PLAYER-A, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: draft and denied places absent from items, counts and paging; keyboard paging; area scalars save and read back. Screen-reader and zoom checks are S04 | `dnd_ai_evidence_20261212/c22-s02/rr`, 039a to 053a |
| V-FEAT-10 | C22-RC16 | `59195587` | S | GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: recording a time leaves the clock unchanged; dirty close asks; focus returns | `dnd_ai_evidence_20261212/c22-s02/rr`, 054a to 057a |
| V-FEAT-11 | C22-RC16 | `59195587` | S | GM, PLAYER-A, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: cancel writes nothing; management and disclosure are separate; history separates confirmed changes from rewards not applied | `dnd_ai_evidence_20261212/c22-s02/rr`, 058a to 064a |
| V-EVT-04 | C22-RC16 | `59195587` | S | GM, PLAYER-A, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: build label for full-tier readers, otherwise "build changed"; an undiscovered character unnamed; the correction reason shown to the editor only | `dnd_ai_evidence_20261212/c22-s02/rr`, 065a to 071a |
| V-ENC-01 | C22-RC16 | `59195587` | D (HTTP), S | GM, PLAYER-A, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: members get started encounters only, without GM prose, hidden participants or preparation. Members have no portal encounter page | `dnd_ai_evidence_20261212/c22-s02/rr`, 072a, 073a |
| V-DEF-09 | C22-RC16 | `59195587` | D (HTTP), S | GM, PLAYER-A, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**, as V-ENC-01 | `dnd_ai_evidence_20261212/c22-s02/rr`, 072a, 073a |
| V-ENC-02 | C22-RC16 | `59195587` | D | no persona (database tests), completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed** for non-disclosure of a hidden encounter id in character detail; **disposition open** (F-C22-009): whether sync state by encounter id is member-readable | `dnd_ai_evidence_20261212/c22-s02/rr`, `db_enc02.log` |
| V-ENC-03 | C22-RC16 | `59195587` | S | GM, PLAYER-A, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Recorded** as the known limitation: a published dungeon area no party has discovered is readable by the player; a draft one is not | `dnd_ai_evidence_20261212/c22-s02/rr`, 074a |
| V-PIL-01 | C22-RC17 | `00cf6141` | S | GM, second GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Failed** at RC16 ([F-C22-041](#f-c22-041)), **passed** at RC17: safe receipt, no data kept, focus on the heading | `dnd_ai_evidence_20261212/c22-s02/rr`, 075a to 078a |
| V-PIL-02 | C22-RC18 | `2c5cb865` | S | GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: one write, saved-but-behind notice, recovery by reads only, for an item operation and a definition edit. Edit-and-return forms show the page's load error until reads work, then announce ([note](#315-s02-completion-pass-sonnet-2026-12-13)) | `dnd_ai_evidence_20261212/c22-s02/rr`, 119a to 128a |
| V-PIL-03 | C22-RC16 | `59195587` | S | GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed** for the scripted part (dirty close, focus return, receipt, fresh picker). The human part is S04 | `dnd_ai_evidence_20261212/c22-s02/rr`, 055a to 057a |
| V-DEF-01 | C22-RC18 | `2c5cb865` | S | GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed** for the 26 inventory operations, probed once each at RC17 and RC18, and the item and claim cases: one write, saved-but-behind notice, no premature done, recovery by read. Other variants of those commands were not probed. One operation failed at RC17 ([F-C22-042](#f-c22-042)) | `dnd_ai_evidence_20261212/c22-s02/rr`, 079a to 132a |
| V-DEF-02 | C22-RC18 | `2c5cb865` | S | GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: three saves with failed reads each show their own notice; row versions advance with distinct keys | `dnd_ai_evidence_20261212/c22-s02/rr`, 130a, 131a |
| V-DEF-03 | C22-RC18 | `2c5cb865` | S | GM, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: the editor is kept with its draft; Save held while the authoring read is outstanding; a detail-only failure leaves Save enabled (PD-1) | `dnd_ai_evidence_20261212/c22-s02/rr`, 130a, 131a |
| V-DEF-04 | C22-RC19 | `044346ef` | S | ADMIN, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Behavior recorded**; the recovery question stays **Blocked** (F-C22-003). [Observed](#315-s02-completion-pass-sonnet-2026-12-13) | `dnd_ai_evidence_20261212/c22-s02/rr`, 160a to 162a |
| V-DEF-07 | C22-RC19 | `044346ef` | S | GM, PLAYER-A, completion-pass instance ([journeys 3.7](p15-c22-s02-journeys.md#37-completion-pass-rows-outside-the-guide-tasks)) | **Passed**: a future join is not current; the clock reaching it makes it current; the end excludes at its time. Unset clock and branch inheritance are D evidence only | `dnd_ai_evidence_20261212/c22-s02/rr`, 153a to 159a |
| V-DEF-05 | C22-RC20 | `13762d4a` | D | not run | **Blocked** (F-C22-004) | [deny matrix](p15-c22-deny-matrix.md) |
| V-DEF-08 | C22-RC20 | `13762d4a` | D, S | not run | **Blocked** (Q-1) | none |
| V-GATE-03 | C22-RC20 | `13762d4a` | S, H | not run | **Unexecuted**: defined at the final head; the human part is S04 and Q-5 | none |
| V-GATE-07 | C22-RC20 | `13762d4a` | S | no persona (records) | **Substitutions recorded** ([journeys 2](p15-c22-s02-journeys.md#2-substitutions-dr-8)) and reruns run; **equivalence is the owner's decision** | this record |

## 3. Findings log

Format per [plan section 5.1](p15-c22-release-verification-plan.md#51-finding-record). Found in S01 by reading documents against accepted contracts and source; no product behavior was exercised. **No implementation mismatch and no product defect is logged.** Already-known open defects stay in the [defect register](defects.md) and are checklist rows V-DEF-01 to V-DEF-11.

### 3.1 Ambiguities

For each: found in S01-T01, C22-RC1, document review; no reproduction; severity not graded (no demonstrated defect); reruns none. The named checklist parts are `Blocked` on the decision; the rest of each row runs.

| ID | Expected (what is missing) | Sources read | Affected records and rows | Disposition | Remaining uncertainty |
|---|---|---|---|---|---|
| F-C22-001 | Organization status at Now for a future-dated status | DEF-008; register org-clock | org-clock; V-DEF-08, V-BLD-11 | owner question Q-1 | Current behavior not exercised |
| F-C22-002 | Restore reason for a relationship | DEF-DOC-01; entity lifecycle restore contracts (silent for relationships) | restore-reason; V-DEF-10, V-BLD-10 | owner question Q-2 | — |
| F-C22-003 | Issuer recovery, duplicate handling and revoke/reissue after a lost invitation response or panel. (Wording narrowed 2026-12-12 under F-C22-014; it first also named the authorization boundary, which access control §3m already settles.) | DEF-010 (5, Medium, proposed) | invite-token, risk; V-DEF-04 | owner question (not among Q-1 to Q-5) | Recovery design needs the decisions DEF-010 names |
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
| F-C22-012 | S01 independent review, C22-RC1 `591a19ba4738a17fc29e2ee42d1420b2f99b190c`, document review | The C06 plan §3.2 and cases F2–F13 require more than an active-plus-archived union: campaign-visible-world deduplication and link, address/legacy-address behavior, Back/Forward, focus and announcement, stale-read handling, empty/error states, first-100 messaging and campaign-picker eligibility. V-FEAT-07 names only the union and campaign-visible worlds, cites only the register criterion, and omits those checks. | 6/10 Medium (test coverage: exposure 2, consequence 1, additional evidence 3; it is the first checklist mapping to the specific C06 contract cases) | Bounded C22 documentation correction in S01; retain the accepted contract and add traceable checks. Do not start S02 until corrected and independently re-reviewed. | C06's earlier implementation evidence and run `48933446871` do not establish the omitted release checks; run 1 failed F8 focus and run 2 passed, with cause unknown. |
| F-C22-013 | S01 independent review, C22-RC1, document review | V-FEAT-01/02 reduce C03-S01/S02 acceptance to a few summary outcomes. They omit distinct recovery/state-safety cases including authoring-vs-detail read failure and read-only retry, save gating/newer draft preservation, stale confirmation callbacks, account change and access loss. C03 plan §6 has explicit A/B cases; the C22 checklist does not map them, and FEAT-01/02 give only `S02-T04`, not a guide/companion case for reproducing the scripted failure/recovery journey. | 6/10 Medium (test coverage: exposure 2, consequence 2, additional evidence 2; several plan acceptance decisions have no explicit release check) | Bounded C22 documentation correction in S01; add precise links to retained cases and an executable scripted journey or narrow the evidence kind only where plan scope permits. Do not begin S02 until corrected and independently re-reviewed. | Companion RC-04–08 provide relevant read-recovery steps for claims; no cited route currently operationalizes the C03-S02 stale-user/access-loss cases. The documented unit/API plans do not substitute for scripted evidence required by the row. |
| F-C22-014 | S01 independent review, C22-RC1, document review | V-DEF-04 and ambiguity F-C22-003 say there is no accepted invitation authorization boundary. Access control §3m already states the bearer-token redemption contract and says `invited_email` is not identity proof. Only issuer handling after a lost response (recovery, duplicate, revoke/reissue) remains unresolved. | 4/10 Low (scope/traceability: exposure 1, consequence 1, additional evidence 2; removing a false open-policy claim clarifies one existing check) | Bounded S01 documentation correction: retain the recovery question, mark the accepted redemption boundary settled, and keep any block confined to V-DEF-04's recovery behavior. | Does not settle how an issuer should recover after a lost response; that remains an owner decision. |

### 3.3 Independent review observations

- The nine ambiguity entries were checked against the current accepted contracts. F-C22-001, -002, -005, -006, -007, -008 and -009 remain scoped to their named checks. F-C22-004 concerns the unresolved read-tier/inventory effect of a per-character `canon.edit` deny; it does not change the accepted separation between a whole-character `campaign.view` deny and operation-specific write denial (ADR 0021 §2.9; access control §3v). No new visibility rule is proposed.
- F-C22-003's acceptance authorization boundary is already stated in access control §3m: the invitation token is a bearer credential, the invited-email label is not identity proof, and the raw token is exposed once. The open issue is the issuer's recovery/duplicate/revoke-and-reissue handling after a lost response (DEF-010), not who may redeem an available valid token. Keep the question and V-DEF-04 limited to that lost-response recovery; it blocks no other validation.
- V-DEF-04 currently describes both recovery and authorization as unsettled; F-C22-014 records this scope correction. It does not close the lost-response owner question.
- The L1–L5 API-only routes and methods exist in the API catalog and match their stated authority and personas. Their setup and expected observations are feasible on the C22 task-owned disposable loopback stack; the governing plan and environment prohibit the owner's servers and databases. No accepted release contract promises a portal surface for those features, so API-only is not a defect. Their API steps must be executed against the cited route contracts, without inferring a portal workflow.
- K3 correctly states the current P15 branch-campaign initialization rule (no mechanical state is read from the parent; lineage seeding remains refused under ADR 0021 §§3.4, 3.6). It does not claim that P15 delivers shared material history: ADR 0021 §4.11 keeps that requirement in P16 and V-MEC-09 records the interim P15 limitation. K7's Access UI path is supported by `CharacterDenyFields.tsx` and access control §3v. Neither correction rewrites the accepted requirement to match implementation.
- Impact sets are responsibility-based declarations, not a proven dependency graph. V-FEAT-07's set (`api:worlds; ui:WorldsPage`) is not conservative for the complete C06 obligation because its planned picker-eligibility check exercises CampaignSetupPage and related choices. The omitted behavior must be added to the checklist; for later carry-forward, rerun the affected C06 checks whenever shared choice/picker code changes unless the set is expanded and justified. Where any other change-to-row relationship is uncertain, rerun the affected check rather than carry evidence by assumption.
- The targeted C03-S01/S02 plan comparison also found F-C22-013: checklist rows V-FEAT-01/02 do not retain enough traceability to the accepted recovery variants or specify the scripted journey for those variants. The companion read-recovery cases help for C03-S01, but do not cover C03-S02's account/access-state reconciliation. This is a checklist/documentation issue, not evidence of a product defect.

### 3.4 Candidate and evidence review

- RC1's executable baseline is the C21 merge `591a19ba4738a17fc29e2ee42d1420b2f99b190c` (tree `fc892dfb0dfcc292ce50fe1ed8008a4178ee2fa3`); the reviewed records head `3d2553b77b060fc8e133c27370a8c25b28b09408` has tree `c3bebae260d7279d19f9246c256ff076879bf0ee`. `git diff --quiet 591a19ba..3d2553b7 -- src tests database docker scripts pyproject.toml uv.lock package.json package-lock.json portal .github` passed: executable content is unchanged. The later task and records commits are documentation-only and do not change RC1's executable tree.
- The carried CI records remain historical C21 evidence, not C22 product validation: `48928225132` is the pre-merge PR run on `26a3921bab5a65baea7f4214409adf9fdcd7eb55` (tree identical to C21 merge `591a19ba`), 14/14 passed. `48933446871` is the post-merge `push` run on C21 merge SHA `591a19ba`: attempt 1 failed 13/14 at WorldsPage filter F8 focus; attempt 2 passed 14/14. The cause of attempt 1 remains unknown. The synthetic merge SHA is not substituted for either PR or merge head. No C22 validation is claimed.
- Every one of the 169 checklist IDs is unique and every C22 ledger row remains `Unexecuted`, with evidence kinds separate. Historical evidence remains labeled historical.

### 3.5 Review disposition

**S01: CHANGES REQUIRED.** F-C22-012 and F-C22-013 are Medium checklist completeness/traceability defects against explicit accepted C06 and C03 plan contracts; F-C22-014 is a Low ambiguity-scope correction. Keep the checklist and guide unchanged during this review. The next eligible action is a bounded S01 documentation correction for these findings, followed by focused independent re-review of S01. S02 validation is not yet eligible. No product validation, database, migration, portal journey or suite was run in this review.

### 3.6 Observations that are not findings

- The portal has no screen for control assignment, assign-control delegation, the player profile, authoring delegations, build scope or character portrayal (searched `portal/src` by route path). No accepted source read in S01 requires those screens for C22, so guide tasks L1 to L5 mark the steps API-ONLY. The owner's deferrals and C14's portal follow-ups are recorded at [actor-a](work-register.md#actor-a) and [actor-c](work-register.md#actor-c).
- Guide K1 and K2 and ledger rows 10.* and 31.* already carried the DR-1 amendment before S01; T02 added the source citation only.
- DEF-001, DEF-005 and DEF-006 have implemented fixes whose closure the defect register does not record. They stay open Mediums here.

### 3.7 Corrections to F-C22-012, F-C22-013 and F-C22-014 (Sonnet, 2026-12-12)

Correction commit `32588e1644dddf28b14e23cd97ce89266ff62de0`. **All three are corrected and await independent re-review. None is closed, and S01 is not passed.** Original grades (6, 6 and 4) and the review text above are unchanged.

| Finding | Correction |
|---|---|
| F-C22-012 | V-FEAT-07 narrowed to the core run; V-FEAT-23 to V-FEAT-29 cover deduplication, address and Back/Forward, focus and announcement, stale reads, states, the first-100 notice and picker eligibility, from C06 plan §3.2, F1–F14 and C06-1. Impact set now includes the picker paths. Runnable as guide task M3. |
| F-C22-013 | V-FEAT-01 and 02 narrowed to their core runs; V-FEAT-12 to V-FEAT-22 cover C03-S01 A and B cases with R1 and R2, and C03-S02 A cases with S02-R1 and F-S02-1. Runnable as guide tasks M1 and M2. Hook-only cases (C03-S01 B10, B14, B15, A13, A14; C03-S02 A3) stay automated (J). |
| F-C22-014 | V-DEF-04 and F-C22-003 state that redemption is bearer-token based (access control §3m); only issuer recovery, duplicate handling and revoke/reissue after a lost response are open. |

Guide tasks M1 to M3 have 21 steps, each with one checklist row and one `Unexecuted` ledger row. No step has been run, so their feasibility is from document and plan reading: the party-recheck setup (M1.f) and the role changes used to obtain a real 403 or 404 (M1.e) are the likeliest to need adjustment when first executed.

### 3.8 Independent re-review of F-C22-012/013/014 (Codex, 2026-12-12)

**Reviewed range:** baseline `ac83dc007bf24bcc1ff6c4cbeae19d56f52f23d7`, correction `32588e1644dddf28b14e23cd97ce89266ff62de0`, records head `dcfe10d3742c6558a1652a9e008c8330c6e42daa`. All are in order on `phase15/completion`; the branch was at the records head and tracked origin with zero ahead/behind. At review start, the worktree contained an uncommitted draft of this §3.8 entry; I preserved and completed it. No unrelated files were present or changed.

- **F-C22-012 — RESOLVED.** V-FEAT-07 and V-FEAT-23–29 map the accepted C06 F1–F14 behaviors to explicit expected outcomes. M3.a–h provide corresponding executable steps for union/campaign visibility, deduplication, address and Back/Forward, focus and announcements, stale reads, empty/failed states, first-100 messaging, and both pickers. The rows' impact sets name WorldsPage, CampaignSetupPage, HierarchyContextPanel and the related choices/utilities, so the picker checks are represented. No C06 requirement is closed by citation alone.
- **F-C22-013 — NOT RESOLVED; remains 6/10 Medium.** V-FEAT-01/02 and V-FEAT-12–22 provide substantive C03 coverage. The mapped cases cover distinct read-back failures and holds, read-only retry, newer drafts, per-user/session/access changes, and hook-level cases clearly labeled J-only. However, M1.f cannot exercise the stated real party-revocation path as written: its persona is a GM with `canon.edit`, and `resolve_knowledge_response` deliberately uses the canonical projection for that caller without applying `resolve_member_knowledge_perspective`. The `character_id`/`party_id` therefore do not make the detail request depend on Mara's party membership. Ending that membership alone will not produce the party-scoped 404 or trigger the page's bootstrap recheck. The smallest correction is to label M1.f as a **simulated client-recovery** check: change the party membership, explicitly fulfill the detail request as 404, and verify the client recheck/address cleanup. Keep that evidence separate from any real authorization/access-loss check; the simulated 404 proves client recovery only, not server authorization or end-to-end access loss. M1.e is feasible for real status evidence if the GM's `canon.edit` role is removed while campaign viewing is retained (for example, retain a Player role): the authoring GET then lacks `canon.edit`, and an unpublished direct detail GET is hidden/not-found. Removing only world `world.canon.read_private` refuses authoring but does not revoke the canonical detail read while `canon.edit` remains. For every real-boundary row, preserve the actual request and response; simulated responses remain UI-only.
- **Additional F-C22-013 traceability gap:** V-FEAT-16/17 impact sets omit `CampaignKnowledgeDetailPage`, which owns party-revocation address cleanup, perspective synchronization and the detail-route handoff. Add that path and directly changed session/route dependencies to the declared impact set, or require reruns for affected checks when those files change. The current sets do not prove independence.
- **C03 late response:** M2.d covers confirmation of A while B's PUT is pending, and the accepted C03-S02 A4 J test separately covers its hook-level case. M2.d does not script A4's distinct order: start Check for X and hold its read, confirm newer save Y, then release X's late check result. Since V-FEAT-20 declares both J and S evidence, add that ordering to M2.d if the scripted evidence is intended to cover that part; otherwise explicitly scope the step's S evidence to the other overlap order. Do not count the A4 unit test as scripted or browser evidence.
- **F-C22-014 — RESOLVED.** V-DEF-04 and F-C22-003 now state the accepted bearer-token redemption rule and limit the unresolved question to issuer recovery, duplicate handling, and revoke/reissue after a lost response. They do not decide a recovery policy.
- **Traceability/evidence:** the checklist has 187 unique IDs, with 29 FEAT rows. M1–M3 contain 21 guide steps, each mapping one-to-one to a checklist row and ledger row. All 101 rows in the C22 RC1 run section of the acceptance ledger remain `Unexecuted`, with J/D/S/H/A columns separate. The earlier draft count of 108 was incorrect; the ledger C22 run section contains 101 rows. Executable paths and tests are unchanged from RC1 `591a19ba4738a17fc29e2ee42d1420b2f99b190c`. Impact sets remain judgment-based; rerun affected checks where dependency is uncertain.
- **Disposition:** F-C22-012 and F-C22-014 are resolved. F-C22-013 remains open at its original 6/10 Medium grade because the M1.f real-boundary setup is not valid as described, its impact sets omit an affected page, and the M2.d scripted evidence does not cover the second A4 ordering while V-FEAT-20 declares both J and S. Overall S01 remains **CHANGES REQUIRED**. No product validation, browser journey, suite, database, migration or CI run was done. S02 validation is ineligible until the bounded documentation correction is made and focused independent re-review confirms it; the accepted S02 checks do not need to wait for unrelated owner questions.

### 3.9 Remaining F-C22-013 correction (Sonnet, 2026-12-12)

Correction commit `1e0b99c01f6b8906638a01e613035aa65598fcac`. **F-C22-013 is corrected and ready for focused re-review. It is not closed, and S01 is not passed.** The CHANGES REQUIRED verdict and the 6/10 Medium grade in §3.8 are unchanged. F-C22-012 and F-C22-014 stay resolved and were not reopened.

| Point | Correction | Evidence boundary |
|---|---|---|
| M1.f | Labelled simulated client recovery (fulfilled 404). The real party boundary is identified on V-ACC-04: PLAYER-A, current party membership, Knowledge detail 200 then 404. | The simulation shows client recovery only. The named database test asserts the guard on bootstrap and the Knowledge collection, not the detail route, so the detail request is still to be made. No step gives a real party-scoped 404 on the post-save path. |
| M1.e | Remove campaign `canon.edit` (GM role) while the Player role keeps viewing. Expected: detail 404 for the unpublished claim, authoring and lifecycle 403. | Traced from `api/knowledge.py`, `api/knowledge_authoring.py`, `api/entity_lifecycle.py` and `queries/entity_lifecycle.py`; not run. Fulfilled 403/404 variants are recorded separately as simulated. |
| Impact sets | V-FEAT-16 and V-FEAT-17 add `CampaignKnowledgeDetailPage`, with `CharacterPerspectiveContext`, `navigationHolds` and `useSessionBootstrap`. Noted in guide M1 and ledger L-M1g. | Judgments, not dependency analysis. |
| M2.d | Order 2 scripts C03-S02 A4: the check read for X is captured and held, Y is saved and confirmed, then X is released. | Real server answers, scripted timing. The page cancels the check read, so the browser shows cancellation and no overwrite; ignoring a delivered late result stays the A4 unit test (J). |

- **One difference from §3.8.** It states that removing only `world.canon.read_private` does not revoke the canonical detail read while `canon.edit` remains. By the source that holds for a published claim; for an unpublished one the detail is hidden too (`queries/entity_lifecycle.py`, `lifecycle_hidden_entity_ids`). M1.e does not use that variant either way.
- **Also fixed.** M1.f named the address parameters `characterId` and `partyId`; the portal reads `character_id` and `party_id`.
- No step has been run. Every product-validation row remains `Unexecuted`.

### 3.10 Independent re-review of F-C22-013 (Codex, 2026-12-12)

**Reviewed range:** baseline `6b21a149d1700b196e3ef6f2241e7542223a341e`, correction `1e0b99c01f6b8906638a01e613035aa65598fcac`, records head `7dc47dca70ac2d3748032cb5392ef1634405936e`. All are ordered ancestors on `phase15/completion`; HEAD and upstream matched the records head with a clean worktree and no unrelated changes at review start.

- **M1.f simulation boundary: corrected.** The fulfilled 404 is explicitly client-recovery simulation, not server authorization or end-to-end access-loss evidence. The route uses `character_id` and `party_id`, matching the portal query keys. For a GM with `canon.edit`, the detail route deliberately uses the canonical projection, so ending Mara's membership alone does not cause a real 404. The separate V-ACC-04 Player A/Mara detail journey is a valid real-boundary check: Player role supplies campaign viewing, the guide's existing Owner relationship supplies `character.view_knowledge`, the published claim is visible, and `resolve_party_perspective` requires the named party to be associated with the campaign and Mara to be a current member on the effective timeline. The 200 before and fixed 404 after are feasible. The existing database test covers bootstrap and list, not the detail route; the detail check remains `Unexecuted` and must be recorded on V-ACC-04.
- **Remaining M1.f/V-ACC-04 setup gap.** Ending a party membership requires selecting `effective_to_world_time_id`; the portal has no implicit “end now” default. The accepted current-membership interval is half-open `[join, leave)`, and each request judges membership at the campaign's effective clock. M1.f and the V-ACC-04 200-to-404 journey say to end membership but do not specify its effective time. If the selected end is after the current clock, the bootstrap still lists the party and the detail route can still return 200, contradicting the stated expected result. Specify the current effective world-time point for the end, then read at that same clock (or advance to the chosen end before the post-change read). This is the bounded correction still required for F-C22-013.
- **M1.e authorization: corrected setup is feasible.** With the claim unpublished, removing GM's campaign `canon.edit` while retaining Player/campaign viewing and no other role or grant that supplies `canon.edit` yields the documented real outcomes: detail 404 (unpublished item hidden), authoring GET 403 (its `_PrivateRead` requires `canon.edit`), and lifecycle GET 403 (campaign `canon.edit` dependency). The Player role preserves campaign viewing; role removal must be verified in the fixture before relying on these outcomes.
- **Correction to §3.8 source statement (history retained).** The prior claim that removing only `world.canon.read_private` leaves the canonical detail read available while `canon.edit` remains was too broad in the M1.e unpublished-claim context. For a **published** Knowledge item, a GM with `canon.edit` can still read the canonical detail. For an **unpublished** Knowledge item, `lifecycle_hidden_entity_ids` also requires world private-read authority to expose it, so removing that authority hides the detail as 404. The Knowledge authoring GET and its lifecycle GET also require world private-read authority and refuse with 403. The selected M1.e path removes `canon.edit`; it does not rely on this alternate world-authority path. Keep §3.8 unchanged as the historical review and this correction explicit.
- **Impact sets: corrected.** V-FEAT-16/17 include `CampaignKnowledgeDetailPage`, `CharacterPerspectiveContext`, `navigationHolds`, and `useSessionBootstrap` alongside the save/read paths. The guide and ledger name the detail page and its party cleanup, perspective synchronization and route handoff; the checklist carries the full declared paths. These are conservative review judgments, not proven dependency analysis; rerun affected checks when uncertain.
- **M2.d/A4: evidence split is accurate.** The five-step S journey starts with X unconfirmed, holds its check read, confirms newer Y, records that the page cancels X, and verifies Y remains selected/saved; it does not claim a delivered late X answer. The separate A4 J test rejects a late check callback and then independently publishes X to verify that X cannot confirm Y. The source routes both callback outcomes through the same stale-episode guard. This split covers the browser cancellation/Y-persistence behavior and the automated stale-result behavior without claiming cancellation proves stale-callback handling. No journey or test was run in this review; L-M2d remains `Unexecuted`.
- **Disposition:** F-C22-013 remains open at original 6/10 Medium because M1.f and V-ACC-04 do not specify the effective leave time needed to produce the promised session/detail change at the campaign clock. The remainder of the correction is acceptable for documentation readiness. Overall S01 remains **CHANGES REQUIRED**; S02 validation is not eligible until that bounded time setup is documented and independently re-reviewed. No product test, browser journey, database, migration or CI was run. Earlier findings, scores, and dispositions remain historical.


### 3.11 F-C22-013 membership-time setup (Sonnet, 2026-12-12)

Correction commit `3cfdf94cd97287518b9004b78dca52f4c46642d1`. **F-C22-013 is corrected and ready for focused re-review. It is not closed, and S01 is not passed.** The CHANGES REQUIRED verdict and the 6/10 Medium grade in §3.10 are unchanged. No other finding or accepted correction was reopened.

- **Setup added (guide M1, "Membership timing"):** record the current effective world time T; require Mara's join J < T; read positively while the membership includes T; end it with `effective_to_world_time_id` = T; keep the clock at T and read the session again; then the session lists no Lantern-Bearers under Mara and the detail request naming her and that party answers 404.
- **Command rule checked:** `end_party_membership` (`commands/party_members.py`) refuses an end at or before the join, so J < T is required. Restoring Mara at T makes J = T, so a later run first advances the clock.
- **Evidence kept separate:** M1.f remains simulated client recovery (its 404 is fulfilled); V-ACC-04 remains the real authorization journey. Neither has been executed.

### 3.12 Focused re-review of membership timing (Codex, 2026-12-12)

- **Reviewed chain:** baseline `07afa55b150253d96576db2cc3c89446faa6ae16`; correction `3cfdf94cd97287518b9004b78dca52f4c46642d1`; records head `58bb95f11017141852f31c3d5f4030133beb43d7`. Ordered ancestors on `phase15/completion`; HEAD and `origin/phase15/completion` matched the records head at review start. The worktree was clean; unrelated files and scratch directories were preserved.
- **Timing setup confirmed against source:** guide M1 records `current.world_time_id` and `current.display` from `GET …/clock`; the endpoint resolves the campaign timeline's effective clock and represents an unset clock as `current: null`. It explicitly requires J < T, checks the session (and V-ACC-04 detail) positively while the open membership includes T, ends using `effective_to_world_time_id = T`, keeps the effective clock at T, and checks the refreshed session before the detail request. `end_party_membership` rejects an end at or before join. The shared current-membership SQL uses the timeline effective clock with PostgreSQL `[)` period semantics, so leave=T excludes membership at T. Bootstrap derives `authorized_parties` from that same predicate. The detail route receives `character_id` and `party_id` and rechecks membership on its own request.
- **Repeat and client behavior:** restore joins Mara at T, which is current at T because joins are inclusive. The guide explicitly handles a later run where J is T or later by advancing the clock and using a later T, restoring J < T. M1.f's detail 404 remains a fulfilled simulation: its client session refresh is not real server authorization. Its saved write remains completed; the recovery outcome does not issue another POST, and the guide expects the save confirmation once. V-ACC-04 is the separate real 200-to-404 detail authorization journey and may reload to obtain the fresh session. Existing database coverage cited by the guide does not prove detail-route behavior; that detail check remains Unexecuted.
- **Disposition:** F-C22-013 **CLOSED** for the scoped membership-timing correction. This focused pass does not reopen accepted portions of F-C22-013, F-C22-012 or F-C22-014. The S01 documentation correction is accepted; overall S01 is **PASS WITH VERIFICATION LIMITS**. S02 validation is eligible to start under the governing plan, but no S02 or product validation was begun by this review. All product-validation ledger rows remain Unexecuted, and executable paths/tests remain identical to RC1 at `591a19ba4738a17fc29e2ee42d1420b2f99b190c`.
- **Limits:** No product tests, browser journey, database, migration, or CI ran. The real detail route and the M1.f simulated client flow remain to be executed in their planned evidence rows; the latter cannot prove server authorization. Impact sets remain conservative judgments rather than proven dependency analysis. The original F-C22-013 finding and 6/10 Medium grade, earlier CHANGES REQUIRED verdicts, and correction/review history are preserved.


### 3.13 S02 findings: branch state, group deactivation and the deny matrix (Sonnet, 2026-12-12)

All found at C22-RC1, commit `35e410a4`, evidence kind D, on the task cluster ([section 5](#5-environment-manifest)). Probes are temporary tests, run and then removed.

#### <a id="f-c22-015"></a>F-C22-015: a branch does not see typed state the parent held at the branch point

| Field | Content |
|---|---|
| Found | S02-T01 |
| Reproduction | Set a dungeon feature state and a quest status in a parent, fork a branch after them, read both from the branch (probe P-BRANCH) |
| Expected / actual | [Domain model §18.2](../DOMAIN_MODEL.md) resolves current timeline state, then inherited parent state up to the branch point; [entity lifecycle §9](../ENTITY_LIFECYCLE.md) records typed-state inheritance as unresolved, and [ADR 0021 §4.11](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) places shared material history in P16. Observed: the parent reads feature searched, alarm 7 and quest `active`; the branch reads searched false, alarm 0 and no quest status |
| Affected records | branch-state; V-REL-01 |
| Severity | not graded: the requirement is not settled |
| Class | ambiguity |
| Disposition | owner question: is inheritance at the branch point required in Phase 15, a recorded limitation, or P16 scope? V-REL-01's inheritance part is blocked. The committed tests assert only that nothing after the branch point leaks |
| Reruns | none |
| Remaining uncertainty | Only dungeon and quest readers were probed |

#### <a id="f-c22-016"></a>F-C22-016: direct access-group commands report a deactivated group as not in the campaign (DEF-017)

| Field | Content |
|---|---|
| Found | S02-T01 |
| Reproduction | Hold a deactivation uncommitted, call add members, update, deactivate, reactivate or `create_resource_grant` for the group, then commit (probe P-DEF017) |
| Expected / actual | A late writer is refused as group not active ([R03](work-register.md), DEF-017 note); a repeated deactivation is a no-op and a reactivation succeeds. Observed: all five raise `AccessGroupNotInCampaignError`, because the lock statement joins the status row |
| Affected records | group-race; DEF-017; V-REL-02 |
| Severity | 1, Low: exposure 0 (no route calls these commands; callers are tests and one development seed script), impact 1, trigger 0, detection 0, blast 0 |
| Class | product defect |
| Disposition | **Fixed** in T06 (`225c1fb9`, C22-RC3): the group row is locked without the status join. 5 tests failed before, passed after |
| Reruns | [rerun log](#4-rerun-log) |
| Remaining uncertainty | — |

#### <a id="f-c22-017"></a>F-C22-017: a whole-character deny does not remove the character's knowledge perspective

| Field | Content |
|---|---|
| Found | S02-T02, probe P-PERSP (a player who owns the character, then a `campaign.view` deny on it) |
| Reproduction | As that player: `GET …/knowledge?character_id=…&party_id=…`, the same with `character_id` only, and the session bootstrap |
| Expected / actual | A whole-character deny suppresses discovery and play from every source ([ADR 0021 §2.9](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md)). Observed: the sheet and parties answer 404, but both knowledge reads answer 200 with the party's and the character's private knowledge, and the bootstrap still offers the perspective |
| Affected records | deny-matrix; V-REL-03 |
| Severity | 8, High: exposure 2 (an owner applies the deny through the portal; player routes), impact 3, trigger 2, detection 1, blast 0 |
| Class | product defect |
| Disposition | **Fixed** in T05 (`93595d5e`, C22-RC2): perspective reads and the bootstrap honor the whole-character deny |
| Reruns | [rerun log](#4-rerun-log) |
| Remaining uncertainty | The AI routes that take a perspective were not probed |

#### <a id="f-c22-018"></a>F-C22-018: GM mechanics and build routes ignore a whole-character deny

| Field | Content |
|---|---|
| Found | S02-T02, probes P-DENY and P-ROUTES (a GM with a `campaign.view` deny on the character) |
| Reproduction | As that GM, call the routes keyed by the character id |
| Expected / actual | A whole-character deny suppresses mechanics from every source ([ADR 0021 §2.9](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md)). Observed: reads answer 404, but hit points, temporary hit points, condition apply and remove, resources, location and build list and create succeed. Activation and state initialization share the same dependency and have no deny check in source; they were not driven to success |
| Affected records | deny-matrix; V-REL-03 |
| Severity | 6, Medium: exposure 1 (a deny placed on a GM is uncommon), impact 3, trigger 1, detection 1, blast 0. The owner may grade this differently |
| Class | product defect |
| Disposition | **Fixed** in T05 (`93595d5e`, C22-RC2): GM mechanics and build routes honor it. Confirmed in the browser at RC5 (L10) |
| Reruns | [rerun log](#4-rerun-log) |
| Remaining uncertainty | — |

#### <a id="f-c22-019"></a>F-C22-019: identity and portrayal authoring under a whole-character deny

| Field | Content |
|---|---|
| Found | S02-T02, probe P-ROUTES |
| Reproduction | As a GM with the deny, `GET …/authoring/player-characters/{id}` and `…/authoring/characters/{id}/portrayal` |
| Expected / actual | [ADR 0021 §2.9](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) suppresses discovery and profiles from every source; [access control §3v](../api/ACCESS_CONTROL.md) says per-character denies do not enter the authoring reads. Observed: both answer 200 |
| Affected records | deny-matrix; V-REL-03; related to DEF-016 |
| Severity | not graded: the sources disagree |
| Class | ambiguity |
| Disposition | owner question: does the whole-character deny reach identity and portrayal authoring (reads and updates)? Not changed |
| Reruns | none |
| Remaining uncertainty | The update routes were not driven with a valid body |

#### <a id="f-c22-020"></a>F-C22-020: campaign records that name a denied character

| Field | Content |
|---|---|
| Found | S02-T02, probe P-DENY |
| Reproduction | As a GM with the deny, create an encounter and an interaction actor that name the character |
| Expected / actual | The contracts do not say which aggregate operations are the denied character's "play" (encounters, interactions, travel, events, sessions, party membership, item transfer, combat sync). Observed: encounter and interaction actor creation answer 201. Travel and event probes were inconclusive |
| Affected records | deny-matrix; V-REL-03 |
| Severity | not graded |
| Class | ambiguity |
| Disposition | owner question: which of these must refuse a caller denied the character, and what should a party operation do with a denied member? Not changed; a rule would be new behavior ([plan §5.4](p15-c22-release-verification-plan.md#54-when-a-correction-is-not-bounded)) |
| Reruns | none |
| Remaining uncertainty | Most of the listed operations were not probed |
#### <a id="f-c22-021"></a>F-C22-021: one inventory test revokes every grant in the database

| Field | Content |
|---|---|
| Found | S02-T02, the cited run (20 files in one process), C22-RC1, commit `35e410a4`, evidence D |
| Reproduction | Run the files listed in the [deny matrix](p15-c22-deny-matrix.md#4-evidence) in one process |
| Expected / actual | A test changes only its own rows. `test_a_revoked_grant_closes_the_inventory_again` runs `UPDATE security.resource_grants SET revoked_at = now()` with no predicate; a row committed by an earlier file made the scope trigger raise |
| Affected records | V-REL-03 evidence run |
| Severity | 1, Low (test defect: order-dependent failure, no product effect) |
| Class | test defect |
| Disposition | **Fixed** in T07 (`62dc92a3`): the update is scoped to the test's campaign. Test-only, no new candidate |
| Reruns | [rerun log](#4-rerun-log) |
| Remaining uncertainty | Which earlier file left the row was not determined |
#### <a id="f-c22-022"></a>F-C22-022: unsaved Run Session log input is dropped when leaving the page

| Field | Content |
|---|---|
| Found | S02-T03, C22-RC3, evidence kind S, GM, isolated stack |
| Reproduction | On a session in progress, type a log entry, choose **Quests** in the sidebar, press Back |
| Expected / actual | No accepted source states what leaving the page does; V-REL-08 covers section changes only. Other pages ask before discarding input ([portal behavior](../reference/portal-behavior.md), account creation). Observed: no prompt, and both fields are empty on return |
| Affected records | run-log; V-REL-08 |
| Severity | not graded: no settled requirement |
| Class | ambiguity |
| Disposition | owner question, with F-C22-008: should the Run page ask before discarding typed input? Not changed |
| Reruns | none |
| Remaining uncertainty | Reload and closing the tab were not tried |

#### <a id="f-c22-023"></a>F-C22-023: the startup selector shows another campaign as the chosen one

| Field | Content |
|---|---|
| Found | S02-T04, M2.f, C22-RC3, evidence S |
| Reproduction | On `/settings`, choose a specific campaign that the session no longer lists when the page re-reads it |
| Expected / actual | The selector shows no chosen campaign and Save stays unavailable until one is chosen (checklist V-FEAT-22, C03-S02 A8b). Observed: the first remaining campaign was displayed as chosen |
| Affected records | V-FEAT-22 |
| Severity | 1, Low: nothing wrong was saved |
| Class | product defect |
| Disposition | **Fixed** in T08 (`d63fc73b`, C22-RC4). The extended A8b test received `campaign-a` before and passes after |
| Reruns | [rerun log](#4-rerun-log) |
| Remaining uncertainty | — |

#### <a id="f-c22-024"></a>F-C22-024: Load latest loses focus

| Field | Content |
|---|---|
| Found | S02-T04, M1.c, C22-RC4, evidence S |
| Reproduction | With a saved-but-behind notice, activate **Load latest** and let the read fail |
| Expected / actual | Focus stays on the button (V-FEAT-13; [portal behavior §5.11](../reference/portal-behavior.md)). Observed: the button became `disabled`, and Chrome moved focus to the document body. jsdom does not do this |
| Affected records | V-FEAT-13 |
| Severity | Suggested Medium (keyboard and screen-reader focus position); the owner may grade it differently |
| Class | product defect |
| Disposition | **Fixed** in T09 (`fbb01462`, C22-RC5): `aria-disabled` and an ignored press while busy. The new unit test failed before and passes after. Two existing assertions in `App.knowledgeClaim.test.tsx` now check `aria-disabled` |
| Reruns | [rerun log](#4-rerun-log) |
| Remaining uncertainty | Other pages that use the notice were not driven in a browser |

#### <a id="f-c22-025"></a>F-C22-025: leaving during the read-backs asks to discard saved input

| Field | Content |
|---|---|
| Found | S02-T04, M1.g, C22-RC5, evidence S |
| Reproduction | Save a claim, hold the read-backs, then leave the page |
| Expected / actual | No accepted requirement was found either way. Observed: "Discard unsaved changes? … It has not been saved", although the server had accepted the write |
| Affected records | V-FEAT-17 (the row's own expectations passed) |
| Severity | ungraded |
| Class | observation |
| Disposition | owner question: should the prompt still appear once the write is confirmed? Not changed |
| Reruns | none |
| Remaining uncertainty | — |

#### <a id="f-c22-026"></a>F-C22-026: Link a player loses the named character

| Field | Content |
|---|---|
| Found | S02, G2, C22-RC5, evidence S |
| Reproduction | Use **Link a player** on a character, then choose Give access to a character |
| Expected / actual | The form opens on the linked character. It opened on the first one, so access could be granted on the wrong character |
| Severity | Medium |
| Class | defect |
| Disposition | Fixed, T10 (`dc6ab38e`); test fails before, passes after |
| Reruns | G2 at RC6 |
| Remaining uncertainty | — |

#### <a id="f-c22-028"></a>F-C22-028: source detach asks no confirmation

| Field | Content |
|---|---|
| Found | S02, H4 and H11, C22-RC6, evidence S |
| Reproduction | Detach a source from a record |
| Expected / actual | Guide H4 step 8 expects a confirmation. Detach is immediate; it is reversible and history is kept. No accepted requirement for a confirmation was found |
| Severity | ungraded |
| Class | guide mismatch |
| Disposition | Owner question: should detach confirm, or should the guide change? |
| Reruns | none |
| Remaining uncertainty | — |

#### <a id="f-c22-029"></a>F-C22-029: the GM event page prints record ids

| Field | Content |
|---|---|
| Found | S02, I2, C22-RC6, evidence S |
| Reproduction | Open a clock, party membership or build event as GM |
| Expected / actual | [Portal behavior 5.11](../reference/portal-behavior.md): raw UUIDs are never rendered. Effects printed identifiers |
| Severity | Medium |
| Class | defect |
| Disposition | Fixed, T11 (`779c9233`) |
| Reruns | I2 at RC7 |
| Remaining uncertainty | — |

#### <a id="f-c22-030"></a>F-C22-030: a claim stays editable after someone is recorded knowing it

| Field | Content |
|---|---|
| Found | S02, I6, C22-RC7, evidence S |
| Reproduction | Record who knows a claim, then edit its wording on the same page |
| Expected / actual | Wording, kind and subject freeze. They stayed editable until a reload; the server refused the change |
| Severity | Low |
| Class | defect |
| Disposition | Fixed, T12 (`28c1a8c4`) |
| Reruns | I6 at RC8 |
| Remaining uncertainty | — |

#### <a id="f-c22-031"></a>F-C22-031: item and knowledge effects print record ids

| Field | Content |
|---|---|
| Found | S02, I8, C22-RC8, evidence S |
| Reproduction | Open an item or knowledge event as GM |
| Expected / actual | Effects are worded. Stored objects were printed as JSON with ids |
| Severity | Medium |
| Class | defect |
| Disposition | Fixed, T13 (`b97ae6eb`, test `efef0bbb`) |
| Reruns | I8 at RC9 |
| Remaining uncertainty | — |

#### <a id="f-c22-032"></a>F-C22-032: an untracked NPC resource is reported as a missing record

| Field | Content |
|---|---|
| Found | S02, I9, C22-RC9, evidence S |
| Reproduction | Adjust a resource the NPC does not track |
| Expected / actual | The panel says the resource is not tracked. It said the record no longer exists |
| Severity | Low |
| Class | defect |
| Disposition | Fixed, T14 (`b29dafd9`) |
| Reruns | I9 at RC11 |
| Remaining uncertainty | — |

#### <a id="f-c22-033"></a>F-C22-033: a session page shows the lifecycle code as its status

| Field | Content |
|---|---|
| Found | S02, I11, C22-RC11, evidence S |
| Reproduction | End a session and open its page |
| Expected / actual | Play status, as in the list. It read "Status: active" |
| Severity | Low |
| Class | defect |
| Disposition | Fixed, T15 (`7a681faa`) |
| Reruns | I11 at RC12 |
| Remaining uncertainty | — |

#### <a id="f-c22-034"></a>F-C22-034: guide J5 and K8 name an account that cannot preview

| Field | Content |
|---|---|
| Found | S02, J5, C22-RC12, evidence S |
| Reproduction | Follow J5 as GM |
| Expected / actual | The guide says GM. The preview needs `access.manage`, which only the campaign owner role holds; the server refuses the GM as designed |
| Severity | ungraded |
| Class | guide defect |
| Disposition | Run as ADMIN (substitution). Guide correction not made here |
| Reruns | none |
| Remaining uncertainty | — |

#### <a id="f-c22-035"></a>F-C22-035: a revision comparison prints record ids

| Field | Content |
|---|---|
| Found | S02, J6, C22-RC12, evidence S |
| Reproduction | Move a location, then compare two revisions |
| Expected / actual | No raw UUIDs. Both parent ids were printed |
| Severity | Medium |
| Class | defect |
| Disposition | Fixed, T16 (`82a86dae`); test fails before, passes after |
| Reruns | J6 at RC13 |
| Remaining uncertainty | — |

#### <a id="f-c22-036"></a>F-C22-036: a world record reader shows no replacement link

| Field | Content |
|---|---|
| Found | S02, J7 and K1, C22-RC13, evidence S |
| Reproduction | Supersede a published world record; open the old one as PLAYER-A |
| Expected / actual | Guide J7 and K1 expect a link to the replacement. The server sends `superseded_by`; the reader shows nothing, and the World publication page shows "Replaced by" as plain text. The portal contract requires the link only on the claim page |
| Severity | ungraded |
| Class | owner question |
| Disposition | **Blocked**: should world record readers link to the replacement? Not changed |
| Reruns | none |
| Remaining uncertainty | — |

#### <a id="f-c22-037"></a>F-C22-037: a branch campaign does not see the parent's earlier narrative events

| Field | Content |
|---|---|
| Found | S02, K3, C22-RC13, evidence S |
| Reproduction | Branch at an event; search the branch campaign for an earlier parent event with no effects |
| Expected / actual | [Entity lifecycle §9](../ENTITY_LIFECYCLE.md) and [worlds and play](../explanation/worlds-and-play.md): parent events through the branch point are inherited. The World Explorer and summary reads match the campaign's own timeline exactly, so they are absent from list, detail, search and Home. Post-branch events are correctly absent |
| Severity | Medium |
| Class | defect against an accepted contract; fix is not bounded |
| Disposition | **Open. Proposal needed**: apply ancestry to the World Explorer, summary and event reads. Not implemented |
| Reruns | none |
| Remaining uncertainty | Which other event readers need ancestry; `effective_events` is the only ancestry-aware path tested |

#### <a id="f-c22-038"></a>F-C22-038: Campaign Home shows the lifecycle code as the latest session's status

| Field | Content |
|---|---|
| Found | S02, I3 and L7, C22-RC13, evidence S |
| Reproduction | Open Home with an unstarted latest session |
| Expected / actual | The session's progress. It read "Status: active" |
| Severity | Low |
| Class | defect |
| Disposition | Fixed, T17 (`738511bd`): Not started, In progress or Completed; test fails before, passes after |
| Reruns | Home as GM and PLAYER-A at RC14 |
| Remaining uncertainty | The summary carries no planned date, so Home cannot say Scheduled; the API contract was not changed |

#### <a id="f-c22-039"></a>F-C22-039: a condition effect on the GM event page is not named

| Field | Content |
|---|---|
| Found | S02 completion pass, T03 event-page rerun, C22-RC14, evidence S |
| Reproduction | Apply or remove a condition with a real command, then open the event as GM |
| Expected / actual | [Portal behavior 5.11](../reference/portal-behavior.md): effects are worded without record ids. It read "condition id: none to an unavailable record" |
| Severity | Medium: every condition event; no disclosure; the GM cannot tell which condition changed |
| Affected state | Read presentation only; stored events and effects are unaffected |
| Class | defect (the F-C22-029 correction missed this component) |
| Disposition | Fixed, T18 (`126ede63`): the condition is named and the line labelled Condition. Database and portal tests failed before and passed after |
| Reruns | Affected database tests (83 passed) and portal tests; condition apply and remove in the browser at RC15; T03 event pages |
| Remaining uncertainty | — |

#### <a id="f-c22-040"></a>F-C22-040: the session does not report the in-app Administrator grant capability

| Field | Content |
|---|---|
| Found | S02 completion pass, V-FEAT-04, C22-RC15, evidence S |
| Reproduction | Set `DND_AI_ALLOW_IN_APP_ADMIN_GRANT=true`, sign in as an administrator and open the staged role editor |
| Expected / actual | C04 S02 plan B4, [ADR 0020](../adr/0020-scoped-system-world-and-campaign-roles.md) §10 and portal behavior §4.4: the Administrator box can be ticked. It stayed disabled, because the session bootstrap did not pass the setting when resolving capabilities |
| Severity | Medium: only with the non-default setting; the server routes already enforced it correctly, so nothing extra was permitted |
| Affected state | The `GET /auth/session` capability list only |
| Class | defect |
| Disposition | Fixed, T19 (`59195587`). The new database test failed before; 82 affected tests passed after. With the default setting the response is unchanged |
| Reruns | V-FEAT-04 and account creation at RC16 with the setting on |
| Remaining uncertainty | — |

#### <a id="f-c22-041"></a>F-C22-041: a refused encounter write leaves GM data on screen

| Field | Content |
|---|---|
| Found | S02 completion pass, V-PIL-01, C22-RC16, evidence S |
| Reproduction | Open a running encounter as a second GM, revoke that role, then record a turn |
| Expected / actual | V-PIL-01 and R05: visibility loss handled in the workflow with a safe receipt. The refusal was stated, but the encounter's GM data stayed on the page |
| Severity | Low to Medium: data already delivered to an authorized reader stays visible until navigation; every further write is refused |
| Affected state | Portal view state only |
| Class | defect |
| Disposition | Fixed, T20 (`00cf6141`): after a 403 or 404 write the page reads again, drops what it can no longer read, says "Your last change was not saved. Your access may have changed." and focuses the heading. Three tests failed before; 36 passed after |
| Reruns | V-PIL-01 at RC17 |
| Remaining uncertainty | Other operational pages were not probed for the same behavior |

#### <a id="f-c22-042"></a>F-C22-042: the relationship panel keeps its "could not be refreshed" note after a successful retry

| Field | Content |
|---|---|
| Found | S02 completion pass, V-DEF-01 (relationship add), C22-RC17, evidence S |
| Reproduction | Add a relationship with the follow-up read failing, then Try again |
| Expected / actual | [Portal behavior](../reference/portal-behavior.md) and V-DEF-01: recovery clears the saved-but-behind notice. The note stayed |
| Severity | Low: misleading text only; the list was current |
| Affected state | Portal view state only |
| Class | defect |
| Disposition | Fixed, T21 (`2c5cb865`): the new test failed before; 96 passed after |
| Reruns | Relationship add in the browser at RC18 |
| Remaining uncertainty | — |

F-C22-027 was not used.

**Observations from the walkthrough, not graded and not changed.** Event wording shows `fully_identified` and lower-case component names, and an attunement event words an unchanged item line. Revision comparison shows field names and codes such as `canon_status`. The stale already-knows alert stays after Cancel. A scrolled comparison table has no keyboard focus stop (S04). Players see an area's searched and alarm levels. Origin notes are visible to anyone who can see the item. An archived item stays in the GM list. Organization Current status shows a change dated after the clock (F-C22-001). The portal shows no current location for a player character.

### 3.14 Independent review of S02 work so far (Codex, 2026-12-13)

**Scope and disposition.** Reviewed baseline `fe24d5b0631f4c44eb23d0f20d73244aceff6b26` through `c23eab1963ab5bb23ccf1d435c999c725cd1c012` (22 commits), including T01–T04's recorded execution and every correction T05–T17, including T07 and T13's separate test commit. This is the owner's requested review of an unfinished slice, not a passing whole-slice gate. **Implemented corrections: PASS WITH VERIFICATION LIMITS; no new executable defect found. Whole S02: INCOMPLETE; no slice acceptance, checkpoint preparation or PR eligibility.** The initial checkout was clean at an older synchronized head; after fetching, this review checkout was fast-forwarded to the requested remote head. Baseline ancestry, tracking equality and clean tracked worktree were verified there. No implementation or test change remains.

**Correction assessment.**
- T05 applies the existing whole-character deny to the named GM mechanics/build routes and Knowledge perspectives without extending the unsettled identity/aggregate policies. The route requirement captures the character and rejudges the deny in the final authorization snapshot; the real final-check test confirms rollback and no footprint. Public Knowledge remains available without a denied private perspective.
- T06 locks the access-group row before resolving its immutable status lookup, preserving lock order and the distinctions between missing, inactive, repeat deactivation and reactivation. The command and HTTP race selections passed. T07 scopes grant revocation to its test campaign and preserves the refusal assertions.
- T08/T10 preserve selection identity for a missing startup choice and the character named by the access link. T09 uses `aria-disabled` plus an explicit click guard so the focused retry remains mounted and cannot start duplicate reads; the two adapted claim-page assertions remain discriminating. This is unit/jsdom evidence here, not human keyboard or AT evidence.
- T11/T13 resolve names only after filtering effect rows by origin disclosure; names are world-bounded and party names route-campaign-bounded. Raw payloads and correction authority remain unchanged. T12 locks the claim fields immediately after a confirmed Knowledge action without replacing an unsaved claim draft. T14's unavailable-resource wording remains non-disclosing. T15/T17 distinguish session progress from lifecycle and label archived sessions. T16's comparison formatting hides record identifiers while retaining reference changes; the server diff flattens authored snapshots to scalar leaf changes, so the scalar formatter matches the supported response shape.

**Evidence and substitutions.** The historical backend and portal full-suite results remain implementer evidence at their recorded candidates, including every failure and rerun. The RC14 source/test trees equal the reviewed records head. New event-name lookups are server changes, so RC3 backend evidence is not carried through them; the separately recorded RC14 full backend run supplies later broad evidence. The review's bounded checks below are independent, not a repetition or certification of those full runs. See §1.4 for the outstanding shared-primitive carry obligation and the candidate identity clarification above.

J5/K8's preview requires `access.manage` (Access Control §3r); ADMIN is therefore a technically valid preview caller, and a canon.edit-only GM's refusal is expected. The substitution does not establish GM-only access, general persona equivalence, or owner approval under DR-8. Seeded and API setup, fulfilled statuses, absent operations, and browser-impossible subcases retain their stated evidence limits. The external Windows browser scripts/screenshots were unavailable in this checkout; no browser journey was independently replayed. Their reported results are carried as reported, not promoted to independent or human evidence.

**F-C22-037.** Its classification as an open accepted-contract defect is supported: ENTITY_LIFECYCLE §9 promises parent narrative events through the branch point; Explorer and event-authoring reads use exact timeline predicates instead. This differs from campaign-local mechanics and unresolved typed-state inheritance (F-C22-015/P16). A proposal should inventory reader ancestry and correction rules while preserving branch cutoffs, effect attribution and audience/deny filters. This review authorizes no architecture change, new scope, deferral or acceptance of the defect. Size alone is not a new policy exception.

**Independent verification.** At the reviewed executable tree, the nine-file changed/adjacent portal selection passed **394 tests**. The independent T10 mutation replaced the linked-character reset with the first character; its regression failed at the wrong selected value (1 failed, 87 skipped). Before/restored SHA-256 `e94d2755d8bb80a2811dc8b6109172e863c1ca3c86af13c2a08872673359a318`; mutated SHA-256 `8d7ad4aa57d9c72cc325b968834f9968b53c5a0f7990e0dbbaaf9bdda6bb3d03`. The restored focused test passed (1 passed, 87 skipped). TypeScript and targeted ESLint passed.

The five-file database selection (`test_release_branch_state`, `test_release_group_race`, `test_release_deny_matrix`, `test_api_event_corrections`, `test_api_characters_inventory_only`) passed **74 tests**, with one upstream Starlette warning, on a verified task-owned PostgreSQL **18.1 UTF8** cluster (supported major 18), loopback port 55441. The data directory was `/workspace/scratch/e93c582be02c/pg-review/c22-s02-contained-data`; no owner/development server was used. The additional `test_event_origin_visibility.py` / `test_api_event_explanations.py` selection passed **38 tests**, with the same warning, on that task-owned cluster; it was stopped by the command exit trap after each successful selection. Both selections use fresh session test databases provisioned and dropped by the repository fixtures.

Initial reviewer environment attempts remain separate: the first cluster start failed because Unix-domain sockets were prohibited; two independently launched pytest attempts could not reach the server across tool process scopes (each **2 passed, 72 setup errors**). They establish no product failure. The successful contained run started, tested and stopped the cluster within one tool process scope with Unix sockets disabled. Logs are outside the repository under `/workspace/scratch/e93c582be02c/pg-review/`.

**Review documentation checks.** Documentation/link checker, `uv lock --check`, plain and CRLF-aware whitespace checks passed. Checklist and ledger product results were not changed. Only this record, the checkpoint plan and work register were edited. No exact-head CI was sought: no C22 PR is open and the workflow does not run on this branch alone.

**Remaining work.** Finish the unblocked checklist rows in journeys §5, fulfill the shared-change scripted reruns, and reconcile guide/persona substitutions before a completed-slice review. Keep policy-dependent checks individually blocked, F-C22-037 open, S04 human/accessibility/AT separate, and historical intermittent/configuration/timing failures unexplained unless new evidence establishes a cause. No full suite, owner acceptance, PR, merge, activation or additional product work was performed by this review.

### 3.15 S02 completion pass (Sonnet, 2026-12-13)

**Scope.** From `fa9a9012c3a9b34ea843cf63a93571bcf802db54`: the pending scripted reruns, the rows [journeys §5](p15-c22-s02-journeys.md#5-not-run) listed, four corrections (T18 to T21), one change made and reverted (T22, T23), and the F-C22-037 proposal below. This is implementer evidence; it is not a review, and it accepts nothing.

**Exact candidates.** RC15 `126ede63eb53a212c64638538e8a9c66e7d12ba6`; RC16 `59195587679c22fcb31f1eef1b632923939082a8`; RC17 `00cf6141906a527f78a8a30a5d52b3ba9c4051ef`; RC18 `2c5cb865a8fbf0770bd2ce470bc6cd34eb5330b5`; RC19 `044346efc3d53228f20ceb8841dc60bb72fbe135`; RC20 `13762d4aef01095f42fb5821c1d96b15510dd82b`.

**The shared-change rerun obligation of §1.4.** M2.a to M2.f, M3.a to M3.h and the T03 reproductions were rerun on the RC14 executable tree (`738511bd`), which contains T09. M2 and M3 matched their earlier logs apart from record ids and setup lines. T03 reproduced as before: the event overview fault did not occur; Home tiles the same; no hover change on closed selects (the open list stays unexecuted); quest party unchanged; the Run Session log draft survives section, stage and width changes and is lost without a prompt on leaving the page; a player is refused the run page. The GM event pages were read again at RC15. The earlier results keep their own revisions.

**Carry through the later corrections.**

| Change | Impact | Carried results and reason |
|---|---|---|
| T18 | The names of condition effects on event reads and the event page | No earlier result depends on that line; the event pages were rerun |
| T19 | The session capability list, only when the in-app grant setting is on | Every other run used the default, where the response is unchanged |
| T20 | The prepared-encounter page after a refused write | No earlier result exercises that path |
| T21 | A note in the relationship panel after a successful retry | No earlier result depends on the note persisting |
| T22 and T23 | The leave guard of five editors (session details, public profile, claim, quest details, quest stage) | RC20's executable tree and tests equal RC18's. Probes run on the RC19 build: V-DEF-04 and V-DEF-07 carry because no invitation, membership or bootstrap file differs. Session details, quest details, quest stage, the public profile draft and a claim lifecycle step (RC-07) were run again at RC20: one write each, recovery by reads only |

**V-DEF-04 observed.** A 201 whose response is lost is shown as "The invitation could not be issued. Try again.", although it was issued. Pressing Issue again on the same page is answered with the replay message "already issued, but the original token is unavailable" and creates no duplicate. After a reload, issuing again creates a second pending invitation for the same label with no warning. Leaving with a token on screen asks nothing and the token is gone; the pending list never shows it. No accepted requirement settles recovery (F-C22-003); the wording of the first message is an observation for the same decision.

**Edit-and-return note (V-PIL-02).** After an item definition is created or edited from a form that returns to its page, a failing destination read shows "The item could not be loaded. Try again." with no statement that the save happened; once reads work, "Item saved" or "Item definition created" is announced. This matches [portal behavior](../reference/portal-behavior.md) for edit-and-return forms. It is recorded as a limit of the Passed result for the reviewer.

**Observations, not graded and not changed.** After an ownership transfer with "No role", the receipt says "No role was kept for you." although the account still holds an earlier Editor role (C05 S02 plan §3.2 item 3 specifies that sentence). After recovery the item page's lifecycle notice still says to reload the page. Several pages need two "Try again" presses; both only read.

**Automated checks.**

| Check | Tree | Result |
|---|---|---|
| Backend row files (40 portal-facing and 16 database selections) | RC15 | database selection **709 passed, 0 failed**; portal selection **624 passed** (run on the RC14 tree) |
| `test_api_characters.py`, `test_api_integration.py` | RC16 | 65 passed |
| Full portal suite | RC20 `13762d4a` | **473 files, 6298 tests passed** |
| Full backend suite | RC14 | the [rerun log](#4-rerun-log); not run again. Later backend changes (T18, T19) ran their affected files |

**Environment.** A new database `dnd_ai_rr` on the task-owned PostgreSQL 18.4 cluster (`127.0.0.1:55432`), seeded by the Phase 13C and 15 scripts; API on `127.0.0.1:8011` from a directory with no `.env`; the built portal on `127.0.0.1:5183`; the same headless Chrome driver. No owner server, development database or other project was used.

#### <a id="f-c22-025-t22"></a>F-C22-025: further reproductions and a proposed change (not adopted)

- **New reproductions (RC18, S).** Session details and the public profile draft keep asking to discard **even after the follow-up read has failed**. Claim, quest details and quest stage ask only while the read-back is in flight. Item definition edit, the entity sources form and campaign settings do not ask. Other editors were not audited.
- **Proposal.** Commit `044346ef` (T22) makes each of the five guards compare with the values the server has confirmed, so a confirmed write is no longer called unsaved; typing after the save still asks. Its five tests failed before and passed after; the portal suite passed apart from intermittent tests; ten leave probes showed no dialog.
- **Why it was reverted (T23, `13762d4a`).** This record had already left the question to the owner and found no accepted requirement either way. Changing it was a policy decision, not a correction. The commit's message and test comments use the number F-C22-043; no separate finding was opened.
- **Owner question.** Should the prompt still appear once the write is confirmed? If not, restore `044346ef`; if so, say whether the two editors that keep asking after a failed read should do so.

#### <a id="f-c22-037-proposal"></a>F-C22-037: proposed correction (for owner disposition; nothing implemented)

**Accepted requirement.** [Entity lifecycle §9](../ENTITY_LIFECYCLE.md#9-branching-timelines), branching contract items 4 and 5: parent events through the branch point are inherited and later ones are not. §9.1: inheritance is by world-time position, exactly as `campaign.effective_events` computes it. This is narrative history, not campaign mechanics, and is separate from the typed-state question (F-C22-015).

**The existing helper.** `campaign.effective_events(timeline)` (migration 059) walks the ancestry and caps each ancestor at the branch point of the timeline below it, by world-time sort key. It returns only `recorded` events, so drafts, corrected and voided originals are excluded. Because status is stored on the event, a correction made in the parent **after** branching also changes what the branch inherits. Today only branch-point choice and the timeline reads use it.

**Readers that match the campaign's own timeline exactly.**

| Reader | Where | Note |
|---|---|---|
| World Explorer list, search, counts, detail and discoverability | `queries/world_explorer.py` | also decides relationship participants and whether a knowledge source event is redacted |
| Event explanations and event references | `queries/event_explanations.py` (`explain_events`, `_event_refs`) | |
| GM event view | `queries/event_authoring.py` | correction preview must stay refused for inherited events |
| Clock cause choices | `queries/campaign_clock.py` | should stay own-timeline |
| Campaign Home recent events | `queries/summary.py` (filters by campaign, not timeline) | a separate choice, below |
| Grant on an event | `commands/access_grants.py` (refuses an event of another campaign) | should stay refused |

**Rules that must not change.**

- **Branch cutoffs:** only what `effective_events` returns; never a parent event past the branch point, including through a search count or a relationship.
- **Effect attribution:** `queries/effect_disclosure.py` filters each effect row. Shared-narrative effects are visible to any campaign; campaign-mechanical and shared-knowledge effects stay with the campaign they are attributed to, so a parent-only mechanical event stays hidden in the branch.
- **Correction authority:** `commands/event_corrections.py` requires the event's own timeline. An inherited event stays read-only in the branch: no correction, void, grant or use as a clock cause.
- **Links and people:** an inherited event's session, participants and editor-only reason belong to the parent campaign and are not linked or named in the branch.

**Smallest viable correction.** In the Explorer, explanation and event-view reads, replace the own-timeline predicate with "own timeline, or an id returned by `effective_events` for this timeline", keeping the branch's own drafts as now, and make inherited events read-only. No migration, table, command or route changes; about three query modules and the portal's handling of a read-only event.

**Tests.** Pre-branch and post-branch parent events; nested branches; draft, voided and corrected parent events; a parent correction made after branching; shared-narrative against mechanical-only effects; denies and player audience; no session link or correction control on an inherited event; counts equal to the items shown.

**Risks.** Parent-campaign narrative becomes readable to branch members, which the contract intends but which changes what some players can see. Per-campaign event denies and draft allows do not carry to the branch campaign. The ancestry query runs inside list and count reads, so its cost should be measured.

**Architecture.** It applies an accepted contract through an existing database function; no layering, schema or ownership change. It does change what several read APIs return.

**Owner decisions.** (1) Make the correction in C22, or schedule it elsewhere with an explicit risk decision. (2) Should a parent campaign's `campaign.view` deny on an event, or on a record it names, apply to branch readers? (3) Should a parent correction after branching change the branch's history, as the function does now? (4) Should Campaign Home's recent events include inherited ones?

The defect stays **open**: not fixed, accepted or deferred.

## 4. Rerun log

| Candidate | Trigger | Scope | Result |
|---|---|---|---|
| C22-RC1 | F-C22-021: 1 of 412 failed in the combined cited run | `tests/database/test_api_characters_inventory_only.py` alone | 26 passed; the initial failure stands |
| C22-RC2 | T05 | deny-matrix tests before the fix | 12 failed, 3 passed |
| C22-RC2 | T05 | affected database tests | first run 2728 passed, 2 failed (a config test reading the checkout `.env`; a control-assignment resolver test, after which the approach changed); rerun 382 passed |
| C22-RC3 | T06 | group-race tests before and after | 5 failed before; 14 passed after |
| C22-RC3 | T06 | affected database tests | 2734 passed, 4 skipped, 1 failed (the same config environment test) |
| C22-RC3 | T06 | `test_gate_arrival_deadline`, one nested-session test | failed once, then 48 passed in isolation; the initial failure stands |
| C22-RC3 | candidate | full backend suite, `run_sharded_tests.py --shards 4` | **10581 passed, 6 skipped**, 10587 executed, 49m33s |
| C22-RC4 | T08 | portal suite, lint, build | 473 files, 6283 tests passed; lint and build passed |
| C22-RC5 | T09 | portal suite, first run | 1 failed, 6283 passed (an assertion that expected `disabled`) |
| C22-RC5 | T09 | portal suite after updating it, lint, type check | 473 files, 6284 passed; clean |
| C22-RC6 to RC12 | T10 to T15 | affected portal and database tests | passed after each fix; each new test failed before its fix |
| C22-RC13 | T16 | `ReviewPages.test.tsx`, type check, lint | 1 failed before; 31 passed after |
| C22-RC13 | candidate | portal suite | 6290 passed, 1 failed (`ItemDefinitionPages.save.test.tsx`, saved status); that file alone 17 of 17. Intermittent, not fixed |
| C22-RC14 | T17 | Home, landing, layout and navigation tests; type check; lint | 85 files, 1893 passed; clean |
| C22-RC14 | candidate | full backend suite, `run_sharded_tests.py` | **10584 passed, 6 skipped**, 10590 executed, 22m33s (8 shards) |
| C22-RC14 | candidate | full portal suite, lint | 473 files, 6294 passed; lint clean |
| RC14 tree | plan §2.3 (T09) | M2.a to M2.f, M3.a to M3.h, T03 reproductions | as before; no new failure except F-C22-039 |
| C22-RC15 | T18 | new tests before, then affected database and portal tests | failed before; 83 database and 14 portal tests passed; type, lint, format clean |
| C22-RC16 | T19 | new test before, then `test_system_roles.py` and related | 1 failed before; 82 passed after |
| C22-RC17 | T20 | encounter page tests | 3 failed before; 36 passed after |
| C22-RC18 | T21 | relationship panel tests | 1 failed before; 96 passed after |
| C22-RC19 | T22 (reverted) | full portal suite, three runs | 6304 passed, 1 failed (`CharacterPublicProfilePage.test.tsx` release-dialog focus; 5 of 5 passed alone); then 6303 passed, 2 failed (`CampaignLayout.contextTransition.test.tsx`, intermittent, and a race in a new test, fixed); then 6305 passed. The initial failures stand |
| C22-RC20 | T23 | full portal suite | 473 files, 6298 passed |
| C22-RC20 | T23 | session, quest, public profile and claim lifecycle recovery probes | passed; the first attempts failed in the probe scripts (an unchanged title, a claim already in review) and were rerun |

Historical reruns of carried evidence are in section 1.2.

## 5. Environment manifest

S01 used no application stack, database or browser.

| Item | S01 (documentation checks) |
|---|---|
| Host | Windows 11; the repository checkout |
| Tools | Python 3.12.13; uv 0.11.32; git 2.53.0.windows.1 |
| Database, API, portal, browser, assistive technology | none started or contacted |

S02 database runs (T01, T02):

| Item | Value |
|---|---|
| PostgreSQL | 18.4, UTF8, task-owned cluster in the session scratch directory, loopback port 55432, disposable |
| Variables | every database URL set explicitly to that cluster; no `.env` fallback |
| Python | the checkout's virtual environment (3.12) |
| API, portal, browser, assistive technology | none started for T01 or T02 (route probes used the in-process test client) |

S02 browser runs (T03, T04): see [reproductions §1](p15-c22-s02-reproductions.md#1-environment) and [journeys §1](p15-c22-s02-journeys.md#1-environment). Ports 8011 (API) and 5183 (portal); Chrome 159.0.8154.58 headless; no assistive technology.

For S02 onwards, record per run: PostgreSQL version and cluster (task-owned, loopback, disposable, every database variable set explicitly), API and portal ports (never 8000 or 5173), portal build, browser and AT versions, fixtures and substitutions (DR-8), and the artifact directory outside the repository ([plan section 7](p15-c22-release-verification-plan.md#7-slices-and-tasks)).

S02 walkthrough (A to K and the rest of L): a fresh disposable instance, database `dnd_ai_ak` on the task cluster; API 8011 and production portal build 5183, rebuilt at each portal candidate; Chrome 159 headless driven by `playwright-core`; no assistive technology. See [journeys §1](p15-c22-s02-journeys.md#1-environment).
