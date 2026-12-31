# P15-C22: human walkthrough of the portal

Written for: the owner, who performs it. **This one document is all you need.** It is a human pass through the user interface, not a full UI test: you click through the screens the way a person would, using menus and buttons. It does not ask you to type addresses, open DevTools, inspect network traffic, resize windows to exact widths or break the server. Those checks (deep links, refusals by address, privacy sweeps, error recovery, layouts at many widths, API-only setup) belong to the automated scripts and are listed at the end only so nothing is silently dropped.

Each case has the same four parts: **Sign in as** (which login), **Steps** (what to click and type), **Expect** (what you should see), and **Verifies** (why the case exists). Write the outcome on the **Result** line as Pass, Fail, Blocked or Unexecuted, with a note. Every case starts Unexecuted. Nothing here is a result.

## 1. Before you start

**What is being tested.** Build C22-RC45 (`a127b03d83161df8ebde31a79dcbdc3cc6e516e8`). No complete human pass of this product has been recorded; the nearest human-observed baseline is the P02 browser acceptance of 2026-11-06 (`81bf164`), and about 800 commits and most of the screens have changed since. Treat this as the first full human look at the screens named below. The "Verifies" line says when a case checks a specific recent change.

**How to open it.** Ask Claude to run `C:\Users\nemes\dnd_ai_evidence_20261212\walkthrough\start-walkthrough.ps1`. It serves the portal at **`http://localhost:5183`** (use `localhost`, not `127.0.0.1`). It uses the database `dnd_ai` on port 5432, which holds accounts only. Nothing in this walkthrough resets or deletes it. Use Chrome, with one profile or private window per login (a second sign-in in the same window replaces the first).

**Logins.** You use your own passwords; never write one here. Sign-in is limited to 10 tries per 15 minutes per account, so do not retry a failed sign-in repeatedly.

| Login | Role in this walkthrough | Starts as |
|---|---|---|
| `admin` | Platform administrator; creates the world and campaign | Administrator and Game Master |
| `gm` | The game master of the campaign | An ordinary Player. It gets its world and campaign roles in cases W-09 and W-12; it is never given a system role |
| `player_a` | Plays Mara Voss | Player |
| `player_b` | Plays Tobin Reed | Player |
| `observer` | Watches | Player |
| `disabled` | Refusal check only; never signs in successfully | Inactive |

**Things the agent does, not you.** Two setup steps have no screen: assigning a player as the controller of a character and tracking a character resource (both in case W-54). The agent does those at that case and records exactly what it ran. They are setup, not tests of the screens. Nothing else in this document needs the agent except starting and stopping the portal.

**Keyboard.** A few cases ask you to use the keyboard only (Tab, Enter, Space, Escape). Do those honestly: note when focus is invisible or lost.

## 2. Sign in and accounts (stop after W-05)

### W-01: Administrator signs in with the keyboard
**Sign in as:** `admin`, in a fresh window.

**Steps**
1. Open `http://localhost:5183/`.
2. Using only the keyboard, type `admin` and your password, Tab to **Sign In**, check that a focus outline is visible, press **Enter**.
3. Open the user menu. Sign out.
4. Sign in again, this time pressing **Space** on **Sign In**.

**Expect**
- The sign-in page is headed **D&D AI World**.
- Campaigns opens, says you are not in any campaigns yet, and offers **Create a world**, **Accept a campaign invitation** and **Create campaign**. A **Platform accounts** link is present and the menu shows **Administrator**.
- Enter and Space both sign you in and focus ends on the Campaigns heading.

**Verifies:** first sign-in, the administrator's tools, and keyboard use of the sign-in button.

**Result:** Unexecuted · Note:

### W-02: A disabled account is refused without saying why
**Sign in as:** `disabled`, then a made-up login `nobody.here`, each once.

**Steps**
1. Try to sign in as `disabled`. Read the message.
2. Try to sign in as `nobody.here`. Read the message.

**Expect**
- The same generic refusal both times, with no hint that the account exists or is inactive.

**Verifies:** sign-in does not reveal which accounts exist.

**Result:** Unexecuted · Note:

### W-03: Platform accounts list
**Sign in as:** `admin`.

**Steps**
1. Choose **Platform accounts**.
2. Use **Search by display name or login name** to find `observer`, then clear the search.
3. Read every row. Do not use any row action.

**Expect**
- 12 accounts. `admin` is Administrator and Game Master. `gm`, `player_a`, `player_b` and `observer` are Active with the Player role only. `disabled`, `contmurd528l`, `contmurdsgm9`, `contmurlnn89`, `tester1` and `invite_test` are Inactive, and `Testing 1` is pending activation.
- *Last login* reads **Never** for accounts that have not signed in since the reset.
- The table reads clearly and does not run off the page.

**Verifies:** the account list and its search.

**Result:** Unexecuted · Note:

### W-04: The other accounts start empty and cannot create worlds
**Sign in as:** `gm`, then `player_a`, `player_b` and `observer`, each in its own window. Repeat the steps for each.

**Steps**
1. Sign in and read Campaigns.
2. Look at the user menu and the navigation for a **Platform accounts** link and a **Create a world** option.
3. Open **Worlds**.

**Expect**
- Each says you have no campaigns yet and offers only **Accept a campaign invitation**.
- None has a **Platform accounts** link or **Create a world**, including `gm` (it is still an ordinary Player).
- Worlds is empty for all four.

**Verifies:** ordinary accounts have no administrator tools and no content yet.

**Result:** Unexecuted · Note:

### W-05: The staged role panel, cancelled
**Sign in as:** `admin`.

**Steps**
1. On Platform accounts choose **Edit roles for Observer**.
2. Tick **Game Master**. Read the Administrator checkbox.
3. Cancel. Reload the list.

**Expect**
- The Administrator checkbox is disabled with a note that granting Administrator is done by the operator script.
- After cancelling, `observer` still has the Player role only.
- Focus returns to the button you started from.

**Verifies:** role changes are staged until confirmed, and Administrator cannot be granted in the app.

**Result:** Unexecuted · Note:

**STOP 1.** Accounts are unchanged; nothing has been created.

## 3. The world and its sharing (stop after W-09)

### W-06: Create the world
**Sign in as:** `admin`.

**Steps**
1. Open **Worlds**, then **New world**.
2. Name `The Saltmarch`, description `Drowned coastal region for the first campaign`. Keep the offered D&D 5e ruleset and give the first timeline the name `Main Timeline`.
3. Save once. Open the world and its Main Timeline.
4. In another window as `gm`, open **Worlds**.

**Expect**
- The world and its primary timeline `Main Timeline` exist and you are its Owner.
- `gm` still sees no worlds.

**Verifies:** creating a world and timeline together.

**Result:** Unexecuted · Note:

### W-07: A second timeline, and edits
**Sign in as:** `admin`.

**Steps**
1. In The Saltmarch choose **Timelines**, **New timeline**. Name `What If Timeline`, description `Independent test timeline`. Save.
2. Edit the world: description `A drowned coast of tidal archives and lamplit quays.` Save.
3. Edit Main Timeline: description `Canon timeline of the first campaign.` Save.

**Expect**
- Two timelines, independent of each other. Both edits persist after reload.
- The timeline edit form has no control to change which timeline it came from.

**Verifies:** timeline creation and editing.

**Result:** Unexecuted · Note:

### W-08: Create the calendar
**Sign in as:** `admin`, then `gm`.

**Steps**
1. In The Saltmarch choose **New calendar**. Name `Saltmarch Reckoning`, epoch `Founding`, 7 days per week, months `Firstfall` and `Lastfall` of 30 days each. Save.
2. Open the form again, enter a month of 0 days and leave the name blank. Submit, then leave without saving.
3. Ask `gm` to find a way to create a calendar (it has no world role yet).

