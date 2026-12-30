# P15-C22-S04: human walkthrough session record

Written for: the person performing [S04-T02](p15-c22-release-verification-plan.md#c22-s04-t02) and the S04 reviewer. It records what was actually done and observed. Expected results live in the [guide](first-campaign-acceptance.md) and the [checklist](p15-c22-s04-checklist.md).

## 1. Session

| Item | Value |
|---|---|
| Performer | Not yet recorded |
| Actual start (date, time, zone) | Not yet recorded |
| Candidate | C22-RC45 `a127b03d83161df8ebde31a79dcbdc3cc6e516e8`, as printed by `start-walkthrough.ps1` |
| Database | `dnd_ai` on `127.0.0.1:5432`, accounts only at the start |
| Portal and API | `http://localhost:5183`, `127.0.0.1:8011` |
| Operating system | Windows 11 Home 10.0.26300 (read by the agent) |
| Chrome | 159.0.8154.58 installed (read by the agent; performer to confirm in `chrome://version`) |
| Screen reader and version | Not yet recorded |
| Display size and scaling | Not yet recorded |
| Reduce motion setting | Not yet recorded |

Guide addresses that say `127.0.0.1:5174` or `8001` are replaced by the portal and API above. Use `localhost`, not `127.0.0.1`, for the portal.

## 2. Itinerary

| Block | Content | Guide | Added checks |
|---|---|---|---|
| 1 | Sign-in, accounts, roles, empty instance | A, B | H-KB-01, H-ZM-01, H-SR-12 |
| 2 | World, timelines, calendar, world access | C, D | World canon page |
| 3 | Campaign, members, roles, times, clock | E | H-KB-02, H-DLG-03, H-ZM-02 |
| 4 | Places, organizations, NPC | F | H-KB-03, H-DLG-02, H-SR-02 to H-SR-04 |
| 5 | Characters, player links, builds, parties, relationships | G | H-KB-07, H-DLG-01 |
| 6 | Sessions, quest, Knowledge, dungeon, items, encounter, sources | H | H-KB-04, H-KB-06, H-KB-08 |
| 7 | Run and wrap up Session 1 | I | H-KB-05, H-DLG-04, H-RUN, H-VP-01 |
| 8 | Player views, preview, revisions, review, privacy, denials | J | H-KB-11, H-SR-07 to H-SR-09, H-VP-02 |
| 9 | Corrections, archive and restore, branching, stale writes, claim grants | K | H-SR-05 |
| 10 | Control, controller actions, campaign isolation, rediscovery | L | H-KB-09, H-KB-10, H-SR-10, H-VP-03 |
| 11 | Read recovery, startup preference, world filter (simulated client failures) | M | none |
| 12 | Account page, account creation and recovery, access groups, effective access, reveal authority, invitation revocation, World Viewer, remaining layout and speech checks | [companion](companion-scenarios.md) | H-SR-01, H-SR-11, H-VP-04, H-KB-12, H-KB-13, H-ZM-03 to H-ZM-08, H-HOV-01 |

**Not through the portal:** control assignment, assign-control delegation, controller player profile, authoring delegation, build scope, player-character portrayal and claim-target grants are API-only. Resource tracking is an internal administrative command.

**Outside this run:** AI "Ask", Discord and Foundry are switched off. TC-56 needs a separate clean installation.

## 3. Results

Evidence kinds are kept apart: **Human** (performer's own observation), **API** (request made for setup) and **DB** (read-only corroboration). Anything not listed here is Unexecuted.

| Time | Step | Persona | Kind | Result | Observation and new addresses |
|---|---|---|---|---|---|

## 4. Findings

No step-level result has been recorded in §3. The owner reported seven findings from the walkthrough on 2026-12-30; they are logged as F-C22-062 to F-C22-068 in [validation record §3.26](p15-c22-validation-record.md#326-owner-reported-walkthrough-findings-and-their-routing-opus-2026-12-30) and planned in the [C24 plan](p15-c24-walkthrough-followups-plan.md). Record any step results, with times and personas, in §3.
