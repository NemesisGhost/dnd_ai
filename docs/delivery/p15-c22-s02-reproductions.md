# P15-C22-S02 targeted reproductions

**P15-C22-S02-T03 (Sonnet, 2026-12-12)** under the [C22 plan](p15-c22-release-verification-plan.md#c22-s02). Written for: the S02 slice reviewer and the owner.

Four register reports were reproduced in a real browser. Nothing here is an acceptance, a human check or an accessibility result.

## 1. Environment

| Item | Value |
|---|---|
| Candidate | C22-RC3 (`225c1fb971c4873243faa37686b32d21c8f5fa38`); the checkout was at `62dc92a3`, which adds a test-only commit |
| Host, browser | Windows 11; installed Google Chrome 159.0.8154.58, headless, driven by `playwright-core` |
| Portal | production build (`npm run build`), served by `vite preview` on 127.0.0.1:5183, proxying to the API |
| API | uvicorn on 127.0.0.1:8011, started from a directory with no `.env` |
| Database | task-owned PostgreSQL 18.4 cluster (UTF8, loopback 55432), fresh database at revision 166 |
| Fixtures | `scripts/setup_phase13c_dev_data.py` and `scripts/setup_phase15_world_content.py` (substitute for the guide's journey data, DR-8) |
| Personas | GM: a bootstrapped administrator holding Campaign Owner and GM. Player: `phase13e.player_a`, owner of Character A |
| Artifacts | `C:\Users\nemes\dnd_ai_evidence_20261212\c22-s02\t03\` (scripts and screenshots; outside the repository) |

## 2. Event overview (V-EVT-02, event-overview)

| Route | GM | Player |
|---|---|---|
| Campaign Home, Recent events (every tile selected) | 12 tiles; each detail shows title, time and text, or "No event description is available." | 11 tiles; same. No GM-only draft event or GM details paragraph |
| World event page, `/app/<C>/world/event/<id>` | title, kind, "What happened", time; "Details: Not recorded" where there is none | same; the other character's name is not shown in the join event |
| Event record page, `/app/<C>/events/<id>` | title, status, time and "What it changed" | "You do not have permission to view this event." (403) |

**Result: the reported blank overview was not reproduced** on any of the three routes. No console error for the GM. The player's event record page also requests the correction preview, which answers 403 like the read.

## 3. Home event tile and detail (V-EVT-03, event-case)

- The member sees the summary only; the GM's second details paragraph and the draft event are absent for the member.
- "Item awarded", "Item transferred" and "Condition applied" tiles name no subject. Their payload has `family: "other"`, no subject and no relations. The seed script writes these events without effects, so this does not show what a real item or condition command produces.
- **Not exercised here:** correction history, and the explanation of an event produced by a real command.

## 4. Timeline placeholder hover (V-REL-05, hover-case)

The report ([2026-11-11 review, I01](review-2026-11-11.md)) is about the context panel's selects. Probed on Campaign Home and Worlds, light and dark colour schemes, all four selects.

- Hovering a closed select changed none of text colour, background, border, cursor, opacity or outline, enabled or disabled.
- Disabled selects show `not-allowed` and 0.7 opacity and are not focusable; enabled ones are focusable.
- **Not observable:** hovering the disabled "No selection" option in the open list. The operating system draws that list and the headless tool cannot capture it.

**Result: not reproduced for the closed control; the open list is unexecuted** and needs a person (S04). Disposition stays with the owner ([F-C22-006](p15-c22-validation-record.md#31-ambiguities)).

## 5. GM quest-party availability (V-REL-06, quest-party)

| Surface | GM, with or without a character perspective | Player |
|---|---|---|
| Quest list | every quest with its campaign-wide status; no party selector | "Party" selector with The Lantern-Bearers; only that party's and campaign-wide quests with a status |
| Quest progress | "Everyone", The Ashen Vigil and The Lantern-Bearers, each selectable | no progress control |

**Observed:** the GM's party choice is on the quest's progress section and lists both parties associated with the campaign; the list has none. No accepted source states what the list should offer ([F-C22-007](p15-c22-validation-record.md#31-ambiguities)). **Owner disposition needed.**

## 6. Run Session log (V-REL-08, run-log)

Session 3 was started from the Run page; both log fields were filled without saving.

| Action | Entry and GM notes | Focus |
|---|---|---|
| Wrap up, Run session, Prepare, Participants and back | kept | page heading after a stage change; the section link after a section change |
| Travel section and back (1280 and 390 px) | kept | page heading |
| 390 px and 640×450 (a stand-in for 200% zoom, not browser zoom) | kept; no horizontal overflow | — |
| Sidebar **Quests**, then Back | **lost, with no prompt** ([F-C22-022](p15-c22-validation-record.md#f-c22-022)) | — |
| Player opens the run route | read-only refusal: "You do not have permission to run sessions in this campaign." | — |

**Not exercised:** the explicit "Advance or correct time" action, which was not shown in this fixture state.

**Result: unsaved input survives section and stage changes.** The handoff and leave behavior have no accepted rule ([F-C22-008](p15-c22-validation-record.md#31-ambiguities)).