**Expect**
- The calendar is saved and shown on the world page.
- The invalid input is explained beside the field and nothing is saved.
- `gm` cannot create a calendar.

**Verifies:** calendar creation, its validation, and that only the owner can do it.

**Result:** Unexecuted · Note:

### W-09: Give `gm` the Editor and Reviewer roles
**Sign in as:** `admin`, then `gm`, then the three player logins.

**Steps**
1. As `admin` open The Saltmarch, **Sharing**. Read it first: only Administrator is listed as Owner and hosting says no one has been given permission.
2. **Give someone a role**: `gm` as **Editor**, then `gm` as **Reviewer**.
3. As `gm` open **Worlds** and The Saltmarch. Look for Edit, Sharing and Transfer ownership. Try to start **New timeline**, then **New calendar**.
4. As `player_a`, `player_b` and `observer` open **Worlds**.

**Expect**
- "Role assigned" appears each time and the table shows Game Master with both roles.
- `gm` now sees The Saltmarch as read-only: no Edit, Sharing or Transfer. A new timeline form is allowed (do not save it); a new calendar is refused.
- The three players still see no worlds.

**Verifies:** world roles take effect, and each role sees only what it should.

**Result:** Unexecuted · Note:

**STOP 2.** The world, two timelines and a calendar exist; `gm` is Editor and Reviewer.

## 4. The campaign, its people and its clock (stop after W-14)

### W-10: Create the campaign
**Sign in as:** `admin`.

**Steps**
1. Choose **Create campaign**. Pick The Saltmarch and Main Timeline, type `Cancelled campaign`, then **Cancel**.
2. Choose **Create campaign** again. World The Saltmarch, timeline Main Timeline, name `The Drowned Archive`, description `First campaign of The Saltmarch`, the offered D&D 5e ruleset. Submit once.
3. Read the new campaign's Home page.

**Expect**
- `Cancelled campaign` does not exist.
- The Drowned Archive opens on its Home page and you are its owner.

**Verifies:** abandoning setup creates nothing; creating a campaign.

**Result:** Unexecuted · Note:

### W-11: Settings and the page chrome
**Sign in as:** `admin`.

**Steps**
1. On the Home page read **Get started**, **Game master tools** and **Campaign time**. Do not set a time yet.
2. Open **Settings**. Change the description to `First campaign of The Saltmarch — the sunken archive.` Save and reload.
3. Using the keyboard only, collapse and expand the sidebar and open the user menu.
4. Open each of the context selectors at the top and move the pointer over the disabled and enabled options.

**Expect**
- Campaign time says no time recorded yet. The description change persists.
- The sidebar and menu work with the keyboard and show a visible focus outline.
- Note anything odd about how the selectors look when hovered (nothing is specified; just describe what you see).

**Verifies:** campaign settings, and keyboard use of the sidebar and menu.

**Result:** Unexecuted · Note:

### W-12: Add the five people and give them roles
**Sign in as:** `admin`, then each person in their own window.

**Steps**
1. Open **Access**, then **Invitations**. Issue an invitation for `GM`. Copy the one-time link privately and open it as `gm`; confirm joining. Repeat for `Player A` and `player_a`.
2. While a one-time link is on screen, try to navigate away; then use **Dismiss token**.
3. **Add campaign member** for `player_b`, then `observer`, using exact login and **Find account**.
4. Look up `disabled`, then `nobody.here`, then `gm` (already a member).
5. Assign roles: `gm` GM, `player_a` Player, `player_b` Player, `observer` Observer.
6. Each person reloads Campaigns and opens the campaign.
7. Open **Access**, then the audit view, and read the entries for what you just did.

**Expect**
- Before a role is assigned a new member sees the campaign but no authoring tools and no character choice.
- Leaving with the token showing asks first; **Dismiss token** ends the question.
- The three lookups give the same neutral "No eligible account found for that login name."
- After roles: `gm` sees authoring links; players see player views and no authoring; `observer` has read access and no character choices. `gm` still has no New world or Platform accounts.
- Audit entries show who did what and contain no invitation link.
- Known limitation (not a pass/fail item): if an invitation request is interrupted, a second issue may create a second invitation, and a lost one-time link cannot be reissued from the portal.

**Verifies:** inviting and adding members, role assignment, and non-disclosing lookup.

**Result:** Unexecuted · Note:

### W-13: Record the world's named times
**Sign in as:** `gm`.

**Steps**
1. Open **World times**, then **Record a time**.
2. Using the keyboard to open the dialog, record these in calendar `Saltmarch Reckoning`, year 1, Firstfall, day 1: 09:00 `Arrival`, 10:00 `Meeting`, 11:00 `Descent`, 12:00 `Discovery`, 13:00 `Departure`. They are T0 to T4.
3. Record a narrative moment `Between bells` after `Meeting` and before `Descent`.
4. Try an invalid time (day 31 or hour 24); do not save it.
5. Open the dialog, type something, press the **Escape** key, and note where focus goes. Open it again, type, and click the dimmed area outside the dialog. Open it again and press **Cancel**.

**Expect**
- The list shows each time with calendar, date, time and label, and a confirmation after each save. **Between bells** sits between Meeting and Descent.
- The invalid input is explained beside the field and nothing is saved.
- With nothing typed, Escape and Cancel close the dialog quietly and focus returns to **Record a time**. With typed text they ask "Discard this time?" (Keep editing or Discard). Clicking outside the dialog does nothing.
- Recording a time does not move the campaign clock; the page says so.

**Verifies:** recording world times, and the dialog's keyboard and focus behavior.

**Result:** Unexecuted · Note:

### W-14: Advance and correct the campaign clock
**Sign in as:** `gm`, then `player_a` and `observer`.

**Steps**
1. On Home, **Campaign time**: **Advance to** `Arrival`, then to `Meeting`. Try `Arrival` again and `Meeting` again.
2. **Correct time** to `Arrival`: cancel at the confirmation, then confirm with the reason `Rehearsing a correction`.
3. Advance to `Meeting` again.
4. As `player_a` and `observer` open Home.

**Expect**
- Each advance persists. Going backwards or repeating is refused with a clear message and changes nothing.
- The final clock reads `Meeting`.
- The players see the time but no Advance or Correct controls.

**Verifies:** advancing and correcting the campaign clock, and that players cannot change it.

**Result:** Unexecuted · Note:

**STOP 3.** The campaign, its five members, the named times and the clock (at Meeting) exist.

## 5. The setting: places, organizations and the NPC (stop after W-18)

`gm` holds the Editor and Reviewer roles and is the campaign GM, so one person can submit, approve and publish.

### W-15: Places
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. Open **World**, **New location**. Create region `Ashen Vale`. From **Lifecycle** submit it for review, approve it and publish it.
2. Create settlement `Hollowmere` (parent Ashen Vale) and building `The Archive` (parent Hollowmere). Publish both. Edit The Archive's summary to `Public archive`.
3. Create one more place and save it as a draft only: `The Hidden Quay`.
4. Keyboard check: on a new place fill in the name and press **Enter** on **Create**. On the next, press **Space**. Then submit once with the name empty.
5. Start a new place, type a name, then choose **Quests** in the sidebar. Press **Escape**, then try again and click outside, then choose **Leave**.
6. Open Ashen Vale and Hollowmere and use their lists of children, the search and the page controls. Follow a child, then use the breadcrumb back.
7. As `player_a` open **World** and the three published places.

