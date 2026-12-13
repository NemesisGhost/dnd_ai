# P15-C22-S02-T04: scripted real-browser journeys

Evidence for [plan task T04](p15-c22-release-verification-plan.md#c22-s02-t04). **T04 is partly done.** Guide sections [L](first-campaign-acceptance.md#l-control-authoring-campaign-state-and-rediscovery-c11-to-c21) and M ran. Sections A to K, the walkthrough from an empty instance, did not run ([section 5](#5-not-run)).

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
| L5 | V-AUT-03 to 05 | D (HTTP) | **Partly run.** Campaign build listed only in its origin campaign and answered like an unknown one elsewhere; player refused portrayal. Not run: activating the campaign build in its origin campaign; the guide's `/npcs` and `/player-characters` legacy reads (the authoring reads and the session detail were read instead) |
| L6 | V-MEC-01, 02, 08 | D (HTTP), S | **Partly run.** Tide Watch starts without mechanical state; hit points, temporary hit points, condition and active build stay isolated. Not run: equipped item (no possession in Tide Watch), correction, copy and seeding refusal (no route to call) |
| L7 | V-MEC-03, 07 | S | **Partly run.** Bounds, stale second window (409, no value in the refusal), no build, encounter or GM command. Not run: reading the session log |
| L8 | V-MEC-04, 05 | S | **Passed.** No control before designation; only the designated condition; out-of-bounds resource change refused, not clamped |
| L9 | V-MEC-06, 07 | S | **Partly run.** Equip and unequip; transfer refused; ownership unchanged. Not run: attune and end attunement (no item requiring attunement), an item not possessed, event inspection |
| L10 | V-ACC-01, 02 | S | **Passed.** Pending change and keyed replay refused after revocation; operation deny blocks only operations; whole-character deny gives 404 to the player and, on the GM routes, to the GM |
| L11 | V-EVT-01 | D (HTTP) | **Partly run.** Each campaign's mechanical event is 404 from the other, correction preview included; the narrative event is visible. Not run: lists, search and counts |
| L12 | V-KNW-01 to 05 | S | **Passed.** Paging, return by breadcrumb and Back with focus, publish, filter disabled under Archived and All, lost eligibility announced and restarted at page one, no filter for a player |

L10's last two checks are the real-browser confirmation of the T05 correction ([F-C22-018](p15-c22-validation-record.md#f-c22-018)).

## 4. Failures and observations

| Item | Disposition |
|---|---|
| [F-C22-023](p15-c22-validation-record.md#f-c22-023): the startup selector showed another campaign as chosen | Fixed, T08 (`d63fc73b`) |
| [F-C22-024](p15-c22-validation-record.md#f-c22-024): **Load latest** lost focus | Fixed, T09 (`fbb01462`) |
| [F-C22-025](p15-c22-validation-record.md#f-c22-025): leaving while the read-backs are held asks to discard input the server already saved | Observation; not changed |

## 5. Not run

- **Guide sections A to K** and every checklist row whose only S step is in them. Their ledger rows stay **Unexecuted**.
- The parts marked "Not run" in section 3.
- Zoom, narrow widths, keyboard-only operation and assistive technology (S04).

T04 and therefore S02 are not complete.
