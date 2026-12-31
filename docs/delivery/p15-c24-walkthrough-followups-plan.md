# P15-C24 checkpoint plan: human-walkthrough follow-ups (with the Phase 16 access screens)

Written for: the owner deciding the open questions, and the Opus/Sonnet implementers and independent reviewers who take the slices.

**Status (Opus, 2026-12-30): planned; owner decisions recorded; nothing implemented.** The owner decided OD-C24-0 to OD-C24-10 on 2026-12-30 (§3.1). Implementation waits for C22's merge (OD-C24-0). Six implementation questions remain (§3.2, OQ-1 to OQ-6); each names the task it blocks. No code, migration, test, commit or push was made. Nothing here is reviewed, merged or accepted.

**Baseline reviewed:** `phase15/completion` at `2e9b951f784351406f140eed1c8e6568200dc2d9` (C22 records after RC45). `origin/main` is `591a19ba` (the C21 merge, PR #91); the branch is 99 commits ahead of it, all of them C22. Migration head: `166_self_manageable_conditions`. Two untracked files were present and were preserved: [the walkthrough guide](p15-c22-human-walkthrough.md) and [the session record](p15-c22-s04-session.md).

**Register rows:** [P15-C24](work-register.md#p15-c24) (the reserved separate-scope ID, reused) and its slices; [D/P16-C10](work-register.md#p16-c10) for the Phase 16 screens; the records [invite-role](work-register.md#invite-role), [invite-token](work-register.md#invite-token) and [p15-owner](work-register.md#p15-owner). The findings are logged as F-C22-062 to F-C22-068 in [validation record §3.26](p15-c22-validation-record.md#326-owner-reported-walkthrough-findings-and-their-routing-opus-2026-12-30).

**Governing sources:** [C22 plan](p15-c22-release-verification-plan.md) §1.3, §5.4 and §6.3 (Q-4); [ADR 0020](../adr/0020-scoped-system-world-and-campaign-roles.md); [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) §2 (control is not perspective, identity is shared); [ACCESS_CONTROL](../api/ACCESS_CONTROL.md) §3d (exact-match lookup), §3g (assignable characters), §3m–§3n (invitations), §3t (owner gate), §3y–§3aa (control assignments); [portal-behavior](../reference/portal-behavior.md) §4.8 and "Browsing a character is not selecting a perspective"; [DOMAIN_MODEL](../DOMAIN_MODEL.md) §2.2 (campaigns may share a timeline); [DATABASE_MODEL](../architecture/DATABASE_MODEL.md) §19; [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md) (for S03 and S05 migrations); [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification); the [grading rubric](grading.md); register sections [R08](work-register.md#r08--world-sharing) and [R11](work-register.md#r11--campaign-roles-in-invitations).

## 1. Origin, routing and conflicts

### 1.1 What the owner asked for (2026-12-30)

The owner reported seven findings from their Phase 15 human walkthrough of the portal and directed their placement:

- **Phase 15, complete before sign-off:** (1) live search for lookups, starting with user lookups; (2) optional campaign roles and character assignments on invitations; (3) Campaign World navigation; (4) one character detail destination; (5) Campaign Owner and GM access to every campaign character in the InfoBox.
- **Phase 16, scheduled together:** (6) a player access summary page with a compact read-only panel; (7) a character Access & Ownership tab.

No step-level walkthrough results were recorded: the [session record](p15-c22-s04-session.md) §3 is still empty. The findings are logged as owner-reported observations, not as case results.

### 1.2 Why this is C24 and not C22

C22 may only correct demonstrated failures against accepted requirements. It may not add features, change accepted contracts, or need an unresolved policy decision ([C22 §1.3](p15-c22-release-verification-plan.md#13-what-c22-may-change), [§5.4](p15-c22-release-verification-plan.md#54-when-a-correction-is-not-bounded)). Items 1, 2 and 5 change documented contracts, items 1 and 2 need policy decisions, and item 4 adds a merged detail view. The register keeps [D/P15-C24](work-register.md#p15-c24) "only for a substantial item the owner admits as separate scope under plan section 5.4". The owner's direction admits items 1–5 to Phase 15, so they are planned as C24.

C24 is one checkpoint: one plan (this one), five slices, one PR ([delivery boundaries](../DEVELOPMENT.md#113-phase-15-verification)). The Phase 16 items get the new provisional ID D/P16-C10. P16-C05 to C09 and P15-C25 to C36 were earlier unadopted proposal IDs; they are not reused, to avoid confusion.

### 1.3 Mapping to existing work

| # | Finding | Existing work it touches | Disposition |
|---|---|---|---|
| 1 | Live search for lookups | [R08](work-register.md#r08--world-sharing) (sharing search policy unresolved; "an indiscriminate autocomplete would expand account enumeration"); [ACCESS_CONTROL §3d](../api/ACCESS_CONTROL.md#3d-get-campaignscampaign_ideligible-accounts-new-13e-b-checkpoint-3) (exact match, deliberately "never a directory/search endpoint"); the existing `ReferenceCombobox` (record lookups) | C24-S04 (OD-C24-1, OD-C24-2 decided) |
| 2 | Roles and character assignments on invitations | [invite-role](work-register.md#invite-role) / R11 (policy unresolved, under C22 Q-4); [invite-token](work-register.md#invite-token) (DEF-010, separate, stays open); C11 control assignments (§3y–§3aa, API-only) | C24-S05, absorbing invite-role (OD-C24-5 to OD-C24-8 decided; OQ-2, OQ-3 open) |
| 3 | Campaign World navigation | [context-navigation plan](context-navigation.md) (Infobox and World menu gates; delivered) | C24-S01. No decision |
| 4 | One character destination | Guide case W-23 ("the same sections and Back behavior either way"); C01 detail tiers; C20 controller sections | C24-S02. No decision |
| 5 | Owner and GM select any campaign character | portal-behavior "Browsing a character is not selecting a perspective" (relationship-scoped selector); migration 086 (`gm` holds `character.view_knowledge`; `campaign_owner` does not) | C24-S03 (OD-C24-3, OD-C24-4 decided; OQ-1 open) |
| 6 | Player access summary page | Access page `MemberAccessCard`; [p16-dashboard](work-register.md#p16-dashboard) (a different, player-facing dashboard) | D/P16-C10-S01 (OD-C24-9; OQ-4 open) |
| 7 | Character Access & Ownership tab | §3h–§3j (relationships, including `owner`), §3y–§3z (control); 15H/16A contracts | D/P16-C10-S02 (OD-C24-10; OQ-5 open) |

### 1.4 Status and scope conflicts found

- **CF-1: invite-role's parent ID.** The record lists its parent as `P15-C06-S02-T01`, an ID from the pre-adoption register. The adopted [P15-C06](work-register.md#p15-c06) is the worlds filter (merged PR #75), so the two share a number but are different work. The [crosswalk](work-register.md#register-p15) rows "P15-C06-S02 · Invitation roles" are historical keys. invite-role is now delivered by C24-S05; the crosswalk is left unchanged and annotated.
- **CF-2: C22 Q-4.** Q-4 asks whether invite-role is admitted before P15 exit or deferred. The owner's direction answers it **for invite-role only**: admitted to P15 as C24-S05. travel-delivery and duration-work stay under Q-4, undecided. The R11 sub-policies are now decided: `campaign_owner` is excluded (OD-C24-5), Add is the default and Replace needs a preview and confirmation (OD-C24-7).
- **CF-3: item 1 against a documented contract.** ACCESS_CONTROL §3d says the account lookup is exact-match by design, to prevent platform-wide enumeration by any `access.manage` holder. Resolved by OD-C24-1: prefix search only within accounts the caller already shares a campaign or world with, exact login for anyone else. §3d is amended in S04-T04. Record lookups are not affected: they already use live search.
- **CF-4: item 5 against a documented contract.** portal-behavior says the Character selector "stays relationship-scoped" and that browsing never makes a character selectable. DATABASE_MODEL §19 says a character is a bootstrap perspective only when the user holds `character.view_knowledge` for it. Item 5 amends both. Resolved by OD-C24-3 and OD-C24-4: Owner and GM select within the campaign's timeline context under the existing character access rules, and `campaign_owner` gains the same campaign-scoped `character.view_knowledge` as `gm`, after S03-T01 proves the scope (§2.7).
- **CF-5: control on invitations versus the Knowledge perspective.** A control assignment grants no `character.view_knowledge` (ACCESS_CONTROL §3y; ADR 0021). A player invited with control of a character could open and run it but could not select it in the InfoBox. In the walkthrough, W-20 gives players their characters through the legacy `owner` relationship, which does grant the perspective. Resolved by OD-C24-6: verified that both are needed (§2.7), so each control item on an invitation pairs the assignment with an access link and shows the resulting access. The link type is OQ-2.
- **CF-6: C22 and C24 on one branch.** The 99 unmerged C22 commits are on `phase15/completion`. A C24 PR cut from that branch would include all of C22, and C22's PR must not contain C24's features. Resolved by OD-C24-0: C22 merges first, then C24 is built and gets its own PR.
- **CF-7: W-23 is an accepted expectation that the code does not meet.** That part of item 4 is a demonstrated failure against the guide, so C22 could correct it on its own. It is planned in C24-S02 with the rest of item 4 to avoid two changes to the same routes. The W-23 result stays Fail until C24-S02 is retested.
- **CF-8: the session record.** §4 says "None recorded". It now points to the owner-reported findings and states that no step results were recorded. No result was invented.

## 2. Current behavior, with evidence

### 2.1 Lookups (item 1)

- **Record lookups are already live search.** [`ReferenceCombobox`](../../portal/src/components/authoring/ReferenceCombobox.tsx) is a WAI-ARIA 1.2 editable combobox with list autocomplete. It never accepts free text, debounces at 200 ms, aborts superseded searches, discards late responses, and supports Down/Up, Enter, Escape and Tab. About 18 consumers use it: location parent, headquarters, quest objectives, item play, Knowledge roster, NPC runtime, organization members, quest completion, relationships, session participants, travel, dungeon authoring, encounters, Knowledge authoring and claims, NPC authoring and party members.
- **Exact-login account inputs (the user lookups):**
  - [`AddCampaignMember`](../../portal/src/components/AddCampaignMember.tsx): "Find account" sends `GET /campaigns/{id}/eligible-accounts?login_name=` ([`find_eligible_campaign_account`](../../src/dnd_ai/queries/access_overview.py), exact normalized match). Every miss gets the same neutral message.
  - [`WorldSharingPage`](../../portal/src/pages/WorldSharingPage.tsx): three typed "Login name" inputs (role grant about line 803, hosting grant about line 863, "New owner's login name" for transfer about line 896), sent to the world-sharing API as exact login names.
- **A non-standard filter-then-select pattern.** [`ResourceTargetSelector`](../../portal/src/components/ResourceTargetSelector.tsx) has three text inputs ("Search locations, organizations, religions, and items", "Search events", "Search knowledge items") that filter a `<select>` and auto-select its first option (`useAutoSelectFirst`). Typing can silently change the chosen grant target.
- **Unbounded selects of records:** [`AddCharacterRelationship`](../../portal/src/components/AddCharacterRelationship.tsx) lists every active character of the world (`assignable_characters`, §3g, no pagination). [`AddMemberRole`](../../portal/src/components/AddMemberRole.tsx) lists the small role catalog, which is fine as a select.
- **Free-form text to preserve:** the invitation's "Optional email label", reasons, names, descriptions, notes, search boxes on list pages (Characters, World, Knowledge, Platform accounts), and every password or token field.
- **Platform account search** ([`AdminAccountsPage`](../../portal/src/pages/AdminAccountsPage.tsx), `GET /admin/accounts`) is an administrator directory. R08 says its permissions are "not automatically safe for world sharers".

### 2.2 Invitations (item 2)

- **Storage:** `security.campaign_invitations` has an optional email label, the token hash, the issuer's membership and the expiry. It records no intended role or character ([`create_campaign_invitation`](../../src/dnd_ai/commands/campaign_invitations.py), line 159).
- **Issue authority:** `access.manage`. Only `campaign_owner` holds it by default; `gm` does not (migration 086, `_ROLE_CAPABILITIES`). The GM therefore cannot issue invitations today.
- **Acceptance:** `_accept_locked_invitation` (line 313) locks the accepting user's membership, then the campaign, then looks again and creates or reopens the membership. It marks the invitation accepted and assigns no role. The new-account path shares it through `accept_locked_onboarding_invitation` ([invitation_onboarding.py](../../src/dnd_ai/commands/invitation_onboarding.py), line 335). A replay by the same user is idempotent; a different user is refused; revoked or expired refuses only a first acceptance. A reopened membership does not regain old character relationships or group memberships (tests in [test_api_campaign_invitations.py](../../tests/database/test_api_campaign_invitations.py): `test_ending_a_membership_then_reaccepting_...`).
- **Character control** is API-only ([walkthrough §2](p15-c22-s04-session.md#2-itinerary)). The authority, `character.assign_control`, comes only from a live built-in `campaign_owner` or `gm` role (or an assistant GM's delegation). Assign refuses `primary_controller_exists` and `control_already_assigned` (§3z).
- **The owner gate:** `access.manage` alone cannot confer `campaign_owner`; the caller must be a live built-in owner (§3t).

### 2.3 Campaign World navigation (item 3)

- The sidebar's **Campaign** group ([`CampaignHomeNavGroup`](../../portal/src/components/CampaignHomeNavGroup.tsx)) offers Campaign Home, the campaign list and "View all campaigns". It has no World link.
- "Campaign world" is the last entry of the world-level **World** group ([`WorldsNavGroup`](../../portal/src/components/WorldsNavGroup.tsx), about lines 211–222), after All worlds, World overview, Timelines, Published canon and Sharing. [`PortalSidebar`](../../portal/src/components/PortalSidebar.tsx) lines 58–59 record this as a choice.
- Campaign Home ([`CampaignHomePage`](../../portal/src/pages/CampaignHomePage.tsx)) shows the summary, the clock, [`GmToolsCard`](../../portal/src/components/GmToolsCard.tsx) (world times, parties, record an event, player conditions) and [`GetStartedCard`](../../portal/src/components/GetStartedCard.tsx) ("Manage your worlds and timelines" goes to `/worlds`, the world-level list). Neither links to `/app/:campaignId/world`.
- The context panel (`HierarchyContextPanel`) shows World › Timeline › Campaign › Character on every campaign page, so context stays visible once the page is reached. Route meta puts `campaign.world` under the `world` task root ([`routeMeta.ts`](../../portal/src/navigation/routeMeta.ts) line 145).

### 2.4 Character destinations (item 4)

There is one identity (the `core.entities` UUID, ADR 0021) and one read family (`GET /campaigns/{c}/characters/{id}` plus `/sheet`, `/relationships`, `/inventory`, `/parties`), but two routes and three compositions:

| Entry | Link producer | Destination | What a `canon.edit` holder sees | What others see |
|---|---|---|---|---|
| Characters list | [`CharactersBrowser`](../../portal/src/components/CharactersBrowser.tsx) line 133 | `/characters/:id` | Sheet; no Details or Relationships section ([`CharacterRecordNav`](../../portal/src/components/characters/CharacterRecordNav.tsx) lines 67 and 86–87); "Open in World" ([`CharacterManageLinks`](../../portal/src/components/CharacterManageLinks.tsx) line 44) | Sheet or summary or profile, with Details as a link out to `/world/character/:id` |
| Campaign World card | [`WorldCard`](../../portal/src/components/WorldCard.tsx) line 33 | `/world/character/:id` | The World record **editor workspace** ([`CampaignWorldDetailPage`](../../portal/src/pages/CampaignWorldDetailPage.tsx) line 58, [`WorldRecordWorkspace`](../../portal/src/components/world/WorldRecordWorkspace.tsx)) | Details panels with the shared record nav (lines 146–165) |
| InfoBox perspective choice | `selectionTransitions` | `/characters/:id` | Same as the Characters row | Same as the Characters row |
| Event explanations, relationship participants | `EventExplanation`, `CharacterRelationshipsSection` | `/characters/:id` | As above | As above |

PCs, NPCs and generic characters (creatures) all use [`CharacterBoundary`](../../portal/src/components/CharacterBoundary.tsx). NPCs add "Run this NPC" and portrayal links. A player-controlled creature gets controller sections (C20) on the sheet. W-23 expects one consistent set of sections; for a GM it does not hold.

### 2.5 Owner and GM character selection (item 5)

- **Opening works today.** `resolve_character_view_tier` ([api/access.py](../../src/dnd_ai/api/access.py), line 648) gives the full tier to any `canon.edit` holder, and both `gm` and `campaign_owner` hold `canon.edit`. Either can open any character of the world that they can discover, including characters outside the party or encounter. The gaps are in what can be *selected*, and in unpublished characters, which need `world.canon.read_private` (ADR 0020 D6).
- **Selection does not work.** The bootstrap candidate list ([queries/bootstrap.py](../../src/dnd_ai/queries/bootstrap.py) lines 375–381) is built from `access.character_capabilities`. That holds only relationship and control-assignment capabilities ([domain/access.py](../../src/dnd_ai/domain/access.py), lines 2122–2142). A role capability never makes a character a candidate, so a GM or Campaign Owner with no relationship has an empty Character select ([`CharacterPerspectiveSelector`](../../portal/src/components/CharacterPerspectiveSelector.tsx)).
- **The server already authorizes a GM's perspective on reads.** `AccessContext.has_capability("character.view_knowledge", character_id=X)` includes the role baseline, and `gm` holds that capability by role (migration 086 line 133). A Campaign Owner without `gm` does not, so a perspective request is refused (`resolve_party_perspective`, line 539).
- **Who is Owner and who is GM.** `create_campaign` gives the creator both `campaign_owner` and `gm` ([campaigns.py](../../src/dnd_ai/commands/campaigns.py) line 614). An owner-only member exists only after the GM role is revoked or ownership is given to another member. In the walkthrough, `gm` holds the campaign GM role and the world Editor and Reviewer roles, and is not a World Owner.
- **Campaign scope on a shared timeline.** Characters are world entities. Nothing records that a character "belongs to" a campaign:
  - `assignable_characters` (§3g) is "every active character of the campaign's own world".
  - The Characters list is world search with `category=character`.
  - `character.character_authoring_origins` records an origin campaign only for a PC created through a campaign route by a caller without world authority, and is "not consulted" ([characters.py](../../src/dnd_ai/persistence/tables/characters.py) lines 643–775).
  - Control assignments and relationships are campaign-scoped. Party membership and Knowledge (`knowledge.entity_knowledge.timeline_id`) are timeline-scoped, so two campaigns on one timeline share both.
  - So the model **cannot** tell "this campaign's characters" from the other characters on its timeline. OD-C24-3 is the policy decision this needs.

### 2.6 Access summary and character access (items 6 and 7)

- **The existing panel:** each member's `MemberAccessCard` on the Access page ([`AccessPage`](../../portal/src/pages/AccessPage.tsx), about line 89) lists that member's roles, character relationships, direct grants and revealed characters, plus the effective-access disclosure ([`EffectiveAccessPanel`](../../portal/src/components/EffectiveAccessPanel.tsx)). It is per campaign and editable, and it does not list control assignments: the access overview omits assignment rows (§3y, "Readers").
- **Ownership** is the legacy `owner` character-relationship type in `security.membership_character_relationships`. It belongs to one campaign membership, optionally narrowed by `timeline_id` and a dated period (DATABASE_MODEL §19). There is one live row per (membership, character, type) (`ux_membership_character_relationships_active_type`), so a character may have owners in several memberships. No timeline-wide or world-wide ownership exists. `character.player_characters.player_user_id` is legacy and unset by current commands (15H table).
- **Control** is a control-assignment row in the same table. It is campaign-scoped, with at most one live primary per character per campaign and one live assignment per membership and character. It is written only by the §3z routes, and the current-control read is limited to `assign_control` holders.

### 2.7 Verification for the owner decisions (code reading at `2e9b951f`, 2026-12-30)

These are read from the code, not from a running system. S03-T01 and S05-T01 turn them into database tests before anything depends on them.

**Authorization scope of role capabilities (OD-C24-4).**

- Role capabilities come only from the caller's own live roles in the request's campaign. The resolver joins `security.membership_roles` on the caller's membership, requires the role unrevoked, unexpired and active, and the capability active. Built-in roles are template rows with `campaign_id IS NULL`, reached only through a membership in the campaign ([domain/access.py](../../src/dnd_ai/domain/access.py), about lines 1269–1275 and 1460–1471).
- So a capability added to the built-in `campaign_owner` template reaches every campaign's owners, but in each case only inside that campaign. A custom campaign role that reuses the code `campaign_owner` is not the template and gains nothing, which is the same distinction §3t draws.
- **A role capability is not character-scoped.** `AccessContext.has_capability(code, character_id=X)` starts from the role set for any `X`, including a character of another world or a missing one (lines 461–463). Only resource-grant `deny` and the whole-character deny narrow it.
- The character read checks the world (`get_character_view` raises `CharacterNotFoundError` when the character's world is not the campaign's timeline world, [queries/character.py](../../src/dnd_ai/queries/character.py) lines 187–190).
- **The Knowledge character-only perspective does not check the world** ([api/knowledge.py](../../src/dnd_ai/api/knowledge.py), `resolve_member_knowledge_perspective`, about lines 565–576). A foreign id finds no knowledge rows, because knowledge is filtered by the campaign's timeline, so nothing leaks. But it is not refused either.
- Today this affects only `gm`. It would affect `campaign_owner` once the capability is added. S03's shared selection rule adds the world and timeline check, so both roles are bounded by the campaign's timeline world.

**Unpublished and inactive characters (OD-C24-3, OQ-1).**

| Read or rule | Draft (unpublished) | Archived or superseded | Inactive (deactivated) | Source |
|---|---|---|---|---|
| Character detail, non-`canon.edit` | NPC definition hidden (404) | Readable, for history | Not established by reading | `_require_published_character`, [api/characters.py](../../src/dnd_ai/api/characters.py) about lines 517–533 |
| Character detail, `canon.edit` (Owner, GM) | Readable | Readable | Not established by reading | Same function (`can_edit_canon`); the player-character gate `build_pc_gate(..., mode="reference")` about lines 495–514 |
| Bootstrap relationship perspective | — | — | Not selectable | `test_a_relationship_to_a_deactivated_character_is_not_selectable` ([test_query_bootstrap.py](../../tests/database/test_query_bootstrap.py)) |
| Control assignment in effect | Not in effect | Not in effect | Not in effect | §3y: "its character active and canon" |
| `assignable_characters` (§3g) | Included if active | Excluded | Excluded | "currently active" lifecycle only |
| Knowledge character-only perspective | No check | No check | No check | `resolve_member_knowledge_perspective` |

The existing rules disagree. That is why no status filter is set until S03-T01 has recorded the runtime matrix (OQ-1).

**Control and the InfoBox (OD-C24-6).**

- A control assignment confers `discover`, `view_summary`, `view_full`, `view_inventory`, `control`, `edit_mechanical_state` and the two player-profile codes, but **not** `character.view_knowledge` (`_CONTROL_ASSIGNMENT_SET`; ACCESS_CONTROL §3y).
- The bootstrap lists a perspective only for `character.view_knowledge` (§2.5).
- Of the legacy access-link types, `owner`, `primary_controller`, `co_controller` and `portrayer` confer it (`BUILTIN_RELATIONSHIP_CAPABILITIES`, domain/access.py lines 169–207).
- So an invitation that is to make a character selectable must add both a control assignment and an access link (OQ-2).

**Campaign scope of the rows Replace may touch (OD-C24-7).**

- Roles: per membership, which is per campaign.
- Control assignments: `campaign_id` is denormalized and immutable on the row; one live primary per (campaign, character); one live assignment per (membership, character).
- Access links: per membership, with one live row per (membership, character, type).
- A player in two campaigns on one timeline holds separate rows in each. Replacing in one campaign cannot reach the other if every statement is keyed by the invited campaign's id. S05's tests prove that with the same character in both campaigns.
- The InfoBox perspective in each campaign comes from that campaign's own membership rows, so a player who co-controls Sella in two campaigns holds two assignments and two access links. Removing the pair in one campaign leaves the other campaign's control and selection intact. Within one membership, a link is kept while an assignment depends on it (OD-C24-7a).

## 3. Owner decisions and open implementation questions

### 3.1 Decisions recorded (owner, 2026-12-30)

Each row quotes the owner's decision as received and states what the plan does with it. Already-decided policy (the D3 owner gate, ADR 0021's separation of control and perspective, A-1/A-2) is reused, not reopened.

| ID | Owner decision | How the plan applies it |
|---|---|---|
| OD-C24-0 | **Merge C22 before C24.** | C22 finishes on its own §11.24 order: human session, S04 review, S05 release review, PR and CI, merge. C24 implementation starts only after that merge, on `phase15/completion`. C24 then gets its own PR. |
| OD-C24-1 | **Approve account prefix search scoped to accounts the caller already shares a campaign or world with. Keep exact-login lookup for new contacts.** | The prefix search returns only active accounts that hold an open membership in a campaign where the caller has `access.manage`, or a world role on a world where the caller has `world.share`. Any other account is found only by its exact login name, as today. ACCESS_CONTROL §3d is amended (S04-T04). |
| OD-C24-2 | **Require explicit selection in grant pickers.** | The three filter-then-select grant pickers are replaced by `ReferenceCombobox`, with no auto-selection. Nothing is chosen until the person picks an option. |
| OD-C24-3 | **Use the campaign's timeline context and existing character access rules for Owner and GM InfoBox selection. Campaigns on the same timeline share character records. Verify how unpublished and inactive characters behave before setting any status filter.** | The selectable set is the characters the caller can open through the existing character read in the campaign's own timeline world, excluding a whole-character deny. Characters shared by campaigns on that timeline are included. **No status filter is set yet**: S03-T01 runs the status verification matrix (§2.7, OQ-1) first. |
| OD-C24-4 | **Give Campaign Owners the same campaign-scoped "view what this character knows" capability as GMs, subject to the same checks. Verify the authorization scope before finalizing the migration approach.** | Code reading confirms role capabilities are campaign-scoped (§2.7). The proposed approach is a `security.role_capabilities` row on the built-in `campaign_owner` template, as migration 086 did for `gm`. It is finalized only after S03-T01's database tests prove the scope. |
| OD-C24-5 | **Exclude the Campaign Owner role from invitations.** | The eligible roles are built-in `gm`, `assistant_gm`, `player` and `observer`, plus the campaign's own active custom roles. The built-in `campaign_owner` is refused at issue and at acceptance. |
| OD-C24-6 | **An invitation granting character control must let the recipient select that character in the InfoBox after acceptance. If control requires both a control assignment and an access link, apply them together and show the resulting access in the invitation.** | Verified: it does need both (§2.7). Each control item on an invitation is a pair, a control assignment plus a controller-type access link, applied in the same transaction. The issue form, the pending list and the acceptance preview show the resulting access in words. The link type is OQ-2. |
| OD-C24-7 | **Default to Add. Require a preview and confirmation for Replace. Replace affects only the recipient's eligible assignments in the invited campaign and preserves ownership. Test that assignments in another campaign survive even when both campaigns use the same character.** | Two independent modes, roles and character control, each defaulting to Add. Replace removes only the recipient's own eligible rows whose `campaign_id` is the invited campaign. It never removes an `owner` relationship, the built-in `campaign_owner` role, the last access manager, or another member's rows. A Replace invitation cannot be accepted without the server-computed preview and an explicit confirmation. Which rows are "eligible" is OQ-3. |
| OD-C24-7a | **(Approved 2026-12-30, with the plan.) A paired access link stays in place while any surviving assignment depends on it.** | Replace removes a controller-type access link (`primary_controller` or `co_controller`) only when, after the change, no live control assignment of the same membership on the same character remains or is being added. A link that an assignment still depends on is kept, whatever OQ-3 decides about other links. Links and assignments in another campaign are separate rows of a separate membership and are never touched (§2.7). The R-09 retest proves this with the same character controlled in both campaigns. |
| OD-C24-8 | **Acceptance is atomic, rechecks authorization, and cannot restore a revoked assignment on replay.** | Membership, roles, control assignments and access links commit together or not at all. Acceptance re-judges the issuer and every target. A refusal writes nothing and leaves the invitation pending. A replay returns the original receipt and writes nothing. |
| OD-C24-9 | **Keep the read-only player panel, editable Player Summary page and character Access & Ownership tab in Phase 16. Scope summary visibility to the campaigns the viewer manages.** | P16-C10 only. A viewer sees a player's summary section for a campaign only if the viewer manages that campaign. The meaning of "manages" is OQ-4. |
| OD-C24-10 | **Reuse the existing Owner relationship. Leave authority to transfer ownership of a timeline-shared character open for Phase 16.** | Ownership in P16-C10 is the live `owner` relationship, edited with §3h–§3j. No ownership-transfer action is planned until OQ-5 is decided. |

### 3.2 Open implementation questions

These are what remains after the owner decisions. Each has a recommendation; none blocks this documentation change.

| ID | Question | What is known | Recommendation | Blocks |
|---|---|---|---|---|
| OQ-1 | **Status filter for Owner/GM selection.** Which of unpublished, archived, superseded and inactive characters may be selected? | §2.7 lists the code-read behavior, which is inconsistent across reads: a `canon.edit` holder can open draft and archived characters, but control assignments and relationship perspectives need active (and canon) characters. Knowledge applies no status check to a character-only perspective. | S03-T01 runs the matrix in a database test and records the result. Then set the filter to match the strictest existing perspective rule: active and canon, as control assignments and relationship perspectives require. Archived and draft characters stay openable but not selectable. The owner confirms the matrix before T02. | S03-T02 and T03 (the filter only; the rest of T01 proceeds) |
| OQ-2 | **Which access link is paired with control on an invitation?** | Of the existing types, `primary_controller`, `co_controller`, `owner` and `portrayer` confer `character.view_knowledge` (`BUILTIN_RELATIONSHIP_CAPABILITIES`). `primary_controller` and `owner` also confer `character.view_private`. | Pair by name: a primary control assignment with a `primary_controller` link, a co-control assignment with a `co_controller` link. This matches what the Access page offers today, never creates `owner`, and is shown in words ("can view this character's private details" for the primary). The alternative is `co_controller` for both, to withhold private details from a primary invited this way. | S05-T01 |
| OQ-3 | **Which of the recipient's rows does Replace remove?** | Roles and control assignments are campaign-scoped (`campaign_id` on the row). Access links of the controller types are the pairs above. | Roles mode: the recipient's other live roles in the invited campaign, except the built-in `campaign_owner`. Control mode: the recipient's other live control assignments in the invited campaign, plus the `primary_controller` and `co_controller` links on those same characters, except a link that a surviving or newly added assignment still depends on (OD-C24-7a). Never `owner`, `viewer`, `portrayer` or approved-viewer links, never rows in another campaign. | S05-T02 |
| OQ-4 | **What does "manages" mean for Player Summary visibility, and does a player see their own summary?** | `access.manage` covers roles and access links. Control is under `character.assign_control`, which a GM holds without `access.manage`. | "Manages" means holding `access.manage` or `character.assign_control` in that campaign, and each section shows only what that authority covers. A player sees their own summary read-only. Both need owner confirmation. | P16-C10-S01 |
| OQ-5 | **Who may transfer ownership of a character shared by campaigns on one timeline?** | Ownership is per campaign membership, so several campaigns can each have owners of the same character. | Left open by the owner for Phase 16. Until decided, P16-C10-S02 edits owners only within the campaign, with no transfer action. | A transfer action in P16-C10-S02 |
| OQ-6 | **Search indexes.** Does prefix search need new indexes on normalized login and display name? | Not measured. | Decide in S04-T01 from the query plan on a realistic account count; add a migration only if needed. | Nothing (inside S04-T01) |

## 4. Phase 15 slices (C24), in implementation order

Order: **S01 → S02 → S03 → S04 → S05.**

- Nothing starts before C22 is merged (OD-C24-0).
- S01 and S02 are portal-only and need no decision. S02 gives S03 the single destination a selection opens.
- S03 settles the selectable character set (OD-C24-3, OQ-1) that S05's character picker reuses.
- S04 is independent of S03. It comes before S05 so S05's issue form is built on the reviewed combobox for any account field it gains.
- S05 is the largest slice (migration and transactional acceptance) and goes last.

Each slice gets one independent review. Each task is one commit.

### 4.1 <a id="c24-s01"></a>S01: Campaign World in campaign navigation (item 3)

**Intended behavior.**

- The sidebar Campaign group lists **World** directly under Campaign Home. It links to `/app/:campaignId/world` for any member with `campaign.view`, and is shown as unavailable ("Select a campaign first") with no campaign.
- Campaign Home gets a **World** entry in its summary area for every member. It names the world and timeline, for example: "The Saltmarch · Main Timeline. World records are shared by every campaign on this timeline." It links to Campaign World.
- The Campaign World page heading area shows the world and timeline names from the campaign's own bootstrap, plus the same sharing sentence. The context panel is unchanged.
- The existing "Campaign world" item in the World group stays (preserving entry points). The world-level pages are unchanged.

**Acceptance.**

- A1: every campaign role reaches Campaign World from the Campaign group in one step, and from Campaign Home in one step.
- A2: the link carries the campaign task and the destination keeps World › Timeline › Campaign in the context panel.
- A3: no link goes to a `/worlds/...` route for a campaign-only member (CNC-1 rule).
- A4: the sharing sentence appears only when the campaign's timeline is known, with no guessed names.
- A5: sidebar keyboard behavior and the collapsed-sidebar title are unchanged.

**Impact.** Portal only: `CampaignHomeNavGroup`, `CampaignHomePage` (a small `CampaignWorldCard`, or an entry in `GetStartedCard` for all roles), and the Campaign World heading. No API, data or migration. Route meta may move `campaign.world`'s nav highlight to the Campaign group; if it does, the breadcrumb root stays `world`.

**Tests.** Existing: [PortalSidebar.test.tsx](../../portal/src/components/PortalSidebar.test.tsx), [App.worldNavigation.test.tsx](../../portal/src/App.worldNavigation.test.tsx), [CampaignHomePage.test.tsx](../../portal/src/pages/CampaignHomePage.test.tsx). Gaps:

- a Campaign group link per role (owner, GM, player, observer) and the no-campaign disabled state;
- the Home entry with world and timeline names;
- no `/worlds/` link for a campaign-only member;
- the active-state highlight.

**Tasks.** S01-T01: Campaign group link and Home entry, with the tests above. S01-T02: the Campaign World heading context sentence, plus the portal-behavior §4 navigation text.

### 4.2 <a id="c24-s02"></a>S02: One character detail destination (item 4)

**Intended behavior.** `/app/:campaignId/characters/:characterId` is the one character destination in campaign context, for PCs, NPCs and generic characters alike.

- **Sections**, each offered only when the character read's `sections` grants it: **Sheet** (or **Summary** or **Profile** at lower tiers), **Details** (the world details now on `/world/character/:id`: identity, species, size, origin, affiliations, released public profile, described in-page instead of linked out), **Relationships**, **Inventory** and **Parties**. Editors get Details and Relationships too (today `CharacterRecordNav` drops them for `canon.edit`).
- **Entries:**
  - Campaign World people cards ([`WorldCard`](../../portal/src/components/WorldCard.tsx), category `character`) and Knowledge subjects (`knowledgeSubject.ts`) link to it.
  - The Characters list, the InfoBox choice, events and relationship participants already do.
  - The InfoBox character panel ([`CharacterContextDetails`](../../portal/src/components/CharacterContextDetails.tsx)) gains an "Open character" link to the same address.
- **Editors' workspace.** The World record workspace remains the authoring tool for publication, sources, review, relationships authoring and Run this NPC. It is reached by the existing "Open in World" (renamed **Manage in World**), never by a browse link. Review-queue links keep going to the workspace, because that is an authoring task.
- **Old addresses.** `/world/character/:id` for a reader without `canon.edit` replaces itself with `/characters/:id?section=details`, carrying the task state. For an editor it stays the workspace. Bookmarks keep working.
- **Back and breadcrumb** follow the task the record was opened in, as `retainedState` does today. Opening never changes the selected perspective, ownership or control.

**Acceptance.**

- A1: for each of owner, GM, player_a (own PC), player_b (another PC), observer and a public-tier reader, the same character opened from Characters, Campaign World and the InfoBox renders the same sections in the same order with the same main section.
- A2: an editor additionally has Manage in World, Edit, Builds, Public profile, and Run this NPC (NPCs).
- A3: a reader's old `/world/character/:id` lands on Details without a history entry.
- A4: no request is made for a section the read did not grant (C01 tier rule).
- A5: an NPC, a PC and a generic character controlled by a player each show their kind eyebrow, and controller sections appear only for an in-effect controller (C20).
- A6: W-23 passes as written.

**Impact.** Portal only: `CharacterRecordNav` (Details as an in-page section on the `sheet` route; editors included), `CharacterSheetRoutePage` (mount the details panels from `CharacterDetailPage`), `WorldCard`, `knowledgeSubject.ts`, `CampaignWorldDetailPage` (reader redirect), `CharacterManageLinks` (label), `CharacterContextDetails` (link). No API: the detail, sheet, relationships, inventory and parties reads exist. No migration.

**Tests.** Existing: [App.characterRecord.test.tsx](../../portal/src/App.characterRecord.test.tsx), [App.characterShell.test.tsx](../../portal/src/App.characterShell.test.tsx), [CampaignWorldDetailPage.test.tsx](../../portal/src/pages/CampaignWorldDetailPage.test.tsx), [CharacterDetailPage.test.tsx](../../portal/src/pages/CharacterDetailPage.test.tsx), [WorldRecordWorkspace.breadcrumb.test.tsx](../../portal/src/components/world/WorldRecordWorkspace.breadcrumb.test.tsx), `CharacterManageLinks.publicProfile.test.tsx`. Gaps:

- a three-entry equivalence matrix (Characters, World, InfoBox) × persona × kind;
- an editor getting Details and Relationships on the canonical route;
- the reader redirect with no new history entry;
- Knowledge subject links;
- no request for ungranted sections after the change.

**Tasks.** S02-T01: canonical sections, editors included. S02-T02: entry links (World cards, Knowledge subjects, InfoBox link) and the reader redirect. S02-T03: portal-behavior character-page text and the walkthrough W-23 wording.

### 4.3 <a id="c24-s03"></a>S03: Campaign Owner and GM select any campaign character (item 5)

Decided by OD-C24-3 and OD-C24-4. The status filter waits for OQ-1.

**Intended behavior.**

- A live built-in `campaign_owner` or `gm` in the campaign may select, as the InfoBox character perspective, any character they can open through the existing character read in the campaign's timeline context, without any relationship or assignment.
  - The set includes characters shared with other campaigns on the same timeline (records are shared), and excludes a whole-character deny.
  - Its status filter is the one recorded under OQ-1.
  - Each role qualifies on its own. A GM needs no world Owner role.
- **What a selection does:** it changes only the reading lens. The context panel details and parties, Knowledge "the selected character's own answer", and the Characters "Selected character" link follow it.
- **What a selection never does:** write a relationship, assignment, grant or audit row, or change ownership or control.
- **Others:** `assistant_gm`, players and observers keep relationship-scoped selection. A player who accepted an invitation with control (S05) selects through the access link the invitation added.
- **The selector** becomes a searchable picker for Owner and GM (`ReferenceCombobox` over the campaign's character search). The holder's own relationship perspectives are listed first. Players keep the plain select.
- **The bootstrap** keeps listing relationship perspectives and adds `character_selection: "relationships" | "campaign_characters"` per campaign. It does not list every character.
- **One server rule.** `may_select_character_perspective(access, character_id)` is used by the bootstrap, URL adoption and every perspective-taking read, the Knowledge character-only branch included. It requires all of:
  - `character.view_knowledge` for the character, from a role or an access link;
  - the character belongs to the campaign's timeline world (closing the gap in §2.7);
  - no whole-character deny;
  - the OQ-1 status rule.

**Capability and migration (OD-C24-4).**

- Migration `167_campaign_owner_view_knowledge` (≤32 characters) adds one `security.role_capabilities` row (built-in `campaign_owner`, `character.view_knowledge`). Its downgrade deletes exactly that row.
- **The approach is final only after S03-T01's database tests show:**
  - the capability reaches an owner only in campaigns where that owner's role is live (other campaigns, revoked and expired roles get nothing);
  - a custom role coded `campaign_owner` gets nothing;
  - a per-character `deny` and the whole-character deny win;
  - the Owner and the GM get identical results for the same character and request.

**Acceptance.**

- A1: Owner-only (GM role revoked) and GM-only (no world Owner role) can each select a character outside every party and encounter. The InfoBox shows it, its Knowledge answer appears on a claim, and a reload keeps it.
- A2: access overview, control-assignment and audit reads are identical before and after selecting.
- A3: `assistant_gm`, `player` and `observer` cannot select a character they have no access link to. A URL `character_id` for one is refused with the existing non-disclosing behavior.
- A4: a character of another world, or one under a whole-character deny, is refused by URL and by the Knowledge character-only perspective. The world part is new.
- A5: each status in the OQ-1 matrix behaves as recorded, for Owner and GM alike.
- A6: on a shared timeline, a character created in the other campaign is selectable. A knowledge source restricted to the other campaign stays hidden (C16 fail-closed).
- A7: revoking the GM role (or the Owner role) clears the selection on the next bootstrap, with the existing message.

**Impact.**

- Server: `queries/bootstrap.py`, `api/access.py` (the shared rule), `api/knowledge.py` (use the rule), and the bootstrap responses in `api/local_auth.py` and `api/preview.py`.
- Migration 167.
- Portal: `selectionEligibility.ts`, `SelectedContextReconciler`, `CharacterPerspectiveSelector` and `HierarchyContextPanel`.
- Docs: portal-behavior's perspective rule, DATABASE_MODEL §19, READ_API (bootstrap), and ACCESS_CONTROL (the capability and the rule).

**Tests.**

- Existing: [test_query_bootstrap.py](../../tests/database/test_query_bootstrap.py), `test_r01_e2_perspective_snapshot.py`, `test_api_preview.py`, [CharacterPerspectiveSelector.test.tsx](../../portal/src/components/CharacterPerspectiveSelector.test.tsx), `HierarchyContextPanel*.test.tsx`, `selectionEligibility.test.ts`, `selectedContext*.integration.test.tsx`.
- Gaps:
  - the status matrix;
  - the role-scope tests above;
  - Owner-only versus GM-only;
  - the shared timeline;
  - selection writing nothing;
  - the foreign-world refusal in Knowledge;
  - migration up and down.

**Tasks.**

- S03-T01: the status and scope verification matrix as database tests (record the results for OQ-1 and OD-C24-4), migration 167, and the shared rule.
- S03-T02: the bootstrap `character_selection`, preview parity and the status filter as recorded.
- S03-T03: the portal picker, eligibility and reconciliation, with persona tests.
- S03-T04: the contract docs.

### 4.4 <a id="c24-s04"></a>S04: Live search for lookups (item 1)

Decided by OD-C24-1 and OD-C24-2. OQ-6 (indexes) is settled inside T01.

**Intended behavior.**

- **One account lookup component**, `AccountCombobox`, built on `ReferenceCombobox`'s interaction:
  - an editable combobox with list autocomplete and no free-text commit;
  - 200 ms debounce, superseded searches aborted, late responses discarded;
  - minimum 2 characters, at most 10 results.
- **Each option** shows the display name and login name. An already-member option is disabled with "Already a member".
- **States:**
  - Loading: "Searching…" in a polite live region.
  - Empty: "No eligible account found. For someone you have not shared a campaign or world with, type their full login name." The wording does not reveal whether the account exists, is inactive or is already a member, unless the account is in the caller's scope under OD-C24-1.
  - Error: "The account search failed. Try again." with a retry.
  - Refused: the panel withdraws as the current 403 handling does.
- **Keyboard:** Down/Up, Enter to choose without submitting, Escape to close, Tab to leave. Focus returns to the input after a choice is cleared.
- **Disambiguation:** two accounts with the same display name are told apart by the login name. The chosen option's user id is submitted, as the existing routes already accept (§3e takes `user_id`).
- **Scope (OD-C24-1).** Prefix matching (login name or display name, case-insensitive, normalized) covers only active accounts that hold an open membership in a campaign where the caller has `access.manage`, or a world role on a world where the caller has `world.share`. Any other active account is offered only when the typed text is its exact login name (new contacts), as today.
- **Endpoints:**
  - `GET /campaigns/{id}/eligible-accounts?q=` (keeps `login_name=` exact for compatibility);
  - `GET /worlds/{id}/sharing/eligible-accounts?q=` for world sharing.

  Both are pure reads with no audit, gated exactly as the write they feed, and bounded and ordered deterministically (display name, then login name, then id).
- **Adopt it in** Add campaign member, World sharing role grant, hosting grant and ownership transfer. The transfer keeps its confirmation and receipt (C05).
- **Grant targets (OD-C24-2):** `ResourceTargetSelector`'s three filter-then-select pickers become `ReferenceCombobox` over the same reads. Nothing is selected until the person chooses an option; typing, filtering or a new result list never chooses one, and the grant button stays disabled until a choice is made.
- **Character access:** the `AddCharacterRelationship` select becomes a combobox over the same `assignable_characters` set.
- **Unchanged:** all free-form fields of §2.1, and the Platform accounts search (an administrator directory, already live filtering).

**Acceptance.**

- A1: each adopted lookup finds an in-scope account by a 2+ character prefix of either name. An account outside the caller's shared campaigns and worlds is found by its exact login name only, never by prefix or display name.
- A2: an out-of-scope account by prefix, `disabled`, an unknown name and an inactive account get the same empty result. An already-member is shown as such only in scope.
- A3: an `access.manage` holder in campaign X cannot list members of campaign Y they do not manage.
- A4: rapid typing never shows results for an older query. A 403 or 404 mid-search withdraws the control without disclosure.
- A5: keyboard-only completion of each lookup works with visible focus.
- A6: the chosen account's id reaches the existing write, which re-checks eligibility (a target that became inactive is refused as today).
- A7: no free-form field became a picker.
- A8: in each grant picker, typing and result changes never select a target; the grant cannot be submitted until an option is chosen, and clearing the input clears the choice.

**Impact.**

- Server: queries in `access_overview.py` and `world_access.py` (bounded scoped prefix search); routes in `api/memberships.py` (or `access_overview.py`) and `api/world_sharing.py`; R01 route-plan registration for the two reads.
- Portal: `AccountCombobox`, `AddCampaignMember`, `WorldSharingPage`, `ResourceTargetSelector` and `AddCharacterRelationship`.
- Indexes: prefix search may need `text_pattern_ops` or trigram indexes on normalized login and display name. Decide in T01 from the query plan, as a migration only if needed (revision 168 if so).
- Docs: ACCESS_CONTROL §3d (and the world-sharing section), and portal-behavior lookups.

**Tests.** Existing: [test_api_access_overview.py](../../tests/database/test_api_access_overview.py) (eligible-accounts exact match), [test_world_sharing.py](../../tests/database/test_world_sharing.py), `test_api_membership_lifecycle.py`, [ReferenceCombobox.test.tsx](../../portal/src/components/authoring/ReferenceCombobox.test.tsx), [ResourceTargetSelector.test.tsx](../../portal/src/components/ResourceTargetSelector.test.tsx), `CampaignAccessPage.addRemoveMember.integration.test.tsx`, `WorldSharingPage*.test.tsx`. Gaps:

- a scope-boundary test (cross-campaign and cross-world enumeration);
- bounds and ordering;
- non-disclosure equivalence of the empty result;
- out-of-order response handling in the account component;
- auto-select removal regression;
- keyboard paths for each adopted form.

**Tasks.** S04-T01: the scoped account search query, both endpoints and database tests. S04-T02: `AccountCombobox`, adopted in Add campaign member and World sharing. S04-T03: grant-target and character-access comboboxes. S04-T04: contract docs.

### 4.5 <a id="c24-s05"></a>S05: Roles and character control on invitations (item 2)

Decided by OD-C24-5 to OD-C24-8. It uses S03's selectable character set for the picker. OQ-2 must be decided before T01 and OQ-3 before T02. Delivers [invite-role](work-register.md#invite-role) (R11). Not in scope: [invite-token](work-register.md#invite-token) (lost one-time links and reissue), which stays open with its D-4 residual.

**Intended behavior.**

- **Issue (Access › Invitations).** The form keeps the optional email label as free text and adds two optional parts:
  - **Roles:** checkboxes for the OD-C24-5 roles, with a mode of **Add** (default) or **Replace**.
  - **Character control:** a picker over S03's set (it never lists characters the issuer cannot open). Per character, choose Primary controller or Co-controller. A mode of **Add** (default) or **Replace**.
- **Each control item is a pair:** the control assignment plus the OQ-2 access link, so the recipient can select the character in the InfoBox. The form states the resulting access, for example: "Can run Mara's hit points, conditions, resources and equipment; can choose Mara in the character menu and see what Mara knows; can view Mara's private details" (the last part only for a primary paired with `primary_controller`). It also says: "Ownership is not changed."
- **Issue validation.**
  - Roles require `access.manage`.
  - Control requires `access.manage` (for the access link) and `character.assign_control` (for the assignment), so in practice the Campaign Owner, or a member holding both.
  - The built-in `campaign_owner` is refused.
  - A GM without `access.manage` still cannot issue invitations (unchanged).
- **The issue screen** says what acceptance will add. For Replace it says that the recipient's other eligible assignments in this campaign will be removed, after the recipient previews and confirms. The issuer cannot know who will accept a bearer link.
- **The pending list** shows intended roles and characters by name, with their mode and resulting access. Never ids.
- **Accept, on both paths (signed-in accept, and new-account onboarding confirm).**
  - The server computes a preview for the accepting account: "You will be given: …". For Replace it adds "You will no longer have, in this campaign: …" and "Kept: your ownership of …; everything in other campaigns".
  - Acceptance needs explicit confirmation. A Replace invitation cannot be accepted by any request that does not carry the current preview's fingerprint. A changed state returns `409 invitation_preview_stale`, nothing is accepted, and the page shows the new preview.
  - A new account has nothing to remove and sees additions only.
- **Commit, in one transaction (OD-C24-8).**
  - Lock order extends the existing acceptance order (invitation, membership, campaign), then role rows, then for each character in ascending id the §3z control lock sequence and the access-link rows.
  - Re-judge the issuer: membership open, account active, `access.manage`, and `character.assign_control` when control is present.
  - Re-judge every target: the role is active and of this campaign and not the owner role; the character is still in the S03 set and not denied; there is no primary held by someone else.
  - Create or reopen the membership. Apply roles, control assignments and access links with the existing writers' semantics.
  - Apply Replace removals (OQ-3) to the recipient's own rows **keyed by the invited campaign's id only**. Never `owner` links, never the built-in `campaign_owner`, never the last access manager.
  - Remove a controller-type access link only after the assignment changes are applied, and only if no live assignment of the same membership on that character remains or was just added (OD-C24-7a). A link still depended on stays.
  - Write one audit row per change, citing the invitation and holding no token.
  - Any refusal rolls everything back with the fixed `invitation_cannot_be_applied`, and the invitation stays pending.
- **Replay.** A repeat accept by the same user, or a lost response, returns the original receipt and writes nothing. An assignment or role revoked after acceptance is never restored. A different user is refused, as today.

**Acceptance.**

- A1: an invitation with no roles or characters behaves exactly as today on both paths.
- A2: roles only; control only; both. Each Add/Replace combination. For an existing member, a reopened member and a new account.
- A3: after accepting control, the recipient can select the character in the InfoBox and sees what it knows. The invitation, pending list and preview stated that access beforehand.
- A4: a Replace acceptance without confirmation, or with a stale preview, is refused and writes nothing. The confirmed preview equals the committed change.
- A5: **Replace never removes ownership:** the recipient's `owner` link on another character survives. **Replace never reaches another campaign:** the recipient's control assignment and access link on **the same character** in another campaign on the same timeline survive unchanged, and the character stays selectable in the InfoBox there.
- A5a: **A depended-on link stays (OD-C24-7a):** Replace keeps a controller-type link while a surviving or newly added assignment on the same character in the same membership depends on it, and removes it only once none does. A test covers Replace that re-invites control of a character the recipient already controls: the link is kept, not removed and re-created.
- A6: issuer authority lost before acceptance (`access.manage`, `assign_control`, membership ended, account deactivated): refused, nothing written, invitation still pending.
- A7: role inactive or the owner role; character no longer selectable or denied; primary held by another member: refused, nothing written.
- A8: replay after the recipient's role, control or access link was revoked restores nothing.
- A9: two acceptances racing for one primary slot: exactly one succeeds (the declared `UniqueWait` on `live_primary`).
- A10: the audit holds no token. Pending and preview reads are non-disclosing to anyone else.
- A11: the email label stays free text.

**Impact.**

- Migration (the next free revision after S03's 167 and any S04 index revision):
  - `security.campaign_invitation_role_intents` (invitation, role);
  - `security.campaign_invitation_control_intents` (invitation, character, control role, paired access-link type);
  - two mode columns on `security.campaign_invitations`, following the `assignment_period_kind` check-constraint precedent or a lookup table per DATABASE_CONVENTIONS;
  - same-campaign and same-world scope triggers like the existing invitation actor scope;
  - comments, grants and a round-trip test.
- Commands: `campaign_invitations.py` (intents, preview, apply) and `invitation_onboarding.py` (the shared apply), reusing the writers in `memberships.py`, `access_grants.py` and `control_assignments.py`.
- Query: `queries/member_assignments.py`, one member's roles, access links and control in one campaign, with explicit audiences. It is used by the preview here and reused by Phase 16.
- API: issue body, list DTO, preview route (`POST /campaign-invitations/preview`, token in the body), onboarding status carrying the preview, R01 route plans and lock declarations.
- Portal: `InvitationsSection`, `CampaignInvitationsPage`, `AcceptCampaignInvitationPage`, `InvitationOnboardingConfirm`.
- Docs: ACCESS_CONTROL §3m–§3n, DATABASE_MODEL, the tables reference and R11.

**Tests.**

- Existing: [test_api_campaign_invitations.py](../../tests/database/test_api_campaign_invitations.py), `test_campaign_invitation_concurrency.py`, `test_invitation_onboarding*.py`, `test_r01_s5b_invitation_acceptance_lock_order.py`, `test_r01_s5d_invitation_routes.py`, `test_r01_s5f_invitation_end_race.py`, `test_control_assignment_commands.py` and concurrency tests, `test_campaign_owner_gate.py`, [InvitationsSection.test.tsx](../../portal/src/components/InvitationsSection.test.tsx), `CampaignInvitationsPage*.test.tsx`, `InvitationOnboarding*.test.tsx`, `App.invitationContinuation.integration.test.tsx`.
- Gaps: everything in A1–A11, including the same-character, two-campaign survival test. The lock-order and end-race tests are extended to the new lock classes, not replaced.

**Tasks.**

- S05-T01: storage, issue validation, the paired-access rule and the list DTO.
- S05-T02: the member-assignment read, preview and atomic apply on both paths, with Replace scope, replay, authority-loss, partial-failure and concurrency tests.
- S05-T03: the portal issue form, pending list, and acceptance preview and confirm on both paths.
- S05-T04: the contract docs and closing R11.

### 4.6 Checkpoint completion gate

- Every slice is independently reviewed (PASS or PASS WITH VERIFICATION LIMITS) and every CHANGES REQUIRED is corrected and re-reviewed.
- The §5 human retest is recorded by the owner.
- Final-head CI passes (DEVELOPMENT §11.3).
- The PR is merged by the owner, after C22's merge (OD-C24-0).

Merge is not acceptance.

## 5. Human retest

### 5.1 Setup in a cleared database

`dnd_ai` is accounts-only ([walkthrough database reset](p15-c22-human-walkthrough.md#1-before-you-start)). The accounts exist; everything else is recreated through the portal, except the steps marked **agent** (control assignment is API-only until S05 ships). Use a fresh browser profile per login.

| Step | Who | Create | Needed by |
|---|---|---|---|
| S-1 | `admin` | World **The Saltmarch** with **Main Timeline** (W-06), calendar **Saltmarch Reckoning** (W-08), times **Arrival** and **Meeting** (W-13); set the clock to Meeting | All |
| S-2 | `admin` | `gm` as world **Editor** only, not Owner (W-09): the "GM without World Owner access" | R-03, R-05, R-06 |
| S-3 | `admin` | Campaign **The Drowned Archive** on Main Timeline (admin is Campaign Owner and GM) | All |
| S-4 | `admin` | Campaign **The Lamplit Quays** on the **same** Main Timeline. Revoke admin's own **GM** role there, so admin is **Campaign Owner only** | R-04, R-06, R-11 |
| S-5 | `admin` | The Drowned Archive: add `gm` (GM), `player_a` (Player), `player_b` (Player), `observer` (Observer) with Add campaign member (W-12). The Lamplit Quays: add `player_a` (Player) | All |
| S-6 | `gm` | Published in The Drowned Archive: **Mara Voss** (PC), **Tobin Reed** (PC), **Archivist Sella** (NPC), **Brine Hound** (generic character). Party **Lantern-Bearers** with Mara and Tobin from Arrival. Sella and Brine Hound are in no party or encounter | R-02, R-03, R-05 |
| S-7 | `gm` | One **unpublished** character **Unfinished Draft**. Archive one extra published NPC, **Retired Clerk** | R-05 |
| S-8 | `admin` | In The Lamplit Quays, published PC **Captain Orrin**, with no access link to anyone | R-04, R-06 |
| S-9 | `admin` | Access links: `player_a` **Owner** of Mara; `player_b` **Owner** of Tobin (W-20) | R-02, R-05, R-09, R-11 |
| S-10 | **agent** | Control: `player_b` primary controller of **Brine Hound** in The Drowned Archive. `player_a` co-controller of **Sella** in **both** campaigns, each with its paired `co_controller` access link: one assignment and link in The Drowned Archive, another in The Lamplit Quays (the same character on the shared timeline). Before R-09, confirm `player_a` can select Sella in the InfoBox in each campaign | R-05, R-09, R-11 |
| S-11 | `gm` | One Knowledge claim known only to Sella | R-03 |

### 5.2 Ordered cases

Record each as Pass, Fail, Blocked or Unexecuted, with a note, in the session record. R-01 to R-06 retest S01–S03, R-07 retests S04, and R-08 to R-12 retest S05.

| ID | Sign in as | Steps | Expect |
|---|---|---|---|
| R-01 | `admin`, `gm`, `player_a`, `observer` | Open Campaign Home. Use the Campaign group's **World**, then Back. Use the Home **World** entry. With no campaign selected (on Worlds), look at the Campaign group | One step each way. The heading names The Saltmarch · Main Timeline with the sentence that campaigns on this timeline share world records. The context panel keeps World › Timeline › Campaign. With no campaign selected the link is unavailable, with its reason. The World group's "Campaign world" still works |
| R-02 | `gm`, then `player_a`, `player_b`, `observer` | Open Mara, Sella and Brine Hound from **Characters**, from **Campaign World**, and (where selectable) from the **InfoBox**. Compare the section rows, the main section and Back | The same sections in the same order from every entry. `gm` has Sheet, Details, Relationships, Inventory and Parties, plus Manage in World; Sella also has Run this NPC. `player_b` on Brine Hound sees controller sections and the kind "Character". `observer` sees Details/Summary only. Opening never changes the InfoBox selection. W-23 passes |
| R-03 | `gm` | In the InfoBox picker search "Sel" and choose **Archivist Sella**. Open the claim from S-11. Reload. Then the agent compares the access overview, control read and audit with the state before selecting | Sella is selectable with no assignment. The claim shows Sella's own knowledge beside the canonical truth, and the selection survives the reload. Nothing was written |
| R-04 | `admin` in **The Lamplit Quays** (Owner only) | Select **Captain Orrin**, then **Mara** (created in the other campaign on the same timeline) | Both selectable: the same capability as a GM, in this campaign. No assignment written |
| R-05 | `gm`, `player_a`, `observer`, `disabled` | `gm`: look for Unfinished Draft and Retired Clerk in the picker. `player_a`: try to select Tobin or Sella. `observer`: open the picker. `disabled`: try to sign in | Draft and archived characters behave as recorded under OQ-1 (record the observed behavior and the decision in force). `player_a` can choose only Mara and Sella in The Drowned Archive: Mara through ownership, Sella through the S-10 control and its paired link. `observer` has none. `disabled` gets the generic refusal |
| R-06 | `gm` in The Drowned Archive | Search the picker for **Captain Orrin** | Selectable and openable, as a shared-timeline record. No Lamplit Quays private notes or restricted sources appear |
| R-07 | `admin` | On Add campaign member type "pla" and pick `player_b` (marked already a member), then clear. Type "obs". Type "tes" (an account sharing no campaign or world with admin, such as `tester1` if inactive, or another unshared account). Type the exact login of an unshared active account. Try "dis" and "nob". Do one full choice with the keyboard only. On World sharing, grant a role and hosting by search, start a transfer by search, and cancel at its confirmation. On a member card, open a grant picker and type without choosing | Prefix results only for accounts already shared through a campaign or world, at most 10, each with display name and login name. An unshared account appears only on its exact login name. `disabled`, inactive and unknown names give the same empty message. Loading, empty and error states are announced. Enter chooses without submitting and Escape closes. The grant picker selects nothing until an option is chosen. The invitation email label is still free text |
| R-08 | `admin` issues; `observer` accepts | Issue: role **Player** (Add) and **Co-controller of Mara** (Add). Read the resulting-access text. As `observer` open the link and read the preview. Confirm. Open the InfoBox | The invitation and the preview both say observer will co-control Mara, can choose Mara and see what Mara knows, and that ownership is not changed. After confirming, `observer` has Observer and Player, can select **Mara**, and `player_a` is still Mara's owner |
| R-09 | `admin` issues in The Drowned Archive; `player_a` accepts | Issue: character control **Replace**, **Co-controller of Brine Hound**. As `player_a` open the link. Try to accept without the preview step (Back to the link and confirm quickly if the page allows; otherwise note it is impossible). Read the preview. Cancel once. Confirm. Then, as `player_a`: in The Drowned Archive open the InfoBox picker; switch to **The Lamplit Quays**, select **Sella**, and open Sella's controller sections | Acceptance is impossible without the preview and confirmation. The preview adds co-control of Brine Hound and removes, in The Drowned Archive only, co-control of Sella. It keeps "your ownership of Mara" and everything in other campaigns, naming Sella in The Lamplit Quays. Cancel changes nothing. After confirming: **The Drowned Archive:** Sella's assignment and its link are revoked; Mara ownership kept; the picker offers Mara and Brine Hound, not Sella. **The Lamplit Quays:** Sella's co-control assignment and its `co_controller` link are unchanged (the agent compares the rows before and after); `player_a` can still select Sella in the InfoBox and run Sella's controller sections there |
| R-10 | `admin` issues; `player_b` accepts; then retry | Issue: role **Observer**, roles **Replace**. As `player_b` read the preview and confirm. Then the agent revokes the Observer role. `player_b` reloads the accept link | The preview removes Player and adds Observer, and touches no control (Brine Hound unchanged). The reload returns the earlier receipt and does **not** restore Observer |
| R-11 | `admin` issues; `gm` changes; `player_a` accepts | Issue in The Drowned Archive: **Primary controller of Tobin**. Before accepting, the agent makes `player_b` primary controller of Tobin there. As `player_a`, confirm. Then issue one with the **Player** role, and before acceptance the agent removes `access.manage` from the issuer (in a scratch campaign); accept it | Both are refused with one plain message ("This invitation can no longer be applied. Ask the person who invited you."). Nothing changed; both invitations are still pending; revoke and reissue works |
| R-12 | `admin` | Try to choose **Campaign Owner** in the invitation role list | Not offered (and refused if sent by API) |

### 5.3 What the retest does not cover

The DEF-010 lost-link recovery, the P16 screens, and performance at large world sizes are covered by their own records.

## 6. Phase 15 sign-off criteria (C24's part)

Phase 15 owner sign-off ([p15-owner](work-register.md#p15-owner)) additionally requires:

1. C22 merged first (OD-C24-0), then C24.
2. OQ-1, OQ-2 and OQ-3 decided and recorded. The S03-T01 scope and status matrix is recorded, and the migration approach confirmed.
3. C24-S01 to S05 independently reviewed, corrections re-reviewed, and final-head CI green.
4. The C24 PR merged by the owner.
5. §5.2 R-01 to R-12 recorded Pass by the owner, and W-12, W-20, W-23 and W-54 rerun on the merged head. Any Fail is either corrected or carried by an explicit owner risk decision.
6. The contract docs amended: ACCESS_CONTROL §3d, §3m–§3n and the new capability; the portal-behavior perspective rule; DATABASE_MODEL §19; READ_API bootstrap.
7. invite-role closed. Q-4 remains for travel-delivery and duration-work only.
8. The existing access entry points (Access page member card, API-only control routes) unchanged in behavior.

## 7. Phase 16: D/P16-C10, scheduled together

<a id="p16-c10-plan"></a>Gated like all P16 work: P15 owner-accepted exit, or a recorded early-slice eligibility under roadmap §6.1. The owner kept all three surfaces in Phase 16 (OD-C24-9): the read-only player panel, the editable Player Summary page, and the character Access & Ownership tab.

### 7.1 What Phase 15 must leave in place

- **C24-S05's `queries/member_assignments.py`**: one member's roles, access links and control in one campaign, with explicit audiences. P16 extends it; it does not write a second one.
- **C24-S04's `AccountCombobox`, C24-S03's selectable character set, and C24-S05's paired control-plus-access rule.** P16's control edits reuse the pairing, so a controller set on the tab can also select the character.
- **C24-S02's single character route,** with a section slot for **Access & Ownership**.
- **The existing entry points through Phase 15:** the Access page member card and the §3z routes. They are not removed before their replacements are reviewed.

### 7.2 <a id="p16-c10-s01"></a>S01: Player Summary page, and the panel as its read-only summary (item 6)

**Intended behavior.**

- The member card on the Access page shows a compact **read-only** summary: roles, owned PCs (`owner` links), and characters the player can control (in effect, ongoing or dated). It links to the **Player Summary** page, `/app/:campaignId/access/players/:membershipId`.
- The page is **editable**. It lists one section per campaign **the viewer manages** (OD-C24-9; the meaning of "manages" and any self-view are OQ-4), showing roles, owned PCs and other controllable characters.
- Edits use the existing commands only: roles under `access.manage` with the owner gate; access links under `access.manage`; control under `character.assign_control`, paired with its access link as in S05.
- The panel, the page and the character tab read one source, so each edit shows in all three on the next read.

**Acceptance.**

- A1: a viewer sees sections only for campaigns they manage, never another campaign's, even for the same player and the same timeline-shared character.
- A2: each edit is refused exactly as its route refuses it.
- A3: after an edit, the panel, the page and the tab agree on the next read.
- A4: the panel itself has no edit controls.

**Impact.** The extended `member_assignments` query and its read routes; the page and the panel summary. No migration expected.

### 7.3 <a id="p16-c10-s02"></a>S02: Character Access & Ownership tab (item 7)

**Intended behavior.**

- The canonical character route gains **Access & Ownership** for managers of the campaign (`access.manage` or `character.assign_control`), and read-only for the character's own owners and controllers. It shows:
  - **Owners:** live `owner` links in this campaign (OD-C24-10), with any timeline or period narrowing;
  - **Control:** the primary, co-controllers, "GM-operated" when there is none, and the history (§3z).
- **Two separate forms.** Ownership uses §3h–§3j; control uses §3z plus the paired access link. Neither implies the other: replacing the primary never changes owners, and removing an owner never revokes control.
- **No ownership transfer** of a timeline-shared character until OQ-5 is decided. Owners are added and removed within the campaign only.

**Acceptance.**

- A1: owner and control changes are independent.
- A2: a replace-primary race has one winner (the existing `UniqueWait`).
- A3: each change shows on the Player Summary page and the panel.
- A4: the same character's owners and controllers in another campaign on the timeline are neither shown nor changed.

**Impact.** A portal section and a read composing §3h and §3z. No new writer except the S05 pairing reused. No migration expected.

### 7.4 Phase 16 order and retest

Order: **S01 → S02.**

Retest, on the C24 setup:

- P-01: the panel summary matches the page for `player_a` and `player_b`.
- P-02: `admin` edits `player_b`'s role on the page; the panel and the tab update.
- P-03: on Brine Hound's tab, `admin` replaces the primary controller with `player_a`. Ownership is unchanged; both players' pages and panels agree; player_a can select Brine Hound.
- P-04: `admin`, as Owner only of The Lamplit Quays, sees only that campaign's section for `player_a`. `player_a`'s Drowned Archive assignments (Brine Hound after R-09) are not shown there.
- P-05: `observer` cannot open another player's page.
- P-06: no ownership-transfer action is offered (OQ-5).

## 8. Records

### 8.1 Planning (Opus, 2026-12-30)

- **Read:** the repository instructions; the work register (P15/P16 rows, R08, R11, invite-role and invite-token); the roadmap (15C, 15H, 15.9, 16A, 16E, 16G); the C22 plan (§1, §5, §6, §11.23–§11.25) and validation record (§3.24–§3.25); the [grading rubric](grading.md); the walkthrough and session record; and the code and tests cited in §2.
- **Wrote:** this plan; the register rows and record notes; validation record §3.26 (F-C22-062–068); C22 plan §11.26; the session record's §4 pointer; roadmap 15.9 and 16G notes.
- **Not done:** no implementation, migration, test run, commit or push. Nothing is marked admitted or complete beyond the owner's 2026-12-30 placement, which is recorded as owner direction.
- **Verification:** documentation-only. Run `uv run python scripts/check_documentation.py` and `git diff --check`.

### 8.2 Owner decisions recorded (Opus, 2026-12-30)

- **Received:** the owner's decisions OD-C24-0 to OD-C24-10 (§3.1), quoted as given.
- **Verified by code reading before recording** (§2.7): role-capability scope; status behavior across the character read, bootstrap, control assignments, `assignable_characters` and Knowledge; that control alone does not make a character selectable; and the campaign scoping of the rows Replace may touch. No runtime test was run; S03-T01 and S05-T01 turn these readings into database tests.
- **Changed:** §1.3, §1.4 (CF-2 to CF-6 resolved), §2.7 (new), §3 (decisions and open questions), §4 intro, §4.3 S03, §4.4 S04, §4.5 S05, §4.6, §5 (setup S-4, S-5, S-7, S-8, S-10 and cases R-04 to R-12), §6, §7. The register, C22 plan §11.26 and validation record §3.26 were updated to match.
- **Still open:** OQ-1 to OQ-6 (§3.2). None was decided by this update.

### 8.3 Plan approved, R-09 corrected (Opus, 2026-12-30)

- **Owner:** approved the plan. R-09 is corrected so that `player_a` controls Sella in both campaigns, and verifies that Replace in The Drowned Archive preserves control and InfoBox selection in The Lamplit Quays. Recorded as OD-C24-7a: a paired access link stays in place while any surviving assignment depends on it.
- **Changed:** §2.7 (per-campaign rows), §3.1 (OD-C24-7a), §3.2 OQ-3, §4.5 (commit order and A5, A5a), §5.1 S-10, §5.2 R-05 and R-09, §7.4 P-04.
- **Unchanged:** OQ-1 to OQ-6 stay at their planned decision points. C24 implementation starts after C22 merges (OD-C24-0).
- **Not done:** no implementation, migration, test run, commit or push.
- **Not done:** no implementation, migration, test run, commit or push.