**Expect**
- The hierarchy is Ashen Vale, Hollowmere, The Archive.
- Create works with Enter and Space. The empty name shows an error beside the field.
- The leave dialog asks before discarding, starts on **Cancel**, and Escape keeps your text.
- Child lists page properly and the breadcrumb returns to the same place.
- `player_a` sees only the three published places; the Hidden Quay draft is not listed.

**Verifies:** creating, publishing and browsing places, and what a player can see.

**Result:** Unexecuted · Note:

### W-16: Other place categories and hierarchy rules
**Sign in as:** `gm`.

**Steps**
1. For each other offered category (not Dungeon), create one place named `Saltmarch <category>` with its required fields. Save as a draft and edit its summary.
2. Try to make a place its own parent, and an ancestor the child of its own descendant.
3. Archive **Hollowmere**. Open The Archive. Then restore Hollowmere with a reason.

**Expect**
- Every category can be created and edited.
- A cycle is refused with a reason.
- Archiving Hollowmere is allowed, The Archive keeps its parent, and restoring needs a reason.

**Verifies:** the place categories, parent rules, and archive/restore.

**Result:** Unexecuted · Note:

### W-17: Organizations and a religion
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. **World**, **New organization**: `Hollowmere Council` (Government, headquarters Hollowmere, summary `Public council`). Submit, approve, publish.
2. Create `Lamplighters Guild` beneath the Council and leave it a draft. Edit its summary.
3. Create `Faith of the Tide` (religion) and `Chapter of the Tide` (religious organization). Publish both.
4. Try to make the Council its own parent.
5. On the Council open **More**, choose **Archive**, then **Cancel**. Repeat with **Escape**.
6. As `player_a` open the Council and the Faith, then look for the Guild.

**Expect**
- Headquarters and religion links persist. A self-parent is refused.
- The archive dialog starts on **Cancel**; after cancelling, focus returns to **More** and nothing changes.
- `player_a` reads the published records and cannot find the draft Guild.

**Verifies:** organizations, religions, and the archive confirmation dialog.

**Result:** Unexecuted · Note:

### W-18: The NPC Archivist Sella
**Sign in as:** `gm`, then `player_a` and `observer`.

**Steps**
1. **Characters**, **New NPC**: `Archivist Sella`, Human, Medium, origin Hollowmere, public appearance `Blue coat`, GM background `GM-NPC-ONLY: secretly paid by the harbour guild`. Save, submit, approve, publish.
2. Edit the appearance to `Blue coat with a brass lantern`.
3. As `player_a` and `observer` find and open Sella from **World**.

**Expect**
- Sella is saved and published.
- Neither player nor observer ever sees the text `GM-NPC-ONLY` anywhere on her page.

**Verifies:** creating an NPC, and that GM-only background stays hidden.

**Result:** Unexecuted · Note:

**STOP 4.** Places, organizations and Sella exist; a draft Guild, a draft Hidden Quay and the category drafts remain drafts.

## 6. Characters, builds, parties and relationships (stop after W-25)

### W-19: Two player characters
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. **Characters**, **New character**, Player character: `Mara Voss` and `Tobin Reed` (Human, Medium, origin Hollowmere). Save, submit, approve, publish each.
2. As `player_a` look for Mara and Tobin in the character list and in **World**.

**Expect**
- Both are published and visible to `gm`.
- `player_a` cannot yet open either (no relationship exists), and sees no sheet or GM background.

**Verifies:** a player cannot see a character they have no relationship with.

**Result:** Unexecuted · Note:

### W-20: Link each player to a character
**Sign in as:** `admin`, then `player_a`, `player_b` and `observer`.

**Steps**
1. Open Mara's page and choose **Manage character**; give `player_a` an **Owner** relationship. Do the same for `player_b` and Tobin.
2. As `gm` try to archive Mara.
3. Each player reloads and opens the character selector.

**Expect**
- The character you started from stays named throughout the flow.
- `player_a` can choose only Mara, `player_b` only Tobin, `observer` neither.
- Archiving a linked player character is refused with a reason.

**Verifies:** linking a player to a character through relationships.

**Result:** Unexecuted · Note:

### W-21: Starting state and builds
**Sign in as:** `gm`, then `player_a` and `observer`.

**Steps**
1. Open Mara, **Builds and starting state**. Set maximum and current hit points to 20 and 20.
2. Create build `Fighter 1` (all scores 10, Fighter level 1). **Activate** it: cancel once, then confirm.
3. Create `Fighter 2` (all scores 12, Fighter level 2). Confirm Fighter 1 is still active, then activate Fighter 2.
4. Try to edit Fighter 1 and to set the starting state a second time.
5. Give Tobin and Sella 20 and 20 hit points and one active build each.
6. Open the Fighter 2 activation event as `gm`, then as `player_a` and `observer`.

**Expect**
- Starting state is set once. Saving a build does not activate it; cancelling the confirmation changes nothing.
- Fighter 1 remains in the history and cannot be edited.
- The event explanation names the character, the action and the change in words, never record ids. `player_a` sees a fuller version than `observer`.

**Verifies:** builds, starting state and activation events.

**Result:** Unexecuted · Note:

### W-22: Parties and membership over time
**Sign in as:** `gm`, then `player_a` and `player_b`.

**Steps**
1. **Parties**, **New party**: `The Lantern-Bearers` (`The first expedition`) and `Reserve` (`Reserve audience`). Edit Reserve's description.
2. Archive Reserve: open **Archive**, cancel; then archive with the reason `Archive check`. Choose **Show archived** and **Restore** with `Restore check`.
3. In Lantern-Bearers choose **Add member**: Mara and Tobin at `Arrival`, reason `Joined for the expedition`.
4. Try a second overlapping Mara membership at `Meeting`. Try to end Tobin at `Arrival` (it should be refused), then end him at `Meeting` with `Left for the night`.
5. Read the history. Add Tobin again at `Descent`. Add Sella to Reserve at `Arrival`.
6. As `player_a` select Mara and expand and collapse **Parties** with Enter, then Space. As `player_b` read Tobin's party view. Also look for party editing controls.

**Expect**
- Join and leave events agree with membership rows. Overlapping or backwards entries are refused with a reason.
- Tobin has no current membership at `Meeting` and is current from `Descent`. A membership that starts after the clock shows as **Upcoming**.
- Players can read parties but cannot manage them.
- Note whether a **Now** choice exists when picking a membership time (you asked for one on 2026-11-24).

**Verifies:** party creation, archive/restore, and time-based membership.

**Result:** Unexecuted · Note:

### W-23: One consistent character page
**Sign in as:** `gm`, then `player_a`, then `observer`.

**Steps**
1. As `gm` open Mara from **Characters** and again from **World**. Compare sections and the Back link. Open the **Inventory** section. Open the full character list.
2. As `player_a` open Mara. As `observer` open Mara.

**Expect**
- The same sections and Back behavior either way; visiting a character does not change your selected perspective.
- Empty inventory reads "No items carried".
- `player_a` sees a read-only inventory; `observer` has no inventory section and no edit controls.

**Verifies:** the character page is consistent however you reach it.

**Result:** Unexecuted · Note:

### W-24: Relationships between records
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. On Mara open **Relationships**. Add Family (Mara and Tobin, family name `Voss-Reed`). On Sella add Employment with the Council, job title `Archivist`. On The Archive add Ownership by the Council. Add one Political and one General example anywhere.
2. Edit a description. Edit a participant's perspective with the private interpretation `GM-RELATIONSHIP-ONLY`.
3. End the General relationship at a later time, archive it, tick **Include archived**, and **Restore** it: first with a blank reason, then cancel, then with a reason.
4. As `player_a` open the same records.

**Expect**
- All five kinds save with their details; a blank restore reason is refused; cancel restores nothing.
- `player_a` sees no GM controls and never sees `GM-RELATIONSHIP-ONLY`.

