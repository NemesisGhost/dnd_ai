# P15-C22-S04: human and assistive-technology checklist

**Prepared by S04-T01 ([plan](p15-c22-release-verification-plan.md#c22-s04-t01)).** Written for: the person who performs [S04-T02](p15-c22-release-verification-plan.md#c22-s04-t02) and the S04 reviewer.

**Every check below is Unexecuted.** No scripted result fills a row here. The owner has put this session last, after all other release work (2026-12-13); that does not waive it. No performer or time is named yet (Q-5). If a later correction creates a new candidate, check the SHA below against the reconciliation before starting.

Candidate **C22-RC45** `a127b03d83161df8ebde31a79dcbdc3cc6e516e8` (changed from RC36 on 2026-12-14; the start script builds it and prints it). The scripted probes were rerun at RC45 with the same results, on the earlier fixture data. The scripted measurements that prepared this session are in [S04 scripted evidence](p15-c22-s04-scripted.md). Four corrections came out of them (F-C22-047 to F-C22-050); the rows that cover them are marked, and a scripted pass does not fill them. Corrections after RC36 (F-C22-051 to 058 and 060) mostly add on-screen and announced statements after a saved change that could not be re-read, and one Worlds filter announcement; how they sound is not verified.

## 1. Session record (fill in first)

| Item | Value |
|---|---|
| Performer | |
| Date and start time | |
| Candidate and SHA shown by the start script | |
| Operating system and build | |
| Chrome version (`chrome://version`) | |
| Screen reader and version | |
| Display size and Windows display scaling | |
| Operating system "reduce motion" setting | |
| Evidence folder | `C:\Users\nemes\dnd_ai_evidence_20261212\c22-s04\human\` |

For every check record **Pass**, **Fail**, **Blocked** or **Unexecuted**, with the browser window size and zoom level used. A check that cannot be performed stays Blocked or Unexecuted with its reason. Screenshots and notes must show no password, link or token.

## 2. Setup

**Starting data changed on 2026-12-14 (owner direction).** The session starts with the existing accounts and no world or campaign content. It no longer uses the S04 fixture data, its `ak.*` logins or `start-s04.ps1`. The database is the one `DATABASE_URL` in the checkout's `.env` names; how it was reset is recorded in `C:\Users\nemes\dnd_ai_evidence_20261212\walkthrough\RESET-RECORD.md`.

1. Requirements: PostgreSQL 18 (running, with that database), `uv`, Node with `npm`, `git`, Chrome, and NVDA or Narrator.
2. In PowerShell run `C:\Users\nemes\dnd_ai_evidence_20261212\walkthrough\start-walkthrough.ps1`. It builds the candidate in `%TEMP%\walkthrough-human` and starts the API on 8011 and the portal on 5183. It seeds nothing and uses neither port 8000 nor 5173.
3. Open `http://localhost:5183`. Sign in with your own account passwords. Use a separate browser profile or private window per persona.
4. After the session run `stop-walkthrough.ps1` from the same folder. The content you created stays in the database.

| Persona here | Login | Guide persona |
|---|---|---|
| ADMIN | `admin` | ADMIN (platform administrator, world and campaign owner) |
| GM | `gm` | GM (campaign GM, not a system GM) |
| PLAYER-A | `player_a` | Player A; controls Mara Voss |
| OBSERVER | `observer` | Campaign observer |

### 2.1 Create the content first

Follow the [guide](first-campaign-acceptance.md). Creating content is not a check in this list. Do the steps a row needs before that row; a row whose content cannot be created stays **Blocked**.

| Content | Guide task | How | Rows that need it |
|---|---|---|---|
| World, timeline, calendar, access | C1 to C3, D1, D2 | Portal | All campaign rows |
| Campaign, members and roles, world times | E2, E4, E6 | Portal | All campaign rows |
| Places and organization | F1, F3 | Portal | H-KB-07, H-DLG-01 |
| Characters, player link, starting state | G1 to G3 | Portal | Mara's rows |
| Claims, publication, reveal | H4, I6 | Portal | H-KB-11, H-SR-07 to H-SR-09 |
| Sessions, one of them in progress | H1, I1 | Portal | H-VP-01, H-KB-05, H-RUN |
| Tide Charm, awarded to Mara | H7, H8, I8 | Portal | H-KB-10 |
| One player-manageable condition | L8 | Portal (GM) | Apply and Remove in H-KB-09 |
| Player A controls Mara | L1 | **API only; no portal screen** | H-KB-09, H-KB-10, H-SR-10 |
| A tracked resource on Mara | none | **Internal command `track_character_resource` only; no screen or route** | Spend and Recover in H-KB-09, H-SR-10; otherwise **Blocked** |

Record who did any API or command step; do not report it as done through the portal. A pager (H-VP-02) appears only with enough claims; record it as not shown if it does not.

### 2.2 Page addresses

Copy each identifier from the address bar once the record exists.

| Placeholder | Record | Value |
|---|---|---|
| `<C>` | `http://localhost:5183/app/<campaign id>` | |
| `<S>` | The in-progress session's id | |
| `<ORG>` | The organization's id (Hollowmere Council) | |
| `<MARA>` | Mara Voss's character id | |

Perform the sections in order; section 7 must follow section 6.

## 3. Viewport spot checks (H-VP)

Source: [guide §5](first-campaign-acceptance.md#5-browser-tools-and-evidence); plan §8.3 "Viewports". Widths were measured by script; spot-check by eye at 100% zoom. Expected: no horizontal page scroll (a table may scroll in its own box), nothing cut off or overlapping, forms usable.

| ID | Persona | Page | Window widths | Look at | Result | Notes |
|---|---|---|---|---|---|---|
| H-VP-01 | GM | `<C>/sessions/<S>/run` | 390, 1280, 2560 | Stage and section menus, clock bar, log form | Unexecuted | |
| H-VP-02 | PLAYER-A | `<C>/knowledge` | 360, 390, 768, 1280, 1920, 2560 | Cards, filters, pager | Unexecuted | |
| H-VP-03 | PLAYER-A | `<C>/characters/<MARA>` | 390, 1280 | Sheet and controller controls | Unexecuted | |
| H-VP-04 | ADMIN | `http://localhost:5183/platform/accounts` | 390, 1280 | Account rows and their actions | Unexecuted | |

## 4. Keyboard activation (H-KB; record B20)

Source: [b20](work-register.md#b20), [ax](work-register.md#ax); plan §8.3; [portal behavior](../reference/portal-behavior.md), "Focus and announcements". No mouse. For each action: Tab to it, confirm the focus ring is visible, activate with **Enter**; repeat the setup and activate with **Space**. Record what happened and where focus landed.

Expected: a button acts on Enter and on Space. A link acts on Enter; Space on a link scrolls the page in every browser and is not a failure, so record it. After a save that moves to another page, focus is on that page's heading and the result is announced once. Focus never drops to the top of the page without a heading.

| ID | Persona | Page | Actions | Enter | Space | Focus after | Result |
|---|---|---|---|---|---|---|---|
| H-KB-01 | signed out | `/login` | **Sign In** | Unexecuted | | | |
| H-KB-02 | GM | `<C>/world-times` | **Record a time**; then the dialog's save button | Unexecuted | | | |
| H-KB-03 | GM | `<C>/world/location/new` | **Create** with a name filled; repeat with the name empty (error expected, focus stays usable) | Unexecuted | | | |
| H-KB-04 | GM | `<C>/sessions/new` | Save the new session | Unexecuted | | | |
| H-KB-05 | GM | `<C>/sessions/<S>/run?section=log` | Add the log entry; **Record a new time**; a section link; a stage link | Unexecuted | | | |
| H-KB-06 | GM | `<C>/knowledge/new` | Save a draft claim | Unexecuted | | | |
| H-KB-07 | GM | `<C>/world/organization/<ORG>?section=publication` | A section link; open **More**, choose **Archive**, then **Cancel**: focus returns to **More** (F-C22-048) | Unexecuted | | | |
| H-KB-08 | GM | `<C>/review` | One claim's or record's review action | Unexecuted | | | |
| H-KB-09 | PLAYER-A | Mara's page (H-VP-03) | **Damage**, **Heal**, **Set temporary hit points**, **Spend**, **Recover**, **Apply condition**, **Remove** | Unexecuted | | | |
| H-KB-10 | PLAYER-A | Mara's **Inventory** section | **Attune**, **End attunement**, **Equip**, **Unequip** for Tide Charm | Unexecuted | | | |
| H-KB-11 | PLAYER-A | `<C>/knowledge` | Change **View**; open a claim; use the breadcrumb back: focus returns to that claim's link (F-C22-049) | Unexecuted | | | |
| H-KB-12 | ADMIN | `http://localhost:5183/platform/accounts` | **Create account** (the link), then the create button | Unexecuted | | | |
| H-KB-13 | GM | any page | Sidebar **collapse/expand**; a split control's two targets; the user menu (opens with focus on its first item; leaving closes it) | Unexecuted | | | |

In H-KB-09 and H-KB-10 the expected announcement states the server's result, for example "Hit points … of …." or "Attuned to Tide Charm.", and the controls are held until the character or inventory has been read again ([portal behavior](../reference/portal-behavior.md), controller paragraphs).

## 5. Escape and backdrop (H-DLG; record B9)

Source: [b9](work-register.md#b9); plan §8.3; [portal behavior](../reference/portal-behavior.md), "Confirmation". For each dialog: open it from the keyboard; note where focus is; press the **physical** Escape key; note whether it closed and where focus is. Reopen; click the dimmed area outside the dialog with the mouse; note again. Record the two separately.

Expected for Escape: the dialog closes, nothing is written, focus returns to the control that opened it. For a confirmation, initial focus is on **Cancel**. No accepted source says whether a backdrop click closes a dialog, so record what happens; a write or lost input without a question is a failure.

| ID | Family | Persona and page | Open with | Focus on open | Escape: closes / focus | Backdrop: closes / focus | Result |
|---|---|---|---|---|---|---|---|
| H-DLG-01 | Confirmation (destructive) | GM, organization page, Publication section (H-KB-07) | **More**, then **Archive**; focus should return to **More** (F-C22-048) | | Unexecuted | Unexecuted | |
| H-DLG-02 | Confirmation (unsaved input) | GM, `<C>/world/location/new` | Type a name, then sidebar **Quests** | | Unexecuted | Unexecuted | |
| H-DLG-03 | Form | GM, `<C>/world-times` | **Record a time** (type in a field before the backdrop click) | | Unexecuted | Unexecuted | |
| H-DLG-04 | Picker | GM, run page log (H-KB-05) | **Record a new time** | | Unexecuted | Unexecuted | |

## 6. Actual zoom and the Run page (H-ZM, record B16; H-RUN, F-C22-008)

Source: [b16](work-register.md#b16); plan §8.3; decision D-11b (plan §6.7); [guide H2](first-campaign-acceptance.md). Use Chrome's own zoom (Ctrl and +), not window resizing. Start with a maximized window and note its width: at 1280 CSS px, 400% equals a 320 px viewport.

Expected: content reflows with no horizontal page scroll (a table may scroll in its own box); headings and the focused control stay visible; nothing is cut off or overlapped, including by sticky bars.

| ID | Persona and page | 200% | 400% | 320 px window at 100% | Result and notes |
|---|---|---|---|---|---|
| H-ZM-01 | `/login` | Unexecuted | Unexecuted | Unexecuted | |
| H-ZM-02 | GM, Campaign Home and `<C>/world-times` | Unexecuted | Unexecuted | Unexecuted | |
| H-ZM-03 | GM, `<C>/knowledge/new` and one claim page | Unexecuted | Unexecuted | Unexecuted | |
| H-ZM-04 | PLAYER-A, `<C>/knowledge` | Unexecuted | Unexecuted | Unexecuted | |
| H-ZM-05 | PLAYER-A, Mara's page and Inventory | Unexecuted | Unexecuted | Unexecuted | |
| H-ZM-06 | ADMIN, `/platform/accounts` | Unexecuted | Unexecuted | Unexecuted | |
| H-ZM-07 | One open dialog from section 5 | Unexecuted | Unexecuted | Unexecuted | |
| H-ZM-08 | GM, the four Access tabs (`<C>/access`), F-C22-047 | Unexecuted | Unexecuted | Unexecuted | |

Run page, GM, the in-progress session (H-KB-05). Keyboard only. Perform each step at 100%, 200% and 400%.

| ID | Steps | Expected | 100% | 200% | 400% |
|---|---|---|---|---|---|
| H-RUN-01 | Type a log entry and GM notes. Choose **Prepare**, then **Run session**, then **Wrap up** | After a stage change, focus is on the heading of the section shown (F-C22-050); typed text is still there on return; no write | Unexecuted | | |
| H-RUN-02 | Move between sections, including **Travel**, with the section menu | After a section change, focus is on that section's heading (F-C22-050); one section shows; text is kept | Unexecuted | | |
| H-RUN-03 | Scroll a long section, change section, and Tab onward | The new section is reachable and visible; focus is never off screen or behind a bar | Unexecuted | | |
| H-RUN-04 | With text typed, choose sidebar **Quests** | It asks before leaving; **Cancel** keeps the text | Unexecuted | | |
| H-RUN-05 | Judge the handoff as a GM running a session | Say whether anything about the order, focus or layout got in the way | Unexecuted | | |

## 7. Context-select hover (H-HOV, F-C22-006)

Do this after section 6. Source: [hover-case](work-register.md#hover-case); plan §7.2. No accepted text states how the open list should look, so record what you see and whether you consider it a fault. The finding closes as not reproduced if you see none; otherwise the owner decides.

| ID | Persona and page | Steps | Record | Result |
|---|---|---|---|---|
| H-HOV-01 | GM, Campaign Home, context panel | Open each select (world, timeline, campaign, perspective). Move the pointer over the disabled **No selection** option and over enabled options, where present | Operating system, theme, which select, focus, enabled or disabled, what changed on hover | Unexecuted |

## 8. Screen reader (H-SR; ax, TC-55)

Source: [ax](work-register.md#ax); plan §8.3; [companion TC-55](companion-scenarios.md#6-tc-55--responsive-keyboard-screen-reader-zoom-and-reduced-motion-pass). Run NVDA (preferred) or Narrator.

**Recording speech.** NVDA: open **Tools, Speech viewer** before the check and paste the relevant lines into your notes. Narrator: write down what is said as you hear it, or record the audio. Quote the words; "announced correctly" alone is not a record. Note the reader, its version, and browse or focus mode.

| ID | Persona and action | Expected speech (content, not exact wording) | Quoted speech | Result |
|---|---|---|---|---|
| H-SR-01 | GM, open Campaign Home, Knowledge, a claim, the run page | Page title and one level-1 heading match the page; heading list and landmarks (navigation, main) make sense | | Unexecuted |
| H-SR-02 | GM, `<C>/world/location/new`: move through fields, submit empty | Each field has a name and hint; the error is spoken and tied to its field | | Unexecuted |
| H-SR-03 | GM, save a location | The success message is spoken once, after the destination page | | Unexecuted |
| H-SR-04 | GM, the same location edited in two windows; save the older one | The refusal is spoken, the typed input remains, and the recovery control is named | | Unexecuted |
| H-SR-05 | GM, stop the API (close its process from `%TEMP%\walkthrough-human\pids`, first line), then save | It says the change may not have been saved and offers Retry. Restart with stop and start afterwards | | Unexecuted |
| H-SR-06 | GM, confirmation H-DLG-01 and form H-DLG-03 | Dialog name and description, then the focused control | | Unexecuted |
| H-SR-07 | PLAYER-A, Knowledge filters: View, search, public lore, party | Each filter has a name and state; result changes are conveyed; the unpublished or archived filters are absent for a player | | Unexecuted |
| H-SR-08 | PLAYER-A, open a claim and go back with the breadcrumb, then again with Back (F-C22-049) | Focus returns to the opened claim's link and the reader says its name. Also record what is spoken on arrival at the claim: the script found focus left on the page body there | | Unexecuted |
| H-SR-09 | GM, repeat H-SR-07 and H-SR-08, plus Member preview of Player A | As above, with the GM-only filters named; preview says whose view it is | | Unexecuted |
| H-SR-10 | PLAYER-A, controller controls on Mara (H-KB-09, H-KB-10) | Every field and button has a name that says what it changes (amount of which resource, which item); results and refusals are spoken | | Unexecuted |
| H-SR-11 | ADMIN, `/platform/accounts` and a world's Sharing page | Tables or lists read sensibly; each row's actions name the person | | Unexecuted |
| H-SR-12 | OBSERVER, a page the observer may not use, for example `/worlds/new` | The refusal page heading is spoken and focus is on it | | Unexecuted |

## 9. The remaining TC-55 pages and reduced motion

The ledger's [AX-01 to AX-40 rows](acceptance-ledger.md#rows--accessibility-and-layout-tc-55) and the [page obligations](companion-scenarios.md#tc-55-page-and-panel-obligations) remain the per-page record: keyboard, screen reader, 200% zoom and reduced motion for each page. The route of each page is listed in the [scripted evidence](p15-c22-s04-scripted.md#5-page-addresses); its identifiers belong to the earlier fixture data. Turn the operating system's reduce-motion setting on for one pass and record anything that still animates distractingly. Rows you do not reach stay Unexecuted.

## 10. Not covered and blocked

- **B21** is owner-deferred and not executed.
- **Two script observations to watch, not graded as findings.** A player's claim page leaves focus on the page body on arrival (H-SR-08). When the script aborted the request of **Submit for review**, an action with no confirmation, focus was on the body afterwards; note where focus is after such an action (H-KB-08).
- **Q-5** (performer and time) is open; until it is answered every row above stays Unexecuted.
- Physical Escape, backdrop clicks, browser zoom and spoken output were not tested by any script.
- The session uses content created during it, in the local development database. It is not evidence about another installation.
