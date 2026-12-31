# P15-C22-S02-T04: scripted real-browser journeys

Evidence for [plan task T04](p15-c22-release-verification-plan.md#c22-s02-t04). Guide sections A to M have now run in a scripted browser. Sections [L](first-campaign-acceptance.md#l-control-authoring-campaign-state-and-rediscovery-c11-to-c21) and M ran first; sections A to K then ran from an empty instance, followed by the rest of L5 to L7, L9 and L11. Some steps are Blocked on owner decisions ([section 4](#4-failures-and-observations)).

Results here are scripted evidence. They are not human, accessibility or assistive-technology evidence.

## 1. Environment

| Item | Value |
|---|---|
| Database | PostgreSQL 18.4, UTF8, task-owned cluster on `127.0.0.1:55432`, database `dnd_ai_t03`, migration head `166_self_manageable_conditions` |
| API | `uvicorn` on `127.0.0.1:8011`, started from a directory with no `.env`, every database URL set explicitly |
| Portal | Production build served by `vite preview` on `127.0.0.1:5183`; rebuilt after each portal correction |
| Browser | Chrome 159.0.8154.58, headless, driven by `playwright-core`, 1280 by 900 |
| Fixtures | `scripts/setup_phase13c_dev_data.py`, `scripts/setup_phase15_world_content.py`, plus the setup in section 2 |
| Artifacts | Scripts, logs and screenshots in `dnd_ai_evidence_20261212/c22-s02/t04/`, outside the repository. No session-state file is kept there. Logs named `-run1` or `-before-fix` are earlier attempts |

Evidence kinds: **S** is a portal journey in the browser. **D (HTTP)** is a request made from a signed-in browser session against the running API, used for the guide's API-only steps.

The walkthrough of A to K and the completion of L used a second, fresh instance: database `dnd_ai_ak` on the same task cluster, started empty, with the same ports, portal build and browser. The portal was rebuilt at each portal candidate, C22-RC5 to RC14. The world is the guide's own (The Saltmarch, The Drowned Archive, Tide Watch). Scripts and logs are in `dnd_ai_evidence_20261212/c22-s02/ak/`. Setup steps with no screen were API requests from the signed-in browser.

## 2. Substitutions (DR-8)

Every substitution is recorded for the owner's equivalence decision. None is decided here.

| Guide | Used |
|---|---|
| The Saltmarch; The Drowned Archive; The Archive (subject) | Phase13C Dev World; Phase13C Campaign A; the first subject option (Ashmark) |
| Tide Watch | M2: Campaign B (Timeline B). L6 and L11: a new campaign "Tide Watch" on Timeline A |
| Mara Voss; The Lantern-Bearers; Tide Charm | Phase13C Character A; the seeded party of that name; The Warden's Lantern |
| Old Harbour | Created by API, `observer_a` given World Viewer, then archived |
| ADMIN | `s02.gm`: platform administrator, Campaign Owner and GM, World Owner |
| GM | `s02.gm` (M1.a to M1.d, M1.f, M1.g). `s02.newbie` with Player, GM and World Editor (M1.e, L4, L12), because a Campaign Owner cannot lose `canon.edit` by losing the GM role |
| PLAYER-A, PLAYER-B, OBSERVER | `phase13e.player_a`, `phase13e.player_b`, `phase13e.observer_a` |
| New account with no worlds (M3.f) | `s02.newbie`, before M1.e |
| Portal setup steps (roles, memberships, claims, party membership end, clock advance) | API requests |
| Campaign clock | Advanced three times during M1.f, V-ACC-04 and L1, so `J < T` holds and a dated assignment can start |

## 3. Results

Candidates: C22-RC3 (`225c1fb9`), RC4 (`d63fc73b`), RC5 (`fbb01462`); see the [candidate log](p15-c22-validation-record.md#1-candidate-log).

### 3.1 Section M

| Task | Checklist row | Kind | Candidate | Result and what was seen |
|---|---|---|---|---|
| M1.a | V-FEAT-01 | S | RC5 | **Passed.** One POST; saved-but-behind notice; "Knowledge claim saved" once; focus to the claim heading |
| M1.b | V-FEAT-12 | S | RC5 | **Passed.** Notice names only what is behind; second POST carries the newly read version; Save disabled while the editor read is outstanding; lifecycle steps only from a fresh read |
| M1.c | V-FEAT-13 | S | RC5 | **Failed at RC4, passed at RC5** ([F-C22-024](p15-c22-validation-record.md#f-c22-024)). Only outstanding reads, once; no POST; failure silent with focus on the button; recovery moves focus to the heading only if the button held it |
| M1.d | V-FEAT-14 | S | RC5 | **Passed.** Newer and restored-old text stay as drafts. The change note cannot be edited while the POST is held (the confirm dialog is modal); edited during the held read-backs it stays, untouched it clears |
| M1.e | V-FEAT-15 | S | RC5 | **Passed.** Real role removal: detail 404, authoring 403, lifecycle 403; claim and editor removed; "Your change was saved."; done once; leaving not guarded; one POST. Simulated 403 and 404 look the same |
| M1.f | V-FEAT-16 | S | RC5 | **Passed (simulated client recovery).** One session read; party removed from the address with history replaced; no prompt; no second POST. Listed party: unavailable, address unchanged. Failed session read: content kept with Load latest |
| M1.g | V-FEAT-17 | S | RC5 | **Passed**, with [an observation](#4-failures-and-observations). Perspective change, leaving, campaign switch and account change: late answers change and announce nothing; no write repeats; the other account reads 404 |
| M2.a | V-FEAT-02 | S | RC4 | **Passed** |
| M2.b | V-FEAT-18 | S | RC4 | **Passed** |
| M2.c | V-FEAT-19 | S | RC4 | **Passed**, except "another screen's session read confirms it", which `/settings` cannot produce in a browser; that case stays unit-test evidence |
| M2.d | V-FEAT-20 | S | RC4 | **Passed.** Order 1 (success, refusal, failure, rejected before the check) and order 2 (the page cancels the late check read; two PUTs) |
| M2.e | V-FEAT-21 | S | RC4 | **Passed** |
| M2.f | V-FEAT-22 | S | RC4 | **Failed at RC3, passed at RC4** ([F-C22-023](p15-c22-validation-record.md#f-c22-023)). Ended session goes to sign-in with no PUT |
| M3.a to M3.h | V-FEAT-07, 23 to 29 | S | RC3 | **Passed.** `next_cursor`, 403, 404 and 401 are simulated. The second list request per position in M3.g is the sidebar's World selector |

### 3.2 The real party boundary

| Row | Kind | Candidate | Result |
|---|---|---|---|
| V-ACC-04 | S | RC5 | **Passed.** PLAYER-A: join earlier than the clock; detail 200; membership ended at that time; same detail request 404; the portal then drops the party and reads without it |

### 3.3 Section L

All at RC5.

| Task | Checklist rows | Kind | Result and what was seen |
|---|---|---|---|
| L1 | V-CTL-01 to 03 | D (HTTP) | **Passed.** Second primary 409; dated control confers nothing before its start; no portrayal, assignment or knowledge perspective from control; revoke promotes nobody; repeated revoke writes nothing |
| L2 | V-CTL-04 | D (HTTP) | **Passed** |
| L3 | V-CTL-05 | D (HTTP) | **Passed.** Both controllers edit, each version attributed; nothing else carries the text; after revocation read and save are 404 |
| L4 | V-AUT-01, 02 | D (HTTP) | **Passed.** Draft visible to its origin campaign only; origin rights end at publication; delegation and revocation behave; a hidden and an unknown id get the same edit refusal |
| L5 | V-AUT-03 to 05 | D (HTTP) | **Partly run at RC5; completed**, see [3.6](#36-section-l-completion) |
| L6 | V-MEC-01, 02, 08 | D (HTTP), S | **Partly run at RC5; completed**, see [3.6](#36-section-l-completion) |
| L7 | V-MEC-03, 07 | S | **Partly run at RC5; completed**, see [3.6](#36-section-l-completion) |
| L8 | V-MEC-04, 05 | S | **Passed.** No control before designation; only the designated condition; out-of-bounds resource change refused, not clamped |
| L9 | V-MEC-06, 07 | S | **Partly run at RC5; completed**, see [3.6](#36-section-l-completion) |
| L10 | V-ACC-01, 02 | S | **Passed.** Pending change and keyed replay refused after revocation; operation deny blocks only operations; whole-character deny gives 404 to the player and, on the GM routes, to the GM |
| L11 | V-EVT-01 | D (HTTP) | **Partly run at RC5; completed**, see [3.6](#36-section-l-completion) |
| L12 | V-KNW-01 to 05 | S | **Passed.** Paging, return by breadcrumb and Back with focus, publish, filter disabled under Archived and All, lost eligibility announced and restarted at page one, no filter for a player |

L10's last two checks are the real-browser confirmation of the T05 correction ([F-C22-018](p15-c22-validation-record.md#f-c22-018)).

### 3.5 Sections A to K

All scripted browser (S). Personas are the accounts used.

| Task | Candidate | Persona | Result | What was seen | Finding |
|---|---|---|---|---|---|
| A1 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| A2 | RC5 `fbb01462` | signed out, ADMIN | Passed | — | — |
| A3 | RC5 `fbb01462` | disabled account | Passed | — | — |
| B1 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| B2 | RC5 `fbb01462` | GM, PLAYER-A, PLAYER-B, OBSERVER | Passed | — | — |
| C1 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| C2 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| C3 | RC5 `fbb01462` | ADMIN | Passed | Guide mismatch: the calendar is not on the world overview | — |
| C4 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| D1 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| D2 | RC5 `fbb01462` | ADMIN | Passed | Guide mismatch: a label | — |
| E1 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| E2 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| E3 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| E4 | RC5 `fbb01462` | ADMIN | Passed | Guide mismatch: a member with no role is not listed. Observation: Add member's Initial role defaults to Campaign Owner | — |
| E5 | RC5 `fbb01462` | ADMIN | Passed | — | — |
| E6 | RC5 `fbb01462` | GM | Passed | — | — |
| E7 | RC5 `fbb01462` | GM | Passed | Guide mismatches | — |
| F1 | RC5 `fbb01462` | GM | Passed | — | — |
| F2 | RC5 `fbb01462` | GM | Passed except archive-parent step (Blocked) | The server accepted archiving a place with a live child; restored. ADR 0015 §5 states no guard | — |
| F3 | RC5 `fbb01462` | GM | Passed | — | — |
| F4 | RC5 `fbb01462` | GM | Passed | Guide step 3 is stale | — |
| G1 | RC5 `fbb01462` | GM | Passed | — | — |
| G2 | RC6 `dc6ab38e` | ADMIN | Failed at RC5, passed at RC6 | — | [F-C22-026](p15-c22-validation-record.md#f-c22-026) |
| G3 | RC6 `dc6ab38e` | GM | Passed | — | — |
| G4 | RC6 `dc6ab38e` | GM | Passed | — | — |
| G5 | RC6 `dc6ab38e` | GM, PLAYER-A, OBSERVER | Passed | Guide note is stale | — |
| G6 | RC6 `dc6ab38e` | GM, PLAYER-A | Passed except restore-reason step (Blocked, Q-2) | A relationship restore collects no reason | — |
| G7 | RC6 `dc6ab38e` | GM, PLAYER-A | Passed | Guide mismatch: a public member is absent from the player roster without discovery | — |
| H1 | RC6 `dc6ab38e` | GM | Passed | Guide expectation is stale (OD-C14-2 accepts a PC as an NPC participant) | — |
| H2 | RC6 `dc6ab38e` | GM | Passed | Guide note: the unsaved-draft checks need a started session and ran after I1 | — |
| H3 | RC6 `dc6ab38e` | GM | Passed | The player check ran in I5 | — |
| H4 | RC6 `dc6ab38e` | GM, PLAYER-A | Passed | Source detach has no confirmation | [F-C22-028](p15-c22-validation-record.md#f-c22-028) |
| H5 | RC6 `dc6ab38e` | GM | Passed | — | — |
| H6 | RC6 `dc6ab38e` | GM, PLAYER-A | Passed | Players have no route view in the portal | — |
| H7 | RC6 `dc6ab38e` | GM, PLAYER-A | Passed | — | — |
| H8 | RC6 `dc6ab38e` | GM | Passed | — | — |
| H9 | RC6 `dc6ab38e` | GM, PLAYER-A | Passed | — | — |
| H10 | RC6 `dc6ab38e` | GM | Passed | — | — |
| H11 | RC6 `dc6ab38e` | GM, PLAYER-A | Passed | Detach has no confirmation | [F-C22-028](p15-c22-validation-record.md#f-c22-028) |
| I1 | RC6 `dc6ab38e` | GM, PLAYER-A | Passed | — | — |
| I2 | RC7 `779c9233` | GM, PLAYER-A | Failed at RC6, passed at RC7 | — | [F-C22-029](p15-c22-validation-record.md#f-c22-029) |
| I3 | RC7 `779c9233` | GM, PLAYER-A, OBSERVER | Passed | The server's late-cause message cannot be reached in the browser: the list is filtered. Database/API coverage: `tests/database/test_api_campaign_clock.py` | — |
| I4 | RC7 `779c9233` | GM | Passed | — | — |
| I5 | RC7 `779c9233` | GM, PLAYER-A | Passed | — | — |
| I6 | RC8 `28c1a8c4` | GM, PLAYER-A, PLAYER-B | Passed (steps 1–3 at RC7, 4–6 at RC8) | — | [F-C22-030](p15-c22-validation-record.md#f-c22-030) |
| I7 | RC8 `28c1a8c4` | GM, PLAYER-A | Passed | — | — |
| I8 | RC9 `b97ae6eb` | GM, PLAYER-A, PLAYER-B | Passed (steps at RC8, event wording at RC9) | Guide mismatch: the Run page award has no quantity | [F-C22-031](p15-c22-validation-record.md#f-c22-031) |
| I9 | RC11 `b29dafd9` | GM, PLAYER-A | Passed; tracked-resource step Blocked | No tracked NPC resource can be established (RC9 to RC11) | [F-C22-032](p15-c22-validation-record.md#f-c22-032) |
| I10 | RC11 `b29dafd9` | GM | Passed | Guide mismatch: the encounter page has no resulting-event links | — |
| I11 | RC12 `7a681faa` | GM | Passed (walk at RC11, status at RC12) | Guide mismatch: no in-world session end label | [F-C22-033](p15-c22-validation-record.md#f-c22-033) |
| J1 | RC12 `7a681faa` | GM, PLAYER-A | Passed | Guide mismatch: no Show archived toggle | — |
| J2 | RC12 `7a681faa` | PLAYER-A, PLAYER-B, OBSERVER | Passed | — | — |
| J3 | RC12 `7a681faa` | PLAYER-A, PLAYER-B, OBSERVER | Passed | — | — |
| J4 | RC12 `7a681faa` | GM, PLAYER-A | Passed | Observation: the event reader's return link reads World | — |
| J5 | RC12 `7a681faa` | ADMIN (guide says GM), PLAYER-A | Passed with a substitution | The preview needs `access.manage`; GM is refused | [F-C22-034](p15-c22-validation-record.md#f-c22-034) |
| J6 | RC13 `82a86dae` | GM, PLAYER-A | Failed at RC12, passed at RC13 | — | [F-C22-035](p15-c22-validation-record.md#f-c22-035) |
| J7 | RC13 `82a86dae` | GM, PLAYER-A | Passed except replacement link (Blocked) | Guide mismatches: no review-queue search; Load more not reachable with 12 items | [F-C22-036](p15-c22-validation-record.md#f-c22-036) |
| J8 | RC13 `82a86dae` | PLAYER-A, PLAYER-B, OBSERVER, ADMIN | Passed | Scripted crawl and database checks; 0 marker hits | — |
| J9 | RC13 `82a86dae` | PLAYER-A, OBSERVER, signed out | Passed | — | — |
| K1 | RC13 `82a86dae` | GM, PLAYER-A | Passed except replacement link (Blocked) | — | [F-C22-036](p15-c22-validation-record.md#f-c22-036) |
| K2 | RC13 `82a86dae` | GM, PLAYER-A | Passed | Cosmetic: a doubled full stop after Replaced by | — |
| K3 | RC13 `82a86dae` | ADMIN, PLAYER-A | Failed for inherited events; other checks passed | Pre-branch parent events with no effects are absent in the branch | [F-C22-037](p15-c22-validation-record.md#f-c22-037) |
| K4 | RC13 `82a86dae` | ADMIN, PLAYER-A | Passed | Guide mismatch: the primary timeline cannot be archived; a side timeline was used | — |
| K5 | RC13 `82a86dae` | GM, ADMIN | Passed | — | — |
| K6 | RC13 `82a86dae` | GM, ADMIN | Passed | — | — |
| K7 | RC13 `82a86dae` | GM, ADMIN, PLAYER-A, PLAYER-B | Passed | Guide gap: it does not set up discovery; Viewer was granted first | — |
| K8 | RC13 `82a86dae` | ADMIN (guide says GM), OBSERVER, PLAYER-A | Passed with a substitution | Same `access.manage` requirement as J5 | [F-C22-034](p15-c22-validation-record.md#f-c22-034) |

### 3.6 Section L completion

| Task | Candidate | Persona | Result | What was seen |
|---|---|---|---|---|
| L5 | RC13 `82a86dae` | ADMIN, GM, PLAYER-A | **Passed** | Campaign build listed and activated only in its origin campaign; from Tide Watch activation answered as for an unknown id; portrayal refused to the player (403) and its text absent from the other reads. Mara Voss substitutes for Ness Harbor. The guide's `/npcs` and `/player-characters` are the authoring reads; no other routes of those names exist |
| L6 | RC13 `82a86dae` | ADMIN, GM | **Passed** | Tide Watch started with no state; hit points, temporary hit points, condition, build and equipped item stayed isolated; one correction changed Tide Watch only; legal ownership unchanged. Seeding and cross-campaign copy have no operation to call (see below) |
| L7 | RC13 `82a86dae` | PLAYER-A, GM | **Passed** | Bounds, stale second window (409, no value in the refusal), 403 for build and encounter commands, attribution to the campaign. The controller form names no session, so the session record lists no events |
| L9 | RC14 `738511bd` | PLAYER-A, GM | **Passed** | Equip, attune, end attunement, unequip; attunement offered only once fully identified; items not held are 404; transfer, award and ownership are 403; ownership unchanged; events inspected |
| L11 | RC13 `82a86dae` | GM | **Passed** | All 33 of The Drowned Archive's own events: 404 from Tide Watch (read, reader, correction preview), absent from search, counts and Home; its narrative events stay readable. Tide Watch has no session, so there is no session activity to search |

**What a browser cannot produce here.** Lineage seeding and cross-campaign copy have no command, route or screen (checked against the running API's operation list), so there is nothing to refuse, and no automated test asserts their absence. Tide Watch had no session, so L11 had no session activity to search. The I3 late-cause refusal cannot be reached because the list is filtered; the API test covers it.

### 3.7 Completion pass: rows outside the guide tasks

A third fresh instance: database `dnd_ai_rr` on the same task cluster, seeded by the Phase 13C and 15 scripts, same ports and browser. Portal rebuilt at each candidate, RC14 to RC20. Scripts and their outputs are numbered pairs under `dnd_ai_evidence_20261212/c22-s02/rr/drv/cmd/`; suite logs are beside them.

| Personas | Account |
|---|---|
| GM, ADMIN | `s02.gm` |
| Second GM, second account | `s02.newbie` |
| PLAYER-A, OBSERVER | `phase13e.player_a`, `phase13e.observer_a` |

- **Reruns:** M2.a to M2.f, M3.a to M3.h and the T03 reproductions reproduced their earlier observations ([record §3.15](p15-c22-validation-record.md#315-s02-completion-pass-sonnet-2026-12-13)).
- **Rows:** each result, with its candidate, SHA, persona and scripts, is in [record §2](p15-c22-validation-record.md#2-results-by-checklist-row).
- **Failures found and corrected:** [F-C22-039](p15-c22-validation-record.md#f-c22-039) to [F-C22-042](p15-c22-validation-record.md#f-c22-042).
- **Kept apart:** lost and failed responses were simulated in the browser; refusals, denies, revocations and time changes were real requests to the running API; database tests are listed separately.

### 3.8 S02-T29 reruns at C22-RC24

A copy of the A to K instance: database `dnd_ai_t29`, created from `dnd_ai_ak` as a template on the same task cluster, same ports and browser, portal built at C22-RC24 (`24eea8ab`). Scripts and outputs are under `dnd_ai_evidence_20261212/c22-s02/t29/` (index in its `README.md`, which also lists two scripts the driver ran twice and one whose output predates a small edit).

**Accounts in the A to K scripts.** ADMIN was `ak.admin` (system administrator and GM; Campaign Owner and GM of The Drowned Archive, Tide Watch and Branch Campaign). Every GM sub-step, including the C3 and D1 compare steps, D2 step 4 and E6 step 5, was `ak.gm`: system Player only, Campaign GM of The Drowned Archive and Tide Watch, no world role before D2 and World Editor and Reviewer after. That is the guide's GM. [Record §3.16.2](p15-c22-validation-record.md#3162-the-other-open-questions) Group E assumed these steps used `s02.gm`; that applies to sections L and M only. The steps were rerun anyway, with `ak.gm` and with a new account `t29.gm` (system Player, created and activated through the admin route, then given World Editor and Reviewer on the Sharing page for D2).

| Task | Candidate | Persona | Result | Notes |
|---|---|---|---|---|
| C3 compare | RC24 `24eea8ab` | `t29.gm` before any world role | Passed | Worlds: "You do not have access to any worlds yet"; new calendar refused |
| D1 compare | RC24 `24eea8ab` | `t29.gm` before any world role | Passed | Sharing list unavailable; `GET /worlds/{W}/access` 404 |
| D2 steps 4 and 5 | RC24 `24eea8ab` | `t29.gm` and `ak.gm`, Editor and Reviewer | Passed | Listed "View only · Editor · Reviewer"; no Edit, Sharing or Transfer; edit and sharing pages refused; new timeline form offered; world creation refused |
| E6 step 5 | RC24 `24eea8ab` | `t29.gm` and `ak.gm` | Passed | "Your role on this world does not include being able to create a calendar for it." No form |
| J5, K8 preview refusal | RC24 `24eea8ab` | `ak.gm`, then `ak.admin` | Passed | GM: preview list and perspectives 403; page "You do not have permission to preview what a member sees." Campaign Owner: 200, member chooser |
| I9 tracked resource | RC24 `24eea8ab` | GM (`ak.gm`), PLAYER-A | Passed with administrative setup | Ki Point 3 of 3 tracked for Archivist Sella by `track_character_resource`, the internal command of OD-C18-1 option (a); no route can begin tracking. Spend 3 to 2 and restore to 3, each with a `resource_adjusted` event; -4 and +1 at maximum refused, unchanged; an untracked resource refused with the F-C22-032 wording; PLAYER-A 403 and no controls. The panel labels the resource from its code ("ki point"). Whether this setup stands in for the owner-supplied fixture the guide names is part of D-12 |
| H2 and T03 run log (T25) | RC24 `24eea8ab` | GM (`ak.gm`) | Passed | Session 2 started through the page (Session 1 is completed). Sections, stages, Back and Forward: no prompt, draft kept, no writes. Leaving by the sidebar with a log entry and GM notes, a journey, an item award or a campaign time: "Discard unsaved input?" naming it; Keep editing stays with the draft; Discard leaves; reload raised the browser prompt; nothing typed leaves without asking |
| K3 (T26 to T28) | RC24 `24eea8ab` | ADMIN (`ak.admin`) in Branch Campaign | Passed | Parent events at or before the branch point (session narrative at Meeting, clock events) listed, searchable and readable; GM view `inherited` true, no session; correction preview and void 404; the page shows "Recorded before this timeline branched…" with no correction controls, after one refused preview request. Post-branch events, "Parent after branch" and a parent mechanical event: absent and 404. Home lists none of the parent's events |
| L11 (T26 to T28) | RC24 `24eea8ab` | GM (`ak.gm`) in Tide Watch | Passed | The Drowned Archive's mechanical events absent from list and counts, 404 on detail, GM view and preview; its narrative events readable, `inherited` false, no session; Home none. The narrative event's correction preview answers 200 from Tide Watch (same timeline; unchanged by these tasks; L11 asks about the hidden event) |
| J8, J9 on the branch (T26 to T28) | RC24 `24eea8ab` | PLAYER-A | Passed | Before membership: Branch Campaign 404 everywhere. Added to Branch Campaign as a player (membership route, as ADMIN): 11 events, counts equal rows, every detail 200, GM notes withheld, post-branch and mechanical events 404, GM view and preview 403. In The Drowned Archive: 96 events, all 200. No marker in any response |
| Nested branch (T26 to T28) | RC24 `24eea8ab` | ADMIN | Passed | Nested Timeline branched from Branch Timeline at Discovery, with Nested Campaign. It shows the root's events through Meeting and Branch Campaign's through Discovery, not Branch Campaign's later clock advance; GM view `inherited` true, preview 404 |

**Latency** (record §3.16.1 asks for a measurement, no threshold). Thirty sequential requests each from the signed-in browser, milliseconds, median and 90th percentile. Event list (`category=event`, limit 100): own timeline 56.2 and 61.4 (96 events); two levels 35.2 and 66.9 (11); three levels 34.1 and 36.5 (10). Counts: 47.7 and 53.3; 33.6 and 63.7; 33.3 and 37.2. The data set is small and the timelines hold different numbers of events, so this indicates no regression at this size and says nothing about large worlds.

### 3.9 S02-T38 reruns

Database `dnd_ai_t38`, portal and API as in [record section 5](p15-c22-validation-record.md#5-environment-manifest). Scripts and outputs: `dnd_ai_evidence_20261212/c22-s02/t38/`. ADMIN is `ak.admin`, GM is `ak.gm`.

| Task | Candidate | Persona | Result | Notes |
|---|---|---|---|---|
| Editor leave probes (claim, quest details, quest stage, session details, public profile) | RC30 | GM | Passed | After a confirmed save with reads failing: no question. Newer or unsaved input: asks. Unanswered write: "may not have been saved". Early attempts failed on probe selectors |
| H2 and T25 | RC30 | GM | Passed | Sections, stages, Back and Forward free with no writes; leaving with typed log, notes, journey, award or time asks; reload prompts; unanswered log asks |
| M1.g (list, campaign, account, perspective) | RC30 | GM, ADMIN | Passed | First perspective runs reselected the current perspective, so nothing changed; corrected by clearing it |
| G7, TC-36 | RC30, reader at RC31 | GM, PLAYER-A | Passed | At RC30 the reader still said "Current status" (corrected, RC31). Status dated after the clock: "takes effect at"; at or before: "effective" |
| G6 restore | RC31 | GM | Passed | Blank and spaces refused, no write; restored with the reason; audit row holds it |
| J7, K1 replacement links | RC31 | GM, PLAYER-A | Passed | Old Pier and Lifecycle Test link their replacements and the links open them; draft 404 as a missing id; archived Sunken Reef readable from Reef Watch; player list omits draft, superseded and archived |
| V-DEF-04 invitation | RC30 executable (unchanged by RC31) | ADMIN | Passed | Shown token: asks, Stay keeps it, dismiss releases. Response dropped after the server acted: "cannot tell" message, pending list shows it, leaving asks |
| V-DEF-05 edit deny | RC31 | ADMIN, GM | Passed for D-5 | Grant and revoke by route |

**Setup writes in the disposable database only:** a GM character relationship to Mara for M1.g (revoked before V-DEF-05), a world time and status changes for G7, a probe quest and stage, log entry, claim, profile, session and quest edits, two invitations, one deny grant (revoked), one relationship archive and restore.

I9's tracked-resource mechanics passed after setup through the administrative `track_character_resource` command. This is not evidence of a portal tracking workflow or an owner-supplied fixture.

### 3.10 Completed-slice S02 review disposition

The reviewed range and finding-by-finding closure are recorded in [validation record §3.20](p15-c22-validation-record.md#320-completed-slice-independent-review-codex-2026-12-13). Independent review inspected implementation, tests and this evidence; full suites and scripted journey results remain implementer-reported, and no product suite was rerun during the review. Limits retained: I9's administrative setup; replacement links only on implemented world-record readers and publication; T28's refused preview request is nonblocking; organization status is latest recorded with an effective-time label, not an as-of-clock projection; the `.env`-dependent standalone config failure is separate from the successful sharded result; historical intermittent failures remain unexplained. D7/D8 remain P15 limitations assigned to P16, not passes. F-C22-043 tracks the duplicate Run-page warning wording as a Low, nonblocking C22 correction follow-up.

## 4. Failures and observations

| Item | Disposition |
|---|---|
| [F-C22-023](p15-c22-validation-record.md#f-c22-023): the startup selector showed another campaign as chosen | Fixed, T08 (`d63fc73b`) |
| [F-C22-024](p15-c22-validation-record.md#f-c22-024): **Load latest** lost focus | Fixed, T09 (`fbb01462`) |
| [F-C22-025](p15-c22-validation-record.md#f-c22-025): leaving while the read-backs are held asks to discard input the server already saved | Corrected by T30 (`e2c69191`) under D-1; closed by the S02 review ([record §3.20](p15-c22-validation-record.md#320-completed-slice-independent-review-codex-2026-12-13)) |
| [F-C22-026](p15-c22-validation-record.md#f-c22-026): Link a player lost the character | Fixed, T10 |
| [F-C22-028](p15-c22-validation-record.md#f-c22-028): detach asks no confirmation | Owner question |
| [F-C22-029](p15-c22-validation-record.md#f-c22-029): event page printed ids | Fixed, T11 |
| [F-C22-030](p15-c22-validation-record.md#f-c22-030): claim stayed editable | Fixed, T12 |
| [F-C22-031](p15-c22-validation-record.md#f-c22-031): item effects printed ids | Fixed, T13 |
| [F-C22-032](p15-c22-validation-record.md#f-c22-032): untracked resource wording | Fixed, T14 |
| [F-C22-033](p15-c22-validation-record.md#f-c22-033): session status code | Fixed, T15 |
| [F-C22-034](p15-c22-validation-record.md#f-c22-034): guide account for preview | Guide defect |
| [F-C22-035](p15-c22-validation-record.md#f-c22-035): comparison printed ids | Fixed, T16 |
| [F-C22-036](p15-c22-validation-record.md#f-c22-036): no replacement link on world records | Corrected by T34 (`d0cefa34`) under D-9; closed by S02 review for implemented world-record readers and publication |
| [F-C22-037](p15-c22-validation-record.md#f-c22-037): branch misses parent narrative events | Corrected by T26 to T28 (`b5cf9818`, `147d595a`, `24eea8ab`); closed by S02 review for the scoped narrative-event contract; D-8 typed-state limitation remains |
| [F-C22-022](p15-c22-validation-record.md#f-c22-022): leaving the Run page drops typed input | Corrected by T25 (`e3a1d90a`); closed by S02 review |
| [F-C22-038](p15-c22-validation-record.md#f-c22-038): Home status code | Fixed, T17 |
| [F-C22-039](p15-c22-validation-record.md#f-c22-039): condition effect not named | Fixed, T18 |
| [F-C22-040](p15-c22-validation-record.md#f-c22-040): Administrator grant capability not reported | Fixed, T19 |
| [F-C22-041](p15-c22-validation-record.md#f-c22-041): GM data left after a refused encounter write | Fixed, T20 |
| [F-C22-042](p15-c22-validation-record.md#f-c22-042): stale relationship note | Fixed, T21 |

## 5. Not run

- **Blocked on a decision** (as recorded before 2026-12-13): F2 archive-parent, G6 restore reason (V-DEF-10, Q-2), J7 and K1 replacement link ([F-C22-036](p15-c22-validation-record.md#f-c22-036)), V-DEF-05 (F-C22-004), V-DEF-08 (Q-1), the V-DEF-04 recovery question (F-C22-003), V-REL-05's open list (F-C22-006).
- **Disposition open, behavior recorded** (as recorded before 2026-12-13): V-ENC-02 (F-C22-009), V-GATE-07 (equivalence).
- **Since the owner decisions of 2026-12-13** ([plan §6.7](p15-c22-release-verification-plan.md#67-owner-decisions-recorded-and-the-remaining-s02-plan-2026-12-13)): F2 runs to the guide corrected by T24; G6, V-DEF-10, J7, K1, V-DEF-08, V-DEF-04 and V-ENC-02 wait for their corrections (S02-T31 to T35) and run in T38; V-DEF-05 runs in T38 to the accepted scope; V-GATE-07's substitutions are accepted (D-12) and the reruns await the S02 review; V-REL-05's open list still waits for S04 (F-C22-006).
- **At the T38 record point** ([3.9](#39-s02-t38-reruns)): the rows blocked on the 2026-12-13 decisions had run; corrections F-C22-001, -002, -003, -009, -025 and -036 then awaited S02 review. Their current dispositions are in §3.10.
- **Reviewed and closed for their scoped corrections:** F-C22-022, F-C22-025, F-C22-036 and F-C22-037; F-C22-037 does not close the D-8 typed-state limitation ([record §3.20](p15-c22-validation-record.md#320-completed-slice-independent-review-codex-2026-12-13)).
- **Run with administrative setup:** I9's tracked-resource mechanics passed after `track_character_resource`; no portal workflow or owner-supplied fixture was exercised. This is not a D-12 fixture substitution ([3.8](#38-s02-t29-reruns-at-c22-rc24)).
- **Not executed:** V-GATE-03, which is defined at the final head.
- Zoom, narrow widths, keyboard-only operation, human sessions and assistive technology (S04).

S02 is reviewed PASS WITH VERIFICATION LIMITS, not checkpoint or owner accepted. See [record §3.20](p15-c22-validation-record.md#320-completed-slice-independent-review-codex-2026-12-13). V-GATE-03, S04 and other later obligations remain pending.

### 3.11 S05 consolidated harness at C22-RC45

**Run 2026-12-14 (Sonnet).** One scripted chain from an empty task-owned database, replacing the one-off S02 probes as the repeatable form. Scripts, per-assertion results and the row index: `dnd_ai_evidence_20261212/c22-final/` (`INDEX.md` there). This is evidence class **S**. It is not human or assistive-technology evidence.

**Environment.** PostgreSQL 18.4 on a task-owned cluster (loopback 55432, database `c22f_live`); API 127.0.0.1:8011 from a clean export (server files identical at RC36 and RC45); production portal build of RC45 on 127.0.0.1:5183; headless Chrome with `playwright-core`; personas administrator (campaign owner and GM), GM, two players, observer and anonymous, without substituting a more privileged one. **Labelled administrative setup:** tracked character resources and a second ruleset version, which no product surface creates.

**Order.** Stages s01 to s19 build the campaign and save a snapshot after each; s20 to s35 branch from those snapshots. Stages s01 to s34 ran as one chain with no failure. The database step for V-REV-08 and stage s35 were run afterwards from the same snapshots; the chain script now includes them and has not been run end to end in that form.

**Browser option.** The privacy stage s28 runs with the GPU disabled ([record section 3.24](p15-c22-validation-record.md#324-s05-completion-of-the-scripted-rows-sonnet-2026-12-14)).

| Stage | What it runs (from the script's header) | Assertions at RC45 |
|---|---|---:|
| s01 | Guide tasks A1-B2: V-SET-01 to V-SET-05, on the accounts-only baseline. | 61 |
| s02 | Guide tasks C1-D2: V-SET-06 to V-SET-11. | 39 |
| s03 | Guide tasks E1-E3: V-SET-12 to V-SET-14. | 27 |
| s04 | Guide tasks E4-E5: V-SET-15 and V-SET-16. | 40 |
| s05 | Guide tasks E6-E7: V-SET-17 and V-SET-18 (V-PIL-03 and V-FEAT-10 are judged in their own steps). | 34 |
| s06 | Guide tasks F1-F4: V-BLD-01 to V-BLD-04. | 54 |
| s07 | Guide tasks G1-G2: V-BLD-05 and V-BLD-06. | 16 |
| s08 | Guide task G3: V-BLD-07. | 23 |
| s09 | Guide tasks G4-G5: V-BLD-08, V-BLD-09, V-DEF-07, and the member-time observations of V-ACC-04. | 39 |
| s10 | Guide task H1: V-BLD-12. | 19 |
| s11 | Guide tasks H7-H9: V-BLD-18, V-BLD-19, V-BLD-20. | 29 |
| s12 | Guide task H3: V-BLD-14. | 25 |
| s13 | Guide task H4: V-BLD-15. | 36 |
| s14 | Guide tasks H5, H6, H10, H11: V-BLD-16, 17, 21, 22. | 69 |
| s15 | Guide task I1: V-RUN-01. | 18 |
| s16 | Guide tasks H2, I2, I3, I4: V-BLD-13, V-RUN-02, 03, 04. | 41 |
| s17 | Guide tasks I5, I6, I7: V-RUN-05, 06, 07 and the player view of V-BLD-14. | 57 |
| s18 | Guide tasks I8, I9: V-RUN-08, V-RUN-09, V-PIL-02. | 57 |
| s19 | Guide tasks I10, I11: V-RUN-10, 11, V-ENC-01, V-DEF-09, V-PIL-01. | 36 |
| s20 | V-DEF-01 (the 26 operations of the DEF-001 inventory, section 4.1) and V-DEF-02. | 275 |
| s21 | M1 Knowledge save/read-back recovery: V-FEAT-01, 12-17, V-DEF-03 and the V-ACC-04 real-server refusal. | 60 |
| s22 | M2 startup preference confirmation: V-FEAT-02, 18-22. | 26 |
| s23 | M3 worlds filter: V-FEAT-07, 23-29. | 40 |
| s24 | Character control, campaign isolation, build scope, portrayal and event visibility (guide L5-L11): V-MEC-01..07, V-ACC-01, V-ACC-02, V-AUT-03, V-AUT-04, V-EVT-01. | 90 |
| s24 | Setup for the character-control and isolation rows (L5-L11). | 2 |
| s25 | V-MEC-06, definition-version rule (ADR 0021 ED-12). | 4 |
| s26 | Maintenance rows, guide tasks K2 to K8: V-MNT-02..08, V-REL-04, V-ACC-03. | 57 |
| s27 | Roster, claim grants and review rows: V-MNT-07 (K7), V-MNT-08 (K8), V-REV-01..06 (J1..J6). | 78 |
| s28 | Privacy sweep and plain-player denial matrix: V-REV-08 (J8), V-REV-09 (J9). | 102 |
| s29 | Unpublished-claim rediscovery (guide L12: V-KNW-01..05) and member time (guide M1: V-ACC-04). | 36 |
| s30 | Public profile, release, revelation, reveal delegation and character denies: V-PUB-01..06, V-DEF-06. | 58 |
| s31 | Account creation route, staged system roles, sharing panels and ownership transfer: V-FEAT-03..06. | 38 |
| s32 | Session order, child places and area scalars, record-time dialog, quest completion, event overview and explanations, dungeon-area observation, tracked resource: V-FEAT-08..11, V-PIL-03, V-EVT-02..04, V-ENC-03, V-RUN-09 (positive tracked resource), V-GATE-07 (substitution record). | 45 |
| s33 | V-GATE-03 (work register "browser"): the clean GM/player loop, access loss, save recovery, snapshots, DR-1 (TC-10/31), DR-3 roster and DR-4/6 cause and explanation, as one continuous journey. | 43 |
| s34 | V-DEF-01 extension: the writes the DEF-001 inventory listed as already compliant (its section 4.2) and no browser run had exercised: the Who knows records, record sources and the item award. | 70 |
| s35 | V-BLD-05, "discoverable without sheet access": a published player character revealed to a member who has no other source for it. | 7 |