**Verifies:** relationship kinds, archive and restore, and private interpretation staying private.

**Result:** Unexecuted · Note:

### W-25: Organization members, offices and status
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. On the Council choose **Members and offices**. Add Sella: office `Keeper`, rank `Senior`, **Known to public** Yes. Add Tobin with Known to public No.
2. Edit Sella's office and rank. Save.
3. Set an offered operational status at `Descent` and read it. Then record one at a time after the campaign clock.
4. As `player_a` read the Council's roster and status.
5. End Tobin's membership at a valid later time and compare the current and historical rosters.

**Expect**
- The status card reads "Latest recorded status" with its effective time; a future time says "takes effect at …".
- `player_a` sees Sella with her office and rank but not Tobin.

**Verifies:** organization membership, public/private roster, and status wording.

**Result:** Unexecuted · Note:

**STOP 5.** Characters, builds, parties, relationships and members exist. `player_a` owns Mara, `player_b` owns Tobin. Nobody controls a character yet.

## 7. Preparing the adventure (stop after W-32)

All as `gm` unless stated.

### W-26: Schedule sessions and prepare participants
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. **Sessions**, **New session**: `Session 1: The Sunken Door` (a near-future date, 19:00, summary `Public plan`), `Session 2: What the Tide Left` (a later date) and `Session 3: Unplanned` with no planned start. Save the first with Enter, the second with Space.
2. Read the order of the Sessions list; change the sort and return.
3. Edit Session 1's title, summary and start; reload.
4. Open **Run Session 1**, **Prepare**, **Participants**. Add Mara (Player character), Sella (NPC) and Tobin (Guest). Try Mara again, Mara as an NPC, and Sella as a Player character. Remove Tobin and read **Left**; add him back as a Player character.
5. As `player_a` open the Sessions list.

**Expect**
- Default order is earliest planned start first, with Session 3 last. Session status is a word such as "Scheduled", never a code.
- Duplicates and a mismatched kind are refused with the real reason. A removed participant stays in history.
- `player_a` sees all three sessions.

**Verifies:** scheduling, ordering and participant preparation.

**Result:** Unexecuted · Note:

### W-27: The Run page without starting
**Sign in as:** `gm`.

**Steps**
1. Open Session 1's **Run** page. With the keyboard only, switch through **Prepare**, **Run session** and **Wrap up** and through each section in each stage without starting the session.
2. Type a log entry and GM notes in the log. Pick a Travel choice and half-enter an Advance time. Move between sections and stages, then use the browser **Back** and **Forward**.
3. With text still typed, choose **Quests** in the sidebar and press **Cancel**.
4. Scroll a long section, change section, and Tab on.
5. Judge the page as a GM who will run a session: is the order sensible, is it ever hard to find where you are?

**Expect**
- Only one section is shown at a time, with its heading. After a section or stage change focus is on that heading.
- Your typed text survives every move. Leaving with unsaved input asks first and **Cancel** keeps it.
- Nothing is written just by opening sections.
- Write down anything that got in your way.

**Verifies:** the staged Run page's navigation, focus and unsaved-input protection.

**Result:** Unexecuted · Note:

### W-28: The quest
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. **Quests**, **New quest**: `Recover the Lost Ledger`, summary `Find the missing record`, GM notes `GM-QUEST-ONLY: the ledger is behind the plinth`.
2. Add stage `Investigate` with a required manual objective `Meet Archivist Sella` (target Sella, visible to players). Add stage `Recover` with a required objective `Retrieve the ledger` (target The Archive) and an optional **GM-only** objective `Learn who the patron is`.
3. Edit an objective's description, reorder, then restore the order. Remove and re-add the optional objective with the keyboard and watch where focus goes.
4. Make `Meet Archivist Sella` a prerequisite of `Retrieve the ledger`. Try the reverse.
5. Add Sella as a participant. Add outcome `success`, `Ledger recovered`, with reward `A council favour`. Edit it, remove it and add it again.
6. Submit, approve and publish. As `player_a` open the quest.

**Expect**
- The reverse prerequisite is refused as a loop. Publishing with a missing part explains what is missing.
- After each edit or removal focus lands somewhere sensible.
- `player_a` sees the quest but never the GM notes or the GM-only objective.
- The GM quest list has no party selector; progress offers Everyone and each party.

**Verifies:** quest authoring, objectives, rewards and hidden GM content.

**Result:** Unexecuted · Note:

### W-29: Knowledge claims and their sources
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. **Knowledge**, **New claim**: `The archive closes at dusk.`, truth True, a sensitivity from the list, subject The Archive. Save as a draft with Enter. Make another draft and save it with Space. Call the first one **K1**.
2. In **Prepare**, **Claim** change the wording; Discard once, then edit again and save.
3. Make an unsaved edit and move among sections with Next and Back. Try to leave for **World**: cancel the dialog, then discard.
4. With an unsaved edit choose **Submit for review**; read the warning, discard, then review, approve and publish. Note where focus lands after Submit for review.
5. Create claim `The hidden quay exists.` about the draft place The Hidden Quay. Submit and approve the claim. Read why it cannot publish; follow **Publish its subject first**; publish both.
6. Create `Rejected claim`: submit, reject with a reason, return it to draft, edit it.
7. On K1 open **Sources**. Write and attach a source `Archive ledger page` (reference `GM-SOURCE-ONLY`). Choose **View provenance**. Start a second source and try to leave (cancel, then discard). Detach the first and reattach it.
8. As `player_a` open Knowledge and look for K1 before and after you publish it.

**Expect**
- One guided page shows one section at a time; Save is available only when something changed; leaving with unsaved edits asks first.
- The blocker names the cause and links to the unpublished subject. Publishing does not need a source.
- Attaching or detaching a source does not change the claim's version and the Sources section stays in place. Detach happens at once without a question.
- `player_a` sees K1 only once it is published and never sees the source reference text.

**Verifies:** claim authoring, review, publication blockers and sources.

**Result:** Unexecuted · Note: K1 =

### W-30: Dungeon, route and items
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. **World**, **New dungeon**: `The Cellar Vaults` (parent Hollowmere, danger 1). Add areas `Entry Hall` and `Store Room`. Edit Entry Hall: summary, size `20 by 20 feet`, environment `Dry stone`.
2. Connect Entry Hall to Store Room (hidden Yes, one-way No); flip and restore it. In Entry Hall add feature `stone plinth`, hazard `trip wire` and interactable `iron lever`; edit each; remove and re-add one. Publish the parent, the dungeon and the areas in order.
3. In Hollowmere's **Relationships** create a **Route** to The Archive (`1 mile`, `20 minutes`, `walk`, Concealed No). Set Concealed Yes, then back to No.
4. Open **Item definitions**: create `Brass Token` (weight 1, value 2 gold, Canon, no attunement), `Tide Charm` (requires attunement) and `Unfinished Relic` (Draft). Try a negative number. Filter by category.
5. **Items**, **New item**: instances `Brass Token` (origin notes `GM-ITEM-ONLY`), `Tide Charm` and `Spare Token`. Submit, approve and publish each.
6. As `player_a` look for Item definitions in the navigation, then open the dungeon, the route and the items.

**Expect**
- Areas belong to the dungeon; the typed fields persist.
- The draft definition is not offered when creating an instance. Definitions cannot be changed after creation. Invalid numbers are explained.
- `player_a` has no Item definitions navigation and cannot see the hidden connection, the concealed route or `GM-ITEM-ONLY`.

**Verifies:** dungeon, route and item authoring, and hidden content.

**Result:** Unexecuted · Note:

