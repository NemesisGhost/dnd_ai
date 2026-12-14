# P15-C22-S04: scripted accessibility and viewport evidence

**Written by S04-T01 ([plan](p15-c22-release-verification-plan.md#c22-s04-t01)).** Written for: the S04 reviewer and the person who performs [S04-T02](p15-c22-release-verification-plan.md#c22-s04-t02).

Everything here is **scripted** evidence. It is not evidence of browser zoom, a physical key or mouse action, spoken output, or human usability ([plan §8.1](p15-c22-release-verification-plan.md#8-browser-persona-and-accessibility-plan)). Those checks are Unexecuted in the [human checklist](p15-c22-s04-checklist.md).

## 1. Environment

| Item | Value |
|---|---|
| Candidates | First pass: C22-RC32 `7cacbd4dc81ef2114e868d31c1d02937219158f5`. Final pass, all scripts rerun: C22-RC36 `09249ea6eeb64373ec4f7a9c0d925f8a2509cb45` |
| Build | Clean `git archive` export, `uv sync --locked`, `npm ci`, production build served by `vite preview` on 5183 |
| API | `uvicorn` in local mode on 127.0.0.1:8011, no `.env` in the export |
| Database | `dnd_ai_s04`, a copy of the S02-T38 disposable database on a task-owned PostgreSQL 18 cluster (127.0.0.1:55432) |
| Setup added for S04 | One scheduled session (API, as the GM); one tracked Ki resource for Mara Voss (internal command `track_character_resource`; no route exists, OD-C18-1(a)); one condition, Blinded, designated player-manageable (API, as the GM) |
| Browser | Chrome 159.0.8154.58, headless, driven by `playwright-core`; Windows 11 build 26300 |
| Personas | signed out; GM `ak.gm`; PLAYER-A `player_a`; OBSERVER `observer`; ADMIN `ak.admin`. `ak.gm` and `ak.admin` stand in for the guide's GM and ADMIN, as in S02 (DR-8, D-12). No result for one persona was taken with another |

## 2. Method

- **Viewport widths** (window resizing at 100%, height 800 to 900): 320, 390, 1280 and 2560 on every page, plus 360, 768 and 1920 on the four Knowledge pages. Each load records page-level horizontal overflow, clipped or ellipsized text, controls outside the window, scrolling boxes, headings, where focus is, and page errors.
- **Keyboard**: synthetic Tab to every focusable control, checking a visible focus style and that the control is in view; then synthetic Enter on links and Enter and Space on buttons. A capture listener cancelled each click before the application saw it, and every non-`GET` request was aborted.
- **Dialogs**: opened with Enter; Tab path; synthetic Escape; synthetic click outside the dialog.
- **Journeys**: Run page sections and stages with a typed draft; Knowledge list, claim and return by Back and by the breadcrumb; the controller controls' accessible names; section changes on every staged page.

No script made a domain write. Sign-ins created sessions.

## 3. Results

### 3.1 First pass, C22-RC32

| Check | Result |
|---|---|
| 1424 page loads | No failed load, page error, missing `h1`, stuck loading state or clipped text. **Page-level horizontal scroll** on the Access and Invitations pages at 320 px (+97) and 390 px (+27) for all four signed-in personas, with the Reveal authority tab off screen at 320. A probe confirmed the same on all four Access tabs: [F-C22-047](p15-c22-validation-record.md#f-c22-047) |
| Keyboard reachability and activation (GM and PLAYER-A at 1280 and 390) | 6188 of 6188 controls reached; no activation failure |
| Dialogs | Cancelling the organization **Archive** confirmation left focus on the page body: [F-C22-048](p15-c22-validation-record.md#f-c22-048) |
| Knowledge return | PLAYER-A by the breadcrumb: focus left on the page body at 1280 and 390; Back restored it: [F-C22-049](p15-c22-validation-record.md#f-c22-049) |
| Run page section and stage changes | Focus on the page `h1`, not the section heading, at every size: [F-C22-050](p15-c22-validation-record.md#f-c22-050) |

### 3.2 Final pass, C22-RC36

| Check | Result |
|---|---|
| Page loads | 1424: signed out, GM, PLAYER-A, OBSERVER, ADMIN. **No page-level horizontal scroll**, clipped text, control outside the window, failed load or page error |
| Scrolling boxes | Data tables only, on the account, character, characters list, party, platform accounts, session, sessions and world sharing pages. TC-55 allows a table to scroll in its own box |
| Keyboard reachability | 6196 of 6196: GM 2389 at 1280 and 1293 at 390; PLAYER-A 1675 and 839 |
| Activation events | 2415 buttons answered Enter and Space, 2699 links answered Enter; no failure. No write request left the browser |
| Focus indicator | One control reported without one: the calendar-picker button inside the date and time input on New session. A screenshot shows Chrome's own ring on it; not a finding |
| Access tabs | 64 loads (four personas, four tabs, 320, 390, 1280, 2560): no overflow, no tab off screen |
| Confirmation dialogs (destructive and unsaved input, 1280 and 390) | Native modal, labelled and described; focus on Cancel or Keep editing; Escape closes; focus returns to **More** or to the link that was chosen |
| Menu actions **Archive** and **Delete draft**, by Escape and by the Cancel button | Focus returns to **More** (8 of 8) |
| Form and picker dialogs (world time, 1280 and 390) | Focus on the first field; Tab stays inside; Escape closes and focus returns to the opening button |
| Tab inside a confirmation | The cycle passes through one browser step (focus on the document). No control behind the dialog received focus |
| Synthetic click outside a dialog | The form, the picker and the unsaved-input confirmation (1280) stayed open. Not scripted for the destructive confirmation. No accepted source says what a backdrop click must do |
| Run page, 1280x900, 390x800, 320x800 and 640x450 | Each stage or section change leaves focus on that section's heading, in view; no horizontal scroll; the typed log entry is kept |
| Knowledge return | 8 of 8 (GM and PLAYER-A, 1280 and 390, Back and breadcrumb) restore focus to the opened claim's link |
| Staged pages' section changes | Run, claim, organization and quest pages focus the section heading; the character page focuses its content heading, as designed |
| Controller controls (PLAYER-A, 320, 390, 1280) | No horizontal scroll; every field and button has a name (for example **Spend Ki Point**, **Amount of Ki Point**) |

### 3.3 Observations that are not findings

- **Arrival focus on direct load.** As GM, 18 list and reader pages leave focus on the body (Campaign Home, sessions, quests, Knowledge and member preview, characters, inventory, the world browser and event reader, Access, Invitations, settings, account, campaigns, home), and PLAYER-A's claim page does so after following its card. The arrival rule read for this task sits under the portal's authoring patterns, so this is left for the human check (H-SR-01, H-SR-08).
- **An aborted immediate action.** With the request of **Submit for review** aborted by the script, focus was on the body. The action has no dialog, and the script's abort is not a normal server answer (H-KB-08).
- **Slow "network idle" on four refusal pages** in the first pass: the browser did not report a refused `GET` as finished, while the API answered the same requests at once and the pages showed their final refusal. A measurement artifact.

## 4. Artifacts

`C:\Users\nemes\dnd_ai_evidence_20261212\c22-s04\`: `scripts\` (the probes), `out\` (final results and screenshots), `out\rc32\` and `out\rc35\` (earlier results, kept as produced), `logs\`, and `handoff\` (the human session's start and stop scripts, data dump and private account list). The first RC32 journey output survives only as its console log (`out\rc32\journeys-rc32.log`): a rerun overwrote the JSON file.

## 5. Page addresses

The paths the scripts loaded, with this data, under `http://localhost:5183`. `{C}` is `/app/c2ec223f-af99-4b5a-a657-8711d9b0e826`; `{W}` is `/worlds/18ee2994-6a4a-463e-b4e7-80108907e64e`.

| Ledger row | Page | Path |
|---|---|---|
| AX-01 | calendar-new | `{W}/calendars/new` |
| AX-02 | world-times | `{C}/world-times` |
| AX-02/38 | campaign-home | `{C}/home` |
| AX-03 | location-new | `{C}/world/location/new` |
| AX-03 | location-edit | `{C}/world/location/39dc8afe-09de-4631-8303-b8add5b44319/edit` |
| AX-04 | organization-new | `{C}/world/organization/new` |
| AX-04 | organization-edit | `{C}/world/organization/fccb38c1-d242-41c7-b360-21781036cf0c/edit` |
| AX-04 | religion-new | `{C}/world/religion/new` |
| AX-04 | religion-edit | `{C}/world/religion/1de1c682-e021-43f3-9819-c5618b34e8e8/edit` |
| AX-05 | npc-new | `{C}/characters/npc/new` |
| AX-05 | pc-new | `{C}/characters/pc/new` |
| AX-05 | character-edit | `{C}/characters/d132b489-19bd-4f9c-a33e-2f0105a1d2b0/edit` |
| AX-06 | builds | `{C}/characters/d132b489-19bd-4f9c-a33e-2f0105a1d2b0/builds` |
| AX-06 | build-new | `{C}/characters/d132b489-19bd-4f9c-a33e-2f0105a1d2b0/builds/new` |
| AX-07 | portrayal | `{C}/characters/6f47bfd2-3ad0-4dfe-8eab-0a97b896cb1a/portrayal` |
| AX-07 | npc-world-page | `{C}/world/character/6f47bfd2-3ad0-4dfe-8eab-0a97b896cb1a` |
| AX-08 | parties | `{C}/parties` |
| AX-08 | party | `{C}/parties/4cab4054-8010-4f96-98dd-55bf7b40c1ce` |
| AX-08 | party-edit | `{C}/parties/4cab4054-8010-4f96-98dd-55bf7b40c1ce/edit` |
| AX-09 | session-new | `{C}/sessions/new` |
| AX-09 | sessions | `{C}/sessions` |
| AX-09/28 | session-completed | `{C}/sessions/1bc41ebc-1629-4186-a765-6d4557393e3b` |
| AX-10 | run-scheduled | `{C}/sessions/ecba034b-1a03-4fef-9f73-9dd8744061ec/run` |
| AX-10 | run-in-progress | `{C}/sessions/cc621948-2cf8-4618-8202-af5340e743e9/run` |
| AX-10 | run-completed | `{C}/sessions/1bc41ebc-1629-4186-a765-6d4557393e3b/run` |
| AX-10 | run-travel | `{C}/sessions/cc621948-2cf8-4618-8202-af5340e743e9/run?section=travel` |
| AX-11 | event-new | `{C}/events/new` |
| AX-11 | event | `{C}/events/3ba3368e-0201-419c-9a35-3e99e8203ffa` |
| AX-12 | quests | `{C}/quests` |
| AX-12 | quest-new | `{C}/quests/new` |
| AX-12 | quest | `{C}/quests/6c724a63-aad6-4f4a-bef2-9f95e13f24a7` |
| AX-12 | quest-progress | `{C}/quests/6c724a63-aad6-4f4a-bef2-9f95e13f24a7/progress` |
| AX-13 | claim-new | `{C}/knowledge/new` |
| AX-13 | claim | `{C}/knowledge/43650bda-7153-48e0-b1f5-72f1f2499736` |
| AX-14 | dungeon-new | `{C}/world/dungeon/new` |
| AX-14 | dungeon-areas | `{C}/world/location/eb376ce7-062a-4880-9048-cac316ea8ae9?section=areas` |
| AX-14 | dungeon-connections | `{C}/world/location/eb376ce7-062a-4880-9048-cac316ea8ae9?section=connections` |
| AX-14 | area-contents | `{C}/world/location/6d967e01-7185-45d2-a988-a84c8ebab624?section=contents` |
| AX-14 | area-now | `{C}/world/location/6d967e01-7185-45d2-a988-a84c8ebab624?section=area-now` |
| AX-14 | dungeon-edit | `{C}/world/dungeon/eb376ce7-062a-4880-9048-cac316ea8ae9/edit` |
| AX-14 | area-edit | `{C}/world/dungeon/eb376ce7-062a-4880-9048-cac316ea8ae9/areas/6d967e01-7185-45d2-a988-a84c8ebab624/edit` |
| AX-15 | settlement-page | `{C}/world/location/56760d5b-5537-4101-aee7-1d95910a77e9` |
| AX-15 | religion-page | `{C}/world/religion/1de1c682-e021-43f3-9819-c5618b34e8e8` |
| AX-16/23 | organization-page | `{C}/world/organization/fccb38c1-d242-41c7-b360-21781036cf0c` |
| AX-17 | item-definitions | `{C}/item-definitions` |
| AX-17 | item-definition-new | `{C}/item-definitions/new` |
| AX-17 | item-definition | `{C}/item-definitions/d995954e-d674-4a82-9de3-269fd24cddd9` |
| AX-18 | items | `{C}/items` |
| AX-18 | item-new | `{C}/items/new` |
| AX-18 | item-edit | `{C}/items/90f4d88c-edf3-4242-8f61-43483d841bf4/edit` |
| AX-18 | item-world-page | `{C}/world/item/90f4d88c-edf3-4242-8f61-43483d841bf4` |
| AX-18 | inventory | `{C}/characters/d132b489-19bd-4f9c-a33e-2f0105a1d2b0/inventory` |
| AX-19 | encounter-new | `{C}/sessions/cc621948-2cf8-4618-8202-af5340e743e9/encounters/new` |
| AX-19 | encounter | `{C}/sessions/1bc41ebc-1629-4186-a765-6d4557393e3b/encounters/96645130-0d0a-4572-8a7f-a2d58337abf2` |
| AX-20 | provenance | `{C}/world/character/6f47bfd2-3ad0-4dfe-8eab-0a97b896cb1a/provenance` |
| AX-21 | review | `{C}/review` |
| AX-22 | history | `{C}/world/character/6f47bfd2-3ad0-4dfe-8eab-0a97b896cb1a/history` |
| AX-25 | world-sharing | `{W}/sharing` |
| AX-26 | platform-accounts | `/platform/accounts` |
| AX-26 | platform-account-new | `/platform/accounts/new` |
| AX-27 | character-mara | `{C}/characters/d132b489-19bd-4f9c-a33e-2f0105a1d2b0` |
| AX-27 | characters | `{C}/characters` |
| AX-27 | characters-all | `{C}/characters/all` |
| AX-27 | public-profile | `{C}/characters/d132b489-19bd-4f9c-a33e-2f0105a1d2b0/public-profile` |
| AX-29 | knowledge | `{C}/knowledge` |
| AX-30 | event-world-page | `{C}/world/event/3ba3368e-0201-419c-9a35-3e99e8203ffa` |
| AX-32 | member-preview | `{C}/knowledge/member-preview` |
| AX-33 | worlds | `/worlds` |
| AX-33 | world | `{W}` |
| AX-33 | world-edit | `{W}/edit` |
| AX-33 | timelines | `{W}/timelines` |
| AX-33 | timeline | `{W}/timelines/1a1a6efc-8372-4da6-84d7-c254ce00a1b7` |
| AX-33 | world-canon | `{W}/canon` |
| AX-33 | world-new | `/worlds/new` |
| AX-34 | world-browse | `{C}/world` |
| AX-36 | access | `{C}/access` |
| AX-36 | invitations | `{C}/access/invitations` |
| AX-37 | campaign-settings | `{C}/settings` |
| AX-37 | user-settings | `/settings` |
| AX-37 | player-conditions | `{C}/player-conditions` |
| AX-39 | account | `/account` |
| AX-39 | campaigns | `/campaigns` |
| AX-39 | campaign-new | `/campaigns/new` |
| AX-39 | home | `/home` |
| AX-39 | login | `/login` |
| AX-39 | activate | `/activate` |
| AX-39 | reset-password | `/reset-password` |
| AX-39 | invitation-accept | `/campaign-invitations/accept` |
| AX-40 | not-found | `/no-such-page` |
