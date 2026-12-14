# C22-S05-T01: final candidate reconciliation

**Status: preparation record, not reviewed. It is not a release verdict, a completed-slice review or an acceptance.** Written 2026-12-13 for [plan §7.5](p15-c22-release-verification-plan.md#75-s05-final-release-review), S05-T01. Every result it cites stays in the [validation record](p15-c22-validation-record.md) at its original candidate; nothing is re-labelled here.

## 1. Intended final candidate

**C22-RC36, `09249ea6eeb64373ec4f7a9c0d925f8a2509cb45`.** Migration head `166_self_manageable_conditions`. The commits after it on `phase15/completion` change documentation and tests only. It is the *intended* final candidate: a correction from any later check creates a new candidate and repeats this reconciliation for the files it changes.

Ancestry checked: RC1 `591a19ba4738a17fc29e2ee42d1420b2f99b190c` (the C21 merge and `origin/main`), RC32 `7cacbd4dc81ef2114e868d31c1d02937219158f5` and RC36 are ancestors of the S05 starting head `a180a6ad415e0ffca885ded7bb1f4cdc0cfff397`, which equalled `origin/phase15/completion` with a clean tree.

## 2. Outcome

**Most scripted browser results do not carry to RC36 under [§2.3](p15-c22-release-verification-plan.md#23-what-carries-to-a-new-candidate).** 134 of the 187 checklist rows owe a scripted rerun at the final candidate, unless the plan is amended or a reviewer disposes of the rule differently.

| At RC36 | Rows | Meaning |
|---|---:|---|
| `AT RC36` | 2 | The scripted result was produced at RC36 (V-REL-08, V-AX-05) |
| `CARRY` | 24 | Carried, with the basis stated in the row |
| `RERUN-DIRECT` | 40 | A file named in the row's impact set changed after the result |
| `RERUN-SHARED` | 94 | No named file changed, but a shared component changed after the result |
| `UNEXECUTED` | 5 | Human or assistive-technology rows (V-AX-01 to 04, V-REL-05) |
| `OPEN` | 23 | No result: decision, record, final-head or blocked rows |

A row with both a database or HTTP result and a browser result has one line for each, so a row can appear twice; it is counted under each disposition it has.

**Why the shared rule applies.** S02-T30 (C22-RC25, `e2c69191`) changed the shared leave guard (`staged/UnsavedInputGuard`), the shared write hook (`useAuthoringMutation`) and added `outcomeUnknown`. The guard and hook are used across the authoring editors and pages. §2.3 asks for **all scripted browser journeys** after a shared primitive change, and says an unclear impact reruns. RC25 reran editor leave probes, H2 and M1.g only. The [S02 review](p15-c22-validation-record.md#320-completed-slice-independent-review-codex-2026-12-13) passed with verification limits and did not dispose of the journeys run before RC25. The [first S02 review](p15-c22-validation-record.md#14-carried-results-across-s02-candidates) applied the same rule to the RC5 retry/focus change and required the reruns, which ran on the RC14 tree.

**What is not affected.** Database and HTTP results carry where no named server file changed. No server behaviour changed after RC31: RC32 changes a script docstring and RC33 to RC36 are portal files. S03 installation and recovery results keep RC31 and RC32 and carry.

**The portal suite does not close this.** It passed at the RC36 tree (476 files, 6362 tests). That is automated evidence (J). It is not scripted-browser (S) or human (H, A) evidence.

## 3. The four changes after RC32

| Candidate | Change | Who renders it | Assessment | Scripted evidence at RC36 |
|---|---|---|---|---|
| RC33 `b48652a5` | `App.css`: `flex-wrap` on `.access-tab-nav__list` only | `AccessTabNav`, on the four Access pages | Local. A shared stylesheet file, but the one selector has one user, so it is not a layout primitive | 64 Access page loads at four widths, no overflow |
| RC34 `fc7856e6` | `EntityLifecyclePanel`: the confirm dialog stays mounted; a menu action focuses **More** first | Item, quest, world record, publication, review and knowledge claim pages | **A shared dialog-focus component in use, not the `ConfirmDialog` primitive itself, which is unchanged.** S04 classed it local. The rows it can affect are lifecycle and record rows: the earlier ones owe a rerun anyway, and the six RC31 record rows are carried with a question for the reviewer | Archive and Delete draft by Escape and Cancel, 8 of 8 |
| RC35 `1bb85b0c` | `KnowledgeCard`, `knowledgeReturnFocus` | Knowledge list and member preview | Local to Knowledge return focus. V-KNW-01 and 05 are `RERUN-DIRECT` | Return journeys, 8 of 8 |
| RC36 `09249ea6` | `SessionRunPage`: one arrival per path | Run page only | Local. V-BLD-13 and V-RUN-11 are `RERUN-DIRECT`. Other I-task rows name server operations and do not expect a focus position | Run page at four sizes and section changes |

The S04 probes at RC36 cover the changed behaviour. They are not the guide journeys, and they do not replace the earlier rows' expected results.

## 4. What the reruns would take

- The S02 browser scripts are numbered one-off probes written against one database state, several with fixed identifiers. They are evidence of what ran, **not a suite that can be replayed**. A final-head pass needs a new fresh instance and scripts written or adapted for it.
- **V-GATE-03** already requires a clean GM and player loop, access loss, save recovery, snapshots, DR-1, DR-3 and DR-4/6 at the final head. It has never run.
- Two ways to close the obligation, for the reviewer and owner to choose between. Neither is chosen or assumed here:
  1. **Full rerun (the plan as written):** all 134 rows at the final candidate.
  2. **Bounded rerun with a plan amendment:** the 40 `RERUN-DIRECT` rows and the V-GATE-03 loop at the final candidate, with an explicit recorded disposition carrying the 94 `RERUN-SHARED` rows. This needs a written amendment to §2.3; it cannot be done by justification alone.

The choice should be made before any rerun, and both fall **before** the human session, which the owner has put last.

## 5. Failures, intermittent results and reruns

The [rerun log](p15-c22-validation-record.md#4-rerun-log) is the record and is unchanged: every initial failure stands beside its separate rerun, including the intermittent portal tests (`ItemDefinitionPages.save`, `CharacterPublicProfilePage` R5 and release-dialog focus, `CampaignLayout.contextTransition`, `WorldsPage.filter` F11), the RC1 inventory and gate-deadline failures, the checkout-`.env` configuration failure and the S04 probe cases that failed on their own locators. Their causes stay unexplained unless the record says otherwise. A carried row's earlier failures (for example V-FEAT-13 at RC4 or V-RUN-02 at RC6) remain in [record §2](p15-c22-validation-record.md#2-results-by-checklist-row).

Automated evidence at the intended candidate: portal suite, lint and build at the RC36 tree; backend shards at RC31 `bff4a34c` (10630 passed, 6 skipped), whose server behaviour RC36 shares. The complete CI run on the PR head is the final full-suite evidence and is still owed.

## 6. Findings and their dispositions

Grades are the recorded ones ([grading](grading.md)). The open Medium list for DR-9 is in [§7](#7-open-medium-list-for-dr-9).

| Findings | Grade | Disposition | Remaining uncertainty |
|---|---|---|---|
| F-C22-001, 002, 009, 022, 025, 036, 037, 039 to 042 | as recorded | Corrected, closed by the S02 review | Stated per finding in record §3.20 |
| F-C22-003 | as recorded | Bounded correction verified under D-4 | Two residual DEF-010 cases, for DR-9 |
| F-C22-004 | not regraded (DEF-016, 4/10) | Accepted P15 scope (D-5) | DR-9 entry |
| F-C22-005 | — | Open owner question (Q-4) | Travel policy |
| F-C22-006, 008 | not graded | **Open until the human session** (V-REL-05, V-REL-08) | Human observation |
| F-C22-007 | not graded | Closed by D-11a | None |
| F-C22-010, 011 | documentation | Guide and documentation corrections in S01 | None recorded |
| F-C22-012 to 014 | 6, 6, 4 | Closed by focused S01 re-reviews | Simulated client recovery stays labelled |
| F-C22-015 | not graded | P15 limitation (D-8), `p16-branch-state` | P16 |
| F-C22-016 to 018, 023, 024, 026, 029 to 033, 035, 038 | as recorded (017 High) | Corrected; corrections reviewed with verification limits ([record §3.14](p15-c22-validation-record.md#314-independent-review-of-s02-work-so-far-codex-2026-12-13)) | No human or AT check |
| F-C22-019 | not graded | Resolved against D-6, regression test | — |
| F-C22-020 | not graded | P15 limitation (D-7), `p16-deny-aggregate` | P16 |
| F-C22-021 | Low | Test corrected (S02-T07) | — |
| F-C22-027 | — | Number not used | — |
| F-C22-028, 034 | ungraded | Guide corrections (S02-T24), in the S02 review range | 034 substitution kept visible (D-12) |
| **F-C22-043** | **Low 2/10** | **Open, nonblocking.** The combined Run-page warning repeats "a log entry" (register S02-T39) | Wording only |
| F-C22-044, 045, 046 | 4, 5, 4 | Closed by the S03 review | PowerShell drill block and role bootstrap not run |
| **F-C22-047, 048, 049, 050** | **Medium 5/10 each** | **Corrected in S04, not independently reviewed** | Zoom, physical keyboard and spoken output are human checks |

## 7. Open Medium list for DR-9

No C22 finding graded Medium or higher is open without a correction. These Medium items still need a review or an owner risk decision:

- F-C22-047 to 050 (Medium 5): corrected, awaiting the S04 review.
- Register defects with a Medium grade whose disposition the owner has not recorded as accepted: DEF-001, DEF-005, DEF-006, DEF-010 (residual), DEF-016, DEF-018. Their current state and risk entries are S05-T02's, in [defects](defects.md).

## 8. Row-by-row table

"Run at" is the candidate of the latest recorded result of that evidence class. "Human part" marks a row whose evidence kinds include H or A: that part is unexecuted for every such row, because the human session is last.

### Setup (A to E)

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-SET-01 | Passed | RC5 | S | RERUN-DIRECT | changed local_auth.py, named in the impact set | pending |
| V-SET-02 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-03 | Passed | RC5 | S | RERUN-DIRECT | changed local_auth.py, named in the impact set | pending |
| V-SET-04 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-05 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-06 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-07 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-08 | Passed | RC5; also rerun at RC24 (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-09 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-10 | Passed | RC5; also rerun at RC24 (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-11 | Passed | RC5; also rerun at RC24 (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-12 | Passed | RC5 | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | pending |
| V-SET-13 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-14 | Passed | RC5 | S | RERUN-DIRECT | changed CampaignSettingsPage.tsx, named in the impact set | pending |
| V-SET-15 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-16 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-SET-17 | Passed | RC5; also rerun at RC24 (rerun log) | S | RERUN-DIRECT | changed WorldTimesPage.tsx, named in the impact set | pending |
| V-SET-18 | Passed | RC5 | S | RERUN-DIRECT | changed CampaignClockCard.tsx, named in the impact set | pending |

### Setting and preparation (F to H)

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-BLD-01 | Passed | RC5 | S | RERUN-DIRECT | changed world_explorer.py, named in the impact set | pending |
| V-BLD-02 | Passed except archive-parent step (Blocked) | RC5 | S | RERUN-DIRECT | changed WorldLocationDetailPage.tsx, named in the impact set | pending |
| V-BLD-03 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-04 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-05 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-06 | Failed at RC5, passed at RC6 | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-07 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-08 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-09 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-10 | Passed | RC31 | S | CARRY | later changes: EntityLifecyclePanel (focus after its dialog closes; on record pages), Access tab wrap, Knowledge return, Run page. No expected result in this row concerns them. **Reviewer to confirm for the panel** | pending |
| V-BLD-11 | Passed | RC31 | S | CARRY | later changes: EntityLifecyclePanel (focus after its dialog closes; on record pages), Access tab wrap, Knowledge return, Run page. No expected result in this row concerns them. **Reviewer to confirm for the panel** | pending |
| V-BLD-12 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-13 | Passed | RC6; also rerun at RC21, RC24 and RC25 (rerun log) | S | RERUN-DIRECT | changed SessionRunPage.tsx, named in the impact set | pending |
| V-BLD-14 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-15 | Passed | RC6 | S | RERUN-DIRECT | changed KnowledgeClaimPage.tsx, named in the impact set | pending |
| V-BLD-16 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-17 | Passed | RC6 | S | RERUN-DIRECT | changed world_explorer.py, named in the impact set | pending |
| V-BLD-18 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-19 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-20 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-21 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-BLD-22 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |

### Session run (I)

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-RUN-01 | Passed | RC6 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-RUN-02 | Failed at RC6, passed at RC7 | RC7 | S | RERUN-DIRECT | changed event_corrections.py, named in the impact set | pending |
| V-RUN-03 | Passed | RC7 | S | RERUN-DIRECT | changed event_explanations.py, named in the impact set | pending |
| V-RUN-04 | Passed | RC7 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-RUN-05 | Passed | RC7 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-RUN-06 | Passed (steps 1–3 at RC7, 4–6 at RC8) | RC8 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-RUN-07 | Passed | RC8 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-RUN-08 | Passed (steps at RC8, event wording at RC9) | RC9 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-RUN-09 | Passed with administrative setup | RC24 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-RUN-10 | Passed | RC11 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-RUN-11 | Passed (walk at RC11, status at RC12) | RC12 | S | RERUN-DIRECT | changed SessionRunPage.tsx, named in the impact set | pending |

### Review and member views (J)

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-REV-01 | Passed | RC12 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-REV-02 | Passed | RC12 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-REV-03 | Passed | RC12 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-REV-04 | Passed | RC12 | S | RERUN-DIRECT | changed world_explorer.py, named in the impact set | pending |
| V-REV-05 | Passed with a substitution | RC12; also rerun at RC24 (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-REV-06 | Failed at RC12, passed at RC13 | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-REV-07 | Passed | RC31 | S | CARRY | later changes: EntityLifecyclePanel (focus after its dialog closes; on record pages), Access tab wrap, Knowledge return, Run page. No expected result in this row concerns them. **Reviewer to confirm for the panel** | pending |
| V-REV-08 | Passed | RC13; also rerun at RC24 (rerun log) | S | RERUN-DIRECT | changed event_authoring.py, event_corrections.py, event_explanations.py +6, named in the impact set | — |
| V-REV-09 | Passed | RC13; also rerun at RC24 (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |

### Maintenance and second session (K)

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-MNT-01 | Passed | RC31 | S, D | CARRY | later changes: EntityLifecyclePanel (focus after its dialog closes; on record pages), Access tab wrap, Knowledge return, Run page. No expected result in this row concerns them. **Reviewer to confirm for the panel** | pending |
| V-MNT-02 | Passed | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-MNT-03 | Passed | RC24 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-MNT-04 | Passed | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-MNT-05 | Passed | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-MNT-06 | Passed | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-MNT-07 | Passed | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |
| V-MNT-08 | Passed with a substitution | RC13; also rerun at RC24 (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | pending |

### Publication and discovery

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-PUB-01 | Passed | RC15 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-PUB-02 | Passed | RC15 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-PUB-03 | Passed | RC15 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-PUB-04 | Passed | RC15 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-PUB-05 | Passed | RC15 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-PUB-06 | Passed | RC15 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |

### Knowledge rediscovery

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-KNW-01 | Passed | RC5 | S | RERUN-DIRECT | changed KnowledgeCard.tsx, named in the impact set | — |
| V-KNW-02 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-KNW-03 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-KNW-04 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-KNW-05 | Passed | RC5 | S | RERUN-DIRECT | changed knowledgeReturnFocus.ts, named in the impact set | pending |

### Other merged portal behaviours

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-FEAT-01 | Passed | RC5 | S | RERUN-DIRECT | changed EntityLifecyclePanel.tsx, KnowledgeClaimPage.tsx, useAuthoringMutation.ts, named in the impact set | — |
| V-FEAT-12 | Passed | RC5 | S | RERUN-DIRECT | changed EntityLifecyclePanel.tsx, KnowledgeClaimPage.tsx, useAuthoringMutation.ts, named in the impact set | — |
| V-FEAT-13 | Failed | RC5 | S | RERUN-DIRECT | changed EntityLifecyclePanel.tsx, KnowledgeClaimPage.tsx, useAuthoringMutation.ts, named in the impact set | — |
| V-FEAT-14 | Passed | RC5 | S | RERUN-DIRECT | changed EntityLifecyclePanel.tsx, KnowledgeClaimPage.tsx, useAuthoringMutation.ts, named in the impact set | — |
| V-FEAT-15 | Passed | RC5 | S | RERUN-DIRECT | changed EntityLifecyclePanel.tsx, KnowledgeClaimPage.tsx, useAuthoringMutation.ts, named in the impact set | — |
| V-FEAT-16 | Passed | RC5 | S | RERUN-DIRECT | changed EntityLifecyclePanel.tsx, KnowledgeClaimPage.tsx, useAuthoringMutation.ts, named in the impact set | — |
| V-FEAT-17 | Passed | RC5; M1.g also in the RC25 rerun set | S | RERUN-DIRECT | changed EntityLifecyclePanel.tsx, KnowledgeClaimPage.tsx, useAuthoringMutation.ts, named in the impact set | — |
| V-FEAT-02 | Passed | RC4; also rerun on the RC14 tree (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-18 | Passed | RC4; also rerun on the RC14 tree (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-19 | Passed | RC4; also rerun on the RC14 tree (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-20 | Passed | RC4; also rerun on the RC14 tree (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-21 | Passed | RC4; also rerun on the RC14 tree (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-22 | Failed | RC4; also rerun on the RC14 tree (rerun log) | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-03 | Passed | RC15 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-04 | Failed | RC16 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-05 | Passed | RC16 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-06 | Passed | RC16 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-07 | Passed | RC3; also rerun on the RC14 tree (rerun log) | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | — |
| V-FEAT-23 | Passed | RC3; also rerun on the RC14 tree (rerun log) | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | — |
| V-FEAT-24 | Passed | RC3; also rerun on the RC14 tree (rerun log) | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | — |
| V-FEAT-25 | Passed | RC3; also rerun on the RC14 tree (rerun log) | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | — |
| V-FEAT-26 | Passed | RC3; also rerun on the RC14 tree (rerun log) | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | — |
| V-FEAT-27 | Passed | RC3; also rerun on the RC14 tree (rerun log) | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | — |
| V-FEAT-28 | Passed | RC3; also rerun on the RC14 tree (rerun log) | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | — |
| V-FEAT-29 | Passed | RC3; also rerun on the RC14 tree (rerun log) | S | RERUN-DIRECT | changed CampaignSetupPage.tsx, named in the impact set | — |
| V-FEAT-08 | Passed | RC16 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-FEAT-09 | Passed | RC16 | S | RERUN-DIRECT | changed world_explorer.py, named in the impact set | — |
| V-FEAT-10 | Passed | RC16 | S | RERUN-DIRECT | changed WorldTimesPage.tsx, named in the impact set | — |
| V-FEAT-11 | Passed | RC16 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |

### Control and controller profile

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-CTL-01 | Passed | RC5 | D (HTTP) | CARRY | changed 76 files; none is named by impact set `api:control_assignments; cmd:control_assignments`; disjoint | — |
| V-CTL-02 | Passed | RC5 | D (HTTP) | CARRY | changed 76 files; none is named by impact set `domain:access; q:control_assignments`; disjoint | — |
| V-CTL-03 | Passed | RC5 | D (HTTP) | CARRY | changed 76 files; none is named by impact set `domain:access,authorization`; disjoint | — |
| V-CTL-04 | Passed | RC5 | D (HTTP) | CARRY | changed 76 files; none is named by impact set `api:assign_control_delegations`; disjoint | — |
| V-CTL-05 | Passed | RC5 | D (HTTP) | CARRY | changed 76 files; none is named by impact set `api:player_profiles; cmd:player_profiles`; disjoint | — |
| V-CTL-06 | no result | — | — | OPEN | decision record (O); no owner decision recorded on the profile writer | — |

### Authoring responsibility

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-AUT-01 | Passed | RC5 | D (HTTP) | CARRY | changed 76 files; none is named by impact set `cmd:npcs,character_authoring; q:pc_visibility,character_authoring`; disjoint | — |
| V-AUT-02 | Passed | RC5 | D (HTTP) | CARRY | changed 76 files; none is named by impact set `api:authoring_delegations`; disjoint | — |
| V-AUT-03 | Passed | RC13 | D (HTTP), S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-AUT-04 | Passed | RC13 | D (HTTP), S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-AUT-05 | Passed | RC13 | D (HTTP) | CARRY | changed 71 files; none is named by impact set `api:npc_authoring,player_character_authoring,sessions`; disjoint | — |

### Mechanical state

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-MEC-01 | Passed | RC13 | D (HTTP), S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-MEC-02 | Passed | RC13 | D (HTTP), S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-MEC-03 | Passed | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-MEC-04 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-MEC-05 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-MEC-06 | Passed | RC14 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-MEC-07 | Passed | RC14 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-MEC-08 | Passed for what exists: no seeding or copy operation is exposed; no dedicated test asserts it | RC13 | D (HTTP) | CARRY | changed 71 files; none is named by impact set `api:character_state`; disjoint | — |
| V-MEC-09 | no result | — | — | OPEN | record (O); written in the S05 dossier, owner acceptance pending | — |

### Access loss

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-ACC-01 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-ACC-02 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-ACC-03 | Passed | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-ACC-04 | Passed | RC5 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |

### Events

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-EVT-01 | Passed | RC24 | D (HTTP), S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-EVT-02 | Passed | RC3 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-EVT-03 | Partly run | RC3 | S | RERUN-DIRECT | changed event_explanations.py, named in the impact set | — |
| V-EVT-04 | Passed | RC16 | S | RERUN-DIRECT | changed event_explanations.py, named in the impact set | — |

### Scope items

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-REL-01 | Phase 15 limitation | RC31 | D | CARRY | changed 6 files; none is named by impact set `q:dungeon,quest,quest_runtime`; disjoint | — |
| V-REL-02 | Passed | RC3 | D | CARRY | changed 78 files; none is named by impact set `cmd:access_groups,access_group_plans`; disjoint | — |
| V-REL-03 | preserve | RC31 | D | CARRY | changed 6 files; none is named by impact set `domain:access,authorization; q:effective_access`; disjoint | — |
| V-REL-04 | Passed for mechanical state | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-REL-04 | Passed | RC1 | D | CARRY | changed 89 files; none is named by impact set `q:campaign_character_core`; disjoint | — |
| V-REL-05 | Unexecuted | RC36 | H | UNEXECUTED | human or assistive-technology result; session is last | — |
| V-REL-06 | Blocked | RC3 | S | OPEN | recorded Blocked at RC3; closed afterwards as accepted by owner decision D-11a (no rerun claimed) | — |
| V-REL-07 | no result | — | — | OPEN | record (O); travel policy unresolved (Q-4) | — |
| V-REL-08 | Scripted part passed | RC36 | S | AT RC36 | produced at the final candidate | pending |

### Encounter references

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-ENC-01 | Passed | RC16 | D (HTTP), S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-ENC-02 | Passed | RC31 | D | CARRY | changed 6 files; none is named by impact set `api:integration,characters; q:integration`; disjoint | — |
| V-ENC-03 | Recorded | RC16 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |

### Pilot adoption

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-PIL-01 | Failed | RC17 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-PIL-02 | Passed | RC18 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-PIL-03 | Passed | RC16 | S | RERUN-DIRECT | changed WorldTimesPage.tsx, named in the impact set | pending |

### Defect rows

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-DEF-01 | Passed | RC18 | S | RERUN-DIRECT | changed useAuthoringMutation.ts, named in the impact set | — |
| V-DEF-02 | Passed | RC18 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-DEF-03 | Passed | RC18 | S | RERUN-DIRECT | changed KnowledgeClaimPage.tsx, named in the impact set | — |
| V-DEF-04 | Passed | RC30 | S | CARRY | the leave safeguards are unchanged; the page has the Access tabs (RC33 wrap only, covered by 64 Access loads at RC36) | — |
| V-DEF-05 | Passed for the accepted scope | RC31 | D, S | CARRY | a deny and read-status check; the later portal changes are focus and tab wrapping; disjoint | — |
| V-DEF-06 | Passed | RC13 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-DEF-07 | Passed | RC19 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-DEF-08 | Passed | RC31 | D, S | CARRY | later changes: EntityLifecyclePanel (focus after its dialog closes; on record pages), Access tab wrap, Knowledge return, Run page. No expected result in this row concerns them. **Reviewer to confirm for the panel** | — |
| V-DEF-09 | Passed | RC16 | D (HTTP), S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-DEF-10 | Passed | RC31 | D, S | CARRY | later changes: EntityLifecyclePanel (focus after its dialog closes; on record pages), Access tab wrap, Knowledge return, Run page. No expected result in this row concerns them. **Reviewer to confirm for the panel** | — |
| V-DEF-11 | no result | — | — | OPEN | record (O); DR-9 entries in S05-T02, owner decision pending | — |

### Installation and checks

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-INS-01 | Passed with corrections | RC31, RC32 | D, S (one sign-in) | CARRY | no migration, model, seed, recovery tool, image or Compose change after RC32; later changes are four portal files | — |
| V-INS-02 | Passed with a documentation correction | RC31 | D | CARRY | changed 6 files; none is named by impact set `scripts/operations/database_recovery.py`; disjoint | — |
| V-INS-03 | no result | — | — | OPEN | final-head CI (J, D); owed on the C22 PR head | — |
| V-INS-04 | no result | — | — | OPEN | documentation and lock checks; run at each preparation head, final-head run owed | — |
| V-INS-05 | no result | — | — | OPEN | TC-56 (S, H); no row result recorded. S03 install evidence is V-INS-01 | pending |

### Accessibility

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-AX-01 | Unexecuted | RC36 | H, A | UNEXECUTED | human or assistive-technology result; session is last | pending |
| V-AX-02 | Unexecuted | RC36 | H, A | UNEXECUTED | human or assistive-technology result; session is last | pending |
| V-AX-03 | Unexecuted | RC36 | H, A | UNEXECUTED | human or assistive-technology result; session is last | pending |
| V-AX-04 | Unexecuted | RC36 | H, A | UNEXECUTED | human or assistive-technology result; session is last | pending |
| V-AX-05 | Scripted part passed | RC36 | S | AT RC36 | produced at the final candidate | pending |
| V-AX-06 | no result | — | — | OPEN | B21 deferred by the owner; record only | — |

### Release records

| Row | Result recorded | Run at | Kind | At RC36 | Basis | Human part |
|---|---|---|---|---|---|---|
| V-GATE-01 | no result | — | — | OPEN | owner decision pending | — |
| V-GATE-02 | no result | — | — | OPEN | owed: final-head journey, install carry, checks and CI | — |
| V-GATE-03 | Unexecuted | RC20 | S, H | OPEN | Unexecuted | pending |
| V-GATE-04 | no result | — | — | OPEN | owed with the S04 human session | pending |
| V-GATE-05 | no result | — | — | OPEN | S05 independent review pending | — |
| V-GATE-06 | no result | — | — | OPEN | owner acceptance after merge | — |
| V-GATE-07 | Group E reruns run | RC24 | S | RERUN-SHARED | no named file changed; the shared leave guard and write-state hook changed (T30) | — |
| V-GATE-08 | no result | — | — | OPEN | owner disposition pending (record only) | — |
| V-GATE-09 | no result | — | — | OPEN | owner disposition pending (record only) | — |
| V-GATE-10 | no result | — | — | OPEN | owner disposition pending (record only) | — |
| V-GATE-11 | no result | — | — | OPEN | owner disposition pending (record only) | — |
| V-GATE-12 | no result | — | — | OPEN | owner disposition pending (record only) | — |
| V-GATE-13 | no result | — | — | OPEN | owner disposition pending (record only) | — |
| V-GATE-14 | no result | — | — | OPEN | owner disposition pending (record only) | — |
| V-GATE-15 | no result | — | — | OPEN | owner disposition pending (record only) | — |

### Rows that owe a rerun, by area

- **`RERUN-DIRECT` (40):** SET 01, 03, 12, 14, 17–18; BLD 01–02, 13, 15, 17; RUN 02–03, 11; REV 04, 08; KNW 01, 05; FEAT 01, 07, 09–10, 12–17, 23–29; EVT 03–04; PIL 03; DEF 01, 03.
- **`RERUN-SHARED` only (94):** SET 02, 04–11, 13, 15–16; BLD 03–09, 12, 14, 16, 18–22; RUN 01, 04–10; REV 01–03, 05–06, 09; MNT 02–08; PUB 01–06; KNW 02–04; FEAT 02–06, 08, 11, 18–22; AUT 03–04; MEC 01–07; ACC 01–04; EVT 01–02; REL 04; ENC 01, 03; PIL 01–02; DEF 02, 06–07, 09; GATE 07.