### W-31: Sella's portrayal and the Vault dispute
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. Open Sella, **Portrayal**. Change **Detail level**. Save with `GM-PORTRAYAL-ONLY` and note `First portrayal`. Change and save again with `Second portrayal`. Open versions 1 and 2. Save once unchanged.
2. Open Session 1, **Run**, **Prepare**, **Encounter preparation**. Prepare an encounter at The Archive called `Vault dispute`: add Mara (friendly) and Sella (opposing). Change Sella's side (Save appears only while changed), restore it, then change and save. Remove and re-add Sella. Try adding Mara twice.
3. As `player_a` look at Sella's page for a Portrayal link.

**Expect**
- Portrayal versions are added; an unchanged save adds none.
- Encounter preparation records no combat events. A duplicate participant is refused beside the row.
- `player_a` finds no Portrayal page and never sees `GM-PORTRAYAL-ONLY`.

**Verifies:** NPC portrayal and encounter preparation.

**Result:** Unexecuted · Note:

### W-32: One source on many records
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. On The Archive open **Sources**. Write and attach `Field notes` (reference `GM-PROVENANCE-ONLY`).
2. Attach it also to the Council, the Faith, Sella, the quest, The Cellar Vaults and Tide Charm. Follow **View provenance** on each.
3. Try to attach it twice to The Archive. Detach and reattach it. Attach to a draft, then approve and publish the draft.
4. As `player_a` look for any provenance or source text.

**Expect**
- Each record shows the attachment. A duplicate is explained. Attaching never resets approval or changes the record's version.
- `player_a` sees no provenance and none of the reference text.

**Verifies:** attaching one source to many records.

**Result:** Unexecuted · Note:

**STOP 6.** The adventure is prepared and nothing has started. The clock is at Meeting.

## 8. Running Session 1 (stop after W-41)

Participants are Mara and Tobin (Player characters) and Sella (NPC). All as `gm` unless stated.

### W-33: Start the session and use the log
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. Open Session 1, **Run**, **Run session**, **Start session**.
2. Open **Session log**. Add a public entry `Mara met the archivist` with GM notes `GM-LOG-ONLY` at `Meeting`: with the keyboard press Enter on **Add**, and on the next entry press Space.
3. Add another entry using **Record a new time** (Firstfall day 1, 10:15, `Quayside bell`). With the picker open press **Escape**, then click outside it, then **Cancel**.
4. Use a section link and a stage link with the keyboard. Open each event and read the public text and GM notes.
5. Try to start Session 2 while Session 1 runs.
6. As `player_a` open Session 1 and its events.

**Expect**
- The session starts only by the button. Run now opens on **Session log**. A second session cannot start while one runs.
- Entries persist; the event page shows names and labels, not record ids.
- The clock bar's Advance and Correct controls appear only in the **Run session** stage.
- `player_a` sees public text only (no `GM-LOG-ONLY`) and has no run controls.

**Verifies:** starting a session, the log, and the time picker.

**Result:** Unexecuted · Note:

### W-34: Record, void and correct events
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. **Record an event**: type Other, `Mistaken meeting`, GM details `GM-EVENT-ONLY`, at `Descent`. Read the correction preview. **Void** it with `Entered twice`: cancel once, then confirm.
2. Record `Wrong title`. **Correct** it with a replacement and the reason `Wrong title`.
3. Reload. Try to correct the voided original. Open the clock event's preview.
4. As `player_a` look for the GM details through the session and World pages.

**Expect**
- Cancel keeps the original. Confirming leaves a void or correction record with links, and a second correction is refused. An unsupported preview explains why.
- Effects are named in words. `player_a` never sees `GM-EVENT-ONLY`.

**Verifies:** voiding and correcting events.

**Result:** Unexecuted · Note:

### W-35: Advance the clock with a cause
**Sign in as:** `gm`, then `player_a` and `observer`.

**Steps**
1. In **Run session** open the clock bar, **Advance time**, then **Optional details**. Set **Cause** to the log event from W-33, **Explanation for members** `The party descended into the cellar.`, and advance to `Descent`.
2. Try a cause that takes effect after the new time.
3. Open the clock event as `gm`. As `player_a` and `observer` read what you are shown.

**Expect**
- The advance links its cause. A later cause is refused with "That event takes effect after the new time, so it cannot have caused this advance." and the field clears.
- Members see the explanation only through an event they may open.

**Verifies:** advancing the clock with a cause and a member-facing explanation.

**Result:** Unexecuted · Note:

### W-36: Travel
**Sign in as:** `gm`.

**Steps**
1. Open **Travel**. Move Mara and Sella to Hollowmere (no route). Then move from Hollowmere to The Archive using the route.
2. Move party **The Lantern-Bearers** to Hollowmere and read who is resolved as travelling.
3. Try a route that does not connect, and a party that has no eligible members.

**Expect**
- Only the chosen or resolved eligible people move. Party travel uses current membership. Invalid choices are refused and nothing partial is saved. Entered choices survive section changes.

**Verifies:** individual and party travel.

**Result:** Unexecuted · Note:

### W-37: Quest in play
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. Open the quest and **Run quest**. For party scope: activate at `Descent`; activate and complete both required objectives; read the completion hint.
2. Suspend and resume the quest. Look at the objective controls while suspended.
3. Complete the quest (confirm), open its event and preview, and void it with `Reopen for test`.
4. Activate the Everyone scope separately. Try to add or reorder objectives.
5. As `player_a` (Mara, Party selected) open the quest.

**Expect**
- Completing objectives gives a hint, not an automatic finish or reward. Global and party states are separate. A suspended or finished quest refuses changes.
- Structure is frozen once progress exists, with a reason. History says what was applied and what was not.
- `player_a` sees the party's view with no GM fields.

**Verifies:** quest progress, completion and reversal.

**Result:** Unexecuted · Note:

### W-38: Knowledge per knower
**Sign in as:** `gm`, then `player_a` and `player_b`.

**Steps**
1. Open K1, **Who knows this**. **Tell** The Lantern-Bearers now. Record Mara learning it with `I believe it closes at sunset`. Record Mara telling Tobin with `I heard it closes at dusk`.
2. Expand Tobin's **Details** and change belief and confidence. Try to tell Tobin again.
3. Make K1 public at Hollowmere. With an unsaved edit open on the claim, do a Who-knows action. Tell Reserve.
4. As `player_a` and `player_b` open Knowledge, with and without a party filter.

**Expect**
- Party, individual and public are kept separate and each action records its own event. Telling an existing knower is refused and your input is kept; use **Change belief** instead.
- The roster shows the new knower. The Who-knows action does not save or discard your unsaved claim edit. Once known, the wording freezes with an explanation.
- Each player sees their own interpretation, no truth or sensitivity they should not, and no duplicate rows.

**Verifies:** per-person knowledge and what each player sees.

**Result:** Unexecuted · Note:

### W-39: Dungeon in play
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. Open Entry Hall, **Area now**. Mark it searched, set alarm level 1 and GM notes `GM-DUNGEON-ONLY`. Set a new connection status, then feature, hazard and interactable statuses.
2. Open each event. Open the latest event's preview and void it. Try to reverse an earlier change while later ones remain.
3. As `player_a` open the dungeon and area.

**Expect**
- Runtime changes record events and never rewrite the structure. Reversing the latest restores the previous state; reversing an earlier one is refused with the real reason.
- `player_a` sees no hidden structure and no `GM-DUNGEON-ONLY`.

**Verifies:** dungeon state changes in play.

**Result:** Unexecuted · Note:

### W-40: Items in play
**Sign in as:** `gm`, then `player_a` and `player_b`.

