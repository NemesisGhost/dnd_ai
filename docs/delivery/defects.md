# Phase 14/15 acceptance — defect register (CP-11)

Use the [maintained work register](work-register.md#maintained-work-register) for current disposition and the [ID crosswalk](work-register.md#id-migration-crosswalk) to map unchanged DEF identifiers to delivery IDs. Dated instructions, environment paths, execution heads, findings and results below belong to their recorded baseline. DEF-002 has one registration at the audited head. DEF-019 has owner closure for the bounded R01 scope. DEF-020 and DEF-021 remain separate.

Started 2026-10-26 for code `9ab549ddbc78cb9b5c1aac9c99f3a967112edc62`. Acceptance handoff record. Graded with the repository's rubric, [grading](grading.md): production exposure 0–3 + impact 0–3 + triggerability 0–2 + detection/recovery 0–1 + blast radius 0–1; bands 9–10 Critical, 7–8 High (both merge blockers), 4–6 Medium (merge only with an explicit, evidence-backed risk decision), 1–3 Low, 0 Informational.

**Environment basis (applies to every score):** no production deployment exists today. The credible production path is the single-instance, self-hosted Compose deployment (ADR 0012/0013) running exactly this API and portal, so reachable application behaviour counts; development-only or test-harness behaviour scores exposure 0.

**Scores below are proposed gradings for the owner to confirm. Nothing here is accepted, and no Medium item is waived (DR-9 requires the owner's explicit decision).**

## 1. Open items found or re-confirmed during CP-11 preparation

### DEF-001 — Confirmed writes that discard the outcome of the follow-up read (deferred from CP-10)

| Field | Value |
|---|---|
| Trigger / workflow | Any author (GM, Admin, Owner) performs a write that succeeds on the server, and the page's immediate re-read of the record then fails (network drop, 5xx, throttling) or is superseded. |
| Persona | GM and Admin in the callers listed below. |
| Expected | The contract CP-2/CP-10 established for Quest, Item and Claim: the mutation reports *confirmed*, the page shows "Saved. Latest data couldn't be loaded." with a read-only **Load latest**, and "done" is announced only when the re-read is `ok`. |
| Actual (by code inspection at `9ab549d`; not yet observed in a browser) | These callers `await refetch()`/`refresh()` and drop its result, so they can announce completion, and show stale content, after a failed re-read. CP-10's handoff names: `TransitionControls`, party pages, NPC portrayal, character build, event pages, `WorldSharingPage`, `SessionRunPage` clock/log hooks, `TravelSection`. A fresh grep for an `await` of a refetch whose result is unused also finds: `useDungeonCommand` (:51), `EntityLifecyclePanel` (:250, World/Item/Quest callers), `NpcRuntimePanel` (:216), `SessionLifecycleControls` (:55), `EncounterPages` (:314), `PartyMembersPage` (:132, :293), `PartyPages` (:137), `CharacterBuildPages` (:140, :252), `NpcPortrayalPage` (:86, :97), `EventPages` (:409), `SessionRunPage` (:375, :711), `WorldSharingPage` (:133), `TravelSection` (:165), `TransitionControls` (:59). Each site must be confirmed by RC-10 before it is counted. |
| Practical impact | A user sees "done" while the screen is behind the saved data. Data is not lost or corrupted; a repeat write is rejected as stale rather than duplicated. The risk is a misleading success message and a stale view of GM-controlled state. |
| Proposed rubric score | Exposure **1** (needs a failed second request immediately after a success; rare) + Impact **1** (minor degradation, no loss) + Triggerability **1** (transient failure/special timing) + Detection **1** (silent and misleading) + Blast **0** (one user/record) = **4 — Medium**. |
| Evidence | Code inspection; CP-10 handoff §"Not changed". Browser reproduction: pending RC-10 (block the re-read GET, perform the write). |
| Affected coverage | RC-10 (and RC-04…RC-08 for the already-fixed callers), tasks D2, G3, G4, H5, H9, I1, I2, I3, I4, I9, I10, J1, K4; TC-11/14/15/19/21/25/34/37/38/42–44/50/51 error-recovery assertions. |
| Original disposition (historical, as of `9ab549d`) | **Open — owner decision required (DR-9).** Either (a) fix, or (b) record an explicit risk acceptance. |
| Disposition (updated 2026-10-26) | **Owner decision: (a) fix, across all affected operations (not a partial fix).** Implemented in the portal at code commit `7990225af3305d7d7221d0daf068ae1c70199aee` (portal and docs only; no backend change). **NOT closed:** it needs Codex review, current-head CI on PR #66, and the RC-10 / affected-task retest on the reviewed head before the owner or Codex can close it. See §5 and [PHASE15_DEF001_INVENTORY.md (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PHASE15_DEF001_INVENTORY.md). |
| Bounded fix handoff (if the owner chooses to fix) | Return the refresh outcome from each call site and join multiple reads with `combineRefetchOutcomes`; report `confirmed` to `useAuthoringMutation`; announce "done" only on `ok`; otherwise render `SavedRefreshFailedNotice` with a read-only **Load latest** (never re-sending the write). One focused test per site modelled on `App.knowledgeClaim.test.tsx` ("write once, read fails, retry reads only"). Gate: ruff/mypy unchanged (portal-only), portal `tsc`/`eslint`/focused `vitest`/`vite build`, current-head CI on PR #66, Codex review. Retest: RC-10 plus the affected tasks listed above. No backend change. |

### DEF-002 — Duplicate route decorator on the access-group member endpoint

| Field | Value |
|---|---|
| Trigger / workflow | Starting the API and fetching `/openapi.json` (also seen in the API start-up log). |
| Persona | Any (operator/developer-visible). |
| Expected | One `@router.post(".../access-groups/{id}/members")` registration and a unique OpenAPI operation id. |
| Actual | `src/dnd_ai/api/access_groups.py:521-526` stacks the same `@router.post(...)` decorator twice above `add_access_group_member_endpoint`; FastAPI warns "Duplicate Operation ID add_access_group_member_endpoint_campaigns__campaign_id__access_groups__access_group_id__members_post". The second registration is unreachable (first match wins). |
| Practical impact | A spurious warning and a duplicated OpenAPI entry (ambiguous for generated clients). No behavioural difference was observed. |
| Proposed rubric score | Exposure **2** (always-on registration, but the effect is cosmetic) + Impact **0** + Trigger **0** + Detection **0** (visible warning) + Blast **0** = **2 — Low**. |
| Evidence | Source lines above; warning in `stack\api_p8001.err.log`. |
| Affected coverage | None of the manual tasks. |
| Disposition | **Open — Low.** Delete one decorator (trivial, no migration); not changed in CP-11 to avoid unrequested product edits. Schedule normally or accept. |

### DEF-003 — A unit test depends on the developer's `.env`

| Field | Value |
|---|---|
| Trigger | `scripts/verify.sh full` (or `pytest tests/unit`) on a machine whose `.env` sets `DND_AI_LOCAL_SESSION_ALLOWED_ORIGINS`. |
| Expected | `test_local_session_allowed_origins_defaults_to_dev_topology_outside_production` is independent of the developer's environment file. |
| Actual | The test sees the `.env` value (a Cloudflare origin) instead of the default and fails: `1 failed, 1204 passed`. It passes in CI (no `.env`). Already recorded in `PHASE15_VERIFICATION.md` as "the known developer-`.env` test". |
| Impact / score | Test-harness behaviour only; no production path. Exposure **0** → **Informational (0)**. |
| Disposition | Pre-existing, not a regression; this run deselected it explicitly (`unit_excluding_env_test`). Harness hardening is outside CP-11. |

### DEF-004 — Pre-existing, already-recorded noise

Recorded in plan §11 and not re-opened: Windows CRLF frozen-seed test failures; intermittent portal timing tests (8 s `findBy` waits) in local full runs; legacy adapter revocation races (documented, separately guarded by automated route/concurrency tests). Informational unless a new run shows a change. Results of this run: see the environment document §6.

### DEF-005 — A second confirmed write in the same mounted view loses its saved-but-behind notice (found by the DEF-001 browser retest)

| Field | Value |
|---|---|
| Trigger / workflow | In one mounted view, a confirmed write whose read-back failed is recovered through the **page's own Try again** (not **Load latest**); a second confirmed write whose read-back fails follows without leaving the view. Reproduced: archive a world with the read failing, recover, then restore without reloading (`retest_20261027\ga.mjs`, "DEF-005 repro"; earlier-run screenshot `shots\FAIL_op1_world_restore_saved_but_behind_notice_held_no_done.png`). |
| Persona | GM / Admin / Owner. |
| Expected | The second write shows its own "saved, but the latest could not be loaded" notice, holds the control, announces when read. |
| Actual | No notice; the held flag is lifted; the recovery announcement is lost. The write is **not** repeated and "done" is not announced early; the page-level stale state still disables the buttons. |
| Cause (code reading, to be confirmed by the fix) | `useConfirmedRefresh` keeps its `recovered` flag set while the caller's synthetic status (the "unread" message state) stays non-null, so the hook never passes through idle for the second write. Callers that keep the unread write in component state **and** have a `pageStale` / automatic recovery path are affected: `TransitionControls`, the `EntityLifecyclePanel` provider, `OrganizationMembers`, `WorldTimesPage`. `WorldTimePicker` (no `pageStale`) and callers that use the mutation's real status are not. |
| Practical impact | The user is not told the second save was confirmed but the view is behind; the view is still guarded. No data loss, no duplicate. |
| Proposed rubric score | Exposure **1** + Impact **1** + Triggerability **1** + Detection **1** + Blast **0** = **4 — Medium** (proposed; the owner decides). |
| Affected coverage | Operations 1, 2, 22 (provider), 24, 26 when two unread writes happen in one mounted view; RC-10. |
| Disposition | **Owner chose to fix (not accept).** Fixed in two steps. (1) `caa6589`: the first fix called the caller's `reset()` from a passive effect once the page's read recovered a write. Codex review found that effect could clear a newer pending or confirmed mutation, or newer unread state, started before it ran. (2) Follow-up commit (the one after `caa6589`): **recovery is now episode-specific and has no cleanup effect.** Every write has a status object of its own (a real mutation's status; for callers that keep "saved, not yet read" in their own state, the new `useUnreadWrite`, whose `mark` creates a new status per write). `useConfirmedRefresh` records recovery against that object, so a different status is a new episode and nothing settled for the previous write carries over, even when the new write says the same thing. Load latest ends only the status it was started for (`useAuthoringMutation().reset(expected)` and `useUnreadWrite().end(ended)` leave a newer write alone). Read-only recovery, receipt/version gating, the uncertain request's payload and key, scope isolation and unmount behaviour are unchanged; a recovered write is announced once. Regressions: `WorldOverviewPage.test.tsx` (archive, page Try again, restore, page Try again: one POST each), `useConfirmedRefresh.test.tsx`, and `useConfirmedRefresh.boundary.test.tsx` (a write started in the same batch as the previous write's recovery stays pending and is sent once; ending an old episode leaves a newer one alone). **Not closed:** needs Codex review, current-head CI and the browser retest. Remaining browser variants: `ga` DEF-005 repro (world archive, page Try again, restore, page Try again); the same two-write sequence for timeline archive/restore (op 2), a lifecycle step pair on a record (op 22 provider), organization status then add member (op 24) and two world-time records on the World times page (op 26); Load latest followed by a further write; and the double-press during the pending state. **Browser-retested on `88ee96a` (scripted, disposable copy; [PHASE15_DEF001_BROWSER_RETEST.md (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PHASE15_DEF001_BROWSER_RETEST.md#9-browser-retest-on-the-reviewed-head-88ee96a-run-2026-10-2627-scripted-disposable-copy) §9):** the world archive, Try again, restore, Try again reproduction now passes, and the same two-write sequences pass for timeline archive/restore, a lifecycle-step pair (provider), organization status then add member, two world-time records, Load latest then a further write, a double press while pending, and ownership transfer / end role / allow and revoke hosting; each write is one POST, reported afresh, announced once. Not exercised in a browser: see §9.6. **Still open until the owner accepts it; the human run is unexecuted.** |
| Bounded fix handoff (superseded) | **SUPERSEDED by the reviewed fixes (see the Disposition row; Codex-reviewed `88ee96a`).** Original proposal, kept for the record only: In `portal/src/hooks/useConfirmedRefresh.tsx`, once `recovered` becomes true (after the announcement) call the caller's `reset()` from an effect so the status returns to idle and the episode state resets; the four callers pass their `reset`. Test (per caller): first write recovered through the page retry, then a second unread write on the same mounted component must show its notice, keep the control held and announce on recovery. Gate: portal `tsc`/`eslint`/focused `vitest`/`vite build`, current-head CI on PR #66, Codex review. Retest: `ga` "DEF-005 repro", RC-10 operations 1, 2, 22, 24, 26. No backend change. |

### DEF-006 — Claim save whose authoring read fails replaces the editor silently (found by the DEF-001 browser retest)

| Field | Value |
|---|---|
| Trigger / workflow | Save a claim (Knowledge → claim → Claim section → Save claim). The save succeeds; the claim's **authoring** read (`GET /campaigns/<c>/authoring/knowledge/<id>`) then fails. (The audience-safe detail read failing is handled correctly: notice, **Load latest**, no premature "Knowledge claim saved".) `retest_20261027\ex5.mjs auth`, `logs\ex5_auth.log`, `shots\ex5_auth.png`. |
| Persona | GM / Admin with `canon.edit`. |
| Expected | The same contract as the detail-read case: a saved-but-behind notice with a read-only retry, no premature "done". |
| Actual | The page header shows the new text, but the claim form is replaced by the read-only "GM and canonical information" presentation with **no notice, no retry and no announcement** (`main` has no buttons). A reload restores the editor. The save is not repeated and "done" is not announced. |
| Cause (code reading, to be confirmed) | The saved-but-behind state (`behind`) lives inside the editable form component, which unmounts when the authoring view read leaves the ready state; the page-level `lifecycleBehind` notice is set only by lifecycle steps. |
| Practical impact | The author cannot tell the save succeeded or why the editor disappeared until they reload. No data loss, no duplicate. |
| Proposed rubric score | Exposure **1** + Impact **1** + Triggerability **1** + Detection **1** + Blast **0** = **4 — Medium** (proposed). |
| Affected coverage | RC-06 and the claim-save error-recovery assertions in the Knowledge tasks (see the coverage matrix). |
| Disposition | **Owner chose to fix (not accept).** Fixed in two steps. (1) `caa6589`: the claim page keeps the authoring view through a recoverable failure (`useKeptData`), so a confirmed save whose authoring read-back fails keeps the editor, shows "Claim saved. The latest claim could not be loaded" with the live-region status and a read-only **Load latest**, holds **Save claim** until the required reads (authoring and detail) both work, removes the editor and says why when the answer is denied or missing, and offers **Try again** for an editor that never loaded. (2) Codex review found the page's dirty calculation still read the live authoring state, so an edit on the retained editor was not counted as unsaved and leaving the page was not guarded. Follow-up commit: the page's `claimDirty` is now computed against the **kept** authoring view; a denied or missing result still drops the kept view and clears the claim draft. Regressions in `App.knowledgeClaim.test.tsx`: confirmed save with a failed authoring read; edit the retained form; Load latest fails again; leaving the page shows the unsaved-changes dialog, Keep editing keeps the draft; denied/missing removes the editor and the draft and leaving is no longer guarded. **Not closed:** needs Codex review, current-head CI and the browser retest. Remaining browser variants: `gl` RC-06 authoring-read variant and `ex5.mjs auth` (500); the same with a 403 and a 404 on the authoring read (private editor and draft gone); edit-then-navigate with the guard dialog; Load latest failing again and then succeeding (the next save carries the new row version); the detail read failing alone and both reads failing; a lifecycle step on the claim with the authoring read failing. **Browser-retested on `88ee96a` (§9):** authoring read 500 (editor kept, Save held, edit guarded, Keep editing keeps the draft, failed Load latest then recovery, next save with the refreshed row version), 403 and 404 (editor and draft removed, leaving unguarded), detail-only and both-reads failures, and a claim lifecycle step whose authoring read fails. **Still open until the owner accepts it; the human run is unexecuted.** |
| Update 2026-11-22 (P15-C03-S01-T01, plan decision PD-1) | The Disposition's hold "until the required reads (authoring and detail) both work" is narrowed: **Save claim** is held while the **authoring** read is outstanding (it carries the row version), not while only the audience-safe detail read is outstanding. The notice names which read is behind, and the write is announced as done once when the last outstanding read is applied. Everything else in the Disposition stands (kept editor, denied or missing removes it, `claimDirty` against the kept view). Commit: see the implementation record in the [C03-S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md#113-implementation-record-sonnet). |
| Bounded fix handoff (superseded) | **SUPERSEDED by the reviewed fixes (see the Disposition row; Codex-reviewed `88ee96a`).** Original proposal, kept for the record only: In `KnowledgeClaimPage.tsx`, report the claim save's unread outcome at page level (reuse `lifecycleBehind` / `SavedRefreshFailedNotice` with a read-only retry that refetches `view`, the lifecycle and the detail) so it survives the form unmounting; keep the last good authoring view (as `useKept` does elsewhere) rather than withdrawing the editor. Test: claim save, authoring read fails, notice and retry shown, editor held, one POST, retry reads only. Gate and retest as DEF-005, plus `gl` RC-06 authoring variant. |

## 2. Blockers to the owner's run (not defects)

| ID | Blocker | Needed from the owner |
|---|---|---|
| BLK-1 | ~~No scripted evidence for imported accounts~~ **Lifted 2026-10-26**: owner pointed to the `.env` password variables; used on a disposable copy only | Further scripted scope is optional |
| BLK-2 | Human visual judgement, NVDA/Narrator, 200 % zoom, reduced-motion and 2560 px checks (TC-55) | Human run with the tools named in the companion scenarios |
| BLK-3 | TC-38 positive NPC resource variant, TC-31 deprecated claim, TC-41 attunement-limit and SR-M14 stale tab | Remain **Blocked** (no supported fixture / not repeatable); see coverage matrix §6 |

## 3. Closed earlier (kept for the record; not re-opened)

CP-4 browser-smoke findings D-1 … D-6 (review queue / item definitions 403 for a campaign-only GM, Sharing table overflow at 390 px, focus to `BODY` after permission loss) were fixed in the CP-4 range with retest evidence (commits `9b11535`, `36910ad`, `b9b166c`, `62c96dc`); they are retested here only through SR-M8, SR-M13, NV-07/08 and AX rows, as fresh coverage.

## 4. Template for new defects found in the run

Copy one block per defect. Number DEF-0nn (product) or DEF-DOC-nn (this guide's wording).

| Field | Value |
|---|---|
| ID / title | |
| Trigger and affected persona/workflow | |
| Expected versus actual | |
| Practical impact (who, what data) | |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | |
| Reproduction and evidence (ledger row, screenshot path; no secrets) | |
| Affected coverage and required retest | |
| Disposition (fix / owner-accepted exception with written reason) and code SHA of the fix | |

**Change control.** An acceptance-blocking defect (High or above, or a Medium the owner will not accept) gets a *bounded fix handoff*: files and behaviour only, tests, Codex review, current-head CI on PR #66, and a list of rows to rerun. If the code SHA changes, update the ledger's "Code change log" naming which prior results still apply and which must be rerun. CP-11 does not expand into broad product work.

## 5. DEF-001 fix record (2026-10-26)

Owner decision (DR-9): **fix**, across all affected operations. Starting HEAD `52fb3de891b3d7b4e61394edbab62a1f5b51dd2d` (CP-10 code `9ab549d` plus the acceptance-handoff docs commit). Code commit: **`7990225af3305d7d7221d0daf068ae1c70199aee`** — portal and docs only; `git diff 9ab549d..HEAD` touches nothing under `src/`, `database/`, `tests/`, `foundry-module/`, `scripts/`, `.github/`, `Dockerfile` or `compose.yaml`.

**Scope found.** The register named 8 callers and listed 14 file locations "to be confirmed". The audit (56 `useAuthoringMutation` call sites plus the shared hooks) found **26 corrected operations** (inventory §4.1), covering every site in the register's list and further ones the list did not contain: encounters, the clock card, session details and archive/restore, dungeon/area commands (the shared `reload()` returned nothing), the lifecycle panel's own read (World, Item, Quest), relationship and organization roster writes, and world-time recording (page and the shared picker). Reference callers (CP-2/CP-10), navigate-away forms and the Phase 13 reload-through-loading family were assessed and not changed (inventory §4.2–4.4).

**What changed.** Each corrected caller returns the outcome of all reads that show its write to `useAuthoringMutation` (`confirmed` unless every read was applied), announces "done" only on `"ok"`, keeps the last good read instead of an error screen, holds writes that would send the stale version/token, shows `SavedRefreshFailedNotice` with a read-only **Load latest**, and announces the write when a read completes. Shared piece: `hooks/useConfirmedRefresh`. `useAuthoringMutation`, `combineRefetchOutcomes` and the backend are unchanged.

**Verification actually performed (portal only; nothing else was applicable).**

| Check | Result |
|---|---|
| `tsc -b` | PASS |
| `eslint .` | PASS |
| `vitest run` (full portal) | **363 files, 3,527 tests passed** (`9ab549d` baseline: 360 files, 3,485 tests) |
| `npm run build` (`tsc -b && vite build`) | PASS (the existing >500 kB chunk warning only) |
| New or tightened regression tests against the **previous** source (non-test files stashed) | **33 fail**, the other 543 tests in the same 22 files pass; restored afterwards |
| Backend (`ruff`, `mypy`, `pytest`) | **Not rerun**: no backend, migration or CI-configuration change since `9ab549d`; the `9ab549d` results in the environment document §6 apply to the backend unchanged. CI reruns them |
| Browser / database | **Not performed.** No browser or database mutation was made in this work; `dnd_ai` and the acceptance databases were not touched |

**Not fixed here (as instructed).** DEF-002 (duplicate route decorator) and DEF-003 (`.env`-dependent unit test) are untouched. Neither the fix nor its tests depend on them; DEF-003 still makes `scripts/verify.sh full` fail locally on a machine whose `.env` sets `DND_AI_LOCAL_SESSION_ALLOWED_ORIGINS`.

**Browser retest (2026-10-26, on the Codex-reviewed candidate `38d2865`).** Scripted real-browser retest done; results, the operation-by-operation evidence map and the remaining coverage are in [PHASE15_DEF001_BROWSER_RETEST.md (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PHASE15_DEF001_BROWSER_RETEST.md). Every exercised operation wrote once, kept the page, explained "saved, but the view is behind", announced no premature "done", held version-dependent controls and recovered by a read; permission loss removed private content. Two residual defects were found (DEF-005, DEF-006, above). Owner acceptance and the human run remain pending, so **DEF-001 stays Open — fix implemented and browser-retested by script; not accepted**.

**Still required before DEF-001 can be called closed.** (1) Codex review of the diff and of inventory §4.4 (the reload-through-loading family was assessed as unaffected and left alone). (2) Current-head CI on PR #66. (3) Retest on the reviewed head: RC-10 (rewritten for the 26 operations) and RC-04 … RC-09, the tasks and cases listed in the register's "Affected coverage" plus the additions in the environment document §9, in a real browser. Until then DEF-001 stays **Open — fix implemented, unverified in a browser**, and no ledger row changes state.


## 6. Working-campaign repair findings (2026-10-30)

These are findings from the owner-authorized repair run on working `dnd_ai` (portal/API 5173/8000), not results from the clean acceptance database. Full evidence, UI-versus-database repair accounting, and limits: [Step G repair report](acceptance-ledger.md).

### DEF-007 — Future party membership is treated as current before its start

| Field | Value |
|---|---|
| Trigger / persona | As `player_b`, open Tobin's Parties section while the campaign clock is Meeting. Saved intervals are Arrival → Meeting and Descent → open-ended. |
| Expected | G4: no current party at Meeting; the rejoin becomes current at Descent. |
| Actual | UI shows Parties (1) and The Lantern-Bearers. Bootstrap authorizes that party despite zero stored intervals containing the Meeting sort key. The GM membership page also calls the future open-ended stint current. |
| Confirmed cause | `queries/party_members.py`, `queries/parties.py`, `queries/bootstrap.py`, and `api/access.py::resolve_party_perspective` check an absent end rather than containment of the effective campaign clock. |
| Impact / rubric | Incorrect current-party context and premature party-perspective authorization. No party-knowledge disclosure was exercised because this instance has no knowledge items. Severity/rubric remains unscored pending owner triage. |
| Reproduction / evidence | `ui_db_repairs_20261030/ui_verification.json`, `after_repairs_read_models.json`, `final_database_verification.json`, `player_b-future-membership-still-current.png`, under the external CP-11 evidence directory. |
| Coverage / retest | G4 / TC-06 / TC-21. Check Arrival, Meeting and Descent boundaries, finite intervals before their end, future open-ended intervals, bootstrap/read consistency and the per-request party-perspective authorization guard. |
| Disposition | **Open — confirmed requirement/implementation mismatch.** The data schedule is repaired. No database workaround removed the required future rejoin. A bounded application change or explicit requirement decision is needed; no source change or acceptance decision was made. |

**DEF-007 disposition update — B1-DEF7a (server) implemented, awaiting review; not accepted.** The commit titled "fix: effective-time party membership on the server (B1-DEF7a)" on `phase15/completion`, after `529bd4b`, replaces every currentness test that looked for an absent end with containment of the effective campaign clock in the stored half-open period (join included, leave excluded) through one predicate and one clock resolved per request (per campaign in the bootstrap): bootstrap `authorized_parties`, `resolve_party_perspective` and its consumers, Knowledge's implicit eligible parties, the character Parties list, the member roster, GM membership rows and the GM party inventory. With no effective clock, current membership is **undetermined** (no Current, Ended or Upcoming label; no membership-derived access), while GM management, history and independently authorized access are unchanged. Additive read fields: `current_time_set` (bootstrap campaign entry and member-preview perspectives), `as_of` and `clock_unset` (character Parties, roster, GM members, party inventory) and per-row `period_status` (GM members); `is_current` is retained and now means `period_status == "in_effect"`. Clock inheritance is not membership inheritance: a branch evaluates its own timeline-scoped rows against its inherited, branch-bounded clock. No migration. Automated tests recorded in the ledger; scripted API retest, browser/human retest (G4 / TC-06 / TC-21) and owner acceptance are **pending**. DEF7b (portal presentation) and DEF7c (stale-selection recovery) are **not** done.

**DEF-007 disposition update — B1-DEF7b (portal presentation) implemented, awaiting review; not accepted.** The portal consumes the DEF7a metadata: the GM party page groups memberships as Current, Upcoming and History from the server's `period_status` (no date arithmetic in the portal), with a clock-unset campaign listing every membership as "Members (current status unknown)" and never as History or Upcoming; the read-only roster, the character Parties disclosure, the GM party inventory and the member-preview party selector say current membership cannot be determined because campaign time has not been set (no count, no "No current members"/"No party memberships"), pointing at Campaign Home only for `canon.edit`. Management actions follow their commands, not the temporal label: **End membership** is offered for a membership with no recorded end (including an upcoming or undetermined one) and never for a finite one. Stale-selection recovery (DEF7c) and a travel-time policy are not implemented. DEF-007 remains open pending review and the human retests.

**DEF-007 disposition update — B1-DEF7c (stale party-perspective recovery) implemented, awaiting review; not accepted.** The portal re-reads eligibility (the existing session bootstrap refresh, coalesced) in the background after a confirmed clock advance or correction, membership add or end, or party archive or restore, and recovers from a party-scoped standard not-found in the Quest and Knowledge list and detail reads with one eligibility refresh per request episode: a party the fresh bootstrap no longer authorizes is dropped from the selection and the address and the no-party view is read once; a party still authorized keeps the ordinary unavailable result; a failed refresh offers a retry and is never read as revocation. The Knowledge public-only view no longer shows the membership warning. No backend, authorization or travel-command change. External changes are discovered on the next failed read only (no polling or push). Browser/human and scripted API evidence are still pending, and DEF-007 remains open.

**DEF-007 disposition update — B1-DEF7c session-read race corrected, awaiting review; not accepted.** Review found that an older shared bootstrap refresh could publish authenticated data after a newer reload found the session unauthenticated, after an expiry, or after a newer read. Session reads now carry start-order tickets and only the current owner may publish; superseded reads (successes and failures) resolve `refresh` as not applied, and party recovery treats not applied as uncertainty (a retry), not as revocation. Separate and unchanged: the recovery-map eviction limitation and the Knowledge detail post-save re-read limitation. DEF-007 remains open.

**DEF-007 disposition update — B1-DEF7c review corrections (idle-check ownership, startup-preference feedback, abort contract), awaiting review; not accepted.** The idle-expiry check now takes a session-read ticket and acts only while it owns its result (it is also aborted with its effect); a confirmed startup-preference PUT whose refresh is not applied is reported as saved-but-unconfirmed, no longer as "denied / nothing was saved"; the refresh abort/not-applied contract is documented and tested with realistic `AbortError` rejections. All other `refresh` consumers were audited and none treated `false` as a refusal. Recovery-map eviction and the Knowledge post-save re-read remain separate follow-ups. DEF-007 remains open.

**DEF-007 follow-up U1 (open, separate): party travel still uses the open-end rule.** `commands/travel.py` expands a party to its open-ended memberships regardless of the travel time, and the portal Travel preview (`TravelSection`) reads the same open-end fact through the GM members rows. This was deliberately left unchanged in B1-DEF7a so the command and its preview keep matching; a not-yet-started open-ended membership therefore still travels with the party. A later small fix should use the shared predicate with the travel time's `sort_key` (the effective travel-time question) and change command and preview together. Temporal membership behavior is therefore **not** claimed fully repaired.

**Correction to U1 (B1-DEF7b, found in review of B1-DEF7a).** The statement above that the portal Travel preview "reads the same open-end fact" and that command and preview "keep matching" was **false** as of B1-DEF7a: the preview filtered `is_current`, which after DEF7a means effective at the campaign clock, while the unchanged command moves memberships whose stored end is absent. The test comment that said the preview "keys on `left_at`" was equally inaccurate. The original text is kept as the record of what was claimed. B1-DEF7b repairs the **preview only**: it now selects the party's members with `left_at === null` (the command's condition, `effective_to_world_time_id IS NULL`), so a future open-ended member is listed (marked "party membership starts later" from the server's `period_status`), a finite member in effect at the campaign time is not, an ended finite member is not, an ordinary current open-ended member is, and a campaign with no clock lists open-ended members under the same operation authority. `commands/travel.py` is untouched. "Current members" and "Characters this travel will move" are now explicitly different sets under this legacy rule; the preview says it is not checked against the campaign time or the travel time. A deliberate travel-time policy (command and preview together) remains the open follow-up U1.

### DEF-008 — A future-dated organization status is immediately displayed as Now

| Field | Value |
|---|---|
| Trigger / persona | GM, Council → Members and offices: clock Meeting; set Dormant with When = Descent. |
| Expected / decision needed | Establish whether the card means effective status at the campaign clock or the latest recorded status. The guide is time-oriented but does not explicitly settle this card's policy. |
| Actual | The save succeeds, records an event/effect at Descent, and immediately displays Now: dormant while the clock remains Meeting. |
| Cause | `queries/organization.py` reads `campaign.organization_state` directly without resolving status at the effective campaign clock. |
| Evidence | Step G repair report; Set status/read-back in `ui_actions.jsonl`; event/state rows in `after_repairs_database_snapshot.json`; `council-members-and-status-after-ui.png`. |
| Impact / rubric | Potentially misleading fictional-time presentation. Unscored observation pending semantics triage; not claimed as a failed status save or proven acceptance blocker. |
| Disposition / retest | **Open for triage.** Decide effective-time projection versus latest-recorded labeling, then retest G7 / TC-36 and the status event explanation. No chronology-changing database workaround or product code change was made. |

### DEF-DOC-01 — G6 requests a restore reason that the relationship UI cannot collect

| Field | Value |
|---|---|
| Expected | G6: restore the General relationship with a reason. |
| Actual | Restore relationship immediately submits; no reason field or confirmation collects one. Family and General restoration both work, with empty ordinary restore audit reasons. |
| Evidence | Relationship restore actions and snapshots in `ui_actions.jsonl`; `archive_restore_audit` in the final database snapshot. |
| Disposition | **Open — UI/documentation mismatch.** Add reason entry or amend the guide. No audit row was changed to imply a reason had been entered through the UI. Human results are unchanged. |

## 7. Source-confirmed privacy findings (2026-11-01)

Found by the Phase 14/15 app-interaction investigation (planning ID ENC-01; investigation D6.4, S05, G02) and repaired in Batch 1 checkpoint B1-1. Not an observed live disclosure: no owner data was read.

### DEF-009 — The campaign encounter detail read ignores the caller's audience

| Field | Value |
|---|---|
| Trigger / persona | Any `campaign.view` holder without `canon.edit` calls `GET /campaigns/{campaign_id}/encounters/{encounter_id}`. |
| Expected | ADR 0016: GM_ONLY fields omitted without `canon.edit`; participants and references limited to what the caller may discover; unstarted preparation not readable. |
| Actual (source) | The route returned `summary` and turn `notes` (both GM_ONLY), `pending` preparation rows, every participant's entity id, `location_id`, `resulting_event_id` and combat-action `item_instance_id` without a discoverability check. An existing test asserted the player-visible notes as intended. |
| Confirmed cause | `get_encounter_view` was written under a "no audience filtering" assumption and never updated after `notes`/`summary` were classified and `pending` rows were added. |
| Impact / rubric | Potential disclosure of GM prose, undiscovered actors and unstarted GM preparation to members. Unscored pending owner triage. |
| Evidence | Source confirmation: `api/encounters.py`, `queries/encounter.py`, `domain/data_classification.py`. Automated (2026-11-01, local PostgreSQL 18, not CI): `tests/database/test_api_encounters_query.py`, 13 passed; with the projection disabled 6 of them fail. **Scripted API retest: not executed.** Owner acceptance: not given. |
| Fix | Projection inside `get_encounter_view` for non-`canon.edit` callers: started encounters only (`aborted` counts as started only with a `resulting_event_id`), `summary` and `notes` null, hidden participants and their turns removed, dense per-round `turn_order`, location/event/item ids nulled unless discoverable. Editor output unchanged. Fixed in the commit titled "fix: audience-project the campaign encounter detail read (DEF-009 / ENC-01)". |
| Disposition | **Open — fix implemented and automated-tested; scripted API retest and owner acceptance pending.** Coverage variant `22.encounter-member` (Unexecuted). |
| Follow-up, not fixed here | (1) `GET …/integration/external-systems/{id}/sync-state?target_encounter_id=` (`api/integration.py`, `queries/integration.py`) returns sync status for an encounter id under `campaign.view`. (2) Character detail's timeline-scoped `active_encounter_id` (`queries/character.py`) — **implemented in P03-A slice A0, see "A0 evidence" below**. (3) `location_id` of a dungeon area follows the World Explorer rule, not campaign dungeon discovery state. (4) A started-aborted encounter whose abort event is physically deleted reads as unstarted for members (`resulting_event_id` is `ON DELETE SET NULL`; fails closed). Inventory for P03-A. |

**A0 evidence (P03-A slice A0, `active_encounter_id` part of follow-up 2; local, not CI; independent review and CI pending).**

- Change: `get_character_view` takes a required `campaign_id` and an `encounter_reader`. The id is returned only for an `active` encounter of that campaign, selected with the campaign filter applied before `ORDER BY … LIMIT 1`. Audience readers must also pass the shared `member_may_read_encounter` rule and be able to discover the character (`discoverable_entity_ids`); `canon.edit` holders read unfiltered, as in the encounter detail route. A caller with no audience context (AI context assembly) gets `null`. No schema, API-shape or portal change; encounter detail untouched.
- Callers traced: portal and Foundry `encounter_read` share `get_character_endpoint` and the same user `AccessContext` (campaign from `access.campaign_id`); AI NPC context has the assignment campaign but no `AccessContext`, so its reference is suppressed.
- Behavior changes: a campaign-less active encounter is no longer returned (existing test updated to pass `campaign_id`); AI NPC context `active_encounter_id` is now always `null`.
- Limit: a full-tier reader always discovers the character (`character.view_full` and `canon.edit` are discover capabilities), so "same-campaign active encounter the full-tier reader cannot discover" cannot be built through the API. The withheld case is covered at query level with an audience that hides the character.

## 8. Found by the P02-7e review (2026-11-04)

Source-confirmed by reading `InvitationsSection.tsx`, `useCreateCampaignInvitation.ts` and `CampaignInvitationsPage.tsx`; **not observed in a browser**. Pre-existing: P02 did not change these files. The proposed grading is for the owner to confirm; nothing here is accepted.

### DEF-010 — Leaving the Invitations page can abandon an accepted issue response and lose the one-time token

| Field | Value |
|---|---|
| ID / title | DEF-010 — Invitations issue operation is not owned across departure |
| Trigger and affected persona/workflow | A GM or Admin issues an invitation on `/app/:c/access/invitations` and leaves the page (breadcrumb, Access tab, Navbar, Back) while the request is pending, or after the token is shown. |
| Expected versus actual | Expected: the page asks before a departure that would abandon a pending write and never discards an accepted response; any recovery of the one-time token is limited to the same currently authenticated and authorized issuer and campaign, stops on logout, a session or owner change or loss of `access.manage`, and does not retain a bearer token beyond that boundary. Actual (source-confirmed): the section has no guard or hold; `useCreateCampaignInvitation` aborts on unmount and ignores a response that arrives after the abort, and its unmount cleanup clears the reserved idempotency key; the shown token lives in the page's state and is gone after departure. |
| Practical impact (who, what data) | The invitation may exist on the server while the issuer never sees its token. **Source-derived:** a matching-key replay returns the sanitized body (invitation id, no token) and the server stores only the token hash, so the key cannot recover the token; a fresh key (or none) creates another invitation, and the reviewed schema (migration 080) has no uniqueness on `invited_email` and the create command does not look for an existing pending invitation. An outstanding invitation can be revoked by id. **Owner decision remaining:** revoke-and-reissue and duplicate handling. No data is exposed. |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | Proposed: 2 (normal path, narrow timing) + 1 (minor degradation, recoverable by revoking and reissuing) + 1 (needs authenticated issuer and timing) + 1 (silent) + 0 (one invitation) → **5, Medium**. |
| Reproduction and evidence | Source reading only. No browser reproduction; no test reproduces it. Follow-up F-1 in [the reconciliation record](work-register.md) §7 holds the acceptance criteria. |
| Affected coverage and required retest | `InvitationsSection.test.tsx`, `CampaignInvitationsPage*.test.tsx`; the Access navigation tests in `App.setupAccessNavigation.test.tsx` do not cover it. Retest: issue then depart (pending and settled), Stay/Leave, late response, replay wording. |
| Disposition | Open. Classified by the P02-7e code review (conversation-supplied) as a nonblocking, **pre-existing** limitation. Not fixed in P02-8 or its correction (an invitation recovery redesign needs the owner decisions above). Recovery criteria, including the authorization boundary, are follow-up F-1 in [PHASE14_15_P02_RECONCILIATION_2026-11-04.md (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PHASE14_15_P02_RECONCILIATION_2026-11-04.md#9-follow-ups) §9. |

## 9. Found while implementing the D3 ownership gate (2026-11-06)

Source-confirmed while tracing the owner-granting paths for the P03-A A1 ownership gate. **Pre-existing, not changed by the gate, not fixed there.** Gradings are proposed for the owner to confirm. The read-only preflight `scripts/preflight_campaign_owner_gate.py` found no affected row in the local development database (2026-11-06).

### DEF-011 — Ownership transfer to a member whose owner assignment expired

| Field | Value |
|---|---|
| ID / title | DEF-011 — `transfer_campaign_ownership` treats an expired, unrevoked owner assignment as current |
| Trigger and affected persona/workflow | A campaign owner transfers ownership to a member whose built-in owner assignment carries a past `expires_at` and was never revoked. Reachable: `POST …/memberships/{id}/roles` accepts `expires_at`. |
| Expected versus actual | Expected: the target gets a live owner assignment. Actual (source): the existence check filters only `revoked_at IS NULL`, so the transfer returns `assigned: false` and, with `relinquish_own_ownership`, still ends the caller's own assignment. Inserting a fresh row would instead hit `ux_membership_roles_active` because the expired row stays unrevoked. |
| Practical impact (who, what data) | A campaign can lose its only live owner while the response says nothing was assigned. The commit-time retention rule refuses (400) only when no other `access.manage` holder remains; with one, the campaign is left without an owner. No data is disclosed. |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | Proposed: 1 + 1 + 1 + 0 + 0 → **3, Low**. |
| Reproduction and evidence | Reproduced 2026-11-06 on `f784cc4` by `tests/database/test_campaign_owner_expired_recipient.py` (local PostgreSQL 18): with the recipient's owner row expired and unrevoked and a custom `access.manage` holder present, a relinquishing transfer returned `assigned: false, relinquished: true`, the caller's assignment was revoked, and the retention rule did not refuse. Preflight counts expired unrevoked owner rows (0 locally). The review of `eba3f63` (CHANGES REQUIRED) found three more recipients still read as "already an owner". Each was turned into a regression and reproduced on `eba3f63` with the same `assigned: false, relinquished: true` response: (1) an owner row that expires while the transfer waits for the recipient's membership lock, because the check used the transaction-start `now()`; (2) an owner row on an inactive account; (3) an owner row in another campaign (the read had no campaign filter). The review of `356b790` (CHANGES REQUIRED) found that the recipient's account could be deactivated between the final check and commit, because the transfer never locked it. Two deterministic HTTP regressions failed on `356b790`. In the first, a deactivation holding the account row did not make the transfer wait. In the second, with the transfer paused after its final check (at its audit insert), the deactivation did not wait for it. A probe on the corrected code also confirmed the time boundary: the transfer paused at its audit insert while the recipient's finite assignment expired, and it then committed a handoff to an expired assignment. After the owner approved option (b), a regression with the recipient's row live for another hour (so it would pass final validation) failed on `0f8b3ab` with `200 assigned: false, relinquished: true`. |
| Affected coverage and required retest | `test_campaign_owner_expired_recipient.py`, 16 tests (two for the approved non-expiring policy: a relinquishing transfer to a live, finite recipient is refused; a non-relinquishing one is unchanged): relinquishing and non-relinquishing replacement, repeat, live recipient unchanged, ineligible recipient refused atomically, recipient ended first without a deadlock, the three review probes, a recipient revocation committed during the wait (seen and replaced), a recipient revocation in flight (waits for the transfer's commit), a live-owner recipient ended first (refused), and recipient account deactivation in both orders over HTTP. Every scenario keeps the custom `access.manage` holder so the retention rule cannot mask the defect. Retest with the owner-gate and lock-order suites. |
| Disposition | **Fixed, corrected after review** (local commit, awaiting independent review). Expiry is judged at a fresh `clock_timestamp()` read after the lock waits, never the transaction-start `now()`. "Already an owner" is the shared live-owner definition (`find_live_builtin_owner_assignment`, new optional `as_of`): same campaign, active built-in role, unrevoked and unexpired assignment, open active membership, active account. Anything less goes to `assign_membership_role`, which refuses another campaign's membership (404) or an ended or inactive membership or account (409). The recipient's already-expired row is locked before its membership (step 1, `clock_timestamp()`) and replaced through `revoke_membership_role`. A row that expires after that lock would need a role lock out of order, so the transfer is refused: 409 `ownership_transfer_recipient_changed`, nothing written, caller keeps ownership; a retry replaces it. After the caller's own revocation, a final check confirms the recipient is still live at a new instant. It first takes the caller-account key-share lock that the audit row's foreign key takes, so no wait remains between the check and commit (a relinquishing transfer already holds the campaign row the retention trigger needs). A relinquishing transfer also locks the recipient's account `FOR KEY SHARE`, after the recipient's membership and before the owner template. Deactivation locks that row `FOR UPDATE`, so a recipient revocation, membership end or account deactivation either commits before the check and is seen, or waits for the transfer's commit (campaign row, recipient membership row, recipient account row) and applies after it. If deactivation holds the row first, the transfer is refused: 409, caller keeps ownership, no transfer audit. If the transfer holds it first, the deactivation waits for the commit. Key share does not conflict with the other side of a mutual transfer (its audit foreign-key lock is also key share), and the transfer still never locks a recipient's live owner row, so mutual transfers are unchanged. The single audit row keeps `replaced_expired_assignment`; `relinquished` still means only the caller's own ownership. No schema change. **Time boundary, closed by the approved policy (option b, owner, 2026-11-06):** a relinquishing transfer requires the recipient's live built-in owner assignment to be non-expiring. A live, finite recipient row is refused before any write with 409 `ownership_transfer_recipient_assignment_expires`, even when it would be live at final validation. Both assignments are preserved, no transfer audit is written, and the assignment is never extended. The completion check enforces the same rule after the caller's revocation. New assignments and replacements of already-expired rows are non-expiring, so those paths are unchanged, and non-relinquishing transfers are unchanged. See the design, §3 "Time boundary". |

### DEF-012 — Recovery cannot restore an owner when a custom role is the only access manager

| Field | Value |
|---|---|
| ID / title | DEF-012 — recovery and the stranded report look for any `access.manage` holder, not an owner |
| Trigger and affected persona/workflow | An administrator runs `recover_campaign_access_manager` for a campaign whose only non-expiring `access.manage` holder is a custom role and which has no live built-in owner. |
| Expected versus actual | Expected: the administrator can restore an owner. Actual (source): the precondition (`commands/recovery.py`) and `queries/stranded.py` treat the custom manager as sufficient, so the campaign is neither reported as stranded nor recoverable. |
| Practical impact (who, what data) | The campaign permanently lacks owner-derived authority (including `character.reveal` once A1 lands). The database retention rule (`security.campaign_has_access_manager`, migration 080) guarantees an access manager, not an owner. No data is disclosed. |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | Proposed: 0 (no application path writes custom role capabilities) + 2 + 1 + 0 + 0 → **3, Low**. |
| Reproduction and evidence | Source reading; the preflight's `active_campaign_without_live_owner` count is 0 locally. |
| Affected coverage and required retest | Add a recovery test with a custom manager and no owner. |
| Disposition | Open follow-up, to be resolved before any application path can grant `access.manage` to a non-owner role. |

### DEF-013 — The D3 gate judges the caller before its lock waits

| Field | Value |
|---|---|
| ID / title | DEF-013 — a caller whose owner assignment expires during a gated command's lock wait still grants the owner role |
| Trigger and affected persona/workflow | A campaign owner whose built-in owner assignment has a finite `expires_at` assigns the owner role or transfers ownership. The command waits on a lock (for example the recipient's membership), and the caller's assignment expires during the wait. |
| Expected versus actual | Expected: a caller who is no longer a live owner when the grant is written is refused (403 `campaign_owner_required`). Actual: the gate (`_require_builtin_campaign_owner`) judges expiry at the transaction-start `now()` before the command's other lock waits and never re-checks it, so the grant proceeds. |
| Practical impact (who, what data) | Owner authority outlives its expiry by the length of one lock wait. The grantee is a real campaign member chosen by a former owner. No data is disclosed. |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | Proposed: 1 + 1 + 0 (needs a finite owner expiry and a coinciding lock wait) + 0 + 0 → **2, Low**. |
| Reproduction and evidence | Reproduced 2026-11-06 on the DEF-011 correction (local PostgreSQL 18) with throwaway probes, not committed. The probes set the caller's (`o1`) owner row to expire in 3 seconds, held the player's membership row so the command waited, waited on the database clock until the row expired, then released. A relinquishing transfer returned 200 `assigned: true, relinquished: true` and made the player an owner. `POST …/memberships/{player}/roles` with the owner role returned 201. | After the fix (2026-11-06): on the pre-fix source 6 of the 11 new tests fail (the five expired-caller cases and the rollback case) and the five live-caller cases pass; on the fix all 11 pass.
| Affected coverage and required retest | `tests/database/test_campaign_owner_caller_expiry.py` (11 tests): for assign, change, add member, relinquishing transfer and non-relinquishing transfer, the caller expires while the command is parked on the lock it needs (403, snapshot of membership roles, memberships and audit rows unchanged, no owner gained) and a still-live caller completes after the same wait (one command audit row, two for add member); plus a transfer whose caller expires after the recipient was assigned, which is refused and rolled back. The owner-gate, lock-order and expired-recipient suites pass unchanged. |
| Disposition | **Fixed** (local commit, awaiting independent review). All four gated commands re-judge the caller with `find_live_builtin_owner_assignment(..., as_of=<fresh clock_timestamp()>)` through `_recheck_caller_is_live_owner`, after the command's last lock wait and before its first protected write: `assign_membership_role` before its INSERT, `change_membership_role` before revoking the old row, `add_campaign_member` before creating the membership, and `transfer_campaign_ownership` before closing the recipient's expired row and again immediately before revoking the caller's own assignment. The gate already holds the caller's row, so the re-check takes no lock and cannot wait or change the reviewed lock order. A caller who is no longer live gets 403 `campaign_owner_required`; the command has written nothing, and in a transfer the exception rolls back the recipient's assignment made in the same transaction. The residual boundary is the one design §3 "Time boundary" already states: an `expires_at` that passes after the last re-check, with no lock able to prevent it. |

## 10. Found by the independent A2a review (2026-11-07)

### DEF-014 — Authoring writes deadlock with administrative recovery

| Field | Value |
|---|---|
| ID / title | DEF-014 — `lock_authoring_scope` takes the campaign row `FOR SHARE` after the author's membership, the reverse of `recover_campaign_access_manager`; the two deadlock (SQLSTATE 40P01) |
| Trigger and affected persona/workflow | An administrator recovers a stranded campaign for a member while that member is in the middle of any authoring write (every command that goes through `lock_authoring_scope` or `lock_operation_scope`: 64 call sites in 28 command modules). Recovery runs only when no active non-expiring access manager exists. |
| Expected versus actual | Expected: one waits for the other and both commit. Actual: the author holds the membership `FOR SHARE` and wants the campaign `FOR SHARE`; recovery holds the campaign `FOR NO KEY UPDATE` and wants the membership `FOR UPDATE`. `FOR SHARE` conflicts with `FOR NO KEY UPDATE`, so PostgreSQL aborts one request with a 500. |
| Practical impact (who, what data) | One request of the pair fails with an unclassified 500; a retry succeeds. Nothing is written by the aborted transaction and no data is disclosed. |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | Proposed: 0 + 1 + 0 (administrative recovery of a stranded campaign, concurrent with the promoted member's write) + 0 + 1 (every authoring command) → **2, Low**. |
| Reproduction and evidence | The review's probe (paused `lock_authoring_scope` before its campaign statement, started recovery, confirmed through `pg_blocking_pids` that recovery was blocked by the author, released the author) gave 40P01. Reproduced again independently on 2026-11-07 on local PostgreSQL 18. In the committed regressions on the unfixed helper (`6a5773d`): `test_recovery_waits_for_an_author_paused_before_its_campaign_lock_and_both_commit` fails with `DeadlockDetected` and `test_an_author_completes_while_recovery_is_paused_after_its_campaign_lock` fails because the author waits for recovery's campaign lock; the other ten new tests pass. |
| Affected coverage and required retest | `tests/database/test_authoring_scope_recovery_locks.py` (12 tests): both orders against recovery; campaign archive and settings edit against an author paused after the campaign lock, and an author started during an archive; revocation of a built-in owner role in both orders; membership end in both orders; account deactivation in both orders; and a deny grant (campaign `FOR UPDATE`) ordered against an author. Every wait is observed through `pg_blocking_pids`. `test_a_creation_waits_for_an_in_flight_campaign_archive_and_is_refused` now observes the archiver's session instead of the text `FOR SHARE`. `test_content_authoring_concurrency.py`, `test_scoped_roles_concurrency.py`, `test_authoring_concurrency.py`, the A1 suites and `test_stranding_and_recovery.py` pass unchanged. |
| Disposition | **Fixed** (local commit, awaiting independent review). `lock_authoring_scope` takes the campaign row `FOR KEY SHARE`; nothing else changed. `FOR KEY SHARE` conflicts only with `FOR UPDATE`, so archive, reactivate and settings edits (`_lock_campaign_for_manage`), the retention trigger at commit, and the resource-grant, relationship and access-group writes still serialize with an authoring write. It does not conflict with recovery's `FOR NO KEY UPDATE`, so recovery now waits for the author at the membership, as `end_campaign_membership` does. Recovery only adds authority, so the author's earlier authorization stays valid. No caller locks the campaign row again after the helper. Related and **not fixed here**: DEF-015 (adding an access-group member against that member's authoring write, which deadlocks under both modes) and DEF-016 (a per-character `canon.edit` deny is unreachable in the view-tier and inventory resolvers). |

### DEF-015 — Adding an access-group member deadlocks with that member's other work

| Field | Value |
|---|---|
| ID / title | DEF-015 — `add_access_group_members` took the campaign row `FOR UPDATE` before the members' memberships, the reverse of every authoring command, `end_campaign_membership` and A2a's release; each pair deadlocked (SQLSTATE 40P01) |
| Trigger and affected persona/workflow | A manager adds a member to an access group while that member is in the middle of an authoring write, while that member's membership is being ended, or while the adding manager's own membership is being ended. The same cycle would have hit A2a's release. |
| Expected versus actual | Expected: one waits for the other and both commit (or the add is refused with the classified 409 when the membership has ended). Actual: the add held the campaign and wanted the membership, the other command held the membership and wanted the campaign (directly, or at commit through the retention trigger); PostgreSQL aborted one request with a 500. |
| Practical impact (who, what data) | One request of the pair fails with an unclassified 500; a retry succeeds. The aborted transaction writes nothing and nothing is disclosed. |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | Proposed: 0 + 1 + 1 + 0 + 1 → **3, Low**. |
| Provenance | Introduced by `1a46b87` (the batch add, 2026-09-20), which moved the campaign lock ahead of the membership locks; `6cbd12a` had locked group, membership, campaign, account. Reported with the P0 review and traced for P1 (P03-A plan §7). |
| Reproduction and evidence | Local PostgreSQL 18, throwaway database. Against the parent `4dd56fd`, 10 of the 13 new regressions fail: the author in both orders (40P01), recovery of the promoted member (the add waits for recovery's campaign lock), ending the member's membership in both orders (40P01), ending the acting manager's membership in both orders (40P01), a grant made by the member being added (the grant waits for the add), crossed adds (the second add waits for the first), and the API case. The other three (recovery with the add first, a grant held before the add, a role revocation) pass on the parent. All 13 pass on the correction. |
| Affected coverage and required retest | `tests/database/test_access_group_member_add_locks.py` (13 tests), with `LockRace` (`tests/lock_race_support.py`). `test_access_group_concurrency.py`, `test_api_access_groups.py`, `test_resource_grant_concurrency.py`, `test_authoring_scope_recovery_locks.py`, `test_content_authoring_concurrency.py`, the A1 suites and `test_stranding_and_recovery.py` pass unchanged. |
| Disposition | **Fixed** (local commit, awaiting independent review). Only `add_access_group_members` changed: group `FOR UPDATE`; each member's membership `FOR NO KEY UPDATE` in a statement without a join; the acting membership `FOR KEY SHARE`; the campaign `FOR KEY SHARE`; then the account locks and the inserts as before. Validation runs after the locks, in the same order and with the same error classes. `FOR KEY SHARE` on the campaign keeps archive serialized with an add and does not conflict with recovery's `FOR NO KEY UPDATE`. `FOR NO KEY UPDATE` on the members still excludes ending a membership, role changes, recovery and a grant to the member, and lets a grant made *by* a member being added take its foreign-key `KEY SHARE`. |

### Follow-ups found while tracing DEF-015 (not fixed by it)

| Follow-up | Demonstrated impact | Provenance | Status |
|---|---|---|---|
| **F-1. The add's actor authorization is judged before its locks and never re-checked.** The route requires `access.manage` without locks. An add that waits behind the end of the adding manager's own membership, or the revocation of that manager's role, still commits. | `test_an_add_waits_for_the_end_of_the_actors_membership_and_both_commit` (S10): the add commits and the new group row's `added_by_membership_id` names the ended membership (probed 2026-11-07: error none, `added_by` ended). At the parent this pair deadlocked instead. `create_resource_grant` and the other `access.manage` commands behave the same way. | Predates DEF-015; design gap of the access-management commands since Phase 13E-B (`e6bb0c2`, 2026-09-20). | Open. Needs its own design: the DEF-013 pattern (lock the actor's role rows and membership, re-check at a fresh instant) applied to the access-management commands as a set. Not a DEF yet. |
| **F-2 (proposed DEF-017). A group locked through a join to `lifecycle_statuses` misclassifies a race.** `add_access_group_members`, `update_access_group`, `deactivate_access_group` and `reactivate_access_group` lock the group `FOR UPDATE OF ag` joined to `lifecycle_statuses`. A command that waited behind a deactivation re-checks the join against the old status row, gets no row, and reports `AccessGroupNotInCampaignError` (404) instead of `AccessGroupNotActiveError` (409). | Probed 2026-11-07 on the correction: deactivation held, add of an active member waits, deactivation commits, the add raises `AccessGroupNotInCampaignError`. No data is written or disclosed; only the error class is wrong. | `e6bb0c2` (2026-09-20), the statement's origin; carried into the batch add by `1a46b87`. | Open, proposed grade 0 + 0 + 1 + 0 + 0 = 1, Low. Fix: lock the group without a join and read the status separately, as P1 now does for memberships. Not changed by P1, which does not edit the group statement. |

## 11. Found by the independent A2a review (2026-11-07)

### DEF-016 — A per-character `canon.edit` deny is not read by the view-tier and inventory resolvers

| Field | Value |
|---|---|
| ID / title | DEF-016 — `resolve_character_view_tier` and `resolve_character_inventory_access` look up `canon.edit` under `character_id`, where no `canon.edit` grant can sit, so a `canon.edit` deny on a character (stored under `entity_id`) does not lower a GM's view tier or inventory access, and other character authoring ignores it |
| Trigger and affected persona/workflow | A GM who holds the role `canon.edit` and is denied `canon.edit` on one character. After A2a-R the deny is creatable through the application (DEF-018), so this is now reachable, not hypothetical. |
| Expected versus actual | Expected (open question): decided separately. Actual: the deny blocks only the public-profile draft's edit and read path (D8 item 5, ADR 0021 section 2.9 "an operation-specific deny blocks only that operation"). The character's GM-tier view, inventory and identity authoring are unchanged. |
| Practical impact (who, what data) | A GM denied `canon.edit` on a character still sees the GM-tier character view and inventory and can still edit the character's identity. No audience data is exposed; the gap is that the deny does less than an owner might expect. |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | Proposed: 0 + 1 + 1 + 1 + 1 → **4, Medium** (owner to confirm). |
| Provenance | `resolve_character_view_tier` ([api/access.py](../../src/dnd_ai/api/access.py)) and `resolve_character_inventory_access` read `has_capability("canon.edit", character_id=...)`; the pattern predates A2 (Phase 13E-B). Recorded by the P03-A plan section 5.7a. |
| Affected coverage and required retest | None added: the behaviour is unchanged by A2a-R. A fix needs its own decision (does a `canon.edit` deny lower the view tier, the inventory and identity authoring?), switching the reads to the `entity_id` key (a deny only), and tests for each reader. |
| Disposition | **Open; registered 2026-11-07 on the owner's instruction (A2a-R Q3) for a separate decision.** The A2a-R deny contract covers public-profile drafting only. |

### DEF-018 — The D8 denies could not be created through the application

| Field | Value |
|---|---|
| ID / title | DEF-018 — `create_resource_grant` refused a character entity under `entity_id` (the P-8 CTI guard) while every reader, and D8, look up the whole-character `campaign.view` deny and the per-character `canon.edit` deny under `entity_id`; `character_id` cannot carry either code |
| Trigger and affected persona/workflow | An access manager (an owner) applying ADR 0021 section 2.9's whole-character deny, or D8's per-character `canon.edit` deny, through `POST /campaigns/{id}/resource-grants`. |
| Expected versus actual | Expected: the deny is created. Actual: 404 for `campaign.view` and `canon.edit` under both `entity_id` (the guard) and `character_id` (the catalog); the denies existed only as raw SQL, and A2a's deny tests and races proved behaviour no application path could reach. |
| Practical impact (who, what data) | A documented access restriction could not be applied. Nothing leaked. |
| Rubric: exposure / impact / triggerability / detection / blast → total, band | Proposed: 0 + 1 + 2 + 0 + 1 → **4, Medium**. |
| Provenance | The guard was added by `ee486f8` (2026-09-26) to stop inert `entity_id` grants for kinds with their own column; it is right for `event`, `quest`, `knowledge_item` and the `character.*` codes, and wrong for `campaign.view` and `canon.edit` on a character. Found by the independent A2a review; designed in the P03-A plan section 8. |
| Reproduction and evidence | At the parent (`0b4704c`), 19 of the new tests fail: every one that creates a deny through the command or the route (the refusal tests pass there, as they should). |
| Affected coverage and required retest | `tests/database/test_resource_grant_target_column.py` (command level, 21 tests), `tests/database/test_character_public_profile_grant_denies.py` (13 HTTP tests: profile reads, saves, releases and idempotent retries before and after revocation, campaign isolation, character detail, access-group membership and deactivation, explanations, and the raw allow rows), and ten new races in `test_character_public_profile_concurrency.py` (deny creation against a save and a release, in both orders, for a membership and a group grantee). |
| Disposition | **Fixed** (local commit, awaiting independent review). `_validate_resource_grant_target` takes the grant's `effect`: a `character`, `npc` or `player_character` entity is accepted as an `entity_id` target for a `deny`, and the capability catalog then confines it to `campaign.view` and `canon.edit`. An `allow`, a `character.*` code and the other own-column kinds stay refused. Scope, lifecycle, duplicate detection, revocation and lock order are unchanged. The access overview and effective-access queries name the character for such a grant. Existing raw `allow` rows of either code under `entity_id` were measured and change no response of the profile, character detail, sheet, inventory, relationships, party and World Explorer readers. No schema change, no migration. The portal control waits for A6 (owner decision Q2). |

## 12. Phase 15 item correction findings (2026-12-08)

<a id="def023-ownership-acquisition-time"></a>

### DEF-023 — Ownership correction leaves the later acquisition time

| Field | Value |
|---|---|
| Track and scope | Application, C19 combined S01. Pre-existing on the inspected main ref. |
| Supported path | An authorized GM voids or corrects a still-reversible ownership change on an existing timeline ownership row. |
| Expected | Restore the previous owner and the previous acquisition time, including null. If there was no previous ownership row, keep the existing removal semantics. |
| Static evidence | At 27c051ee50f94d5d355fb878972b0c77db2b7b3b, [the write](../../src/dnd_ai/commands/item_operations.py) sets acquired_world_time_id and records only owner identity in the effect. [Compensation](../../src/dnd_ai/commands/event_corrections.py) restores owner identity and the token but does not restore the timestamp. The [existing test](../../tests/database/test_item_ownership_decoupling.py) checks owner restoration without asserting the acquisition time. |
| Example | X acquires the item at day 10. Y acquires it at day 12. Voiding Y's change restores X and leaves day 12 in the row. A previously null time is likewise lost on that path. |
| Proposed grade | **5/10 Medium**. Exposure 2 (ordinary authorized correction). Impact 1 (one incorrect provenance field). Triggerability 1 (a still-reversible change over an existing owner). Detection 1 (the correction succeeds with the wrong time). Blast radius 0 (bounded to one ownership row). |
| Disposition | **Verified and closed 2026-12-08: PASS WITH VERIFICATION LIMITS.** The independent review inspected the shared writer and compensation used by standalone ownership and mixed award/transfer, and passed the focused ownership/correction selection (44 passed) plus a disposable mixed-event legacy-payload atomicity regression (1 passed). Missing prior time is `unsupported_effect`, not null; refusal leaves effects, state, status, audit, correction links and idempotency footprint unchanged. No concrete defect remains. Keep the original **5/10 Medium** grade and finding as historical; it was a correctness defect on the ordinary authorized correction path. Prior implementation reproduction, correction and run history remain in [C19 plan §10.9](p15-c19-item-state-cutover-plan.md#109-destroyed-item-policy-alignment-and-def-023-sonnet-2026-12-08-ready-for-independent-review); independent review, limits and verdict are in [§10.10](p15-c19-item-state-cutover-plan.md#1010-independent-review-of-od-c19-2-and-def-023-codex-2026-12-08). |

## 13. Phase 15 C22 reconciliation (S05-T02)

Added 2026-12-13 at intended final candidate C22-RC36 `09249ea6`. **The entries above are unchanged history.** This section states where each stands now. It closes nothing by itself, accepts no risk and records no owner decision that is not linked. "Rerun owed" means the [S05 reconciliation](p15-c22-s05-reconciliation.md) does not carry the scripted result to RC36.

**Update 2026-12-14.** The rows marked "rerun owed" below were run at C22-RC45 `a127b03d` and passed ([reconciliation section 9](p15-c22-s05-reconciliation.md#9-the-134-rows-at-c22-rc45-2026-12-14)). That run extended V-DEF-01 to writes previously recorded as compliant and found F-C22-052, 053 and 055 to 058 ([record section 3.24](p15-c22-validation-record.md#324-s05-completion-of-the-scripted-rows-sonnet-2026-12-14)); they are corrected and not reviewed. No owner closure is recorded by this.

### 13.1 Current state of each entry

| Entry | Grade recorded | State | C22 evidence | Still open |
|---|---|---|---|---|
| DEF-001 | 4 Medium (proposed) | Fixed; fix reviewed at `88ee96a`; owner chose fix | V-DEF-01 passed at RC18 (one probe per operation) | Passed at RC45 after F-C22-052 to 058; the focused correction review found no defect (§3.25); formal S05/owner closure remains pending |
| DEF-002 | 2 Low | Open | — | Cosmetic duplicate route registration |
| DEF-003 | Informational | Open | The `.env`-dependent test failed again in C22 standalone runs and passes on a clean export | Test-harness only |
| DEF-004 | noise | Recorded | — | — |
| DEF-005 | 4 Medium (proposed) | Fixed; reviewed at `88ee96a` | V-DEF-02 passed at RC18 | Passed at RC45; owner closure not recorded |
| DEF-006 | 4 Medium (proposed) | Fixed; reviewed at `88ee96a` | V-DEF-03 passed at RC18 | Passed at RC45; owner closure not recorded |
| DEF-007 | unscored | Server and portal corrections in B1; merged | V-DEF-07 passed at RC19 for the set-clock cases; unset clock and branch are database evidence | Passed at RC45; [member-time](work-register.md#member-time) verification waits for actor-s acceptance |
| DEF-008 | unscored | Decided D-3; corrected S02-T32; reviewed (F-C22-001) | V-DEF-08 passed at RC31, carried | As-of-clock projection is not provided, by decision |
| DEF-DOC-01 | unscored | Decided D-2; corrected S02-T31; reviewed (F-C22-002) | V-DEF-10 passed at RC31, carried | — |
| DEF-009 | unscored | Corrected; sync-state target decided D-10 and corrected S02-T35; reviewed (F-C22-009) | V-ENC-01/02, V-DEF-09 passed | V-DEF-09 and V-ENC-01 passed at RC45 |
| DEF-010 | 5 Medium (proposed) | Bounded safeguards under D-4 (S02-T33), verified in review | V-DEF-04 passed at RC30, carried | Two residual cases ([13.2](#132-dr-9-risk-entries)); [invite-token](work-register.md#invite-token) design open |
| DEF-011, 013, 014, 015 | as recorded | Fixed; merged with the A2/A4 work and its recorded reviews ([a4](work-register.md#a4), [r01](work-register.md#r01)) | Backend suite at RC31 | No C22 row of their own |
| DEF-012 | as recorded | Open follow-up | — | [custom-manager](work-register.md#custom-manager) design |
| DEF-016 | 4 Medium (proposed) | Kept in accepted P15 scope (D-5) | V-DEF-05 passed for that scope at RC31, carried | Risk entry ([13.2](#132-dr-9-risk-entries)) |
| DEF-017 | — | Corrected by S02-T06 (F-C22-016), reviewed | V-REL-02 passed at RC3, carried | — |
| DEF-018 | 4 Medium (proposed) | Fixed; merged | V-DEF-06 passed at RC13 | V-DEF-06 passed at RC45 |
| DEF-023 | 5 Medium | Verified and closed 2026-12-08 | — | — |

### 13.2 DR-9 risk entries

Prepared for the owner's decision under DR-9. **No decision is recorded in any row.** Nothing here is accepted or waived.

| Risk | Grade | What remains if nothing more is done | Evidence | Choices | Owner decision |
|---|---|---|---|---|---|
| R-1: DEF-010 duplicate invitation after a reload | Medium (the entry's 5 is for the unmitigated defect; the residual is not regraded) | After a lost issue response, a reload lets the issuer create a second invitation with no warning | [D-4 residual record](p15-c22-validation-record.md#318-owner-decisions-and-the-remaining-s02-plan-opus-2026-12-13) | Accept with the invite-token design as destination, or require a correction in C22 | None |
| R-2: DEF-010 no revoke-and-reissue path | as R-1 | A lost one-time token cannot be revoked and reissued from the portal | as R-1 | as R-1 | None |
| R-3: DEF-016 `canon.edit` deny not read by view tier and inventory | 4 Medium | A GM holding `canon.edit` and denied it on one character still reads that character's detail, sheet, inventory, identity and portrayal | V-DEF-05 | D-5 kept the P15 scope; record the risk as accepted with that scope, or require a change | D-5 sets scope; the DR-9 acceptance itself is not recorded |
| R-4: F-C22-047 to 050 | 5 Medium each | Corrections independently inspected; focused tests pass. Human keyboard, physical Escape, actual zoom and screen-reader evidence remains pending, as does the formal S04 review after the human session | [record §3.25](p15-c22-validation-record.md#325-independent-technical-review-of-s04-corrections-and-s05-evidence-codex-2026-12-14) | Owner risk disposition remains pending; do not infer human or S04 acceptance | Not applicable to this technical review |
| R-5: DEF-001, 005, 006, 018 fixed, and rerun only after further corrections | 4 Medium each | F-C22-052 to 058 were rerun at RC45 and independently inspected; no defect found in the reviewed cases. Other writes outside those cases and formal S05/owner closure remain pending | [record §3.25](p15-c22-validation-record.md#325-independent-technical-review-of-s04-corrections-and-s05-evidence-codex-2026-12-14) | Owner risk disposition remains pending; this review approves no risk | None |

**Low, listed so it is not lost.** F-C22-043 (2/10, open): with a log entry both typed and unanswered, the Run-page warning names "a log entry" twice. Register [S02-T39](work-register.md#p15-c22-s02-t39).

**Phase 15 limitations and Phase 16 obligations**, decided and not risks to re-decide: D-7, a caller denied a character can still name it in aggregate records ([p16-deny-aggregate](work-register.md#p16-deny-aggregate)); D-8, a branch campaign does not see typed dungeon, quest or organization state held at the branch point ([p16-branch-state](work-register.md#p16-branch-state)); the interim material-state limitation recorded with [actor-s](work-register.md#actor-s); B21 deferred by the owner.

### 13.3 Unresolved focus observations

Recorded by the [S04 scripts](p15-c22-s04-scripted.md#33-observations-that-are-not-findings). **They are not passes and not findings.** No requirement is added here.

| Observation | Exact reproduction | What an accepted source says | Assessment |
|---|---|---|---|
| Focus stays on `<body>` after a direct load | C22-RC36, Chrome 159 headless, 1280 wide, signed in as `ak.gm`; load the address directly and read the focused element after the page settles. Campaign Home, a completed session, sessions, quests, Knowledge, member preview, inventory, a character sheet, both character lists, the event World page, the world browser, Access, Invitations, user settings, account, campaigns, home | [Portal behavior §5.11](../reference/portal-behavior.md#511-authoring-patterns-phase-14) says focus moves to the `<h1>` on arrival at a loaded page, inside the Phase 14 authoring patterns. It does not say whether reading and list pages are included | **Unresolved.** The page components checked in source (Campaign Home, session detail, sessions, quests, Knowledge list and detail, member preview, character detail, world browser, Access, Invitations, settings, account, campaigns) do not call the arrival hook (`usePageArrival`), so for those this is how they are built, not an intermittent failure. The other pages in the row were not checked in source. Whether they should is a question for the reviewer or owner. Human rows H-SR-01 and H-SR-08 observe it |
| PLAYER-A's claim page leaves focus on `<body>` after following its card | Sign in as `player_a`, open Knowledge, activate a claim's card link, read the focused element; 1280 and 390 wide | The same sentence; no claim-page rule for this arrival was found in the sources read. C21 specifies focus on the **return** to the list, which passes | **Unresolved**, in-app navigation. H-SR-01, H-SR-08 |
| Focus on `<body>` after an aborted **Submit for review** | GM, claim page; the script aborted the request. No dialog is involved | None found for a request that never answers | **Unresolved**, produced by the script's abort, not a server answer. H-KB-08 |

In-app menu navigation to the pages in the first row was not measured, so the [navigation menu rule](../reference/portal-navigation.md) (an accepted child-link activation focuses the new page's heading) is neither passed nor failed by these observations.
