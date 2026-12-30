# P15-C22 validation record

**Opened by P15-C22-S01-T03 (Sonnet, 2026-12-12)** under the [C22 plan](p15-c22-release-verification-plan.md). Written for: the slice reviewers and whoever runs S02 to S05.

This record holds C22 candidates, results, findings, reruns and environments. Dated execution results and failed runs are retained; later entries update current dispositions without erasing that history. **At opening, no product check had run. S02 and S03 results and their completed-slice reviews are recorded below; both slices are reviewed PASS WITH VERIFICATION LIMITS. No checkpoint or owner acceptance is implied.** The [checklist](p15-c22-validation-checklist.md) lists the checks; the [ledger](acceptance-ledger.md#c22-run-candidate-c22-rc1) holds guide-task results.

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
| **C22-RC21** | `e3a1d90a` | [F-C22-022](#f-c22-022) (T25) | `portal/src/pages/SessionRunPage.tsx`, `components/sessionRun/reportUnsaved.ts` (new), `components/TravelSection.tsx`, `components/AwardItemSection.tsx`, `components/CampaignClockCard.tsx`, test `App.sessionRunLeave.test.tsx` | unchanged | portal suite, lint, build; H2 and the T03 run log |
| **C22-RC22** | `b5cf9818` | [F-C22-037](#f-c22-037) (T26) | `src/dnd_ai/queries/timeline_history.py` (new), `queries/world_explorer.py`, tests `test_branch_inherited_events.py` (new), `test_api_event_explanations.py` | unchanged | World Explorer, explanation, event-authoring, origin and timeline database tests |
| **C22-RC23** | `147d595a` | [F-C22-037](#f-c22-037) (T27) | `queries/event_explanations.py`, `queries/event_authoring.py`, `api/event_corrections.py`, tests `test_branch_inherited_events.py`, `test_api_event_corrections.py` | unchanged | the same database tests |
| **C22-RC24** | `24eea8ab` | [F-C22-037](#f-c22-037) (T28) | `portal/src/pages/EventPages.tsx`, `types/eventAuthoring.ts`, test `App.eventCorrections.test.tsx` | unchanged | portal suite, lint, build; K3, L11, J8 and J9 on the branch; full backend suite |
| **C22-RC25** | `e2c69191` | [F-C22-025](#f-c22-025) (T30) | portal: `hooks/outcomeUnknown.ts` (new), `hooks/useAuthoringMutation.ts`, the guarded editors and pages of §3.19 | unchanged | portal suite, lint, build; editor leave probes, H2, M1.g |
| **C22-RC26** | `b2fdf2f2` | F-C22-002 (T31) | relationship restore command and route, `RelationshipEditor.tsx` | unchanged | affected database and portal tests; G6 |
| **C22-RC27** | `04e80416` | F-C22-001 (T32) | `queries/organization_members.py`, `api/organization_members.py`, `OrganizationMembers.tsx` | unchanged | affected tests; G7, TC-36 |
| **C22-RC28** | `88b337a9` | F-C22-003 (T33) | `useCreateCampaignInvitation.ts`, `InvitationsSection.tsx`, `InvitationLeaveGuard.tsx` (new), `CampaignInvitationsPage.tsx` | unchanged | affected tests; V-DEF-04, E4 |
| **C22-RC29** | `d0cefa34` | [F-C22-036](#f-c22-036) (T34) | `components/world/ReplacedBy.tsx` (new), the three world readers, `WorldPublication.tsx` | unchanged | world and quest portal tests; J7, K1 |
| **C22-RC30** | `b4ee1d98` | F-C22-009 (T35) | `api/integration.py` | unchanged | integration, combat-sync and encounter tests |
| **C22-RC31** | `bff4a34c` | F-C22-001 (T32 follow-up) | `api/world_explorer.py`, `queries/organization_members.py`, `WorldOrganizationDetailPage.tsx`, `types/world.ts` | unchanged | full portal and backend suites; G7; J7, K1 |
| **C22-RC32** | `7cacbd4d` | [F-C22-044](#f-c22-044) (S03-T03) | `scripts/bootstrap_admin.py` (docstring/usage text) | unchanged | executable-path change under §2.1, even though behavior is unchanged; login-name regression and documented bootstrap rerun. T01 bootstrap reran at `ab459ea9` (same executable tree); other T01 installation/migration rows and T02 carry by disjoint impact sets |
| **C22-RC33** | `b48652a5` | [F-C22-047](#f-c22-047) (S04-T03) | `portal/src/App.css` | unchanged | stylesheet test; Access pages at all widths |
| **C22-RC34** | `fc7856e6` | [F-C22-048](#f-c22-048) (S04-T04) | `portal/src/components/EntityLifecyclePanel.tsx` | unchanged | panel tests; lifecycle dialogs |
| **C22-RC35** | `1bb85b0c` | [F-C22-049](#f-c22-049) (S04-T05) | `portal/src/components/KnowledgeCard.tsx`, `navigation/knowledgeReturnFocus.ts` | unchanged | return-focus tests; Knowledge journeys |
| **C22-RC36** | `09249ea6` | [F-C22-050](#f-c22-050) (S04-T06) | `portal/src/pages/SessionRunPage.tsx` | unchanged | Run page tests; full portal suite; every S04 scripted check. All four are local changes (§2.3): no shell, router, dialog primitive, dependency or backend file. S03 rows carry: no migration, model, seed, recovery tool, image or Compose change |
| **C22-RC37** | `53b60684` | [F-C22-051](#f-c22-051) (S05-T04) | portal: `utils/eventEffectLabels.ts` (new), `pages/EventPages.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |
| **C22-RC38** | `811da442` | [F-C22-052](#f-c22-052) (S05-T05) | portal: `items/useItemOperation.tsx`, `items/ItemWorkspace.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |
| **C22-RC39** | `556a9875` | [F-C22-053](#f-c22-053) (S05-T06) | portal: `EntityLifecyclePanel.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |
| **C22-RC40** | `2960506a` | [F-C22-054](#f-c22-054) (S05-T07) | portal: `authoring/RelationshipEditor.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |
| **C22-RC41** | `6d2d8fc1` | [F-C22-055](#f-c22-055) (S05-T08) | portal: `knowledge/KnowledgeRoster.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |
| **C22-RC42** | `815b0887` | [F-C22-056](#f-c22-056) (S05-T09) | portal: `EntitySourcesSection.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |
| **C22-RC43** | `0f4f6203` | [F-C22-057](#f-c22-057) (S05-T10) | portal: `AwardItemSection.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |
| **C22-RC44** | `82d7aec8` | [F-C22-058](#f-c22-058) (S05-T11) | portal: `quests/QuestWorkspace.tsx`, `quests/QuestProgressPanel.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |
| **C22-RC45** | `a127b03d` | [F-C22-060](#f-c22-060) (S05-T13) | portal: `pages/WorldsPage.tsx`, test | unchanged | the correction's test and the affected test files; all rerun together at RC45 |


**Intended final candidate (S05-T01, 2026-12-13).** C22-RC36, `09249ea6eeb64373ec4f7a9c0d925f8a2509cb45`. [The S05 reconciliation](p15-c22-s05-reconciliation.md) gives each checklist row's state at it. 134 rows owe a scripted rerun under plan §2.3, so this record is not yet complete at the final candidate.

**Candidate after the S05 corrections (2026-12-14).** **C22-RC45, `a127b03d83161df8ebde31a79dcbdc3cc6e516e8`** is the intended final executable candidate and supersedes RC36 above. The later commit `c46552c9` changes one test file. All 134 rows were run at RC45 ([reconciliation section 9](p15-c22-s05-reconciliation.md#9-the-134-rows-at-c22-rc45-2026-12-14)). S05 task commits T04 to T14 are not independently reviewed.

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

The 134 rows rerun at C22-RC45 are tabled in [reconciliation section 9](p15-c22-s05-reconciliation.md#9-the-134-rows-at-c22-rc45-2026-12-14) and are not repeated here. The entries below keep their original candidates.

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
| V-INS-01 | C22-RC31, RC32 | `bff4a34c`, `7cacbd4d` | D, S (one sign-in) | no persona beyond the bootstrap administrator; disposable Compose project and native cluster ([section 5](#5-environment-manifest)) | **Passed with corrections** (S03-T01): upgrade, check, round trip, seed, start, bootstrap and sign-in. The documented bootstrap command failed at RC31 ([F-C22-044](#f-c22-044)) and passed at RC32; host access by `localhost` was unusable ([F-C22-045](#f-c22-045)) | [S03 evidence](p15-c22-s03-recovery.md); `dnd_ai_evidence_20261212/c22-s03/` |
| V-INS-02 | C22-RC31 | `bff4a34c` | D | GM, player and denied player; two disposable Compose projects | **Passed with a documentation correction** (S03-T02): 240 tables, schema, ownership, grants and 93 persona reads match. The documented drill environment file failed ([F-C22-046](#f-c22-046)); the corrected file ran the drill at `ab459ea9` | [S03 evidence](p15-c22-s03-recovery.md); `dnd_ai_evidence_20261212/c22-s03/` |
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
| V-BLD-05 | C22-RC5 | `fbb01462` | S | GM, disposable instance ([journeys](p15-c22-s02-journeys.md#35-sections-a-to-k)) | **Passed** (G1; original criterion wording later corrected to require revelation before discovery) | `dnd_ai_evidence_20261212/c22-s02/ak` |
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
| V-REL-08 | C22-RC24 | `24eea8ab` | S | GM (`ak.gm`), T29 instance ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)) | **Passed** for leaving the page (F-C22-022 corrected by T25): a path change with typed log, notes, journey, award or time asks; reload prompts; sections, stages and Back/Forward free. Handoff and focus stay with F-C22-008 (D-11, S04) | `dnd_ai_evidence_20261212/c22-s02/t29`, 013h2, 014h2others, 016awardclock |
| V-MNT-03 | C22-RC24 | `24eea8ab` | S | ADMIN, PLAYER-A, T29 instance ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)) | **Passed** (K3 rerun; F-C22-037 corrected by T26 to T28): pre-branch narrative events inherited read-only, post-branch and mechanical parent events absent, nested ancestry capped | `dnd_ai_evidence_20261212/c22-s02/t29`, 017k3, 021j8branch, 022nested |
| V-EVT-01 | C22-RC24 | `24eea8ab` | D (HTTP), S | GM (`ak.gm`), T29 instance ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)) | **Passed** (L11 rerun): sibling isolation unchanged | `dnd_ai_evidence_20261212/c22-s02/t29`, 018l11 |
| V-RUN-09 | C22-RC24 | `24eea8ab` | S | GM (`ak.gm`), PLAYER-A, T29 instance ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)) | **Passed with administrative setup**: the resource was tracked by `track_character_resource` (no route; OD-C18-1 option (a)); spend, restore, bounds, untracked and player refusals. Equivalence to an owner-supplied fixture is D-12 | `dnd_ai_evidence_20261212/c22-s02/t29`, `setup/track_i9.py`, 006i9, 007i9pa |
| V-GATE-07 | C22-RC24 | `24eea8ab` | S | `ak.gm`, `t29.gm`, `ak.admin`, T29 instance ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)) | **Group E reruns run**: C3 and D1 compare, D2 step 4, E6 step 5 with guide-equivalent GMs; J5/K8 GM refused, Campaign Owner allowed. **Equivalence remains the owner's decision (D-12)** | `dnd_ai_evidence_20261212/c22-s02/t29`, 003gm, 004j5k8, 005j5page |
| V-DEF-10 | C22-RC31 | `bff4a34c` | D, S | GM, T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed** (G6): blank and space-only reasons refused with no write; the restore and its reason are in the audit row. F-C22-002 awaits review | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-BLD-10 | C22-RC31 | `bff4a34c` | S | GM, T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed**, restore-reason step included (G6); the other G6 steps stand from C22-RC6 | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-DEF-08 | C22-RC31 | `bff4a34c` | D, S | GM, PLAYER-A, T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed** (G7, TC-36): card and reader say "Latest recorded status" with "effective" or "takes effect at"; no projection. F-C22-001 awaits review | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-BLD-11 | C22-RC31 | `bff4a34c` | S | GM, PLAYER-A, T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed** (G7); membership visibility stands from C22-RC6 | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-REV-07 | C22-RC31 | `bff4a34c` | S | GM, PLAYER-A, T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed** (J7): both replacement links open the replacement; editor Publication section links it. Other J7 steps stand from C22-RC13; lifecycle code unchanged | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-MNT-01 | C22-RC31 | `bff4a34c` | S, D | GM, PLAYER-A, T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed** (K1): draft equals the missing-id answer, archived place readable by reference, superseded and archived absent from the player list, replacement followed. Hidden and unavailable replacements are database and component tests | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-DEF-04 | C22-RC30 | `b4ee1d98` | S | ADMIN (`ak.admin`), T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed** for the safeguards: leaving with a shown token or after a lost response asks; dismissing releases it. The two residual D-4 cases are not covered | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-DEF-05 | C22-RC31 | `bff4a34c` | D, S | ADMIN, GM, T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed for the accepted scope** (D-5): under a `canon.edit` deny on Mara the public-profile read and player-profile GM read answer 404; detail, sheet, inventory, identity and portrayal reads stay 200. Unchanged by the deny, as DEF-016 records | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-ENC-02 | C22-RC31 | `bff4a34c` | D | no persona (tests), T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed**: member encounter-read rule on `target_encounter_id`, Foundry contract kept (`test_api_integration.py`, sharded run). F-C22-009 awaits review | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-REL-03 | C22-RC31 | `bff4a34c` | D | no persona (tests), T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | Authoring rows **preserve** (`test_character_authoring_under_deny.py`, T36). Aggregate rows: **Phase 15 limitation** (D-7, `p16-deny-aggregate`), not a pass | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-REL-01 | C22-RC31 | `bff4a34c` | D | no persona (tests), T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | No leak past the branch point passes (sharded run). Typed-state inheritance: **Phase 15 limitation** (D-8, `p16-branch-state`), not a pass | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-REL-08 | C22-RC30 | `b4ee1d98` | S | GM, T38 instance ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | **Passed**: H2 and travel, award and clock leave checks; the Run page asks for unanswered writes. RC31 changes only the organization reader | `dnd_ai_evidence_20261212/c22-s02/t38` |
| V-AX-05 | C22-RC36 | `09249ea6` | S | signed out, GM (`ak.gm`), PLAYER-A, OBSERVER, ADMIN (`ak.admin`), S04 instance ([scripted evidence](p15-c22-s04-scripted.md)) | **Scripted part passed**: 1424 loads, no page-level horizontal scroll or clipping (F-C22-047 corrected). Human spot checks Unexecuted | `dnd_ai_evidence_20261212/c22-s04` |
| V-AX-01 to V-AX-04 | C22-RC36 | `09249ea6` | H, A | none: Q-5 names no performer | **Unexecuted** ([human checklist](p15-c22-s04-checklist.md)). Scripted keyboard, dialog and focus observations are not results for these rows | none |
| V-REL-08 | C22-RC36 | `09249ea6` | S | GM, S04 instance ([scripted evidence](p15-c22-s04-scripted.md#32-final-pass-c22-rc36)) | **Scripted part passed**: section and stage changes focus the section heading (F-C22-050 corrected), draft kept, no horizontal scroll at the sizes run. Handoff, zoom and human judgement stay open (F-C22-008) | `dnd_ai_evidence_20261212/c22-s04` |
| V-REL-05 | C22-RC36 | `09249ea6` | H | none | **Unexecuted**: the open-list hover follows the Run page session (F-C22-006) | none |

## 3. Findings log

Format per [plan section 5.1](p15-c22-release-verification-plan.md#51-finding-record). Found in S01 by reading documents against accepted contracts and source; no product behavior was exercised. **No implementation mismatch and no product defect is logged.** Already-known open defects stay in the [defect register](defects.md) and are checklist rows V-DEF-01 to V-DEF-11.

### 3.1 Ambiguities

For each: found in S01-T01, C22-RC1, document review; no reproduction; severity not graded (no demonstrated defect); reruns none. The named checklist parts are `Blocked` on the decision; the rest of each row runs.

| ID | Expected (what is missing) | Sources read | Affected records and rows | Disposition | Remaining uncertainty |
|---|---|---|---|---|---|
| F-C22-001 | Organization status at Now for a future-dated status | DEF-008; register org-clock | org-clock; V-DEF-08, V-BLD-11 | owner question Q-1. **Decided D-3 (2026-12-13)**; correction S02-T32 planned ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) | Current behavior not exercised |
| F-C22-002 | Restore reason for a relationship | DEF-DOC-01; entity lifecycle restore contracts (silent for relationships) | restore-reason; V-DEF-10, V-BLD-10 | owner question Q-2. **Decided D-2 (2026-12-13)**; correction S02-T31 planned ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) | — |
| F-C22-003 | Issuer recovery, duplicate handling and revoke/reissue after a lost invitation response or panel. (Wording narrowed 2026-12-12 under F-C22-014; it first also named the authorization boundary, which access control §3m already settles.) | DEF-010 (5, Medium, proposed) | invite-token, risk; V-DEF-04 | owner question (not among Q-1 to Q-5). **Decided D-4 (2026-12-13)**: correction S02-T33 planned; residual risk recorded ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) | Recovery design needs the decisions DEF-010 names |
| F-C22-004 | Whether a per-character `canon.edit` deny narrows view tier and inventory | DEF-016 (4, Medium, proposed); access control §3v; ADR 0021 §2.9 | risk, deny-matrix; V-DEF-05, V-REL-03 | owner question (not among Q-1 to Q-5). **Decided D-5 (2026-12-13)**: accepted P15 scope kept; V-DEF-05 in S02-T38 ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) | S02-T02 may narrow it |
| F-C22-005 | Party travel membership instant and preview mismatch behavior | register travel-policy; DEF-007 follow-up U1 | travel-policy, travel-delivery; V-REL-07, V-RUN-04 | owner question Q-4 | Party travel is known to use the open-end rule; not rerun |
| F-C22-006 | Intended timeline placeholder hover | register hover-case | hover-case; V-REL-05 | owner disposition after S02-T03 | Never reproduced |
| F-C22-007 | Intended GM quest-party availability | register quest-party | quest-party; V-REL-06 | owner disposition after S02-T03. **Closed by owner disposition D-11a (2026-12-13)**: accepted as intended ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) | Never reproduced |
| F-C22-008 | Run Session log handoff, focus, scroll, narrow layout | register run-log; guide H2 settles draft retention only | run-log; V-REL-08 | owner disposition after S02-T03. **Decided D-11b (2026-12-13)**: accepted as intended; open until the S04 human session ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) | Never reproduced |
| F-C22-009 | Whether encounter sync status is readable under `campaign.view` | DEF-009 follow-up; register encounter-refs | encounter-refs; V-ENC-02 | owner disposition. **Decided D-10 (2026-12-13)**; correction S02-T35 planned ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) | Behavior not exercised |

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
| Disposition | owner question: is inheritance at the branch point required in Phase 15, a recorded limitation, or P16 scope? V-REL-01's inheritance part is blocked. The committed tests assert only that nothing after the branch point leaks. **Decided D-8 (2026-12-13): moved to Phase 16** with a P15 limitation (lifecycle §9) and the P16 obligation `p16-branch-state` ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)). V-REL-01's inheritance part is recorded as that limitation in S02-T38 |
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
| Disposition | owner question: does the whole-character deny reach identity and portrayal authoring (reads and updates)? Not changed. **Decided D-6 (2026-12-13): it does not**; access control §3v states it; the update routes are pinned by S02-T36 ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) |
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
| Disposition | owner question: which of these must refuse a caller denied the character, and what should a party operation do with a denied member? Not changed; a rule would be new behavior ([plan §5.4](p15-c22-release-verification-plan.md#54-when-a-correction-is-not-bounded)). **Decided D-7 (2026-12-13): moved to Phase 16** with a P15 limitation (access control §3v) and the P16 obligation `p16-deny-aggregate` ([§3.18](#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13)) |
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
| Disposition | Historical owner question, with F-C22-008. **Reclassified** as a defect against portal behavior "Unsaved changes" ([§3.16.2](#3162-the-other-open-questions) Group A); **corrected by S02-T25** (`e3a1d90a`, C22-RC21) ([§3.17](#317-s02-tasks-t24-to-t29-opus-2026-12-13)); **closed by the completed-slice S02 review** (§3.20). F-C22-008 remains open for S04. |
| Reruns | H2 and the T03 run log at C22-RC24, passed ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)) |
| Remaining uncertainty | Reload and closing the tab were not tried before the fix; after it, reload raised the browser prompt. F-C22-008 (handoff, focus) is separate |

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
| Disposition | Historical owner question. **Decided D-1 (2026-12-13)**: confirmed input is saved; warn about newer input or an unknown outcome. Corrected by S02-T30; **closed by the completed-slice S02 review** (§3.20). T22 remains reverted reference history. |
| Reruns | T38 editor and Run-page probes at RC30; see §3.19 and journeys §3.9 |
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
| Disposition | Historical block pending D-9. **Decided D-9 (2026-12-13)**: link when the reader may open the replacement; corrected by S02-T34 and **closed by the completed-slice S02 review** (§3.20) for the implemented world-record readers and publication surface only. No item or character reader coverage is claimed. |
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
| Disposition | Historical open proposal. **Assessed bounded** ([§3.16.1](#3161-f-c22-037-inherited-narrative-events-in-a-branch-campaign)); **corrected by S02-T26 to T28** (`b5cf9818`, `147d595a`, `24eea8ab`; C22-RC22 to RC24) ([§3.17](#317-s02-tasks-t24-to-t29-opus-2026-12-13)); **closed by the completed-slice S02 review** (§3.20) for the scoped accepted narrative-event contract. Campaign Home stays campaign-local (not a defect). D-8 typed-state inheritance remains a P15 limitation assigned to P16, not a pass. |
| Reruns | K3, L11, J8 and J9 on the branch, a nested branch and the full backend suite at C22-RC24, passed ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)) |
| Remaining uncertainty | Which other event readers need ancestry; `effective_events` is the only ancestry-aware path tested. After T26 to T28: Home, session activity, the clock cause picker, grant targets and typed state are unchanged by design (§3.16.1); typed-state inheritance is F-C22-015. Latency was measured on a small data set only |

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

#### <a id="f-c22-043"></a>F-C22-043: Run-page unknown-outcome warning repeats the entry label

| Field | Content |
|---|---|
| Found | Completed-slice S02 review at C22-RC31 (`bff4a34c`), source inspection |
| Reproduction | On the Run page, type a log entry, submit it, then navigate while the mutation result is unknown and the typed value remains in the field. The leave dialog combines “a log entry whose result is not known” and “a log entry”. |
| Expected / actual | Expected: one concise warning naming the typed entry and its unknown result. Actual: “You have entered a log entry whose result is not known and a log entry. It may not have been saved.” The warning communicates the relevant states but repeats the label. |
| Track / supported path | Application presentation; GM Run-page workflow during an unresolved write with retained typed input. No business data is at risk from the wording. |
| Severity | **Low, 2/10:** exposure 1 (constrained timing in a supported GM workflow) + impact 1 (minor degradation) + triggerability 0 (requires a write outcome to remain unresolved while text remains) + detection/recovery 0 (visible wording) + blast radius 0 (one dialog/user). |
| Disposition | **Open, nonblocking.** Does not fail the S02 acceptance contract: the dialog correctly warns that the result is unknown and input may not have been saved. Register as a bounded follow-up in the existing C22 correction workflow, work-register item S02-T39. No code change in this review. |
| Smallest correction | Deduplicate or combine the log-entry phrase and add a focused assertion for the typed-plus-unanswered state. Verify the affected portal test and applicable portal checks when the follow-up is taken up. |
| Evidence / uncertainty | Inspected `portal/src/pages/SessionRunPage.tsx` around the `useReportUnsaved` descriptions and the combined Run-page handoff requirement. No additional product test was run during the review. |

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
- **Why it was reverted (T23, `13762d4a`).** This record had already left the question to the owner and found no accepted requirement either way. Changing it was a policy decision, not a correction. The commit's message and test comments used F-C22-043 for that proposal, but no finding was opened then; this review assigns the identifier to the distinct combined-warning wording finding in §3.20.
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

### 3.16 Owner decision package and reassessment (Opus, 2026-12-13)

Planning record. No product test, browser run, database or migration was run, and nothing was implemented. Nothing here closes, accepts or defers a finding: the classes, grades, dispositions and reruns recorded above are unchanged. Where this section reads a finding differently against an accepted source, that is a proposal for the S02 review and the owner. The owner-facing summary is [plan section 6.6](p15-c22-release-verification-plan.md#66-decision-package-after-s02-2026-12-13).

**Starting state.** `phase15/completion` at `738b2cc9ed8c7ba2c34f36b668687b570163b2fe`, equal to origin, clean; `origin/main` (`591a19ba`) is an ancestor. RC20 (`13762d4a`) has the same trees as RC18 (`2c5cb865`): `src` `7a04202a`, `portal` `0e8bdea3`, `tests` `7b014645`, `database` `fd7c4345` (unchanged since RC1), `scripts` `fcab7887`, `foundry-module` `315cd0ac`. No executable path changed in `13762d4a..738b2cc9`. RC19 (T22) and its revert (T23) stay recorded as they happened.

#### 3.16.1 F-C22-037: inherited narrative events in a branch campaign

**Assessment: a demonstrated defect against an accepted contract, bounded under [plan section 5.4](p15-c22-release-verification-plan.md#54-when-a-correction-is-not-bounded). No owner policy decision is needed; the questions the proposal asked are answered by accepted sources below.**

- **The contract.** [Entity lifecycle section 9](../ENTITY_LIFECYCLE.md#9-branching-timelines), items 4, 5 and 7; section 9.1: "Inheritance is by world-time position, exactly as `effective_events` computes it: a parent event recorded *later* at a world time at or before the branch point is pre-branch history by definition and is inherited." Section 9's status line already says "Events and clocks have ancestry-aware reads", and [worlds and play](../explanation/worlds-and-play.md) says "Effective event history follows ancestors only through that point." The World Explorer, explanation and GM event reads do not do this (K3 at RC13).
- **What it is not.** Narrative events are shared timeline history ([ADR 0021 §3.1](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md), table), not campaign mechanics. It is separate from typed-state inheritance ([F-C22-015](#f-c22-015); section 9 item 6, which the lifecycle document itself marks unresolved) and from material history, which [ADR 0021 §4.11](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#material-timeline-history) gives to Phase 16 ("Phase 16 defines branch inheritance for material history").
- **Why it is bounded.** It adds no feature (the contract and `campaign.effective_events` exist), no domain concept or route family, changes no accepted contract or ADR, needs no unresolved policy (below) and changes no architecture (a predicate in three existing query modules, one additive response field, a read-only state in two portal pages). It is several task commits. Size alone does not move it out of C22 (plan section 5.4; [review §3.14](#314-independent-review-of-s02-work-so-far-codex-2026-12-13)).

**What the accepted sources already settle.**

| Question (proposal item) | Answer | Source |
|---|---|---|
| Do a parent campaign's denies or allows apply to branch readers? (2) | No; the route campaign's authorization governs. A grant or deny belongs to a membership or an access group of its own campaign, so a parent grant cannot reach a branch member's access context. The branch campaign's own denies (entity `campaign.view`, character discovery, the player-character gate, draft rules) apply to inherited events and to everything they name, as for its own events | [Access control §3k](../api/ACCESS_CONTROL.md) (grantee is a campaign membership or access group); §3ae ("every existing audience, deny … check still applies first"); ADR 0021 §3.5 |
| Can a branch campaign place an event-targeted grant or deny on an inherited event? | No. An `event_id` target must belong to the route campaign or be campaign-less and visible (§3ae "Grant targets"; the revision 080 scope trigger). A branch GM therefore cannot hide one inherited event with an event deny; they can deny the records it names. Allowing it would change the target-scope contract: separate scope | Access control §3k, §3ae |
| How do corrections made after branching interact? (3) | By world-time position and current status. A parent event recorded after branching at a pre-branch world time is inherited (§9.1). A correction records its correcting event at the original's own world time on the original's timeline and moves the original to `corrected` or `voided` ([lifecycle §8.2](../ENTITY_LIFECYCLE.md#82-historical-corrections)). So a parent correction or void made after branching changes what the branch inherits, as `effective_events` already does for state. Recording time does not decide inclusion; effective world time does, against each ancestor's cutoff (the branch point of the timeline below it); status is read as it is now. A replacement placed after the branch point is not inherited, and the link to it is omitted (§3ae "Links") | Lifecycle §8.2, §9.1 |
| May a branch correct, void, cite as a cause, or grant on an inherited event? | No. Correction requires the event to be on the route campaign's timeline ([ADR 0021 §3.3](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md), corrections item 1; `commands/event_corrections.py`); new events belong only to the branch (§9 item 7); a clock cause must be visible to every campaign on the route timeline (§3ae). Reading an event does not authorize correcting it | ADR 0021 §3.3; lifecycle §9; access control §3ae |
| Should Campaign Home include inherited events? (4) | No. Recent events are the route campaign's own (`events.campaign_id = route`, the existing filter recorded in the [C16 plan](p15-c16-origin-aware-event-visibility-plan.md) surface table and kept by C16). A sibling campaign's narrative events on the **same** timeline are already absent from Home while readable in the World Explorer (guide L11, passed at RC13). An inherited event is another campaign's event, so the same rule excludes it. The Home part of the F-C22-037 observation is therefore not a defect | C16 plan; guide L11 |
| Which effects are shown? | Unchanged §3ae rules: `shared_narrative` effects are shown; `campaign_mechanical` and `shared_knowledge` effects only to their origin campaign, which is never the branch campaign. A parent event whose effects are all mechanical or knowledge is not visible in the branch; a mixed one shows its narrative part | Access control §3ae; ADR 0021 §3.3 |
| What does an inherited event name or link? | Its narrative part follows the rules that already apply to another campaign's event on a timeline: participants and locations filtered by the branch caller's denies and discovery; party and session references bounded to the route campaign, so the parent's session is never linked (the GM view must apply the same bound to its `session_id`). GM-only details and correction reasons go to the branch's `canon.edit` holders, as `get_event_authoring_view` already returns them for another campaign's narrative event (it filters by timeline and origin disclosure, not by campaign). No source sets a stricter rule; the proposal's "not named in the branch" would be new policy and is not adopted here | Access control §3ae ("Mixed events", "Links"); `queries/event_authoring.py` |
| Parent drafts? | Never inherited: a draft is not history (`effective_events` returns recorded events only; a draft-only world time is not a branch point, §9.1). The branch's draft allows and denies apply to its own drafts only | Lifecycle §9.1; migration 059 |

**A correction to the proposal.** `effective_events` returns `recorded` events only, while the own-timeline World Explorer shows `corrected` originals and hides only `voided` ones (`queries/world_explorer.py`). Using `effective_events` ids directly would hide a corrected parent original that the parent's own readers show. The history predicate should be: the route timeline's own events under today's rules; **or** an event returned by `effective_events(route timeline)` that is on an ancestor timeline; **or** a `corrected` original on an ancestor timeline whose correcting event is returned by `effective_events(route timeline)`. The last clause relies on §8.2 placing the correcting event at the original's world time on the original's timeline; a test pins that. This uses the existing function, needs no migration and does not re-implement the ancestry walk. (A new read-only SQL function returning the ancestry bounds would also work but needs a migration revision and S03 reruns.)

**Proposed correction scope.**

| Reader | Change | Unchanged |
|---|---|---|
| World Explorer search list, counts, keyset paging (`queries/world_explorer.py`, search predicate) | The history predicate, inside the statement, before `LIMIT`, paging and `count(*)` | Own-timeline draft and voided rules |
| Discoverability (`_entity_discoverable_expr`): relationship participants, knowledge source-event redaction, links | The same predicate, kept aligned with search | — |
| World event detail (`get_event_view`) | Accepts an inherited event; 404 for a post-branch parent event, a parent draft or a voided event | Participant and location filtering |
| Explanations and event references (`event_explanations.explain_events`, `_event_refs`) | Admit inherited events; cause, correction and replacement links only to events the same predicate admits | Session and party bounds |
| GM event view (`event_authoring.get_event_authoring_view`) | Readable for an inherited event; one additive boolean (for example `inherited`) so the portal offers no Void or Correct and requests no correction preview; `session_id` bounded to the route campaign | The correction routes keep their 404 for inherited events |
| Portal GM event page and world event page | Read-only inherited event: no Void or Correct, no preview request, a plain note such as "Recorded before this timeline branched. It can be corrected only where it was recorded." Never names the parent campaign | — |
| Not changed | Campaign Home recent events; session activity; the clock cause picker and advance; event grant targets; the correction commands; `effective_events`; typed-state readers (F-C22-015) | — |

Documentation in the same commits: access control §3ae (an "Inherited events" bullet), the lifecycle §9 status line, the operations catalog for the new field, portal behavior for the read-only page.

**Regression tests (fail before, pass after).** A pre-branch parent event in list, counts, search, detail and explanation. A post-branch parent event absent everywhere, counts and links included. Nested branches (a grandparent capped at the parent's branch point). A parent event recorded after branching at a pre-branch time is inherited. A parent draft is never inherited. A parent void after branching removes the event. A parent correction after branching shows the corrected original and the correcting event, and the replacement only when its time is pre-branch. Mechanical-only and knowledge-only parent events hidden; a mixed one shows its narrative part. A branch entity deny and an undiscovered character hide or omit as for own events. Player audience. No parent session link. GM view `inherited` true and correction preview, void and correct answer 404. An event-targeted grant on an inherited event is refused. Counts equal the rows shown. Sibling-campaign isolation (the L11 cases) unchanged.

**Reruns and compatibility.** `test_event_origin_visibility.py`, `test_event_origin_corrections.py`, the World Explorer, explanation, event-authoring and timeline tests; the portal event-page tests; scripted K3, L11 and the J8/J9 player crawl on the branch campaign; a sharded backend run, because the World Explorer and explanations are shared readers ([plan section 2.3](p15-c22-release-verification-plan.md#23-what-carries-to-a-new-candidate)). Measure list and count latency on a three-level branch against the own-timeline baseline and record it; no threshold is invented. No migration, so S03 is not affected.

**Consequences.** Branch members newly see the parent's pre-branch narrative events, as a sibling campaign on the same timeline already does. While F-C22-015 is unresolved, a branch can show a parent's pre-branch "quest completed" event while the branch's own quest shows no status. A branch's visible past follows later parent corrections of pre-branch history (§9.1). The finding is recorded as Medium without rubric components; the S02 review should score it.

**Proposed tasks:** S02-T26 (World Explorer reads, tests, access control and lifecycle text), S02-T27 (explanations, references and the GM view field, tests, operations catalog), S02-T28 (portal read-only inherited event, tests, portal behavior); one commit each, then the reruns above.

#### 3.16.2 The other open questions

**Group A: leaving a page with typed input (F-C22-022, F-C22-025, F-C22-008).**

- **F-C22-022 is a defect, not an ambiguity.** [Portal behavior](../reference/portal-behavior.md), "Unsaved changes": "A dirty form holds in-app navigation that changes the path (a data router's blocker) and sets a `beforeunload` prompt." Observed at RC3 and again on the RC14 tree: Run Session log entry and GM notes typed, sidebar **Quests**: both lost, no prompt. Section and stage changes are query-only and stay non-departures (guide H2, passed). **No owner decision.** Proposed correction S02-T25: the Run page's unsaved inputs (log entry, GM notes, travel choices, award recipient, half-entered time) hold path changes and set the `beforeunload` prompt; an unresolved log or travel attempt (`holdUnresolved`) also asks. Regression: a portal test that fails before; scripted rerun of the T03 run-log steps and H2. Suggested grade for the reviewer: Medium (typed input lost on a normal path, no warning).
- **F-C22-025, by state.**

| State | Accepted source | Observed | Assessment |
|---|---|---|---|
| Input the server confirmed saved (read-backs pending or failed) | Portal behavior, "Write outcomes and refresh": three outcomes, "a page must not blur them"; "Settings after a confirmed save": edits are measured "against what the server is known to hold (the loaded values, or the values of a confirmed save whose re-read has not arrived)" | Claim, quest details and quest stage ask "It has not been saved" while read-backs run; session details and the public profile also after the read failed | Saying confirmed input "has not been saved" blurs confirmed with not-confirmed. The settings rule fixes what counts as unsaved, but is written for the settings form only |
| Newer input typed after the save | Settings rule; the general guard | Asked | Settled: must ask |
| The follow-up read failed | Write outcomes: the write is `confirmed`, its key and body spent, recovery is a read | Two editors ask | Nothing from that write is unsaved |
| The write outcome is unresolved (network or server failure) | Write outcomes: "we cannot tell whether this was saved"; the input is kept | Not separately probed | Must ask; "It has not been saved" overstates it, "may not have been saved" matches |

  **Owner decision needed, narrow:** is the settings rule the rule for every guarded editor? **Recommended: yes.** Consequence: one new correction task, using T22 (`044346ef`) as reference rather than reverting T23: each guarded editor compares with the values the server confirmed; the two editors that ask after a failed read stop asking for confirmed input; the unresolved state asks with "may not have been saved"; the other guarded editors are audited for the same pattern. Reruns: the five editors' leave probes, M1.g (V-FEAT-17), and V-DEF-01 to 03 samples. Only the leave-prompt observation waits on this.
- **F-C22-008 (handoff, focus, scroll, narrow layout).** Guide H2 settles draft retention across sections, stages and Back/Forward; it passed. Observed: focus to the page heading after a stage change, to the section link after a section change; no overflow at 390 px. No accepted text found that this contradicts. Leaving the page is F-C22-022. **Owner disposition:** recommended to accept the observed handoff and focus behavior, subject to the S04 human session (keyboard, 200% and 400% zoom). The run-log record can then close after F-C22-022's fix and S04.

**Group B: character deny boundaries (F-C22-004 with DEF-016, F-C22-019, F-C22-020).** The accepted rules are distinct and stay distinct: a whole-character `campaign.view` deny suppresses discovery, profiles, mechanics and play from every source ([ADR 0021 §2.9](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md); applied to GM routes and perspectives by T05); an operation-specific deny blocks only that operation; view tier, inventory, authoring and aggregate operations each have their own rule.

- **F-C22-004 / DEF-016.** A per-character `canon.edit` deny covers public-profile drafting and the player-profile GM read branch ([access control §3v, §3x](../api/ACCESS_CONTROL.md); deny matrix A-CANON), and "an operation-specific deny blocks only that operation" (ADR 0021 §2.9). Current behavior matches. DEF-016 asks whether to broaden it to the view tier, inventory and identity authoring; that changes an accepted contract (plan section 1.3), so it cannot be a C22 correction. **Owner decision:** keep the accepted scope for P15, or admit separate scope. **Recommended: keep.** Consequence: no code; V-DEF-05 runs to the accepted expectation; DEF-016 (4, Medium) needs a DR-9 risk decision recorded as "by design for P15"; a GM denied `canon.edit` on one character still sees its full sheet and inventory and can edit its identity.
- **F-C22-019.** ADR 0021 §2.9 lists discovery, profiles, mechanics and play; access control §3v says per-character denies do not enter the authoring reads, while a whole-character deny removes the profile. Identity and portrayal authoring are world definition work under world authority (stewardship) or C13 origin and delegation rights. **Owner decision needed** (the two sources are read differently). **Recommended:** the whole-character deny governs the campaign's discovery, profiles, mechanics and play, and does not reach identity or portrayal authoring. A campaign deny set by a campaign owner should not restrict world authoring, and a steward reads the definition through world authoring anyway. Consequence: no code; one clarifying sentence in access control §3v; V-REL-03's authoring rows become preserve.
- **F-C22-020.** No source says which aggregate operations are the denied character's "play". Observed: a GM denied the character still creates an encounter and an interaction actor naming it (201); travel and event probes inconclusive. **Owner decision needed.** **Recommended:** for P15, record a limitation: a caller denied a character can still name it in GM aggregate records (encounters, interactions, travel, events, sessions, party membership, item transfer, combat sync). Rule for later scope: a write naming a character the caller cannot discover is refused as an unknown id (404); existing records and other members' operations are unchanged. That touches about eight command families' target validation, so it is separate scope, not a focused correction. Exposure is low: these are GM operations and a whole-character deny on a GM is uncommon (F-C22-018, exposure 1). Consequence: V-REL-03's aggregate rows close as a limitation listed in the dossier.

**Group C: branch typed state (F-C22-015).** Lifecycle §9 item 6 implies inheritance and marks it unresolved (Fable C1); dungeon and quest readers read the requested timeline only. Typed state is one current row per timeline (for example `campaign.organization_state`, migration 076), so the parent's value **at the branch point** has to be reconstructed from history, not copied from the parent's current row. That is the effective-state service of [system architecture §9](../architecture/SYSTEM_ARCHITECTURE.md): architecture work, outside C22 (plan section 5.4). **Owner decision needed (scope).** **Recommended:** record a P15 limitation with destination Phase 16, beside material history, which needs the same reconstruction; keep the committed no-leak tests. Consequence: V-REL-01's inheritance part closes as a limitation; the dossier names its interaction with F-C22-037.

**Group D: policy and disposition questions.**

| Item | Accepted sources and observed | Decision needed? | Recommendation | Consequence |
|---|---|---|---|---|
| **Q-1** organization status at Now (F-C22-001, DEF-008) | No source defines the card. One current row per (timeline, organization), no history (`queries/organization.py`, migration 076). Walkthrough: a change dated after the clock shows as current | Yes | Show the latest recorded status with its effective time and, when that time is after the campaign clock, a plain "takes effect at …" note. A projection at the clock needs the reconstruction of Group C: later scope | A bounded query and portal wording task; G7, TC-36 and V-DEF-08 run to that expectation |
| **Q-2** relationship restore reason (F-C22-002, DEF-DOC-01) | Lifecycle §13: restoration requires "a restoration reason and source" (written for entities). Portal behavior, "Confirmation": restore is a consequential action with a modal dialog and a reason "required for restore". ADR 0017 and `restore_relationship` are silent. Observed: restore submits at once, no dialog, no reason | Yes, for the reason only. The missing dialog is already contrary to the Confirmation rule | Yes: a required reason in the confirmation dialog, recorded in the restore audit, as for every other restore | One bounded task (command and route accept the reason, audit, dialog); G6, V-DEF-10, V-BLD-10 unblock. If "no": the dialog without a reason, and G6 amended |
| **F-C22-003** invitation recovery (DEF-010, invite-token) | Redemption settled (access control §3m). Observed at RC19: a lost 201 says "could not be issued"; Issue again on the page replays without a duplicate; after a reload a second invitation is created without warning; leaving with the token shown asks nothing. The account-creation page asks "Leave without the activation link?" | Yes (design) | In C22: say it cannot tell whether the invitation was issued and point to the pending list; ask before leaving while an issue is pending or a token is shown. Leave duplicate detection and revoke-and-reissue to the invite-token design, with a DR-9 risk decision for the rest of DEF-010 (5, Medium) | One bounded portal task; V-DEF-04 runs to these expectations; the rest is a recorded limitation |
| **F-C22-036** replacement link on world records | The portal contract requires the link on the claim page only; the server sends `superseded_by` | Yes | Link to the replacement on world record readers when the reader can see it, nothing otherwise | One bounded portal task; J7 and K1 unblock. Alternative: amend J7 and K1 |
| **F-C22-009** encounter sync state under `campaign.view` | DEF-009 expected (ADR 0016 audience): unstarted preparation is not readable and references are limited to what the caller may discover; the sync-state read answers for any encounter id | Yes (disposition) | Apply the existing encounter member-read rule to `target_encounter_id` for callers without `canon.edit` | One bounded server task with a test; encounter-refs disposition recorded |
| **F-C22-028** source detach without confirmation | Portal behavior "Confirmation" lists archive, restore, reactivate, delete draft and supersede; detach is reversible and keeps history | No | Correct guide H4 step 8 and H11 (plan §4 rule 4) | Docs only. A confirmation would be new behavior, only if the owner wants it |
| **F2** archiving a place with live children | [ADR 0015](../adr/0015-typed-world-content-authoring.md) item 5 names the only archive precondition (an NPC with active user-character relationships); item 6: "Existing references to later-archived records are preserved"; lifecycle §12 keeps archived records available to references. Observed: accepted | No | Correct guide F2 step 3 | Docs only. A guard would be new behavior, separate scope |
| **F-C22-006** hover-case | Closed selects: no hover change; the open list cannot be observed headless | Not now | Add the open-list hover to the S04-T01 human checklist; close as not reproduced if the person sees no fault | Disposition after S04 |
| **F-C22-007** quest-party | No source states the GM list's options. Observed: the GM list has no party selector; quest progress offers Everyone and each associated party; players get a party selector | Yes (disposition) | Accept as intended | quest-party closes; no code |
| **I9** tracked NPC resource step | Blocked because no tracked NPC resource could be set up (RC9 to RC11). Not a policy question | No | Find whether any route records a tracked resource for an NPC; if none, log a finding (guide step or missing behavior) for the S02 review | Evidence task |

**Q-3, Q-4 and Q-5** are unchanged ([plan section 6.3](p15-c22-release-verification-plan.md#63-open-questions-for-the-owner-now)).

**Group E: fixture and persona equivalence (DR-8, V-GATE-07).** Assessed per tested obligation; the guide's GM is a Campaign GM with no world role before D2 and world Editor and Reviewer after, not a system GM and not Campaign Owner ([guide section 4](first-campaign-acceptance.md#4-personas-sessions-and-authority)).

| Substitution ([journeys §2](p15-c22-s02-journeys.md#2-substitutions-dr-8)) | Obligations exercised | Equivalent? | Rerun needed |
|---|---|---|---|
| Seeded world, campaign and subject names (M, L, T03) | Client recovery, filters, reproductions | Yes: names do not enter the behavior; A to K used the guide's own world | None |
| Seeded events written without effects (T03 §3) | V-EVT-03 explanations of real commands | No, for that part | None new: I2, I8, the T18 condition events and L tasks used real commands; map them to V-EVT-03 in S05-T01 |
| Mara Voss, The Lantern-Bearers, Tide Charm → Character A, the seeded party, The Warden's Lantern | Membership timing, controller item operations | Yes where the properties used match (carried, attunable; L9 exercised attunement) | None |
| Tide Watch → Campaign B (M2); a new campaign on Timeline A (L6, L11) | Startup preference (M2); sibling isolation on one timeline (L6, L11) | Yes: L6 and L11 used the Drowned Archive's timeline | None |
| Old Harbour created by API; portal setup steps by API; clock advanced three times | The behavior read after the setup | Yes for that behavior; not evidence of those setup screens, which their own tasks cover | None |
| ADMIN = `s02.gm` (platform administrator, Campaign Owner and GM, World Owner) | ADMIN tasks | Yes where the guide's ADMIN holds the same | None |
| GM = `s02.gm` for client-recovery steps (M1.a to d, f, g) | Save and read-back recovery | Yes: the guide GM's reads succeed the same way | None |
| GM = `s02.gm` where the expected result is a GM **refusal or restricted controls** | C3 and D1 "Compare" (refused: no world role yet), D2 step 4 (no management actions), E6 step 5 (calendar creation still refused) | **No**: an account with World Owner and administrator rights cannot show these | Rerun each with a guide-equivalent GM |
| J5 and K8 run as ADMIN | Preview needs `access.manage` (access control §3r) | ADMIN shows the owner path only. The guide persona is wrong (F-C22-034) | Correct the guide to Campaign Owner; one D check (or a cited test) that a `canon.edit`-only GM is refused |
| `s02.newbie` (Player, GM, World Editor) for M1.e, L4, L12 | Loss of `canon.edit` | Yes | None |

Journeys §3.5 does not say which account performed each "⟲ GM" sub-step of A to K. The rerun task first reads the A to K scripts; any further GM step with a refusal or restricted-control expectation that `s02.gm` performed joins the rerun list. **Owner decision** after the reruns: equivalence per row; recommended to accept the rows marked yes.

#### 3.16.3 Readiness and evidence

- **RC20 equals RC18** in every executable tree and in `tests` (hashes above). RC19's portal suite runs and the T22 probes stay recorded as RC19 evidence.
- **V-GATE-03** belongs to the final-head gate ([plan sections 2.4, 2.5 and 9](p15-c22-release-verification-plan.md#24-full-suite-automated-evidence)): CI on the exact final PR head and the final scripted sample. It does not block S02's completion; its human part is S04 (Q-5).
- **S04** human, accessibility and assistive-technology work stays separate; no scripted or jsdom result stands in for it.
- **V-DEF-01's 26 inventory operations** were each exercised in one variant (one write, the saved-but-behind notice, recovery by a read) at RC17 and RC18. Other variants of those commands were not exercised in the browser. That is a scripted-evidence limit, not a defect. Further sampling is needed only if the reviewer finds a caller that does not share `useConfirmedRefresh`.
- **Edit-and-return forms (V-PIL-02).** Portal behavior keeps create-and-open and edit-and-return forms in their own shape: they navigate to a destination that loads its own data, and the success message is announced after the destination's fetch resolves ("Every other caller" and "Focus and announcements"). The observed delayed confirmation matches. Limit: while the destination read fails, the person is not told the save happened. Changing that would change the accepted contract: owner and separate scope, not a C22 correction.
- **Not independently reviewed:** T18 to T21 and their test changes, T22 and T23. The completed-slice S02 review covers them with the new tasks; [§3.14](#314-independent-review-of-s02-work-so-far-codex-2026-12-13) assessed T05 to T17 only.
- **Unexplained intermittent results stay recorded:** RC13 `ItemDefinitionPages.save.test.tsx`; RC19 `CharacterPublicProfilePage.test.tsx` focus and `CampaignLayout.contextTransition.test.tsx`; RC3 `test_gate_arrival_deadline`; the configuration test reading the checkout `.env`; the watch list (WorldsPage F8, PB4). This package explains none of them.
- **Blocked checks stay confined to their rows** (V-REL-01 inheritance, V-REL-03 authoring and aggregate rows, V-REL-05 open list, V-REL-06, V-DEF-04 recovery, V-DEF-05, V-DEF-08, V-DEF-10, J7 and K1 link, I9); they stop no other work.

#### 3.16.4 Proposed execution order

**Can proceed now (no owner answer needed):**
1. **S02-T24 (docs):** guide corrections from accepted sources: F2 step 3 (ADR 0015), H4 step 8 and H11 (portal Confirmation), J5 and K8 persona (F-C22-034); matching ledger notes.
2. **S02-T25:** F-C22-022, the Run page leave guard.
3. **S02-T26 to T28:** F-C22-037, as in 3.16.1.
4. **S02-T29 (evidence):** identify the A to K GM account per step; rerun the Group E rows marked "no" with a guide-equivalent GM; the J5/K8 GM refusal check; the I9 setup investigation; the reruns owed by T25 to T28.
5. **S02 records commit**, then the **completed-slice independent S02 review** (T18 onward, the T22/T23 history and the new tasks).
6. **S03** after T28 (no migration is proposed, but the candidate moves until then). **S04-T01** after the S02 code changes; S04-T02 needs Q-5.

**After the owner answers:** each admitted answer is a correction task in the slice open at the time (plan section 5.3 item 5): F-C22-025 (D-1), Q-2 with the confirmation dialog, Q-1, F-C22-036, F-C22-009 and the F-C22-003 part. Each limitation or deferral (F-C22-004, F-C22-015, F-C22-020, the rest of F-C22-003, Q-4) is recorded only when the owner decides it.

### 3.17 S02 tasks T24 to T29 (Opus, 2026-12-13)

**Scope.** From `93534454` (the decision package): the six tasks §3.16.4 lists as able to proceed. No owner decision was made or assumed; D-1 to D-12 and Q-3 to Q-5 stay open, T22 stays reverted, and no limitation, deferral, exception or equivalence was recorded as accepted. This is implementer evidence, not a review.

| Task | Commit | Candidate | Change |
|---|---|---|---|
| T24 | `da5d7d28` | — (documentation) | Guide F2, H4, H11, J5 and K8 corrected to their accepted sources; ledger notes |
| T25 | `e3a1d90a` | C22-RC21 | F-C22-022: the Run page reports its typed input (log entry, GM notes, start and end times, recap, journey, item award, campaign time) to one leave guard; an unresolved log or journey attempt also asks. Query-only section changes are not departures. D-1's confirmed-save question is not touched |
| T26 | `b5cf9818` | C22-RC22 | F-C22-037: the history predicate of §3.16.1 in World Explorer search, counts, paging, discoverability and event detail; detail drops the parent's session |
| T27 | `147d595a` | C22-RC23 | F-C22-037: explanations and event references use the same predicate; the GM event view is readable for an inherited event, gains `inherited` and bounds `session_id` to the route campaign; correction preview, void and correct keep their 404 |
| T28 | `24eea8ab` | C22-RC24 | F-C22-037: the GM event page shows an inherited event read-only with the note "Recorded before this timeline branched. It can be corrected only where it was recorded." |
| T29 | — (evidence, outside the repository) | — | Group E reruns, the J5/K8 refusal check, I9 with a tracked resource, and the reruns owed by T25 to T28 ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)) |

**Before and after each fix** (failing-first; logs in `dnd_ai_evidence_20261212/c22-s02/t25` to `t29`):

- **T25:** the new `App.sessionRunLeave.test.tsx` failed 6 of 10 before the fix (the first before-fix attempt failed on an ambiguous label in the test and was corrected and repeated); after it 11 of 11, three runs. L4 and L7 first passed intermittently after the fix because the guard stays unresolved until the follow-up read; they now wait for it.
- **T26:** `test_branch_inherited_events.py` (16 tests): 10 failed, 6 passed before; 16 passed after. One participant test first failed on its own setup (a required role) and was corrected, then shown failing for the intended reason.
- **T27:** six more tests in that file: 4 failed, 18 passed before; 22 passed after.
- **T28:** three portal tests ("an inherited event"): I1 and I2 failed before; the four event-page test files 89 of 89 after.

**Two earlier assertions encoded the defect** and were changed in the same commits, each with a comment: `test_api_event_explanations.py` expected 404 for an event at the branch point (now 200; the post-branch assertion is unchanged and passes), and `test_api_event_corrections.py` expected the GM view of a parent event at the branch point to be 404 like a missing event (now 200 with `inherited` true; preview and void stay indistinguishable 404s).

**A deviation from §3.16.1, recorded.** The package says the portal "requests no correction preview" for an inherited event. T28 first delayed the preview until the event had loaded; that broke three accepted read-recovery tests (`App.readRecovery`: recovering a failed event read alone, retrying only the failed read, a 404 answered before a 403). The committed version keeps both requests concurrent and ignores the preview for an inherited event, so the page sends one refused preview request on arrival (observed in K3 at RC24) and shows no correction controls. Removing that request would change the accepted read-recovery behavior and is left to the reviewer.

**Correction to §3.16.2 Group E.** The A to K scripts ran every GM sub-step as `ak.gm` (system Player, Campaign GM, no world role before D2), which is the guide's GM; `s02.gm` was used in sections L and M only. The rows marked "No" were rerun at RC24 anyway with `ak.gm` and a new `t29.gm`, and matched the guide. Equivalence is still the owner's decision (D-12).

**Checks.**

| Check | Candidate | Result |
|---|---|---|
| Portal files related to T25 (six) | RC21 | 146 passed; type check, lint and build clean |
| Full portal suite after T25 | RC21 | run 1: 1 failed (`CharacterPublicProfilePage.test.tsx` R5, focus returned to the heading instead of the Release button; 58 of 58 alone); run 2: 6309 passed. Intermittent, cause unknown |
| Database tests related to T26 (33 files and `test_event_origin_corrections.py`) | RC22 | 877 passed, 1 failed (the branch-point assertion above); after updating it, the file passed |
| Database tests related to T27 (35 files) | RC23 | 568 passed, 1 failed (the GM-view assertion above); after updating it, passed |
| `ruff format --check`, `ruff check`, `mypy src` | RC22, RC23 | clean (one import-order fix applied in T27) |
| Event-page portal files; type check, lint, build | RC24 | 89 passed; clean |
| Full portal suite after T28 | RC24 | run 1: 1 failed (`WorldsPage.filter.test.tsx` F11, a filter callback not called with its arguments; 32 of 32 alone); run 2: 6312 passed. Intermittent, cause unknown |
| Full backend suite, `run_sharded_tests.py` (8 shards) | RC24 | **10608 passed, 6 skipped**, 10614 executed, 22m02s |
| Scripted reruns | RC24 | [journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24): all passed |

The two intermittent portal failures join §3.16.3's list. Neither run explains them, and the later passes do not.

**State.** T24 to T29 are done. S02 is **not complete**: F-C22-022 and F-C22-037 are corrected but not reviewed; the decision-dependent obligations below remain; T25 to T28 and these records have had no independent review.

**Remaining before S02 can complete:**
- Owner decisions D-1 to D-12 and Q-3 to Q-5 (plan §6.6), and the correction tasks any admitted answer creates.
- Rows still blocked on them: F2 archive-parent guard; G6 restore reason (V-DEF-10, Q-2); J7 and K1 replacement link (F-C22-036, D-9); V-DEF-05 (F-C22-004, D-5); V-DEF-08 (Q-1, D-3); V-DEF-04's recovery question (F-C22-003, D-4); V-REL-01's inheritance part (F-C22-015, D-8); V-REL-03's identity and aggregate rows (D-6, D-7); V-ENC-02 (F-C22-009, D-10); F-C22-007 and F-C22-008 (D-11); F-C22-025 (D-1); V-GATE-07 and the I9 setup (D-12).
- F-C22-006 after the S04 human check. V-GATE-03 at the final head.
- The completed-slice independent S02 review (T18 onward, the T22/T23 history, T24 to T29).

### 3.18 Owner decisions and the remaining S02 plan (Opus, 2026-12-13)

**Scope.** Recorded at `2a6ef130`; executable candidate C22-RC24 (`24eea8ab`). Documentation only: no code, test, browser run or review. The owner answered the §3.16 package; the answers and the tasks they create are in [plan §6.7](p15-c22-release-verification-plan.md#67-owner-decisions-recorded-and-the-remaining-s02-plan-2026-12-13). The earlier proposals, grades and verdicts above stay as written.

**What each decision settles, by finding.** A decided policy closes no finding by itself.

| Finding | Decision | State after this record |
|---|---|---|
| F-C22-025 | D-1: confirmed input is saved despite a failed follow-up read; warn about newer input or an unknown outcome | Open: correction S02-T30 planned |
| F-C22-002 (DEF-DOC-01) | D-2: a relationship restore requires a reason | Open: correction S02-T31 planned |
| F-C22-001 (DEF-008) | D-3: "Latest recorded status" with its effective date, and "takes effect at …" when after the campaign clock; no "Now" projection | Open: correction S02-T32 planned |
| F-C22-003 (DEF-010) | D-4: bounded safeguards; the rest is accepted residual risk | Open: correction S02-T33 planned; the residual risk is recorded below |
| F-C22-004 (DEF-016) | D-5: keep the accepted P15 scope | Behavior matches the accepted scope; V-DEF-05 runs in T38; DEF-016's DR-9 entry ("by design for P15") is written in S05-T01 |
| F-C22-019 | D-6: the whole-character deny does not reach separately authorized identity or portrayal authoring | Rule stated in access control §3v; the update routes are still unexercised: test S02-T36 |
| F-C22-020 | D-7: moved to Phase 16 | P15 limitation (access control §3v); P16 obligation `p16-deny-aggregate` |
| F-C22-015 | D-8: moved to Phase 16 | P15 limitation (lifecycle §9); P16 obligation `p16-branch-state` |
| F-C22-036 | D-9: link to a visible replacement | Open: correction S02-T34 planned |
| F-C22-009 (DEF-009) | D-10: the existing encounter-read rule | Open: correction S02-T35 planned |
| F-C22-007 | D-11a: accept the GM quest-party arrangement | Closed by owner disposition; no code |
| F-C22-008 | D-11b: accept the intended Run-page interaction | Open until the S04 human session (keyboard, focus, 200% and 400% zoom) |
| V-GATE-07 (DR-8) | D-12: accept the documented equivalent substitutions, subject to the persona reruns | Rows marked equivalent in §3.16.2 Group E are accepted; the reruns ran at RC24 (§3.17) and await the S02 review |

**Residual invitation risk (D-4), recorded.** After the safeguards, two DEF-010 cases remain: a reload after a lost issue response lets the issuer create a second invitation without warning, and there is no revoke-and-reissue path. Both stay with the invite-token design. The owner accepted carrying them; DEF-010's DR-9 entry in S05-T01 cites this.

**Phase 15 limitations and Phase 16 obligations (D-7, D-8).**
- **D-7.** In P15 a caller denied a character can still name it in campaign aggregate records (encounters, interactions, travel, events, sessions, party membership, item transfer, combat sync); observed for encounters and interaction actors (F-C22-020). Existing records and other members' operations are unaffected. P16 decides which of these operations refuse and how. The §3.16.2 rule ("a write naming a character the caller cannot discover is an unknown id, 404") is a design input there, not an approved design.
- **D-8.** In P15 a branch campaign does not see typed state (dungeon, quest, organization status) its parent held at the branch point; nothing after the branch point leaks (V-REL-01). P16 delivers the remaining inheritance. Three things stay distinct: **narrative events**, inherited through the branch point since T26 to T28; **routine campaign mechanics**, campaign-local with no lineage seeding (ADR 0021 §3.4, §4.11); and **material history**, P16-C04. Whether typed-state inheritance uses P16-C04's reconstruction is for P16 planning; §3.16.2's suggestion is not approved.

**P16 canon-conflict direction (owner, 2026-12-13).** Flagged canon conflicts need manual GM resolution. A material update whose in-game time is out of order relative to its real-world recording order is flagged for resolution. D-3's situation is included: a status recorded after another but effective before it. This replaces roadmap 16F's earlier "backdated events … can still auto-canonize" for material updates. Routine campaign resource expenditure stays outside material-history conflicts (ADR 0021 §4.11). **Ordering inputs, from existing contracts:**
- **Occurrence:** `core.world_times.sort_key` of the effect's world time, within its world.
- **Recording order:** `narrative.events.created_at`, and per entity `core.entity_revisions` `(entity_id, row_version)`.
- **Gap:** no existing contract orders two events recorded at the same instant, or events of different entities beyond `created_at`. P16-C04-S01 must define it. This record adds no ordering policy.

The P15 "takes effect at …" note (D-3) is a display warning. It does not flag, hold or resolve anything.

**D-1: why T22 is not restored.** T22 (`044346ef`) predates T25. It changed five editors and added no unknown-outcome wording, and its tests assert the RC18 code. T30 corrects the current code:
- every leave-guard caller is audited, not only the five;
- the Run page's T25 handling stays: newer input asks, and an unresolved log entry or journey asks with "may not have been saved" instead of "It has not been sent.";
- T22 serves only as a reference.

**T28: the refused correction preview, by source.**
- **Accepted sources.** Access control §3ae ("Inherited events") requires the preview, void and correct routes to answer 404 for an inherited event, and they do. Portal behavior's event-page row (amended by T28) records the request and that its refusal is ignored.
- **What is not an accepted source.** No accepted text forbids the request. "Requests no correction preview" appears in §3.16.1's *proposed correction scope*. That was a design detail of a bounded correction, assessed as needing no owner decision, not an accepted requirement.
- **Effects.** The request discloses nothing (the 404 matches a missing event) and leaves no error, retry or control on the page. It is one unnecessary read per arrival.
- **Read recovery.** The three read-recovery tests that failed when the request was deferred (`App.readRecovery`) protect the page's concurrent first load. Their failure does not settle the contract. It shows that deferring the request changes documented read-recovery behavior, which a bounded correction should not do.
- **Assessment.** An unnecessary read, not a violation. No correction task is planned. The S02 reviewer assesses it. Removing it means sending the preview only after the event read answers. That changes the concurrent first load the read-recovery behavior documents, so it would need an amended portal-behavior contract, not a bounded correction. If the reviewer requires it, it is planned then.

**I9: the tracked-resource setup, against the accepted expectation.**
- **What the guide expects.** I9 and TC-38: the positive variant is "Blocked (no supported pre-tracked NPC fixture) unless the owner supplies one".
- **OD-C18-1 option (a).** The owner decided on 2026-12-07 ([C18 plan §10.3](p15-c18-conditions-resources-cutover-plan.md#103-owner-decision-od-c18-1-recorded-option-a-2026-12-07)) that a resource begins tracking only through the internal administrative command `track_character_resource`. C18's live verification tracked a resource that way. The guide's premise that there is no supported fixture therefore predates the decision.
- **Setup validity.** T29 called that command, with its own world, version and duplicate checks, against the disposable database, and recorded it. It wrote no SQL directly. The command's docstring names its callers as the development-data script and tests; T29's one-off administrative script is neither. That is the one open point.
- **Equivalence.** This is not a fixture substitution, so D-12 neither covers it nor needs to, and no approved substitution is reopened.
- **Plan.** T37 corrects the guide's premise to cite OD-C18-1 option (a). The S02 reviewer decides whether a one-off administrative call is the supported path. If not, the positive variant stays Blocked as the guide expects, and the passed refusal steps stand.

**Remaining obligations, kept separate from the decisions.**
- **Unreviewed work:** F-C22-022 and F-C22-037 corrections (T25 to T28), T18 to T21, the T22/T23 history, and the T29 evidence.
- **Planned:** tasks T30 to T38.
- **Open questions:** Q-3 to Q-5.
- **Later gates:** F-C22-006 after S04; V-GATE-03 at the final head; DR-9 entries in S05-T01.

### 3.19 S02-T30 to T38 (Sonnet, 2026-12-13)

**Baseline** `f7409da09715d77ec7e1a92226bfe70f8cba4a62`: equal to origin, clean, `24eea8ab` an ancestor, no later commit. One commit per task, each pushed; no review, PR, merge or activation.

| Task | Commit | Candidate | Failing first | After |
|---|---|---|---|---|
| T30 | `e2c69191` | RC25 | 18 failed, 240 passed, plus one `WorldTimesPage` test (its first two attempts failed on test setup) | portal suite 475 files, 6335 passed; lint and build clean |
| T31 | `b2fdf2f2` | RC26 | 4 database tests failed, 25 passed; portal test failed. An earlier run was invalid: exported variables made every request forbidden | 105 passed (one intermediate run: 1 failed and 2 type errors, fixed); panel 96 passed |
| T32 | `04e80416` | RC27 | 6 database tests (one for bad branch setup, corrected) and 4 portal tests failed | 32 database and 26 portal tests passed. The focused run missed `WorldRecordWorkspace.runtime.test.tsx` |
| T33 | `88b337a9` | RC28 | 6 failed, 4 passed | 151 passed (one intermediate run: 1 failed, a refused issue while held, fixed) |
| T32 test follow-up | `b3d6849f` | none (test only) | 2 stale expectations failed during T34 | passed |
| T34 | `d0cefa34` | RC29 | 4 failed, 149 passed | 1118 passed (first run carried the two stale T32 failures) |
| T35 | `b4ee1d98` | RC30 | 2 failed, 4 passed | 128 passed; unit suite 2205 passed, 1 failed (`test_config.py`, the checkout `.env` sets an extra origin; environmental) |
| T36 | `9670a026` | none (test only) | not applicable | 2 passed |
| T37 | `e0bed1f4` | none (docs) | not applicable | documentation check and whitespace clean |
| T32 follow-up | `bff4a34c` | RC31 | 2 database and 2 portal tests failed | 92 database tests; 246 world portal tests; portal suite 6358 passed |

**T32 follow-up.** The T38 player check showed the organization reader still saying "Current status: Banned" for a status dated after the clock, which F-C22-001's observation names. T32 had corrected the members card only. The detail route now returns the same two fields from the same query.

**T30 guard audit** (every `useUnsavedChangesGuard` and `UnsavedInputGuard` caller).
- **Changed:** session details and Run page, public-profile draft, knowledge claim, quest details, stage, objective, outcome and other quest forms, GM notes, world times, settings, the create pages for worlds, timelines, calendars, campaigns, parties, sessions and content, content edit, event pages, character build, travel, and the picker's inline world time. The shared guards read the unknown-outcome state while their dialog is open.
- **Unchanged, no defect found:** the item, quest and world-record workspaces only aggregate what their forms report; the quest detail page does the same; account creation, admin account roles and world sharing already word their own unknown outcomes.
- T25's Run-page handling is kept; T22 served only as reference.

**Finding states at this historical record head.** Corrected and awaiting review at that time: F-C22-025 (T30), F-C22-002 (T31), F-C22-001 (T32 and follow-up), F-C22-003 (T33, within D-4), F-C22-036 (T34), F-C22-009 (T35); F-C22-019 had its regression test (T36); F-C22-004 was confirmed at the accepted scope. F-C22-008 remained open for S04. The completed-slice dispositions are appended in §3.20.

**Observations for the reviewer, not changed.**
- With a log entry both typed and unanswered, the Run page dialog reads "You have entered a log entry whose result is not known and a log entry. It may not have been saved."
- Item and character readers are not sent `superseded_by` and show no replacement link; D-9's correction covers places, organizations and religions.
- T28's refused preview request and the I9 setup are unchanged.

**F2 step 3, H4 step 8, H11.** Carried, not rerun. The C22-RC5 and RC6 observations match the guide as corrected by T24 (the archive is allowed; detach asks no confirmation), and the lifecycle commands, routes and queries and `EntitySourcesSection.tsx`, the only detach control, are unchanged since `fbb01462`.

**State as recorded before the completed-slice review.** S02 implementation and its own evidence were complete and ready for review at this head. Separate obligations remained: V-GATE-03 at the final head; the S04 human and assistive-technology session (including F-C22-008); F-C22-006 after S04; Q-3 to Q-5; DR-9 entries in S05-T01. Review range: T18 to T21, the T22/T23 history, T24 to T38 and these records. The outcome is recorded in §3.20.

### 3.20 Completed-slice independent review (Codex, 2026-12-13)

**Reviewed records head:** `e49e95ee3860f842cd06cb1c19f0877bff144d6f`. **Reviewed executable candidate:** C22-RC31, `bff4a34c310d229d09eabf0e3ce68f9567c63b1e`; candidate is an ancestor of the records head. At review start `phase15/completion` was clean, tracked `origin/phase15/completion` at the same records head, and the remote ref matched. The documentation commit that adds this review is subsequent; it does not extend the reviewed executable range.

**Scope:** T18–T21; T22 and its revert T23; T24–T38, including the T32 follow-ups; and the records at the reviewed head. Full task SHAs and independent/implementer evidence boundaries are in [plan §11.18](p15-c22-release-verification-plan.md#1118-completed-slice-independent-review-of-s02-codex-2026-12-13). The review inspected the implementation and tests, accepted sources, finding grades, journey records, and T38 scripts/outputs. It did not rerun product tests or suites. The RC31 backend and portal totals and other checks remain implementer-reported; T38 artifacts support the backend shard total and scripted observations. RC30 and earlier failing runs remain failures in history even when a later run passed. Previously carried F2/H4/H11 evidence remains explicitly carried with the unchanged-scope justification from §3.19.

**Verdict: PASS WITH VERIFICATION LIMITS.** This closes the S02 slice review only. It does not establish C22 checkpoint acceptance, final-head V-GATE-03, owner acceptance, PR readiness, or merge.

| Finding / item | Review disposition |
|---|---|
| F-C22-022 | **Closed: corrected.** T25 preserves typed Run-page input on navigation; the recorded reruns pass. |
| F-C22-025 | **Closed: corrected under D-1.** T30 distinguishes confirmed saved input from newer input and unknown outcomes; T22 remains reverted history, not the correction. |
| F-C22-002 | **Closed: corrected under D-2.** T31 requires and audits a restore reason; G6 rerun passed. |
| F-C22-001 | **Closed: corrected under D-3.** T32 and its RC31 follow-up show “Latest recorded status” and distinguish a future effective time. This is not an as-of-clock projection. |
| F-C22-003 | **Bounded correction verified under D-4.** T33's pending/token leave safeguards and V-DEF-04 rerun pass. Residual DEF-010 duplicate-after-reload and revoke/reissue risks remain for S05-T01 DR-9; this does not close those risks. |
| F-C22-036 | **Closed: corrected under D-9.** J7/K1 verify replacement links on the implemented world-record readers and publication surface when visible. Item and character readers are outside this evidenced correction; no broader link coverage is claimed. |
| F-C22-037 | **Closed: corrected for the scoped accepted contract.** T26–T28 and branch reruns establish inherited narrative events through the branch point with post-branch events excluded. Home remains campaign-local; typed-state inheritance is the separate D-8/P16 limitation. The refused preview request on an inherited event is nonblocking under the reviewed contract. |
| F-C22-009 | **Closed: corrected under D-10.** T35 follows the member encounter-read rule; V-ENC-02 rerun passed. |
| F-C22-019 | **Resolved against the accepted contract under D-6.** T36 pins authoring reads and updates as preserved under the whole-character deny; this is not an aggregate-operation authorization pass. |
| F-C22-039, F-C22-040, F-C22-041, F-C22-042 | **Closed: corrected and reviewed.** T18–T21 test/fix evidence is consistent with the recorded outcomes. |
| F-C22-004 / DEF-016 | **Accepted scope confirmed, risk record pending.** V-DEF-05 ran to D-5; the required S05-T01 DR-9 entry remains owed, so this is not an implied risk-record completion. |
| F-C22-015 / F-C22-020 (D-8 / D-7) | **P15 limitations recorded; assigned to P16.** V-REL-01 inheritance and V-REL-03 aggregate operations are not passes. Preserve the P16 obligations `p16-branch-state` and `p16-deny-aggregate`. |
| F-C22-008; F-C22-006 | **Open at S04.** F-C22-008 still needs the human/assistive-technology session; F-C22-006 follows that session. |
| F-C22-043 | **New, Low 2/10, nonblocking.** With a log entry both typed and unanswered, the Run-page warning repeats “a log entry.” This is redundant wording; it still communicates unknown outcome and unsaved text. Keep open for a bounded wording correction in the existing C22 correction workflow, with a focused combined-state regression assertion. No product change was made in this review. |

**Verification limits retained.** I9 demonstrates resource mechanics after the administrative `track_character_resource` setup; it does not demonstrate a portal tracking workflow or use an owner-supplied fixture. Replacement-link evidence covers implemented world-record readers and publication only. Organization status is the latest recorded status, with a future effective-time label, not a clock-projected current value. The standalone `test_config.py` failure occurs because the checkout `.env` adds a local-session allowed origin beyond the test's expected development default; it remains separate from the successful RC31 sharded run and is not rewritten as a passing unit run. Historical intermittent failures remain unexplained. V-GATE-03, S04 human/accessibility/AT work, Q-3–Q-5, and S05-T01 risk entries remain pending at their existing gates.


### 3.21 S03 installation, migration and recovery (Sonnet, 2026-12-13)

Findings from [S03](p15-c22-s03-recovery.md). All three are bounded corrections of operator documentation, each in its own commit with a test in `tests/unit/test_operator_documentation.py` that failed before the change.

#### <a id="f-c22-044"></a>F-C22-044: the documented bootstrap command uses a reserved login name

| Field | Content |
|---|---|
| Found | S03-T01, C22-RC31 (`bff4a34c`), D, fresh Compose database |
| Reproduction | On an empty migrated database run `bootstrap_admin.py --login-name admin --display-name "Platform Administrator"`, as [start locally](../operations/start-locally.md) step 4 said. |
| Expected / actual | Expected: the first administrator and an activation token (plan §7.3; start locally). Actual: exit 1 with an uncaught `LoginNameFormatError` traceback; `admin` is reserved (D-11). No user was created. |
| Affected records | V-INS-01; start locally, reset-development-database, companion TC-56, the script's usage text |
| Severity | **Medium, 4/10:** exposure 1 (operator only) + impact 1 (installation stops; modest work) + triggerability 2 (routine: following the guide) + detection/recovery 0 (visible) + blast radius 0 |
| Class | Documentation defect |
| Disposition | **Closed on independent S03 review.** C22 correction S03-T03 (`7cacbd4d`, C22-RC32): the documents name `platform-admin` and say which names are refused. The focused test calls the login-name validator for the documented value; the fresh-database CLI rerun at `ab459ea9` issued an activation token and refused a second run. The original Medium 4/10 grade and failing-first history remain unchanged |
| Reruns | Four regression cases failed before and passed after. At `ab459ea9` the command read from start locally exited 0 on a new database, and a second run was refused |
| Remaining uncertainty | The script still prints a traceback for any refused login name. That is presentation only and was not changed |

#### <a id="f-c22-045"></a>F-C22-045: a host connection by `localhost` to the Compose database stalls on Windows

| Field | Content |
|---|---|
| Found | S03-T01, C22-RC31, D, Windows 11 with `compose.override.yaml` |
| Reproduction | Publish `db` with the override (IPv4 loopback only) and connect from the host with the documented `...@localhost:...` URL. Measured: 130.1 s; with `connect_timeout=15`, 15.07 s; by `127.0.0.1`, 0.01 s; a raw socket to `::1` was refused in about 2 s. |
| Expected / actual | Expected: the host URL the guides give connects promptly. Actual: every new connection stalled, so the bootstrap command appeared to hang with no output. |
| Affected records | V-INS-01; start locally, Development §3.3 and §3.6, `.env.example` |
| Severity | **Medium, 5/10:** exposure 1 (operator and developer) + impact 1 (long stall; modest work) + triggerability 2 (routine on this platform) + detection/recovery 1 (silent, hard to diagnose) + blast radius 0 |
| Class | Documentation defect |
| Disposition | **Closed on independent S03 review.** C22 correction S03-T04 (`848f96c5`): the host URLs use `127.0.0.1`; container-internal `MIGRATION_DATABASE_URL` and `API_DATABASE_URL` still address `db`, not container loopback. Compose still publishes IPv4 loopback only. No executable path changed; `.env.example` is outside §2.1's executable path classes and the commits changed documentation/tests |
| Reruns | Three regression cases failed before and passed after. At `ab459ea9` the bootstrap with the `.env.example` URL form finished in 0.7 s |
| Remaining uncertainty | Measured on one Windows host. Why the refused `::1` attempt did not fail over sooner was not established. Other platforms were not measured |

#### <a id="f-c22-046"></a>F-C22-046: the recovery drill's environment file cannot run Compose

| Field | Content |
|---|---|
| Found | S03-T02, C22-RC31, D, disposable Compose project |
| Reproduction | Write `.env.restore-test` as [database recovery](../operations/DATABASE_RECOVERY.md#isolated-restore-drill) showed and run `docker compose --env-file .env.restore-test -p <new> -f compose.yaml up -d --wait db`. |
| Expected / actual | Expected: the drill's first step starts `db`. Actual: `required variable API_DATABASE_URL is missing a value`; `API_LOCAL_SESSION_ALLOWED_ORIGINS` is required in the same way. Compose checks every service before any command. |
| Affected records | V-INS-02; both environment-file examples in database recovery (drill and role bootstrap) |
| Severity | **Medium, 4/10:** exposure 1 (operator only) + impact 1 (the drill or role bootstrap stops; modest work) + triggerability 2 (routine: following the document) + detection/recovery 0 (the error names the variable) + blast radius 0 |
| Class | Documentation defect |
| Disposition | **Closed on independent S03 review.** C22 correction S03-T05 (`ab459ea9`): both examples define the two variables with unused values, and the text says why. The focused test compares all required Compose interpolation variables with both shell examples; the Bash environment was used in the documented restore rerun. `compose.yaml` is unchanged; no candidate |
| Reruns | The regression test failed before and passed after. At `ab459ea9` the drill ran with the file generated from the documented block: `up`, build, `restore --mode fresh`, `verify`, `teardown` |
| Remaining uncertainty | The role-bootstrap procedure itself was not run; only its file's variables are tested. The test reads Bash and PowerShell blocks, but only the Bash form was executed |

**Observations, not graded.** A `character_id` grant with `campaign.view` returns 404 by design; a whole-character deny is written under `entity_id`. `test_local_session_allowed_origins_defaults_to_dev_topology_outside_production` fails when `tests/conftest.py` loads the checkout `.env`, which adds an origin beyond the expected development default; it passes with conftest cut off in a clean working directory. This standalone environment-dependent failure is separate from the successful sharded run.

### 3.22 Independent review of S03 (Codex, 2026-12-13)

**Reviewed range:** baseline `11a14e1e78f114612528d7d8dd802966e57e7ee9`; T01 `b433e41cdc9e829d92622c6217f97bdc10987b7d`; T02 `7dcb0810444bcd6dabc192b756bdc2a18207e927`; T03 `7cacbd4dc81ef2114e868d31c1d02937219158f5`; T04 `848f96c56aa22d69a084bc237903f280a0f9fa82`; T05 `ab459ea9bfb1e9c389c9f8f18675de43abb08d29`; records head `03c0e3fd194fec38fd2267392133a5c0c4c1fe49`. Branch `phase15/completion`; records head was `HEAD`, ancestor-complete and equal to `origin/phase15/completion` and the remote ref when verified. No intervening commits followed the records head. The reviewed executable candidate is C22-RC32, `7cacbd4dc81ef2114e868d31c1d02937219158f5`; migration head `166_self_manageable_conditions`.

**Evidence classes.** I inspected the complete §7.3 task range and corrections, plan, grading rubric, checklist, S03 recovery record, changed operator documentation, Compose configuration, bootstrap script and focused tests. The external bundle `C:\Users\nemes\dnd_ai_evidence_20261212\c22-s03\` was available. The installer/recovery logs, comparison JSON, read samples, helper scripts and rerun logs are implementer evidence, not independent replays. Independent checks in this review were: `tests/unit/test_operator_documentation.py` (8 passed); the single config-default test with `--confcutdir` and a clean working directory (1 passed); bootstrap `--help`; equality of both 240-table hash artifacts; and a recursive comparison of all three persona response sets, which found exactly 19 differences and every difference was an error `correlation_id`. I did not rerun the install, migrations, restore, app flows, sharded suites or portal suite. The dump and disposable environment files were intentionally absent, so the rehearsal itself was not independently reproducible from this bundle.

| Finding | Grade retained | Independent disposition and acceptance impact |
|---|---:|---|
| F-C22-044 | Medium 4/10 | **Closed.** The test exercises the actual reserved-name validator, while the evidence rerun invokes the corrected CLI on a fresh database; the login succeeds and the second bootstrap is refused. T01's bootstrap substep is supported by the later rerun at `ab459ea9`; unrelated installation/migration rows carry under the path-impact rule. No S03 blocker remains. |
| F-C22-045 | Medium 5/10 | **Closed.** The measured Windows observation supports changing host-side published-port addresses to `127.0.0.1`. Documentation tests reject the stale host form, and the later accepted bootstrap URL form completed in 0.7 seconds. Container-internal addressing remains `db`; the observation does not establish a universal Windows cause or timing. No S03 blocker remains. |
| F-C22-046 | Medium 4/10 | **Closed.** Tests compare all required Compose variables with both shell examples; the recorded Bash block was then used for a fresh-mode restore/verify/teardown rerun. The PowerShell block was not executed and role bootstrap was not run. No S03 blocker remains. |

**T01:** the clean export used the baseline tree whose executable paths match RC31; native PostgreSQL and fresh Compose install evidence records 167 revisions through `166_self_manageable_conditions`, `alembic check`, downgrade-to-base/re-upgrade, idempotent seed, 165/166 downgrade refusals, account activation/sign-in, and the Compose API connected as `app_read_write`. These are disposable-environment installation claims, not owner-host or deployment claims. The initial bootstrap failed at RC31 due to the reserved documented name and is corrected by the reviewed CLI rerun. **T01 disposition: PASS WITH VERIFICATION LIMITS.**

**T02:** the S02 source was read-only for its initial hash and dump. The drill copy received the additional deny fixtures; source and destination were exercised by container APIs as `app_read_write`, and the destination comparison was taken before its API touched restored data. The evidence reports matching row counts and hashes for 240 tables, schema/ownership/grants and database ACLs, and 93 GM/player/denied-player reads. My independent artifact comparison confirms the 19 response differences are only nondeterministic correlation IDs, preserving status and authorization/disclosure differences. This is one small-data rehearsal on one machine, not owner-data recovery, existing-cluster restore, role-bootstrap recovery or Phase 17 release recovery. **T02 disposition: PASS WITH VERIFICATION LIMITS.**

**Whole S03: PASS WITH VERIFICATION LIMITS.** Corrections F-C22-044–046 are closed individually above. The standalone config test fails when root `tests/conftest.py` loads the checkout `.env` extra origin and passes in the clean selection; it remains separate from the successful sharded result, not a product defect or acceptance failure. Historical intermittent failures remain unexplained. No missing evidence is upgraded to a product finding.

**Still owed at existing gates:** V-GATE-03 at final head; S04-T01 as preparation/scripted accessibility work and S04-T02 human/accessibility/AT session (F-C22-008, then F-C22-006); Q3–Q5; S05-T01 DR-9 entries; and owner acceptance. They are not implied complete by S03. Next eligible work is Sonnet's S04-T01 under plan §7.4; this review did not begin it.

### 3.23 S04 scripted checks (Sonnet, 2026-12-13)
Four deviations from accepted requirements, all corrected inside S04 and awaiting the slice review. Evidence is in [S04 scripted evidence](p15-c22-s04-scripted.md).

#### <a id="f-c22-047"></a>F-C22-047: the Access tabs scroll the page sideways at narrow widths

| Field | Content |
|---|---|
| Found | S04-T01, C22-RC32 (`7cacbd4d`), S, signed-in personas |
| Reproduction | Open any of the four Access tabs in a 390 px or 320 px window. |
| Expected / actual | Expected: no horizontal page scroll ([TC-55](companion-scenarios.md#6-tc-55--responsive-keyboard-screen-reader-zoom-and-reduced-motion-pass); 320 px reflow, b16). Actual: the tab list does not wrap; the page is 27 px wider at 390 and 97 px at 320, with Reveal authority off screen at 320. |
| Affected records | V-AX-03, V-AX-05 |
| Severity | **Medium, 5/10:** exposure 2 (normal Access pages) + impact 1 (sideways scrolling; the tab stays reachable) + triggerability 2 (every narrow visit) + detection/recovery 0 (visible) + blast radius 0 |
| Class | Application defect |
| Disposition | Corrected by S04-T03 (`b48652a5`, C22-RC33): the list wraps |
| Reruns | A stylesheet test failed before and passes after; 64 Access page loads at RC36 show no overflow |
| Remaining uncertainty | Browser zoom is a human check |

#### <a id="f-c22-048"></a>F-C22-048: cancelling a lifecycle dialog loses focus

| Field | Content |
|---|---|
| Found | S04-T01, C22-RC32, S, GM |
| Reproduction | On a world record's Publication section open **More**, choose **Archive**, press Escape. |
| Expected / actual | Expected: focus returns to what opened the dialog ([portal behavior](../reference/portal-behavior.md), Confirmation; [TC-55](companion-scenarios.md#6-tc-55--responsive-keyboard-screen-reader-zoom-and-reduced-motion-pass)). Actual: focus on the page body. The panel removed the dialog on cancel, so it never handed focus back, and the More menu hid the chosen button. |
| Affected records | V-AX-01, V-AX-02; every record page with lifecycle actions |
| Severity | **Medium, 5/10:** exposure 2 (authors on record pages) + impact 1 (keyboard and screen reader users lose their place) + triggerability 2 (every cancel) + detection/recovery 0 + blast radius 0 |
| Class | Application defect |
| Disposition | Corrected by S04-T04 (`fc7856e6`, C22-RC34): the dialog stays mounted, and a menu action hands focus to **More** first |
| Reruns | A panel test failed before and passes after; Archive and Delete draft by Escape and Cancel at 1280 and 390 (8 of 8) at RC36 |
| Remaining uncertainty | Physical Escape and spoken output are human checks. An action with no dialog was not assessed |

#### <a id="f-c22-049"></a>F-C22-049: the breadcrumb return does not restore Knowledge focus for a player

| Field | Content |
|---|---|
| Found | S04-T01, C22-RC32, S, PLAYER-A |
| Reproduction | Open Knowledge from the sidebar (address without a perspective), open a claim, use the **Knowledge** breadcrumb. |
| Expected / actual | Expected: focus on the opened claim's card link ([C21 plan §12.7](p15-c21-knowledge-rediscovery-plan.md), [C21 §7.2 item 4](p15-c21-knowledge-rediscovery-plan.md#c21-s02-t01)). Actual: focus on the page body. The breadcrumb adds the default `character_id` to the address, so the exact-address match dropped the journey. Back worked. |
| Affected records | V-AX-04; C21 return focus |
| Severity | **Medium, 5/10:** exposure 2 (players with a character) + impact 1 (place lost) + triggerability 2 (normal path) + detection/recovery 0 + blast radius 0 |
| Class | Application defect |
| Disposition | Corrected by S04-T05 (`1bb85b0c`, C22-RC35): the address with the claim link's perspective also ends the journey; a different perspective still does not |
| Reruns | A unit test failed before and passes after; 8 of 8 journeys at RC36 |
| Remaining uncertainty | What a screen reader says on return is a human check |

#### <a id="f-c22-050"></a>F-C22-050: the Run page takes focus back from the section heading

| Field | Content |
|---|---|
| Found | S04-T01, C22-RC32, S, GM |
| Reproduction | On the Run page choose a section or stage link with the keyboard. |
| Expected / actual | Expected: focus moves to the section heading ([portal behavior](../reference/portal-behavior.md), staged pages). Actual: the heading took focus and the page arrival immediately moved it to the `h1`, because the page counted each `?section=` change as a new arrival. |
| Affected records | V-REL-08; V-AX-01, V-AX-04 |
| Severity | **Medium, 5/10:** exposure 2 (GM running a session) + impact 1 (screen reader and keyboard users are sent back to the top) + triggerability 2 (every section change) + detection/recovery 0 + blast radius 0 |
| Class | Application defect |
| Disposition | Corrected by S04-T06 (`09249ea6`, C22-RC36): the arrival is once per path, as on the other workspaces. This does not reopen D-11b, which accepted the intended interaction; [F-C22-008](#31-ambiguities) stays for the human session |
| Reruns | A route test failed before and passes after; Run page at four sizes and section changes on every staged page at RC36 |
| Remaining uncertainty | Zoom and spoken output are human checks |

### 3.24 S05 completion of the scripted rows (Sonnet, 2026-12-14)

The consolidated browser harness for the 134 rows that owed a rerun found eight product deviations, and the portal suite runs beside it exposed three intermittent tests. Each correction is its own commit. **None of them has been independently reviewed.** A grade is exposure + impact + triggerability + detection/recovery + blast radius ([grading](grading.md)).

| Finding | Found at | Deviation (expected / actual) | Grade and factors | Correction and regression evidence |
|---|---|---|---|---|
| <a id="f-c22-051"></a>F-C22-051 | RC36, S, GM | The event record words what changed. Dungeon state, temporary hit point and resource effects were listed by stored column name | Low 3/10 (1+0+2+0+0) | T04 `53b60684`, C22-RC37. 11 of 12 label cases fail without it |
| <a id="f-c22-052"></a>F-C22-052 | RC37, S | A confirmed write whose re-read fails says that it was saved (DEF-001). After an item operation only the hidden announcer said so | Medium 4/10 (2+1+1+0+0) | T05 `811da442`, C22-RC38. Test failed before |
| <a id="f-c22-053"></a>F-C22-053 | RC38, S | Same contract. A confirmed lifecycle step on a World record or quest whose status re-read failed showed no saved notice | Medium 4/10 (2+1+1+0+0) | T06 `556a9875`, C22-RC39. Test failed before |
| <a id="f-c22-054"></a>F-C22-054 | RC39, S | The out-of-date warning ends once a read succeeds. The relationship form kept "do not save it again" after a successful retry | Low 3/10 (2+0+1+0+0) | T07 `2960506a`, C22-RC40. Test failed before |
| <a id="f-c22-055"></a>F-C22-055 | RC40, S | DEF-001. After a confirmed reveal or learning record whose audience read failed, Who knows dropped its list and only advised reloading | Medium 4/10 (2+1+1+0+0) | T08 `6d2d8fc1`, C22-RC41. Test failed before |
| <a id="f-c22-056"></a>F-C22-056 | RC40, S | DEF-001. After a confirmed source attach or detach whose re-read failed, the Sources section disappeared with no message | Medium 4/10 (2+1+1+0+0) | T09 `815b0887`, C22-RC42. Test failed before |
| <a id="f-c22-057"></a>F-C22-057 | RC40, S | DEF-001. After a confirmed item award whose item read failed, the form was replaced by "Items could not be loaded" | Medium 4/10 (2+1+1+0+0) | T10 `0f4f6203`, C22-RC43. Test failed before |
| <a id="f-c22-058"></a>F-C22-058 | RC40, S | DEF-001. After a confirmed quest edit or objective action whose re-read failed, only the hidden announcer said it was saved | Medium 4/10 (2+1+1+0+0) | T11 `82d7aec8`, C22-RC44. Test failed before |
| <a id="f-c22-059"></a>F-C22-059 | RC44, J | Test defect. A claim save test read the live region before the effect that fills it had run | Low, test only | T12 `dab0c057`. Failed once in a full suite run |
| <a id="f-c22-060"></a>F-C22-060 | RC44, J | A change of the Worlds filter is announced once. A change made after the first list appeared but before that render's effect ran was settled against the list already shown, so nothing was announced | Low 2/10 (1+1+0+0+0) | T13 `a127b03d`, **C22-RC45**. Failed once in a full suite run; reproduced every time by a test outside `act`, which failed before and passes after |
| <a id="f-c22-061"></a>F-C22-061 | RC45, J | Test defect. An invitation test navigated between the refusal appearing and the leave guard hearing of it. Holding and then cancelling that departure is the guard's designed behaviour | Low, test only | T14 `c46552c9`. Failed once in a full suite run; reproduced every time by a probe, then corrected |

F-C22-055 to 058 came from extending V-DEF-01 to the writes the [DEF-001 inventory](defects.md) had recorded as already compliant, which had not been exercised in a browser before.

F-C22-060 has the same shape as the `WorldsPage.filter` F11 failures recorded in [section 4](#4-rerun-log) at RC24. It reproduces that symptom, but no earlier run kept enough to show it was the cause. The C21 post-merge F8 failure is **not** claimed to be explained.

#### Harness and environment events

- **HTTP 500 and 503 after a database restore (explained).** One `s01` run at RC40 had a 500 on `/worlds`. The chain drops and recreates the database under a running API; the engine is created without `pool_pre_ping`, so each pooled connection that died fails one later request. Reproduced in 2 of 3 trials. The chain now waits for eight consecutive readiness passes. Whether the product should recover without a failed request is an **owner observation, ungraded**: no accepted requirement was found.
- **Browser crashes in the privacy stage (cause not established).** Early runs of `s28` ended with `0xC0000005` in all browser contexts. The stage runs with the browser's GPU disabled and ran clean that way at RC36, RC40 and RC45. The correlation is recorded; it is not a proof of cause.
- **One unidentified portal failure.** The first full portal suite run at RC44 had one failure whose name was not captured. It is **unexplained**. The later runs' failures are F-C22-059 to 061.

### 3.25 Independent technical review of S04 corrections and S05 evidence (Codex, 2026-12-14)

**Reviewed range:** completed S03 review records head `6cd9b59fd3686e6eae54aacf00ba1005b9753ff7`; intervening documentation and executable/test commits through RC45 `a127b03d83161df8ebde31a79dcbdc3cc6e516e8`; test-only T14 `c46552c9e3c77f3ee5e604a72549e1e0bee68b05`; records head at review start `cdf07ed8a85a13f0083be035dc13404b232dc89b`. All are ordered ancestors on `phase15/completion`; HEAD and `origin/phase15/completion` matched, and the worktree was clean. The executable review range is `6cd9b59f..a127b03d`; test changes through `c46552c9` are included. No unrelated work was changed.

**Independent checks:** inspected all S04 and S05 product/test diffs, shared `useConfirmedRefresh` behavior and accepted save/recovery, focus, navigation, discovery, and access contracts; ran the 13 affected portal test files independently: **672 passed**. S05 full-suite, browser-chain, V-GATE-03 (43 assertions), V-BLD-05 stage s35 (7 assertions), privacy-stage, and repeated S04 scripted totals remain implementer-reported. The separate V-REV-08 database step and s35 were run from the saved snapshots; the updated chain script containing both was **not** executed end to end. The initial RC44 unidentified portal failure remains unexplained. No full suite or 134-row browser rerun was repeated in this review.

**Verdict: PASS WITH VERIFICATION LIMITS for the inspected corrections.** No new executable defect was found. This is a technical assessment only: it does not complete S04 acceptance, execute or approve the human session, provide zoom or screen-reader evidence, approve the S05 release review, or constitute checkpoint or owner acceptance.

| Finding / item | Independent disposition |
|---|---|
| F-C22-047–050 | **Corrected; no remaining scripted defect found.** Retain original Medium 5/10 grades and the human keyboard, actual-zoom, viewport-spot-check, physical Escape and spoken-output limits. 672 focused tests pass; the implementer-reported RC45 probes show the corrected scripted states. |
| F-C22-051 | **Corrected.** Effect labels are human-readable; retain Low 3/10. |
| F-C22-052–053, 055–058 | **Corrected.** Confirmed writes remain explicitly saved when follow-up reads fail; the last readable content stays available, newer unsaved input is not falsely cleared, writes are held against stale state, and recovery retries reads without resending the write. Retain original Medium 4/10 grades. |
| F-C22-054 | **Corrected.** A successful read clears the stale-save warning; retain Low 3/10. |
| F-C22-059, 061 | **Test-only timing corrections verified.** Assertions remain awaited/guarded on the intended announcement and leave-guard state. The focused suite passes; retain these as low-priority test-reliability findings, not product defects. |
| F-C22-060 | **Corrected.** The Worlds filter baseline includes the list already rendered when the change occurs; its regression test asserts the announcement. Retain Low 2/10. The earlier RC44 full-suite failure remains unexplained and is not attributed to this cause. |
| F-C22-043 | **Open, nonblocking, Low 2/10.** The combined unknown-write and retained-input warning still repeats “a log entry.” It conveys both states and risks no business data; keep as bounded wording follow-up, not a pre-human blocker. |
| Six carried rows (V-BLD-10, V-BLD-11, V-REV-07, V-MNT-01, V-DEF-08, V-DEF-10) | **Carry confirmed with limits.** Their impact sets are server modules unchanged since RC31; intervening changes are portal-local and do not alter those expected results. S05 stages s07–s27 are supplementary observations without row-specific assertions. |
| V-BLD-05 | **Passed under the accepted contract after a required checklist correction.** Revelation is required before another player can discover the character, and revelation yields only its released public profile, without sheet access. No relationship or revelation means unavailable. The acceptance checklist's former wording was ambiguous and is corrected in this records commit; product behavior does not redefine the source requirement. |
| V-GATE-07 / D-12 | **Existing owner approval confirmed subject to completed persona reruns.** D-12 already accepts the documented Group E equivalent substitutions subject to those reruns; RC24 records the guide-equivalent GM reruns and J5/K8 refusal/owner checks, and the completed S02 independent review checked that evidence. No new approval is requested. The final run's task-owned disposable database, seeded accounts, and API setup are environment mechanics; labelled tracked-resource/ruleset fixtures are administrative setup, not normal portal setup. I9 therefore remains evidence of mechanics only and is not promoted to an accepted portal workflow. |
| V-GATE-03 | **Implementer-reported pass, not independently reproduced.** The recorded 43 assertions are separate from the 134 row count. They do not establish human evidence. |

#### Specific reconciliation limits

- The updated guide's G1 now says the player without a source cannot discover the character; a later revelation makes it discoverable as its released public profile only. The validation checklist has now been made equally explicit.
- The RC45 snapshot state is documented as the same saved snapshots used by the earlier chain; the separately executed privacy/database check and s35 establish only their own recorded results. Their addition to the chain script is not an end-to-end rerun.
- Existing D-12 approval applies to the named Group E equivalence decisions and required persona reruns. It does not convert administrative fixture setup into a supported product setup path.
- No human session was started, no human checklist row was executed, and no human, physical-key, actual-zoom, or screen-reader result is claimed.

### 3.26 Owner-reported walkthrough findings and their routing (Opus, 2026-12-30)

The owner reported these from their human walkthrough (S04-T02, candidate C22-RC45 `a127b03d`, the [guide](p15-c22-human-walkthrough.md)). No step-level results were recorded in the [session record](p15-c22-s04-session.md), so every guide case keeps its recorded state (Unexecuted). Each finding below is an owner observation. The behavior is confirmed by reading the code at `2e9b951f`; no browser rerun was made for this record.

- **Destination.** Each finding is outside C22 under [plan §5.4](p15-c22-release-verification-plan.md#54-when-a-correction-is-not-bounded): a new feature, a contract change, or a policy decision, except the W-23 part of F-C22-065. The owner placed F-C22-062 to 066 in Phase 15 before sign-off ([D/P15-C24](work-register.md#p15-c24)), and F-C22-067 and 068 in Phase 16 together ([D/P16-C10](work-register.md#p16-c10)).
- **Plan:** [C24 plan](p15-c24-walkthrough-followups-plan.md), with evidence in §2, decisions in §3 and the retest in §5. The owner recorded OD-C24-0 to OD-C24-10 on 2026-12-30 (C22 merges first); the findings' dispositions are unchanged, and none is closed until the C24 retest.
- **Grades.** A grade is given only where the finding is a deviation from an accepted expectation. Feature requests against a documented design are classed as out-of-scope requests and not graded.

| Finding | Owner report | Class and grade | Accepted source and current behavior | Disposition |
|---|---|---|---|---|
| <a id="f-c22-062"></a>F-C22-062 | Lookups should be live search, starting with user lookups | Out-of-scope request (contract change); not graded | [ACCESS_CONTROL §3d](../api/ACCESS_CONTROL.md#3d-get-campaignscampaign_ideligible-accounts-new-13e-b-checkpoint-3) requires exact login match by design. Record lookups already use live search (`ReferenceCombobox`) | C24-S04; OD-C24-1, OD-C24-2 |
| <a id="f-c22-063"></a>F-C22-063 | Invitations should optionally carry campaign roles and character assignments, additive by default, with an explicit replace and preview | Out-of-scope request; not graded | R11 / [invite-role](work-register.md#invite-role) (policy unresolved, C22 Q-4). Acceptance creates or reopens membership only | C24-S05; OD-C24-5 to OD-C24-8. Q-4 answered for invite-role only |
| <a id="f-c22-064"></a>F-C22-064 | World is hard to find from campaign navigation and the overview | Usability deviation; **Medium 5/10** (exposure 2, every member's campaign navigation; impact 1, extra navigation through the world-level menu; triggerability 2; detection 0; blast 0) | W-45 expects members to browse the world. The only link is the last item of the world-level World menu; Campaign Home has none | C24-S01 |
| <a id="f-c22-065"></a>F-C22-065 | Characters, Campaign World and the InfoBox should reach one character detail | **Application defect for W-23, Medium 5/10** (exposure 2, GM path; impact 1, inconsistent sections, recoverable; triggerability 2; detection 0; blast 0). The merged-detail part is an out-of-scope request | W-23 expects the same sections and Back behavior either way. A `canon.edit` holder gets the editor workspace from World and the sheet without Details from Characters | C24-S02 (CF-7: W-23 stays Fail until retested) |
| <a id="f-c22-066"></a>F-C22-066 | Campaign Owner and GM should open and select any campaign character in the InfoBox without assignments | Out-of-scope request (contract change); not graded | portal-behavior: the selector "stays relationship-scoped". Opening already works through `canon.edit`; selection does not | C24-S03; OD-C24-3, OD-C24-4 |
| <a id="f-c22-067"></a>F-C22-067 | A player access summary page, with the existing panel as a read-only summary | Out-of-scope request; Phase 16 | Access page `MemberAccessCard` (per campaign; omits control assignments) | D/P16-C10-S01; OD-C24-9 |
| <a id="f-c22-068"></a>F-C22-068 | A character Access & Ownership tab, editing ownership and control separately | Out-of-scope request; Phase 16 | `owner` relationships (§3h–§3j) and control assignments (§3z); there is no portal control writer in P15 | D/P16-C10-S02; OD-C24-10 |

**Remaining uncertainty.** No browser reproduction was made for this record. The owner's own steps, personas and data are not recorded. The C24 retest (§5 of its plan) is the evidence that closes these findings.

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
| C22-RC21 | T25 | new leave tests before and after; related portal files; type check, lint, build | 6 of 10 failed before; 11 passed after (three runs); 146 passed; clean |
| C22-RC21 | T25 | full portal suite | run 1: 1 failed (`CharacterPublicProfilePage.test.tsx` R5; 58 of 58 alone); run 2: 6309 passed. The initial failure stands |
| C22-RC22 | T26 | new branch tests before and after; related database tests | 10 failed before; 16 passed after; 877 passed, 1 failed (an assertion encoding the defect, updated) |
| C22-RC23 | T27 | new tests before and after; related database tests | 4 failed before; 22 passed after; 568 passed, 1 failed (an assertion encoding the defect, updated) |
| C22-RC24 | T28 | event-page portal tests; type check, lint, build | 2 failed before; 89 passed after; clean |
| C22-RC24 | T28 | full portal suite | run 1: 1 failed (`WorldsPage.filter.test.tsx` F11; 32 of 32 alone); run 2: 6312 passed. The initial failure stands |
| C22-RC24 | candidate | full backend suite, `run_sharded_tests.py` | **10608 passed, 6 skipped**, 10614 executed, 22m02s (8 shards) |
| C22-RC24 | T25 to T28; Group E | scripted reruns: C3, D1, D2, E6, J5, K8, I9, H2, T03 run log, K3, L11, J8 and J9 on the branch, nested branch | passed ([journeys 3.8](p15-c22-s02-journeys.md#38-s02-t29-reruns-at-c22-rc24)); several scripts first failed on their own selectors or data state and were rerun, as the evidence index records |

| C22-RC25 to RC30 | T30 to T35 | per-task tests, before and after ([§3.19](#319-s02-t30-to-t38-sonnet-2026-12-13)) | as tabled there |
| C22-RC30 (`e0bed1f4`) | T38 | full portal suite; type check, lint, build | 475 files, 6356 passed; clean |
| C22-RC30 (`e0bed1f4`) | T38 | full backend suite, `run_sharded_tests.py` | **10628 passed, 6 skipped**, 10634 executed, 24m23s. Superseded by the RC31 run |
| C22-RC30 (`e0bed1f4`) | T38 | `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, `alembic check` (disposable), `git diff --check` | clean. The first `alembic` command failed for a missing `-c` |
| C22-RC31 | candidate | full portal suite; type check, lint, build | 475 files, 6358 passed; clean |
| C22-RC31 | candidate | full backend suite, `run_sharded_tests.py` | **10630 passed, 6 skipped**, 10636 executed, 23m31s (8 shards) |
| C22-RC31 | candidate | static checks as above | clean; no schema, dependency or Terraform change since the baseline |
| C22-RC30, RC31 | T38 | scripted reruns ([journeys 3.9](p15-c22-s02-journeys.md#39-s02-t38-reruns)) | passed; scripts that failed on their own selectors, data state or navigation were rerun and are kept |

| C22-RC31 | S03-T01, T02 | migration round trip, seed-idempotency and 165/166 refusal tests; install, backup and restore | 48 and 7 tests passed; results and failures in [S03 evidence](p15-c22-s03-recovery.md) |
| C22-RC32 | S03-T03 | login-name regression cases before and after | 4 failed before; 4 passed after |
| RC32 tree | S03-T04, T05 (documentation and tests) | host-address and environment-file cases before and after | 3 and 1 failed before; all passed after. One run of `test_config.py` in the checkout had 1 failure from the owner's `.env` |
| C22-RC32 (`ab459ea9`) | S03 corrections, focused rerun from a clean export | operator-documentation, config, compose-file and conftest-guard tests; restore drill; documented bootstrap | 168 passed; drill and bootstrap succeeded. No full suite: the only executable change is a docstring |
| C22-RC32 | S04-T01 first scripted pass | viewport, keyboard, dialog and journey probes | four findings (F-C22-047 to 050); some probe cases failed on their own locators and were rewritten, both outputs kept |
| C22-RC33 to RC36 | S04-T03 to T06 | new regression tests against the unfixed source, then fixed; affected test files | 4 failed before; all passed after |
| C22-RC36 tree | S04 corrections | full portal suite; lint; build | 476 files, 6362 passed; clean. No backend change since RC32 |
| C22-RC36 | S04-T01 final scripted pass | every probe, clean export | passed for the corrected checks; see [scripted evidence](p15-c22-s04-scripted.md#32-final-pass-c22-rc36) |
| C22-RC36 | S05-T02 coverage, backend selection | unit and 56 database files under coverage; then 55 more, appended | first 3424 passed, **1 failed** (`test_relationship_capability_defaults.py`, unfiltered update; file alone 36 passed); second 1867 passed, 5 skipped |
| C22-RC36 | S05-T02 coverage, portal | full suite under coverage, twice | run 1: 1 failed (`CharacterPublicProfilePage` release focus; file alone 60 passed); run 2: 1 failed (`EncounterPages` confirmed-start recovery; file alone 36 passed). Initial failures stand |
| C22-RC36 | S05 scripted run, privacy stage | browser chain | browser contexts crashed (`0xC0000005`) in early runs; with the GPU disabled 102 passed |
| C22-RC37 to RC44 | T04 to T11 | each new test before and after; affected test files | failed before; passed after |
| C22-RC40 | first full chains | s01 to s28 | three harness assertion failures (s08, s17, s18), then one HTTP 500 after a database restore (s01); see section 3.24 |
| C22-RC40 | branch stages | s20 to s33 | failures in s20 (2), s24 (1) and s33 (5): the T08 defect and harness faults (a stale rule id, a missing retry); corrected and rerun. Two refusal checks in s24 had passed without testing anything |
| C22-RC40 | candidate | portal suite, lint, type check | 477 files, 6377 passed; clean |
| C22-RC44 | candidate | full portal suite | run 1: 1 failed, **name not captured, unexplained**; run 2: 6381 passed; run 3: 1 failed (F-C22-059); after T12: 1 failed (F-C22-060) |
| C22-RC45 | candidate | full portal suite; type check; lint | 1 failed (F-C22-061), 6381 passed; clean |
| C22-RC45 tree (`c46552c9`) | T14 | full portal suite; the same suite under coverage | 477 files, **6382 passed** in each |
| C22-RC45 | S05 | browser chain s01 to s34 | every stage passed |
| C22-RC45 | V-REV-08 database step | first run | **1 failed** (preview audit entries: 0): the query did not join the action lookup and the state held no preview |
| C22-RC45 | the same, corrected | s27 rerun from the same snapshot, then the step | 8 of 8; 11 preview audit entries with metadata only |
| C22-RC45 | V-BLD-05 | stage s35 | 7 of 7 |
| C22-RC45 | V-AX-05, V-REL-08 | S04 viewport, keyboard, dialog and journey probes | 1424 page loads; results equal RC36 except the Account page control count, which follows the number of unexpired sessions |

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

S02-T29 (2026-12-13): database `dnd_ai_t29`, a template copy of `dnd_ai_ak` on the same task cluster (PostgreSQL 18.4, loopback 55432); API 8011 from a directory with no `.env`, every database URL explicit; production portal build at C22-RC24 on 5183; Chrome 159 headless with `playwright-core`; no assistive technology. The full backend suite used the shard runner's own throwaway clusters. All task services were stopped afterwards; `dnd_ai_t29` is kept, stopped, for re-inspection. Evidence: `dnd_ai_evidence_20261212/c22-s02/t29/`.

S02-T38: the same task cluster; database `dnd_ai_t38` (a template copy of `dnd_ai_t29`); API 127.0.0.1:8011 with `--no-env-file`; portal preview 5183 built at `e0bed1f4`, rebuilt at `bff4a34c` with API and preview restarted; the same Chrome, headless; no assistive technology. Evidence: `dnd_ai_evidence_20261212/c22-s02/t38`. All task processes were stopped afterwards.

S03 (2026-12-13): see [S03 evidence §1.1](p15-c22-s03-recovery.md#11-environment) for versions, projects and ports. T01 used a clean export of `11a14e1e`, a new Compose project and a new native cluster; T02 two new Compose projects fed from a read-only dump of `dnd_ai_t38`; the focused rerun a clean export of `ab459ea9`. Every destination was task-owned, loopback or internal, and torn down afterwards. The owner's `dnd_ai` project on port 5433 was not touched.

S04 scripted run (2026-12-13): a task-owned PostgreSQL 18 cluster (127.0.0.1:55432, database `dnd_ai_s04`), API on 8011 and production portal on 5183 from a clean export, Chrome 159.0.8154.58 headless through `playwright-core`; no assistive technology. Setup and limits: [scripted evidence §1](p15-c22-s04-scripted.md#1-environment). The handoff scripts were run once end to end on port 55442 and stopped. All services were stopped afterwards.

S05 completion run (2026-12-14): see [journeys section 3.11](p15-c22-s02-journeys.md#311-s05-consolidated-harness-at-c22-rc45). PostgreSQL 18.4 task cluster on 127.0.0.1:55432 (databases `c22f_live`, its snapshots and a copy of `dnd_ai_s04`), API 8011, portal 5183, headless Chrome 159. The human-session start script was run once at RC45 on port 55442 and stopped. All task services were stopped afterwards; no owner server, development database or port 5433 project was used. Evidence: `dnd_ai_evidence_20261212/c22-final/`.