**Steps**
1. In **Run session** choose **Award item**: `Brass Token` to Mara, quantity 3.
2. Equip it. Try to give it to Tobin while equipped (refused). Unequip, then give it to Tobin as an ownership change.
3. Read both inventories and the **Party inventory**. Place it at Hollowmere. Consume one. Damage it, then repair it.
4. Award `Tide Charm` to Tobin. Attune at `Descent`. Try to transfer or destroy it. Use **Advance time** with no cause to `Discovery` and read the "manual advance" label. End attunement.
5. Consume the rest of the Brass Token; try one more operation.
6. Archive and restore `Spare Token` (cancel the destructive confirmation once first).
7. Open the latest item event's correction preview and void it.
8. As `player_a` and `player_b` read their inventories and try to open each other's.

**Expect**
- Awards, custody and equipment are recorded as events. An equipped item cannot be transferred. Quantities never go negative. The last unit removes the item and later operations are refused.
- Attunement needs the carrier, blocks transfer and destruction, and ends only after it started.
- Event text uses names, not ids. Players see only their own characters' inventories; Party inventory is GM-only; no `GM-ITEM-ONLY`.

**Verifies:** awarding and managing items.

**Result:** Unexecuted · Note:

### W-41: NPC in play, encounters, and ending the session
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. On Sella's World page choose **Run this NPC**. Change hit points by `-3`. Add an offered condition with source `Salt rot`, then remove it. Move her to Hollowmere. Open **Resources** and try to spend `-1` of an offered resource.
2. Open the Vault dispute encounter, **Start encounter**. Read Round 1; try to change the preparation. Have Mara attack Sella (Hit, Damage 2). Take Sella's turn. Try a duplicate turn for one actor in a round. Read both hit-point values and the history. End with an outcome and `Dispute resolved`.
3. Prepare `Discard test` and **Discard** (cancel, then confirm). Prepare `Abort test`, add Mara, start it, take one turn, **Abort** (cancel, then confirm).
4. Open **Wrap up**, **Session review**. Read each section and follow every **Go to** link.
5. **End session** with recap `Session 1 complete`, ending at `Departure` (advance the clock to `Departure` first if asked): cancel once, then confirm.
6. As `player_a` try to change something on an encounter and look at what remains on the page.

**Expect**
- Sella's hit points read 17 with a recorded event; the condition and location changes succeed. Resources says "None tracked" and the change is refused with an explained, non-error message.
- Starting an encounter makes one start event. Damage changes hit points once and never below zero. End makes it read-only. Discard ends it with no play event; Abort keeps its turns and invents no outcome. The lists show pending, active, completed and aborted.
- Session review links work and GM notes stay GM-only. Cancel leaves the session running; confirming completes it.
- `player_a` cannot change anything and no GM data appears.

**Verifies:** running an NPC, encounters, and ending a session.

**Result:** Unexecuted · Note:

**STOP 7.** Session 1 is completed. The clock reads `Departure` (or the last time you advanced to).

## 9. What members see and review (stop after W-47)

### W-42: A completed session is read-only; archive and restore
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. Open Session 1 and **Run Session 1** again. Try to add a log entry, participant, travel, award or encounter. Try to edit the planned start.
2. **Archive** the session with `Archive check`. As `player_a` reload the Sessions list.
3. As `gm` choose **Show archived** and **Restore** with `Restore check`.

**Expect**
- Every section explains that it is read-only and no play action works. The planned start is frozen.
- Archived sessions disappear for players; restoring returns it to **completed** with its history.

**Verifies:** a finished session cannot be changed, and archive/restore.

**Result:** Unexecuted · Note:

### W-43: The session roster as a player and observer
**Sign in as:** `player_a`, `player_b` and `observer`.

**Steps**
1. Open Session 1 and read **Participants**.
2. Compare with the `gm`'s roster.

**Expect**
- Each person sees only participants they may discover, including Tobin's left and rejoin. Names are links only where that person could open the character. No management controls. The count matches the rows.

**Verifies:** the member view of a session's participants.

**Result:** Unexecuted · Note:

### W-44: Knowledge as a player and as the observer
**Sign in as:** `player_a`, `player_b` and `observer`.

**Steps**
1. As `player_a` open **Knowledge**. Set **Known**, no party filter, public included. Find K1. Choose The Lantern-Bearers and compare. Open K1. Repeat as `player_b`.
2. As `observer` choose **Known** with public, then **Public only**, then turn public off. Open K1 and its **Who knows** section.
3. With the keyboard change **View**, open a claim, then return using the breadcrumb and again using the browser **Back**.
4. Look for a Publication filter or an Unpublished badge.
5. (Optional, screen reader) listen to the filters and what is announced when results change and when you return to the list.

**Expect**
- A character sees their own belief plus their party's knowledge, each claim once. Neither player sees the other's private belief. No truth or sensitivity they should not see.
- The observer sees public knowledge only, as plain text with no editing or Who-knows controls.
- Returning to the list puts focus on the claim you opened.
- Players have no Publication filter and see no Unpublished badge.

**Verifies:** the player and observer Knowledge views.

**Result:** Unexecuted · Note:

### W-45: Browse the world and move around
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. Open **World**. Select each category and compare the count with the list across every page.
2. Search `hollowmere`; change category; search nonsense; **Clear search**.
3. As `gm` turn on hidden preview and find drafts.
4. Open a record, follow a related record and the breadcrumb, then **Back to World**. On **All entries** go to the next page, open a record, return, **Previous page**, then browser Back, Forward and reload.
5. Walk Worlds → The Saltmarch → Timelines → Main Timeline → Campaign world. Use the selectors at the top; open one, close it, press browser Back.
6. Repeat the counts and search as `player_a`.

**Expect**
- Counts match the lists and, for a player, never include drafts or archived records.
- Category, search and page survive following links and reloading; changing search or category returns to page one.
- Selectors and what is on screen always agree; a closed selector stays closed after Back.
- `player_a` has no hidden-preview control.

**Verifies:** browsing the world and moving between worlds, timelines and campaigns.

**Result:** Unexecuted · Note:

### W-46: Member preview, revisions and the review queue
**Sign in as:** `admin`, then `gm`, then `player_a`.

**Steps**
1. As `admin` open **Knowledge**, **Member preview**. Before choosing anyone read the page. Choose `player_a` then Mara; compare **Known**, **Rumors**, **Character private** and **Public only** with what `player_a` sees. Choose The Lantern-Bearers, open a claim, go back, reload. Switch to the observer.
2. As `gm` look for Member preview. As `player_a` look for it.
3. As `gm` open The Archive, **Revision history**. Select two revisions and compare. Swap them. Save an unchanged edit and refresh the history.
4. Open **Review**. Create `Lifecycle Test`: filter Drafts; submit, reject with a reason, return to draft, edit, resubmit, approve and publish, checking the filter and count each time.
5. Create and publish `Lifecycle Replacement`. Supersede `Lifecycle Test` with it and follow the replacement link. Archive the replacement with a reason (cancel once), then restore it.
6. Create `Delete Draft` and delete it with confirmation. Use the category, status and search filters and **Load more**.
7. As `player_a` look for Review in the navigation.

**Expect**
- Member preview shows nothing until you choose someone, then matches what that person sees, with a banner saying it is a read-only preview. Only `admin` can use it.
- Revision comparison shows names (not ids), real actors and times; an unchanged save adds no revision.
- Counts match; every confirmation is clear and Cancel changes nothing. Only the eligible draft is deleted. The superseded record shows **Replaced by** with a link.
- `player_a` has no Review page.

**Verifies:** previewing as a member, revision history, review queue and lifecycle.

**Result:** Unexecuted · Note:

### W-47: What a player must never see
**Sign in as:** `player_a`, `player_b` and `observer`.

