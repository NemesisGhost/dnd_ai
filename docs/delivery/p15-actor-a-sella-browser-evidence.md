# actor-a: Sella / T82 / D6.8 scripted browser evidence (2026-12-02)

**Status:** recorded 2026-12-02 by Sonnet from the checklist in [C12 plan §10.8](p15-c12-s01-controller-profile-plan.md#108-owner-deferrals-and-sella-acceptance-handoff-2026-12-02). This is **scripted, agent-driven real-browser evidence**: headless Chrome driven by Playwright through the production portal build and real signed-in persona sessions. It is **not** a human run, **not** an assistive-technology, zoom or responsive run, **not** [actor-a](work-register.md#actor-a) acceptance and **not** final Phase 15 acceptance. The [acceptance ledger](acceptance-ledger.md#result-states-and-evidence-rules) allows only the human field to produce a UI `Pass`, so whether this evidence can stand for the "manual corrected Sella persona run" is the owner's decision (§7). The C02 browser-gate result supplied by the same run is kept separately in §5.

## 1. Environment

| Field | Value |
|---|---|
| Served code | `f262d5c2c3d319756f2144b42e14b02c095ebcec` on `phase15/completion` (HEAD = `origin`, clean worktree before and after). API `uvicorn dnd_ai.api.app:app` from that tree; portal a production `vite build` of that tree, served with the portal's `/api` and `/auth` proxy rules by a small static server. |
| Schema revision | `152_controller_player_profiles` |
| Database | disposable `dnd_ai_actor_a_20261202` on the local PostgreSQL 18 server, created, migrated and seeded for this run and **dropped afterwards**. No owner campaign, owner database, owner server (8000/5173) or existing configuration was used or changed. |
| Ports | API `127.0.0.1:8003`, portal `127.0.0.1:5176` (stopped afterwards) |
| Browser | Chrome 158.0.8127.89, headless, Playwright-core 1.49.1, Node 24.13.1; viewport 1280×900 |
| Namespace | records `AA-20261202 …`; accounts `aa.*` (synthetic). Persona IDs are in the evidence folder's `ids.json`. |
| Sign-in | one random secret generated for the run, held only in a scratch file outside the repository and the evidence folder and passed through child environments; never printed or written to evidence. The secret and every cached session state were **deleted** after the run. |
| API log | 3,097 requests, **no 5xx response and no traceback**. |
| Artifacts (outside the repository) | `C:\Users\nemes\dnd_ai_evidence_20261202\actor-a\`: scripts (`lib.mjs`, `obs.mjs`, `flows.mjs`, `setup*.mjs`, `run*.mjs`, `tools\`), result JSON per step, `RUNLOG.md` (every attempt, abort, harness defect and rerun), `responses\` (103 redacted response files: Sella, campaign, world and timeline IDs replaced by labels, CSRF tokens removed), `shots\` (screenshots of positive and negative states). A scan of results, responses and logs found no password, activation token, session cookie or CSRF value. |

## 2. Fixtures

Created over HTTP through the personas' own sessions unless stated.

- **World and campaigns.** World `AA-20261202 Sella World`, primary timeline; campaign A (owner `aa.owner`) and campaign B on the **same world and timeline** (created by the owner; `aa.r` added as its GM. R's own attempt to create B was refused 404).
- **Accounts:** the bootstrap admin and nine personas were created with the repository's `bootstrap_initial_admin` / `_create_local_account_impl` commands. The per-case L/X personas (`aa.late.{g,c,f}`, `aa.x.{g,c,f}`) were created through `POST /admin/accounts` and activated through `/auth/activate`.
- **Campaign A memberships:**
  - owner (`campaign_owner`, `gm`);
  - built-in GM `aa.gm` (`gm`, later given world role `world_editor`, see O-3);
  - P1 and P2 (`player`), O (`observer`), X (`player`);
  - custom manager `aa.mgr` (a campaign-A custom role with `campaign.view` + `access.manage`).
  - The custom role was written with the repository's test factories, because custom roles have no HTTP route.
- **Group G** = {P1}.
- **Sella.** NPC `AA-20261202 Archivist Sella`, published to canon through submit-for-review, approve and publish.
  - Protected values: `GM-NPC-ONLY` in the GM notes and the legacy appearance, background and summary; `AA-BRIEFING-PROTECTED` in the portrayal guidance and disclosure boundaries.
- **Released public profile:** appearance `Blue coat with a brass lantern`.
- **Session** `AA-20261202 Session One`, with Sella as an NPC participant.
- **Step 5 references:**
  - organization `AA-20261202 Archive Order` (canon) with an employment relationship to Sella;
  - a canon knowledge item about Sella;
  - a quest, which could not be published or given Sella as a participant (§6).

## 3. Results by checklist step

PASS, FAIL and OBS (observation) as recorded. Where a recorded FAIL came from the harness and not the product, the row says so and points to the rerun. All attempts are in `RUNLOG.md`.

| Step | Checks | Result | Notes |
|---|---|---|---|
| 1 Environment and fixtures | — | **Done** | Fixture corrections during the run: Sella published to canon (a draft has no public profile or revelation); `world_editor` for the GM (O-3); fresh L/X per audience kind; player role re-assigned after each rejoin (O-6). |
| 2 Publication and attachment do not reveal | 2.1–2.7 | **PASS** | The owner saved and released v1 in the portal; no revelation was created by the release or by attaching Sella to the session. P1, P2, O, the custom manager and R: not discoverable, every Sella read 404, the session read does not name Sella, no marker anywhere. 2.7 passes once the GM holds a world role (attempts 2 and 2b failed: the harness checked innerText, then the GM lacked world authority, O-3). |
| 3 T82 matrix, `member(P1)` | 19 | **PASS** | P1 Y; P2/O/L/X/R N. 3.m.6 was recorded FAIL on the harness's expected tier code (`public`; the actual is `public_profile`), with every other probe refused; corrected for the later cases. |
| 3 T82 matrix, `access_group(G)` | 25 | **PASS** | P1 Y; P2/O/R N; L N, then Y once added to G; X N after rejoining, Y once re-added. |
| 3 T82 matrix, `campaign_current` | 22 | **PASS** | P1/P2/O Y; L/X/R N. X's reopened membership has the **same** membership ID and is still excluded. |
| 3 T82 matrix, `campaign_current_and_future` | 24 | **PASS** | P1/P2/O/L/X Y; R N. |
| 3 Revealing grants nothing else | per case | **PASS** | The revealed persona gets only `view_tier: public_profile` (keys `character_id, character_kind, name, public_profile, sections, view_tier`). Sheet, inventory and player profile 404; NPC authoring, portrayal and control assignments 403; no perspective; canon edit 403. A revoke through the portal ends each case, and the audience is back to 404. |
| 4.1 Group lifecycle | 6 | **PASS** | Removed from G: N. Re-added while the revelation is live: Y. G deactivated: revelation ended `access_group_deactivated`, N. Reactivated: still N (contract: nothing restored). |
| 4.2 Independent source | 4 | **PASS with OBS** | P2 keeps Sella through a co-controller assignment after the revelation is revoked, and loses it when the control is revoked. P1 is unaffected. Authoring and portrayal stay 403. 4.2c was recorded FAIL and reclassified: see O-2. |
| 4.3 Whole-character vs operation deny | 5 | **PASS** | Whole deny: Sella gone for P1 only. `canon.edit` deny: P1 keeps the public tier. A GM `canon.edit` deny removes public-profile drafting (404 before the token check) but not reading, and drafting returns after the revoke. 4.3e was recorded FAIL against the NPC `can_edit` flag and re-checked against the documented scope (O-8). |
| 4.4 Archive / restore | 3 | **PASS + OBS** | Archived: a new reveal is refused 409 `public_profile_character_not_active`; the live revelation row stays; P1 sees nothing (O-9). Restored: P1 sees Sella again. |
| 4.3b / 4.5 Open tab reloaded | 2 | **PASS** | After a whole-character deny and after a revocation, reloading the already-open Sella tab shows neither the name nor the appearance. |
| 5 Disclosure sweep (no live revelation) | 10 + 4 rerun | **PASS with OBS and gaps** | P1, P2, O and L: **11 pages, 15 direct reads**, no name, ID or marker. That covers world search (counts 0), characters, organization detail (200, with members and relationships 200), knowledge list, session, quests, and the sheet, inventory and detail refusals. R: 404 everywhere. X: 403 everywhere (no role, vacuous). Custom manager: O-1. Owner member-preview adapters as P1: no profile content and nothing of Sella. GM private read still shows both markers. Gaps in §6. |
| 6 Owner-to-GM delegation | 5 | **PASS with OBS** | 6.1 grant on the Reveal authority page. 6.2 the delegated GM reveals campaign-wide in the portal and P1 discovers Sella (O-4). 6.3 after the owner revokes, the GM has no Reveal button and create returns 403 `character_reveal_required` (O-5). 6.4 re-grant, then GM role revoked: the GM reveal is refused (403) and no live or lapsed delegation is offered (O-7). 6.5 custom manager: overview 200, no Grant control, reveal 403 `character_reveal_required`, grant 403 `campaign_owner_required`. |

## 4. Observations for the owner

None of these is recorded as a defect: each matches a documented rule or is outside the checklist's assertion. Each is listed for the owner's scoped decision.

- **O-1:** a custom manager (`campaign.view` + `access.manage`, no authority over Sella) receives Sella's display name and ID in `GET /access-overview` `assignable_characters`, which the Quests page loads for a manager. No marker is included, and the manager's Sella detail and revelation reads are 404. The checklist says a custom manager "may read the applicable management information".
- **O-2:** a caller who reaches Sella through a non-revelation source (co-controller assignment) gets the canonical `core.entities.summary` in world search (D5-c, `queries/world_explorer.py`). The run had seeded that summary with `GM-NPC-ONLY`, so the marker appeared. Revelation-only callers get the released `public_summary`. No GM note, legacy appearance or background, briefing or private-side read reached the controller.
- **O-3:** Sella is shared world content (`campaign_originated: false`). A campaign `gm` without a world role is refused its private side (403 `world_authority_required`) and its character read reports `can_read_private: false`. The run treated the GM plus `world_editor` as the checklist's "authorized GM".
- **O-4:** a delegated GM without `access.manage` is offered only the two campaign-wide audiences, because the member and group pickers need `access.manage`. This matches C02 §7.3 ("a delegated GM reveals campaign-wide").
- **O-5:** a revelation made by the GM while delegated stays live after the delegation is revoked. It was revoked by the owner for cleanup.
- **O-6:** accepting an invitation reopens the same membership with **no** role. This is documented: acceptance "does not assign a campaign role, restore prior role/resource/access-group assignments". X therefore needs a role re-assigned before any campaign-wide audience can apply.
- **O-7:** revoking the GM role left no lapsed delegation entry. `lapsed_delegations` was empty, and the GM was not listed for Grant or Revoke.
- **O-8:** a per-character `canon.edit` deny on the GM leaves the NPC's world-authoring `can_edit: true`. The documented scope of that deny is public-profile drafting only.
- **O-9:** while archived, a revealed Sella is invisible to its live audience. It is visible again on restore with the same revelation.

## 5. C02 browser-gate result (separate from actor-a)

The same fixture supplied the [C02 §7.3](p15-c02-s03-reveal-delegations-plan.md#73-separate-events-not-this-slices-review-verdict-and-not-c02-merge-gates) persona checks. They are recorded under [browser](work-register.md#browser) as **scripted** evidence at `f262d5c2`. They are not human, AT or final-integrated-head evidence.

| C02 check | Result | Source |
|---|---|---|
| Editor without reveal authority reads only (GM: no Reveal button, create 403 `character_reveal_required`, list 200 with `can_reveal: false`) | **PASS** | `s6-attempt1.json` (attempt 2's row is invalid: run while delegated) |
| Reveal holder under a `canon.edit` deny still reveals (owner, portal) | **PASS** | `s6-from6.4.json` C02-b |
| Owner grants to a GM; the GM's next reveal succeeds (campaign-wide) | **PASS** | 6.1, 6.2 |
| Owner revokes; the GM's next reveal is refused | **PASS** | 6.3 |
| GM role revoked; no delegation remains usable or offered | **PASS** | 6.4 |
| Custom manager reads only | **PASS** | 6.5 |
| Owner reveals to a member, then revokes; the player sees the public tier appear and disappear on the next request | **PASS** | step 3 member case (3.m.0, 3.m.1, 3.m.7) |
| Player sees nothing new before a reveal | **PASS** | step 2 |
| AT checks (focus trap, announcements, reflow, zoom) | **Not run** | out of scope |

## 6. Limits and gaps

- **Not a human run.** The checklist names a manual persona run, and the ledger keeps human evidence separate. Every result here is scripted browser evidence.
- **Actions in the UI versus in-page API.** Through the portal UI:
  - the draft save and release;
  - every reveal except one cleanup;
  - every revoke except the step-6 cleanup;
  - delegation grant and revoke.

  Through in-page API calls from the personas' sessions, with the same cookies, CSRF and wiring:
  - membership add and end, and invitations;
  - group changes, denies and control assignments;
  - archive and restore, canon publication, the GM role revoke and re-assign.
- **References not exercised:**
  - **Quests:** the quest could not be given a participant once approved and cannot be published without stages.
  - **Knowledge:** the knowledge item about Sella is not visible to players (404), so its reference was not exercised.
  - **Encounters:** no encounter was created.
  - **Backlinks:** not separately exercised beyond the organization members and relationships reads.
- **X persona:** the step-5 `aa.x` results are vacuous, because it has had no role since the member case.
- **Archived revoke in the portal:** the known C02 limitation (nobody can revoke an archived character's revelation in the portal) was not retested.
- **Harness history:** the run log records harness defects found and corrected mid-run, with every affected attempt kept. They were a server path bug, a body-reading listener, selectors, tier codes, a deny target field, expired cached sessions, and continuation sequencing that let one invalid C02-a request create a revelation (revoked in cleanup). No production code was changed.

## 7. Owner acceptance brief

| Area | Result |
|---|---|
| Publication versus revelation | **Pass** (scripted) |
| T82 audience matrix, all four kinds, with late-join, leave/rejoin and group changes | **Pass** (scripted) |
| Revocation, independent authority and deny boundaries | **Pass** (scripted), with O-2 and O-8 |
| Protected-data non-disclosure | **Bounded pass** for the enumerated step-5 P1/P2/O/L/R surfaces: no Sella name, ID or marker was returned there under those personas' then-current authority state. O-1 is permitted management metadata; O-2 separately exposes the seeded canonical summary marker to a co-controller under D5-c, so the run does not establish a blanket no-marker result for every authorized non-revelation source. Quest, Knowledge, encounter and additional backlink references were not exercised; X's step-5 checks are vacuous because X had no campaign role. |
| Owner-to-GM reveal delegation and revocation | **Pass** (scripted), with O-4, O-5 and O-7 |
| Human browser run | **Not done** |
| AT / zoom / responsive | **Not done** |

The owner decides:

1. whether this scripted run satisfies actor-a's "scoped browser evidence", or a human run is still required;
2. whether O-1 to O-9 are acceptable as documented behavior;
3. the scoped actor-a decision itself.

This evidence does not establish that every indirect-reference surface is covered, that X was an authorized campaign reader during the disclosure sweep, or that an archived revelation can be revoked through the portal. See the independent review and proposed bounded exception in C12 plan §10.10 before treating the scripted run as actor-a functional evidence.

Nothing here accepts actor-a, merges or enables C12, opens a PR or grants broader acceptance.

## 8. Supplemental check: archived-revelation revoke through the portal (2026-12-02)

Appended after the [§10.10 review](p15-c12-s01-controller-profile-plan.md#1010-independent-review-of-scripted-actor-a-sella-evidence-and-proposed-owner-decision-2026-12-02). It runs only the review's archived-revoke discriminator. Sections 1 to 7 are unchanged and remain the record of the main run. This is also **scripted** evidence (same harness design), not a human run, not AT/zoom/responsive evidence and not acceptance.

| Field | Value |
|---|---|
| Served code | worktree HEAD `716a9de4` on `phase15/completion`; executable code identical to the reviewed `f262d5c2c3d319756f2144b42e14b02c095ebcec` (no change outside `docs/` between them). API `uvicorn dnd_ai.api.app:app`; portal a production `vite build`, served as in §1. |
| Schema revision | `152_controller_player_profiles` |
| Database | disposable `dnd_ai_actor_a_ar_20261202`, **dropped afterwards** |
| Ports / browser | API `127.0.0.1:8003`, portal `127.0.0.1:5176` (stopped afterwards); Chrome 158.0.8127.89 headless, Playwright-core 1.49.1, viewport 1280×900 |
| Namespace | records `AR-20261202 …`; accounts `ar.owner` (world creator, campaign owner) and `ar.p1` (player) |
| Fixture markers | Private markers only in contractually withheld fields: `AR-PRIVATE-NOTE` in the NPC GM notes and `AR-PRIVATE-BRIEFING` in the portrayal briefing. The canonical summary carries no marker (the O-2 correction). Released profile marker `AR-RELEASED-APPEARANCE`. |
| Artifacts (outside the repository) | `C:\Users\nemes\dnd_ai_evidence_20261202\actor-a-archived-revoke\`: `run.mjs`, `lib.mjs`, `obs.mjs`, `tools\`, `RUNLOG.md`, `result.json`, attempt logs, `responses\` (11 redacted files), `shots\` (22 screenshots), `api-access.log` (165 requests, no 5xx), `credential-scan.log` (counts only: no secret, password, token, cookie or credentialed URL in retained text; no secret bytes in screenshots). The run secret, session states and build were deleted. |

**How each action was taken.**
- **Setup (in-page API, not UI coverage):** world and campaign creation, P1 membership, NPC creation, portrayal save, canon publication, and the archive and restore lifecycle actions.
- **Portal UI:** the public-profile draft save and release v1, the member reveal to P1, and the **revoke while archived**.

| Step | Result (scripted) | Evidence |
|---|---|---|
| 1. A live member revelation to P1; P1 sees the released profile | **Pass** (re-judged, see below) | P1's character detail returned 200 with `view_tier: public_profile`, the released summary and `AR-RELEASED-APPEARANCE`. It contained no `AR-PRIVATE-NOTE`, no `AR-PRIVATE-BRIEFING` and no canonical-summary text. |
| 2. Archive; P1 loses access | **Pass** | Archive returned 200. P1 got 404 on the detail and the page reads, and Sella did not appear in search or the list. The revelation row stayed live. |
| 3. Revoke through the portal while archived | **Pass** | The owner's public-profile page on the archived character offered **Revoke** on the live row (screenshot `3a`). The dialog took a reason (`3b`); the UI sent one `POST …/revelations/{id}/revoke`, which returned 200 `{"revoked":true}`. The page announced "Revocation saved." and moved the row to **Ended: Revoked** (`3c`). |
| 4. Revoke recorded; P1 still denied | **Pass** | The owner's list shows `ended_at` set with `end_reason: revoked` and no live row. P1 still got 404 and Sella was still not discoverable. |
| 5. Restore; P1 still lacks discovery and detail, with no independent source | **Pass** | Restore returned 200 and the owner reads Sella again (200). P1 got 404 and Sella was not discoverable. Independence: no live revelation; the control-assignment list does not name P1. In the access overview P1 holds only `player`, with no character relationships, grants or revelations, and no group, grant or other entry outside P1's own row names P1's membership. |

**Run defects (all recorded in the run log).**
- **Attempt 1:** aborted before any write. The disposable API did not list the portal origin in `DND_AI_LOCAL_SESSION_ALLOWED_ORIGINS`, so sign-in was refused 403. This was stack configuration only; the origin was set in the child environment and `.env` was left untouched.
- **Attempt 2, step 1:** printed FAIL because of a harness criterion error. The criterion required P1's direct `GET …/public-profile` to return 200, but that route is the editor read and answers 404 to audience members (§3's revealed P1 rows show the same 404). The audience receives the released tier through the character detail read. Step 1 was re-judged from the retained detail body; the printed line is kept as is.

No production code changed.

**Observation.** After the revoke, the archived character's page still offers **Reveal**. §3 step 4.4a showed that a create there is refused with 409 `public_profile_character_not_active`. That was not exercised again here.

**Correction to §6.** §6 calls archived revoke a "known C02 limitation". That was wrong. The limitation described the rejected Option B of the [C02-S02 offer-rule decision](p15-c02-s02-revelations-plan.md); the implemented rule uses server `can_reveal`, and its page test expects an archived character to offer revoke. This check confirms that behaviour in the browser.

**Limits still in force.** This check closes only the archived-revoke discriminator. These limits from §6, §7 and the §10.10 review are unchanged:
- quest, Knowledge, encounter and additional backlink references were not exercised in a persona run;
- X's step-5 sweep is vacuous because X had no role;
- O-2 is the canonical-summary fixture classification issue in the main run;
- no human, AT/keyboard, zoom or responsive run was done;
- the main run's credential-scan claim has no retained scan log. This check retains `credential-scan.log` for its own folder only.

Nothing here accepts actor-a, merges or enables C12, opens a PR or grants broader acceptance.

## 9. Owner decision (2026-12-02)

The owner approved the §10.10 bounded scripted-evidence exception, including the §8 archived-revoke supplement, and granted **scoped actor-a acceptance with the recorded limitations**. Record: [C12 plan §10.12](p15-c12-s01-controller-profile-plan.md#1012-owner-decision-scoped-actor-a-acceptance-2026-12-02).

The decision does not change any result above, and the limitations in §6 to §8 still apply. Human, AT/keyboard, zoom and responsive checks remain pending. The acceptance is not final Phase 15 acceptance and does not authorize a C12 merge, which still needs exact-head CI and the normal merge decision.