**Steps**
1. In each window walk Home, World, every record you created, Sessions, Session 1, its events, Quests, Knowledge, Characters, Items and the dungeon.
2. Look for any text beginning `GM-` (for example `GM-NPC-ONLY`, `GM-LOG-ONLY`, `GM-EVENT-ONLY`, `GM-QUEST-ONLY`, `GM-SOURCE-ONLY`, `GM-ITEM-ONLY`, `GM-PORTRAYAL-ONLY`, `GM-DUNGEON-ONLY`, `GM-RELATIONSHIP-ONLY`, `GM-PROVENANCE-ONLY`).
3. Look in each window's navigation for any GM-only entry (Review, Item definitions, Access, Member preview, Platform accounts).

**Expect**
- No `GM-` text appears anywhere for any of the three. None has a GM-only navigation entry.

**Verifies:** GM-only content and tools stay hidden from players and observers.

**Result:** Unexecuted · Note:

**STOP 8.** The read-side is complete.

## 10. Corrections, archive, branching and access (stop after W-53)

### W-48: A branch timeline and campaign
**Sign in as:** `admin`, then `gm` and `player_a`.

**Steps**
1. In The Saltmarch open **Timelines**, Main Timeline, **Create branch**. Name it `Branch Timeline`, branching after the first session's early events.
2. Choose **Create campaign** on it: `Branch Campaign`.
3. Open its Home, its clock and its event list.
4. As `gm` in The Drowned Archive record an Other event `Parent after branch` at a later time.
5. As `admin` look for that event in Branch Campaign.
6. As `player_a` look for Branch Campaign in the campaign list.

**Expect**
- The branch keeps the earlier events up to its branch point and not later ones; the later parent event never appears in the branch.
- The branch campaign starts with no membership and no characters' play state. Its clock moves separately from the parent's.
- `player_a` does not see the branch campaign.

**Verifies:** branching a timeline and the boundary of what it inherits.

**Result:** Unexecuted · Note:

### W-49: Archive rules
**Sign in as:** `admin`, then `player_a`.

**Steps**
1. Try to archive The Saltmarch and Main Timeline while campaigns depend on them.
2. Create world `Empty Marsh` with timeline `Empty Timeline` and no campaign. For the timeline and then the world: open Archive, cancel, archive with a reason, restore with a reason.
3. In The Drowned Archive **Settings** rename it `The Drowned Archive (renamed)`; save. **Archive campaign** with a reason. As `player_a` look at the campaign list. As `admin` **Show archived** and reactivate it. Rename it back.

**Expect**
- Archiving something with active campaigns is refused with an explanation. An eligible archive and restore work with a reason and no deletion; Cancel changes nothing.
- An archived campaign disappears from `player_a`'s list; reactivating returns the memberships and history.
- Leave Empty Marsh and Empty Timeline active.

**Verifies:** archive guards and archiving or reactivating a campaign.

**Result:** Unexecuted · Note:

### W-50: Archived and replaced records, and claims
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. Create and publish places `Old Pier` and `New Pier`; supersede Old Pier with New Pier. Create and publish `Sunken Reef` and organization `Reef Watch` (headquarters Sunken Reef). Create draft place `Harbor Draft`. Archive Sunken Reef with a reason.
2. As `player_a` look at the lists, open Reef Watch and follow its link to Sunken Reef, and open Old Pier.
3. As `gm` archive K1 with a reason. Look at **Who knows**. Restore it with a reason. Then create and publish `The archive closes at midnight.` and **Supersede** K1 with it.
4. Use the **Active / Archived / All** filter as `gm`. As `player_a` look for that filter.

**Expect**
- Archived and replaced places are not in a player's lists but remain readable as history from a link already visible; Old Pier says "Replaced by" New Pier. The draft never appears.
- Archiving K1 keeps recorded knowledge and offers no new learning; restore needs a reason. The replacement claim does not inherit who knew the old one.
- `player_a` has no Archived or All filter.

**Verifies:** archive and supersede behavior for places and claims, from a player's side.

**Result:** Unexecuted · Note:

### W-51: Session 2 and a participant a player may not see
**Sign in as:** `gm`, then `admin`, then `player_a` and `player_b`.

**Steps**
1. As `gm` create and publish NPC `Quiet Courier`. In Session 2 **Prepare**, **Participants** add Mara, Tobin, Sella and Quiet Courier.
2. As `admin` open **Access**, add a resource grant for `player_a`: character Quiet Courier, deny the whole-character view, tick the confirmation.
3. As `player_a` and `player_b` open Session 2's participants.
4. As `admin` revoke only that grant. `player_a` reloads.
5. As `gm` edit Session 2's summary and leave it scheduled.

**Expect**
- `player_a`'s list omits Quiet Courier entirely (no name, placeholder or count) while `player_b` sees him. After revoking they match.

**Verifies:** hiding one character from one player using an access deny.

**Result:** Unexecuted · Note:

### W-52: Invalid input and the error you see
**Sign in as:** `gm`.

**Steps**
1. Open The Archive's **Edit**. Blank the name and submit. Use the link in the error summary. Type `GM pending` in a field without saving.
2. Fix it and save. Reload and return to the editor.

**Expect**
- The error is next to the field with a summary link that moves focus there, and nothing is saved. Reloading shows the saved record.

**Verifies:** form validation messages.

**Result:** Unexecuted · Note:

### W-53: Pages after the role is taken away
**Sign in as:** `admin`, then `gm`.

**Steps**
1. As `gm` start editing a draft place and leave the form open.
2. As `admin` remove only `gm`'s campaign GM role. As `gm` try to save, then reload.
3. As `admin` restore the role. Then end `gm`'s world Editor role while `gm` has a draft open; `gm` tries to save and reloads. Restore Editor.

**Expect**
- A role removed mid-edit stops the save with a clear message. After world Editor is removed the draft's private content is hidden and the form is read-only.
- Restoring the roles restores access. `gm` ends the case with the GM role, world Editor and Reviewer.

**Verifies:** changing someone's role takes effect for a page already open.

**Result:** Unexecuted · Note:

**STOP 9.** Maintenance is complete. Session 2 is scheduled; the branch campaign and Empty Marsh exist.

## 11. A player controls a character (stop after W-58)

A control assignment has no screen, so the agent sets it up. Everything you check here is on the player's screens.

### W-54: Before control (setup then check)
**Sign in as:** `player_a`.

**Steps**
1. Open Mara's page and her Knowledge view. Look for any hit-point, condition, resource or equipment actions.
2. Ask Claude to assign `player_a` as Mara's controller and to track one resource on Mara (it records exactly what it ran).
3. Reload Mara's page.

**Expect**
- Before: Mara is readable and no actions are offered.
- After: controller actions appear for Mara only, and none for Tobin.

**Verifies:** only a controller assignment gives a player action controls.

**Result:** Unexecuted · Note:

### W-55: Hit points and temporary hit points
**Sign in as:** `player_a`.

**Steps**
1. On Mara change hit points up and down, to below zero and above the maximum. Add and remove temporary hit points. Reload.
2. Use only the keyboard for one change and note focus afterward.

**Expect**
- Allowed values persist with a clear "saved" message. An out-of-range value is refused next to the field with focus on the message. No GM-only text appears.

**Verifies:** a controller changing hit points.

**Result:** Unexecuted · Note:

### W-56: Conditions, resources and equipment
**Sign in as:** `player_a`.

**Steps**
1. Apply and remove a condition the player may manage; try a GM-only one.
2. In **Resources** **Spend** and **Recover** on the tracked resource, including more than the maximum.
3. Equip, unequip and attune an item; try to exceed the attunement limit. Reload.

**Expect**
- The condition you manage works, the GM-only one is refused. Spend and Recover work within the maximum. Equipment changes persist and the attunement limit is refused beside the control.

**Verifies:** a controller's conditions, resources and equipment.

**Result:** Unexecuted · Note:

### W-57: Other characters, other campaigns, and rediscovery
**Sign in as:** `player_a`, then `gm`.

**Steps**
1. As `player_a` open Tobin's and Sella's pages and look for the same controls.
2. As `gm` create an unpublished Knowledge claim. As `player_a` search Knowledge for its words. Publish it as `gm` and search again.
3. As `admin` create campaign `Tide Watch` on Main Timeline and add `player_a` as Player. Compare its events and lists with The Drowned Archive's.

**Expect**
- Tobin and Sella are read-only for `player_a`.
- The unpublished claim is not found; after publishing it is found.
- Events and lists from one campaign never appear in the other.

**Verifies:** control stops at the assigned character, unpublished claims stay hidden, and campaigns stay separate.

**Result:** Unexecuted · Note:

### W-58: Control removed
**Sign in as:** `player_a`.

**Steps**
1. With Mara's page open, ask Claude to remove the control assignment.
2. Try one more change, then reload.

**Expect**
- The change is refused with a clear message; after reload the controller actions are gone.

**Verifies:** removing control takes effect.

**Result:** Unexecuted · Note:

**STOP 10.** Ask the agent to remove any leftover assignment you do not need.

## 12. Accounts, sharing and profiles (stop after W-62)

### W-59: Create and manage an account
**Sign in as:** `admin`, with a private window for the new account.

**Steps**
1. **Platform accounts**, **New account**: login `walkthrough_tester`, display name `Walkthrough Tester`. Copy the one-time activation link privately.
2. In the private window open it, set a password and finish activation. Sign in, read Campaigns, sign out.
3. As `admin` edit its roles: tick **Game Master**, review, confirm. Then untick and confirm.
4. Use the reset-password action; open its link in the private window and set a new password.
5. Disable the account and try to sign in. Re-enable it and sign in.

**Expect**
- The activation link works once. A role changes only after confirming. A disabled account cannot sign in and gets the same generic refusal as a stranger; re-enabling restores access. Reset replaces the old password.

**Verifies:** the account screens: create, activate, reset, disable and role changes.

**Result:** Unexecuted · Note:

### W-60: Account page, public profile and reveals
**Sign in as:** `player_b`, then `gm`, `observer`, `player_a` and `admin`.

**Steps**
1. As `player_b` open **Account** from the user menu and try a wrong current password once.
2. As `gm` open Mara's **Public profile**, write `A scholar of the tide.` and save the draft without releasing it. As `observer` try to open Mara. Release it; `observer` reloads.
3. As `gm` add a revelation that discloses Mara to `observer`. `observer` reloads.
4. As `player_a` try to add a revelation for Tobin in **Access**. As `admin` give `player_a` reveal authority; `player_a` tries again. `admin` revokes it; `player_a` tries once more.

**Expect**
- The Account page is read-only apart from the password form; the wrong password is refused and you stay signed in.
- A draft profile is invisible to others; after release and a revelation `observer` sees only the public profile.
- Reveal authority is refused, allowed, then refused again.

**Verifies:** the Account page, public profiles and who can reveal a character.

**Result:** Unexecuted · Note:

### W-61: Access groups, grants and effective access
**Sign in as:** `admin`, then `player_b`.

**Steps**
1. In **Access** create group `Walkthrough Group`, add `player_b`, remove them, add again.
2. Add a resource grant allowing `player_b` to view Hollowmere. Open **Effective access** for `player_b`. As `player_b` open Hollowmere.
3. Add a deny on Hollowmere for `player_b` (tick the confirmation). Read effective access; `player_b` reloads.
4. Open the audience preview on K1.
5. Revoke the deny, the allow and the group.

**Expect**
- Effective access lists each source by label; a deny beats an allow; Hollowmere is hidden while the deny exists and returns once revoked. The audience preview agrees with effective access.

**Verifies:** access groups, grants and denies, and effective access.

**Result:** Unexecuted · Note:

### W-62: World viewer and reader roles, and ownership transfer
**Sign in as:** `admin`, then `player_b` and `gm`.

**Steps**
1. As `player_b` open **Worlds**. As `admin` give `player_b` world **Viewer** (Sharing). `player_b` reloads and opens the world and its canon page. Change to **Reader**; reload. Remove the role; reload.
2. Transfer `Empty Marsh` to `gm`. Read the receipt. As `gm` confirm it. Transfer it back to `admin` and read that receipt.

**Expect**
- Before: no world. Viewer: the world is listed with minimal information. Reader: readable canon. After removal: closed again.
- Each transfer shows a receipt naming both parties. A retry of a transfer that already completed is refused rather than repeated.

**Verifies:** the Viewer and Reader roles, and ownership transfer.

**Result:** Unexecuted · Note:

**STOP 11.**

## 13. Final passes (stop after W-65)

### W-63: Worlds filter
**Sign in as:** `admin`.

**Steps**
1. Create world `Old Harbour`. Open **Worlds**.
2. Filter by name and by archived. Clear it. Repeat with a screen reader if you have one.

**Expect**
- The list changes immediately and the result count is announced; clearing restores everything.

**Verifies:** the worlds filter.

**Result:** Unexecuted · Note:

### W-64: Keyboard, zoom and reduced motion
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. With the keyboard alone go from Home to a character page, then to the Run page of a session.
2. Set the browser to 200% and then 400% zoom. Open Home, a place page, World times and the Run page.
3. Turn on the operating system's reduce-motion setting and reload Home.

**Expect**
- Every control is reachable with a visible focus outline, and focus is never lost behind a bar.
- At 200% and 400% the page reflows without sideways scrolling (a table may scroll in its own box) and nothing is cut off.
- Nothing animates with reduce-motion on.

**Verifies:** basic keyboard use, zoom and reduced motion across the main screens.

**Result:** Unexecuted · Note:

### W-65: Screen reader pass and your own observations
**Sign in as:** `gm`, then `player_a`.

**Steps**
1. (Optional, needs a screen reader) with it running, go from Home to a character, to a claim and to the Run page by headings and landmarks.
2. Without one, just look at the whole product once more for the issues you noted on 2026-11-24: party membership lacking a "Now" option; an inconsistent left edge between screens; Character, Relationship highlighting both World and Character in the navigation; Quest layouts differing between owner and GM views; Knowledge and Quest canon badges looking inconsistent.

**Expect**
- Each page has a title and one main heading; navigation and main landmarks make sense.
- Part 2 records only. Anything you still see is a finding for you to rank, not a failure of this walkthrough.

**Verifies:** screen reader navigation and your earlier observations.

**Result:** Unexecuted · Note:

## 14. Not part of this human pass

These are covered by automated scripts or are blocked by an accepted limitation. Do not mark them Pass here.

- Deep links and refusals by typed address, the plain-player denial matrix, privacy sweeps of server responses, CSRF and origin checks, signed-out writes.
- Stale writes, repeated requests, a stopped server, failed or slow reads, "saved but behind" messages, and other simulated failures.
- API-only setup (control assignment and delegation, controller profile, authoring delegation, build scope and portrayal, claim-target grants) and the resource-tracking command. Only the agent's setup in W-54 is used here, labelled as setup.
- Layouts at many exact widths, and the in-flight race and last-administrator refusals.
- Known limits: interrupted invitation reissue and an unrevocable lost link; the view tier of a `canon.edit` deny; the aggregate deny; branch typed state; no "as of the clock" status; no resource-tracking screen; AI Ask, Discord and Foundry are off; clean-install checks run in CI; the owner-deferred screen reader acceptance (the optional steps above record observations but do not close it).
