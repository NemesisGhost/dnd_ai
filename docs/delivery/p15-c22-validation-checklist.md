# P15-C22 validation checklist

**P15-C22-S01-T01 (Sonnet, 2026-12-12).** The checks C22 must run, under [plan section 7.1](p15-c22-release-verification-plan.md#c22-s01). Written for: the S01 reviewer and whoever runs S02 to S05.

**This is a list of checks, not a record of results.** No row has been run, tested, accepted or deferred. Results go to the [validation record](p15-c22-validation-record.md) and the [ledger](acceptance-ledger.md).

## How to read a row

- **Expected** comes from the cited accepted source ([plan section 4](p15-c22-release-verification-plan.md#4-accepted-requirements-as-test-expectations)), never from what the application currently does. Where no accepted source settles a point, the row says so and names an ambiguity `F-C22-<nnn>`; [all of them are listed below](#ambiguities).
- **Evidence**: `J` unit or jsdom, `D` database or API, `S` scripted real browser, `H` human, `A` assistive technology, `O` owner decision or record, `R` independent review. One kind never stands in for another ([plan section 8.1](p15-c22-release-verification-plan.md#81-evidence-kinds-never-substituted-for-one-another)).
- **Task**: a guide task (A1 to K8, L1 to L12, M1.a to M3.h), a test case, or the C22 task that runs the row.
- **Impact set** (plan section 8.4): `api:` modules under `src/dnd_ai/api`, `cmd:` under `commands`, `q:` under `queries`, `domain:` under `domain`, `ui:` portal pages or components. Names are the files a check exercises; when the impact of a change is unclear, the row reruns (section 2.3).
- **Depends**: `Q-n` is an [open owner question](p15-c22-release-verification-plan.md#63-open-questions-for-the-owner-now). It blocks only the part of the check that needs the answer.
- **History**: `H:` marks earlier evidence. It is context only and never counts as C22 evidence.

## Sources

| Key | Source |
|---|---|
| GUIDE | [First Campaign guide](first-campaign-acceptance.md), used only where it agrees with the contracts below |
| REG | [Work register](work-register.md): the named record's criteria or the DR decision table |
| PLAN | [C22 plan](p15-c22-release-verification-plan.md) |
| DEF | [Defect register](defects.md) |
| GRADING | [Grading rubric](grading.md) |
| DEV | [Development](../DEVELOPMENT.md) |
| CLAUDE | [Repository rules](../../CLAUDE.md) |
| AC | [Access control](../api/ACCESS_CONTROL.md) |
| LC | [Entity lifecycle](../ENTITY_LIFECYCLE.md) |
| PB | [Portal behavior](../reference/portal-behavior.md) |
| AUDIT | [Audit history](../reference/audit-history.md) |
| ARCH | [System architecture](../architecture/SYSTEM_ARCHITECTURE.md) |
| RECOVERY | [Database recovery](../operations/DATABASE_RECOVERY.md) |
| C20 | [C20 plan](p15-c20-controller-mechanics-plan.md) |
| C21 | [C21 plan](p15-c21-knowledge-rediscovery-plan.md) |
| ADR03 | [ADR 0003](../adr/0003-separate-world-timeline-and-campaign.md) |
| ADR04 | [ADR 0004](../adr/0004-use-event-assisted-state.md) |
| ADR05 | [ADR 0005](../adr/0005-separate-rules-definitions-from-world-instances.md) |
| ADR07 | [ADR 0007](../adr/0007-separate-knowledge-from-truth.md) |
| ADR09 | [ADR 0009](../adr/0009-separate-owning-role-from-login-roles.md) |
| ADR10 | [ADR 0010](../adr/0010-use-sort-key-ranges-for-fictional-time-intervals.md) |
| ADR15 | [ADR 0015](../adr/0015-typed-world-content-authoring.md) |
| ADR16 | [ADR 0016](../adr/0016-data-classification-and-private-data-handling.md) |
| ADR17 | [ADR 0017](../adr/0017-world-relationship-lifecycle-and-projection.md) |
| ADR18 | [ADR 0018](../adr/0018-world-creation-eligibility.md) |
| ADR19 | [ADR 0019](../adr/0019-world-visibility-and-viewer-role.md) |
| ADR20 | [ADR 0020](../adr/0020-scoped-system-world-and-campaign-roles.md) |
| ADR21 | [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md), with amendments A-1, A-2 and §4.11 |

## SET: Setup: sign-in, accounts, world, campaign, access, time (guide A to E)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-SET-01 | Administrator sign-in on an empty instance | Signs in to Campaigns; session lists the Administrator and Game Master roles and their capabilities; no world data; no secret readable in the response. | ADR20, ADR16 | p15-integration, browser | S, H (sample) | A1 | api:auth,local_auth; ui:LoginPage,CampaignsPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-02 | Login return and opening is not creating | A signed-out deep link returns after sign-in; opening a creation page sends no write. | GUIDE A2 (TC-01), ARCH §7 | p15-integration, browser | S, H (sample) | A2 | api:auth; ui:App routing | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-03 | Disabled and unknown logins | Both get the same generic refusal; no workspace; account status is never revealed. | ADR16, AC | p15-integration, browser | S, H (sample) | A3 | api:local_auth; cmd:local_auth | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-04 | Platform accounts list | Accounts show login, status and system roles; a login name confers nothing. | ADR20 | p15-integration, browser | S, H (sample) | B1 | api:auth; q:accounts; ui:AdminAccountsPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-05 | Plain personas see nothing and no platform or creation surface | No Platform accounts link or Create a world; typed addresses give Access denied; no data request succeeds. | ADR20, ADR18, AC | p15-integration, browser | S, H (sample) | B2 | api:auth,worlds; q:system_authority; ui:route guards | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-06 | World and primary timeline created atomically | One request creates one world and one timeline; creator is Owner; others see nothing. | ADR18, ADR19 | p15-integration, browser | S, H (sample) | C1 | api:worlds; cmd:worlds | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-07 | Independent second timeline | No shared events or lineage. | ADR03, LC | p15-integration, browser | S, H (sample) | C2 | api:timelines; cmd:timelines | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-08 | Calendar creation and authority | Saved once; invalid input explained per field and writes nothing; a non-Owner is refused. | ADR20, LC | p15-integration, browser | S, H (sample) | C3 | api:world_time; cmd:world_time; ui:CreateCalendarPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-09 | World and timeline edits | Edits persist; lineage and branch point are read-only. | LC | p15-integration, browser | S, H (sample) | C4 | api:worlds,timelines | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-10 | World sharing read and refusal | Owner sees roles, hosting and transfer; a non-holder gets no sharing data. | ADR19, ADR20, AC | p15-integration, browser | S, H (sample) | D1 | api:world_sharing,world_access; ui:WorldSharingPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-11 | World Editor and Reviewer grant | Author and review shared canon only; no share, transfer or manage; refusals name the reason (missing or hidden world stays neutral). | ADR20, LC §3.2a | p15-integration, browser | S, H (sample) | D2 | api:world_access; cmd:world_memberships; q:world_authority | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-12 | Campaign setup cancel and recovery | Cancel creates nothing; stale choices are cleared or rejected. | GUIDE E1 (TC-12) | p15-integration, browser | S, H (sample) | E1 | ui:CampaignSetupPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-13 | Campaign creation | Submitted once creates one campaign with a pinned ruleset and timeline; creator is campaign owner. | ADR20, ADR05 | p15-integration, browser | S, H (sample) | E2 | api:campaigns; cmd:campaigns | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-14 | Home and Settings | Empty but offers next actions; ruleset and timeline shown; edit persists. | PB | p15-integration, browser | S, H (sample) | E3 | api:summary,campaigns; ui:CampaignHomePage,CampaignSettingsPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-15 | Invitation, add-member and role assignment | Membership alone grants nothing; lookup of ineligible logins is one neutral result; roles make the difference. | ADR20, AC | p15-integration, browser | S, H (sample) | E4 | api:campaign_invitations,memberships; cmd:campaign_invitations,memberships | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-16 | Access overview and audit | Roles exactly as assigned; audit names actor, target and reason with no token. | AC, AUDIT | p15-integration, browser | S, H (sample) | E5 | api:access_overview,audit_history | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-17 | Named world times | T0 to T4 and a narrative moment in order; invalid input writes nothing; calendar creation stays Owner-only. | ADR10, LC | p15-integration, browser | S, H (sample) | E6 | api:world_time; ui:WorldTimesPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-SET-18 | Advance and correct the clock | Each change records a causal event; refused and cancelled changes write nothing; members read the time only. | ADR04, PB | p15-integration, browser | S, H (sample) | E7 | api:campaign_clock; cmd:campaign_clock; ui:CampaignClockCard | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |

## BLD: Setting, characters and preparation (guide F to H)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-BLD-01 | Places hierarchy and draft concealment | Published hierarchy readable by members; a draft is indistinguishable from a missing id. | LC §3.3 | p15-integration, browser | S, H (sample) | F1 | api:location_authoring,world_explorer; q:world_explorer | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-02 | Every location category and hierarchy guards | All supported categories create and edit; cycles and unsafe archive refused with a reason. | ADR15, LC | p15-integration, browser | S, H (sample) | F2 | cmd:locations; ui:location pages | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-03 | Organizations and religion | Typed fields persist within the world; cycles refused; drafts concealed. | ADR15 | p15-integration, browser | S, H (sample) | F3 | cmd:organizations,religions | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-04 | NPC with GM-only background | No player response contains GM background text. | ADR16, LC §3.3 | p15-integration, browser | S, H (sample) | F4 | api:npc_authoring; q:character | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-05 | Two player characters | Created and published by the GM; discoverable without sheet access. | ADR20, ADR21 §4.4 | p15-integration, browser | S, H (sample) | G1 | api:player_character_authoring; cmd:player_characters,character_authoring | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-06 | Player to character link | Each player selects only their own; no user field on the identity form. | ADR21 §1, AC | p15-integration, browser | S, H (sample) | G2 | api:access_grants; q:bootstrap | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-07 | Starting state and immutable builds | Initialized once per campaign; saving does not activate; activation keeps the earlier build and records an event. | ADR21 §3.1, §5; AC §3ac | p15-integration, browser | S, H (sample) | G3 | api:character_builds,character_state; q:character,campaign_character_core | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-08 | Parties and temporal membership | Join inclusive, leave exclusive; overlap refused; party membership grants no character authority. | REG member-time, DEF DEF-007 | p15-integration, browser | S, H (sample) | G4 | api:parties; cmd:party_members; q:party_membership_period | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-09 | One coherent character record | Same sections and Back behavior on both entry paths; denied inventory is explained. | PB | p15-integration, browser | S, H (sample) | G5 | ui:CharacterDetailPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-10 | Relationships between records | Typed fields and roles save atomically; player sees no GM interpretation. Restore-reason collection is not settled (see V-DEF-10). | ADR17 | p15-integration, browser | S, H (sample) | G6 | api:relationships,relationship_authoring | Q-2 (restore only) | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-11 | Organization members and offices | Public office visible to players, non-public member absent; status is an event. Status at Now for a future date is not settled (see V-DEF-08). | ADR17 | p15-integration, browser | S, H (sample) | G7 | api:organization_authoring; q:organization,organization_members | Q-1 (TC-36 status only) | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-12 | Schedule sessions and participants | Distinct server numbers; a role mismatch is refused naming the real reason; planned start is not world time. | PB, ADR21 §1 | p15-integration, browser | S, H (sample) | H1 | api:session_authoring,sessions; cmd:session_authoring | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-13 | Run page staged navigation | One section at a time; unsaved input survives section changes and Back/Forward. | GUIDE H2 (TC-23), PB | p15-integration, browser | S, H (sample) | H2 | ui:SessionRunPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-14 | Quest definition | Order persists; cycles refused; player sees no GM notes or GM-only objective; defining activates nothing. | ADR15, LC | p15-integration, browser | S, H (sample) | H3 | api:quest_authoring; cmd:quest_definitions | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-15 | Knowledge claims, review and publication | Claim visible to players only after publication; source reference never reaches a player. | ADR07, LC §3.3 | p15-integration, browser | S, H (sample) | H4 | api:knowledge_authoring; q:knowledge; ui:KnowledgeClaimPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-16 | Dungeon structure | Areas belong to the dungeon; structural edits create no play events. | ADR04 | p15-integration, browser | S, H (sample) | H5 | api:dungeon_authoring | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-17 | Concealed route | Concealed route details absent from player reads. | ADR16 | p15-integration, browser | S, H (sample) | H6 | api:location_authoring; q:world_explorer | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-18 | Item definitions | World-owned; draft yields no instance; players have no management surface. | ADR05 | p15-integration, browser | S, H (sample) | H7 | api:item_definition_authoring | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-19 | Item instances | Require a published definition; start as drafts. | ADR05, LC | p15-integration, browser | S, H (sample) | H8 | api:item_authoring; cmd:item_instances | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-20 | NPC portrayal | Versioned; unchanged save adds no version; never reaches a player. | ADR21 §7, AC §3ad | p15-integration, browser | S, H (sample) | H9 | api:npc_portrayal,character_portrayal | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-21 | Encounter preparation | No combat events; duplicates refused. | ADR04, PB | p15-integration, browser | S, H (sample) | H10 | api:encounter_preparation | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-BLD-22 | Provenance | Attach and detach do not revise the record; players cannot read it. | ADR16, LC | p15-integration, browser | S, H (sample) | H11 | api:sources; q:provenance | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |

## RUN: Session run (guide I)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-RUN-01 | Start session, log and clock bar | Explicit start only; one running session; player sees no GM markers or run controls. | PB, LC | p15-integration, browser | S, H (sample) | I1 | api:session_play; cmd:session_play | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-02 | Record, void and correct an event | Original preserved with a correction record; nested correction refused; players never see GM-only text. | ADR04, LC §8.2, AC §3ae | p15-integration, browser | S, H (sample) | I2 | api:events,event_corrections; cmd:event_corrections | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-03 | Clock advance with cause and explanation | Cause linked; members see the explanation only through an event they may open; admin reason stays in audit. | REG DR-4, PB CP-9b | event-explain | S, H (sample) | I3 | api:campaign_clock,event_explanations; q:event_explanations | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-04 | Travel for individuals and party | Only eligible travellers move; refusals are atomic. Membership instant for party travel is not settled (see V-REL-07). | ADR04, LC | p15-integration, browser | S, H (sample) | I4 | api:travel; cmd:travel | Q-4 (party instant only) | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-05 | Quest runtime | Objective completion is a hint; prerequisites guide only; reversal keeps history. | ADR04, PB | p15-integration, browser | S, H (sample) | I5 | api:quest_runtime; cmd:quest_runtime | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-06 | Knowledge runtime | Each action records an event; beliefs never change canonical truth. | ADR07 | p15-integration, browser | S, H (sample) | I6 | api:knowledge_runtime; cmd:knowledge_runtime | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-07 | Dungeon runtime | Runtime changes never rewrite structure; players see no hidden structure. | ADR04 | p15-integration, browser | S, H (sample) | I7 | api:dungeon; cmd:dungeon_state | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-08 | Items in play | Event-backed; equipped item cannot transfer; quantities never negative; ownership changes only by explicit intent. | ADR21 §3.1.1, LC | p15-integration, browser | S, H (sample) | I8 | api:items; cmd:item_operations; q:inventory | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-09 | NPC runtime | HP change records a causal event in this campaign; untracked resource is refused, never created by adjustment; players cannot operate NPC controls. | ADR21 §3.2, AC §3ac | p15-integration, browser | S, H (sample) | I9 | api:character_state; cmd:character_state | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-10 | Encounters | Start opens round 1; HP never below zero; end is read-only; discard records no play event. | ADR04, PB | pilot-encounter, encounter-refs | S, H (sample) | I10 | api:encounters; cmd:encounter_operations | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-RUN-11 | Review and end the session | Cancel leaves it running; completion records world and real-world end. | PB | p15-integration, browser | S, H (sample) | I11 | api:session_play; ui:SessionRunPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |

## REV: Review of state and member views (guide J)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-REV-01 | Completed session is read-only; archive and restore | No play command succeeds; restore returns it to completed. | LC | p15-integration, browser | S, H (sample) | J1 | api:sessions; cmd:sessions | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-REV-02 | Member-safe roster | Only discoverable participants; no hidden id, placeholder or count; participation grants nothing. | REG roster (DR-3) | roster | S, H (sample) | J2 | api:sessions; q:session,pc_visibility | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-REV-03 | Knowledge as player and observer | Own belief plus eligible parties; no canon-only claims or truth fields; canonical wording cannot be probed by search. | ADR07, AC | p15-integration, browser | S, H (sample) | J3 | api:knowledge; q:knowledge_browse | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-REV-04 | World browse counts and state | Counts equal authorized lists; browse state survives navigation; hidden flag grants a player nothing. | LC §3.3, PB | p15-integration, browser | S, H (sample) | J4 | api:world_explorer; ui:CampaignWorldPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-REV-05 | Member preview | Matches the member's own projection; no request before a member is chosen. | AC, PB | p15-integration, browser | S, H (sample) | J5 | api:preview; ui:KnowledgeMemberPreviewPage | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-REV-06 | Revision history | Real earlier and later values; GM-only. | ADR16, LC | p15-integration, browser | S, H (sample) | J6 | api:world_canon; q:provenance | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-REV-07 | Review queue and lifecycle | Every transition follows the lifecycle table; physical delete only for an eligible draft. | LC §3.1 | p15-integration, browser | S, H (sample) | J7 | api:review_queue,entity_lifecycle; cmd:entity_lifecycle | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-REV-08 | Privacy sweep and database corroboration | Zero GM markers in player responses; receipts and audit hold no narrative; reporting role cannot read credentials or revision snapshots. | ADR16, ADR09 | p15-integration, browser | D, S | J8 | all member read routes | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-REV-09 | Plain-player denial matrix | Every GM page family refuses with the supported state, no partial form, no GM fields. Record each address. | ADR20, AC | p15-integration, browser | S, H (sample) | J9 | ui:route guards; api authorization dependencies | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |

## MNT: Maintenance and second session (guide K)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-MNT-01 | Archived and superseded places (TC-10) | Draft is the missing-id answer; archived or superseded published records stay readable by reference where already visible and are absent from player lists. | REG DR-1, LC §3.3 | first-history | S, H (sample) | K1 | q:world_explorer,entity_lifecycle | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-MNT-02 | Claim archive, restore, supersede and browse (TC-31) | Archived claims keep knowledge and take no new learn or belief writes; replacement inherits no knowers; player archive filter is 403. | REG DR-1, DR-5; LC §3.3 | first-history | S, H (sample) | K2 | api:knowledge; q:knowledge_browse | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-MNT-03 | Branch timeline and foreign campaign | Parent history stops at the branch point; a branch campaign starts with no mechanical state and reads none from the parent; foreign and missing campaigns answer alike. | ADR21 §2.4(5), §3.4; AC §3ac; ADR03 | p15-integration, browser | S, H (sample) | K3 | api:timelines,campaigns; q:campaign_character_core,campaign_clock | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-MNT-04 | Archive guards and restore | Dependent active campaigns block unsafe archive; restore keeps history. | LC | p15-integration, browser | S, H (sample) | K4 | cmd:entity_lifecycle,timelines,worlds | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-MNT-05 | Validation, stale writes, uncertain retries | Stale write refused with input kept; same key replays once; changed body conflicts. | LC §18 | p15-integration, browser | S, H (sample) | K5 | api:idempotency; authoring routes | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-MNT-06 | CSRF, signed-out writes, mid-edit revocation | Refused with no state change; next request after revocation loses authoring. | ADR16, AC authorization timing | browser | S, H (sample) | K6 | api:auth,deps; cmd:authorized_transaction | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-MNT-07 | Undiscovered participant is absent | Denied member's roster omits the participant entirely; revocation restores it. | REG roster, AC §3v (entity_id deny) | roster | S, H (sample) | K7 | api:access_grants,sessions; ui:AddResourceGrant | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |
| V-MNT-08 | Targeted claim grants and preview agreement (TC-58) | A claim-targeted allow is never GM authority; a deny removes the claim; preview follows the subject. | AC, GUIDE K8 | p15-integration, browser | S, H (sample) | K8 | api:access_grants,preview; q:knowledge | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |

## PUB: Public profile, revelation and discovery (C01, C02)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-PUB-01 | Public tier rendering (C01) | A reader sees only released fields, on direct entry too; authority loss removes them. | REG criteria-p15-c01-s01, ADR21 §6 | browser, actor-a | J, D, S | S02-T04 | api:characters,character_public_profile; ui:CharacterDetailPage | none | H: C01 scripted run at 61da59e |
| V-PUB-02 | Effective-access explanation (C01) | Identity and hidden-source counts stay protected across tier changes. | REG criteria-p15-c01-s02 | browser | J, D, S | S02-T04 | api:access_overview; q:effective_access; ui:EffectiveAccessPanel | none | H: slice reviews and checkpoint CI at merge |
| V-PUB-03 | Draft and release (C02) | Save keeps a draft; release creates a version and no revelation; edit and release refusals are separate. | AC §3v, ADR21 §6 | actor-a | J, D, S | S02-T04 | api:character_public_profile; cmd:character_public_profile | none | H: slice reviews and checkpoint CI at merge |
| V-PUB-04 | Revelations (C02) | Only current reveal authority creates or revokes; stale UI after lost delegation is refused; other sources survive revocation. | ADR21 §6, AC | actor-a | J, D, S | S02-T04 | api:character_revelations; cmd:character_revelations | none | H: actor-a scripted run at f262d5c2 |
| V-PUB-05 | Reveal-authority delegations (C02) | Owner to GM only; no redelegation; ends with the bound role. | AC §3u | actor-a | J, D, S | S02-T04 | api:character_reveal; cmd:reveal_delegation_plans; ui:CampaignRevealAuthorityPage | none | H: slice reviews and checkpoint CI at merge |
| V-PUB-06 | Character-scoped denies (C02) | A view deny blocks every source, owner included; an edit-only deny blocks drafting only and leaves reveal authority. | AC §3v, ADR21 §2.9 | actor-a, deny-matrix | J, D, S | S02-T04 | api:access_grants; ui:CharacterDenyFields | none | H: slice reviews and checkpoint CI at merge |

## KNW: Rediscover unpublished Knowledge (C21)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-KNW-01 | Publication filter (X1) | An eligible author pages unpublished claims and sees one move to published; badges shown only to authors. | LC §3.3 (publication filter) | browser | J, D, S | L12 | api:knowledge; q:knowledge_browse; ui:KnowledgeItemsBoundary,KnowledgeCard | none | H: CI 48928225132 (X1 to X6) |
| V-KNW-02 | Ineligible callers (X2, X3) | Member, campaign-only GM and another campaign's GM never list unpublished claims and are refused the filter; a targeted deny removes the claim everywhere; preview reports both flags false. | LC §3.3, AC | browser | J, D, S | L12 | api:knowledge,preview | none | H: C21 §12.9 |
| V-KNW-03 | Cursor identity and revocation (X4) | A cursor under another scope is 400; authority lost between pages is 403; the portal restarts at page one with one notice. | LC §3.3 (cursor identity) | browser | J, D, S | L12 | api:knowledge,pagination; ui:useKnowledgeItems | none | H: C21 §12.9 |
| V-KNW-04 | Archived drafts and read-only retries (X5, X6) | Archived draft absent from active and archive browsing, present in the review queue; reads and retries write nothing. | LC §3.3 | browser | D, S | L12 | api:knowledge,review_queue | none | H: slice reviews and checkpoint CI at merge |
| V-KNW-05 | Journey-bound return focus | List to claim and back to the same list restores focus once; any other route ends the token; a failed next page keeps the stale page with Try again. | C21 §12.7, §12.8; PB | browser, ax | J, S, H, A | L12 | ui:knowledgeReturnFocus,AuthenticatedAppLayout | none | H: jsdom only |

## FEAT: Other merged portal behaviors (C03 to C10)

V-FEAT-12 to V-FEAT-29 were added under F-C22-012 and F-C22-013 and are listed after the row each one extends. Their runnable steps are guide tasks [M1 to M3](first-campaign-acceptance.md#m-read-recovery-startup-preference-and-world-filter-c03-and-c06); each step has its own ledger row. Their impact sets are a conservative judgment, not a dependency analysis: when it is unclear whether a change touches one, rerun its whole group (M1, M2 or M3).

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-FEAT-01 | Recover a failed read after a confirmed save (C03) | One write, one announcement, newer draft survives, inaccessible content cleared. Core run; V-FEAT-12 to V-FEAT-17 carry the detail. | REG criteria-p15-c03-s01; [C03-S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md) §6.1 A1, A5; §6.2 B1, B7 | browser | J, D, S | M1.a (S02-T04) | api:knowledge,knowledge authoring,lifecycle; ui:KnowledgeClaimPage,KnowledgeDetailBoundary,EntityLifecyclePanel,useKnowledgeSaveReads,useKnowledgeDetail,useConfirmedRefresh,useAuthoringResource,useAuthoringMutation,authoring/feedback,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-12 | Each Knowledge read-back reports separately and only the authoring read holds Save (from V-FEAT-01) | The notice names only the part that is behind (claim details, editor or both). A detail-only failure leaves claim Save enabled and the next save carries the newly read row version; an outstanding authoring read holds Save and keeps typed text as unsaved. A lifecycle step behaves the same way. "Saved, but…" is heard once and done is not heard while a read is outstanding. | REG criteria-p15-c03-s01; [C03-S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md) §6.1 A1–A4, A7–A9; §10 PD-1 | browser | J, S | M1.b (S02-T04) | api:knowledge,knowledge authoring,lifecycle; ui:KnowledgeClaimPage,KnowledgeDetailBoundary,EntityLifecyclePanel,useKnowledgeSaveReads,useKnowledgeDetail,useConfirmedRefresh,useAuthoringResource,useAuthoringMutation,authoring/feedback,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-13 | Retry is read-only, re-reads only what is outstanding and announces done once (from V-FEAT-01) | Load latest sends one GET per outstanding read and none for reads already applied; no second write. A double press does not duplicate reads. A repeated failure keeps the notice and focus on the button and announces nothing again. Success announces the original done message exactly once and moves focus to the page heading only if the button still had it. | REG criteria-p15-c03-s01; [C03-S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md) §6.1 A5, A6, A8; §6.2 B1–B6 | browser, ax | J, S | M1.c (S02-T04) | api:knowledge,knowledge authoring,lifecycle; ui:KnowledgeClaimPage,KnowledgeDetailBoundary,EntityLifecyclePanel,useKnowledgeSaveReads,useKnowledgeDetail,useConfirmedRefresh,useAuthoringResource,useAuthoringMutation,authoring/feedback,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-14 | Newer drafts survive a pending save and read-back (from V-FEAT-01) | Text typed while the POST or the read-back is pending stays in the box as unsaved against the new row version, including a field changed back to its pre-save value. A submitted field left alone is no longer marked changed. A submitted change note is cleared and a note edited after submit is kept. | REG criteria-p15-c03-s01; [C03-S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md) §6.1 A10–A12; §11.4 R1 and its correction §11.5–11.7 | browser | J, S | M1.d (S02-T04) | api:knowledge,knowledge authoring,lifecycle; ui:KnowledgeClaimPage,KnowledgeDetailBoundary,EntityLifecyclePanel,useKnowledgeSaveReads,useKnowledgeDetail,useConfirmedRefresh,useAuthoringResource,useAuthoringMutation,authoring/feedback,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-15 | A refused read-back clears protected content and still confirms the write (from V-FEAT-01) | A 403 or 404 read-back removes the claim content and editor, shows only a non-disclosing saved confirmation (no statement, name or identifier), announces done once without "could not be loaded", holds nothing and does not guard departure. 403 and 404 look the same. A refused lifecycle read-back adds no second announcement. One write. | REG criteria-p15-c03-s01; [C03-S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md) §6.2 B7–B9; §11.4 R2 and its correction §11.5–11.7 | browser | J, S | M1.e (S02-T04) | api:knowledge,knowledge authoring,lifecycle; ui:KnowledgeClaimPage,KnowledgeDetailBoundary,EntityLifecyclePanel,useKnowledgeSaveReads,useKnowledgeDetail,useConfirmedRefresh,useAuthoringResource,useAuthoringMutation,authoring/feedback,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-16 | Party access revoked between a save and its read-back (from V-FEAT-01) | The session is re-read once for that episode. A party no longer listed is dropped from the address without a discard prompt, history is replaced, the claim is read without it and the write is announced once. A party still listed gives the ordinary unavailable result and no address change. A failed session re-read keeps the content with Load latest. No second write. Hook-only parts B10 and B14 are J. | REG criteria-p15-c03-s01; [C03-S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md) §6.2 B10–B14 | browser | J, S | M1.f (S02-T04) | api:knowledge,knowledge authoring,lifecycle; ui:KnowledgeClaimPage,KnowledgeDetailBoundary,EntityLifecyclePanel,useKnowledgeSaveReads,useKnowledgeDetail,useConfirmedRefresh,useAuthoringResource,useAuthoringMutation,authoring/feedback,useRetryFocus; usePartyNotFoundEpisodes | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-17 | Late or superseded answers never cross a perspective, page or owner (from V-FEAT-01) | After a perspective change, leaving the page, or a campaign or account change while a read-back is outstanding, the late answer changes nothing, nothing from the old episode is shown or announced and no write repeats. A read superseded by a newer read raises no failure notice of its own; a newer applied read can complete the episode, and no episode announces twice (A13, A14, B15 are J). | REG criteria-p15-c03-s01; [C03-S01 plan](p15-c03-s01-knowledge-read-recovery-plan.md) §6.1 A13, A14; §6.2 B15–B18; §8 | browser | J, S | M1.g (S02-T04) | api:knowledge,knowledge authoring,lifecycle; ui:KnowledgeClaimPage,KnowledgeDetailBoundary,EntityLifecyclePanel,useKnowledgeSaveReads,useKnowledgeDetail,useConfirmedRefresh,useAuthoringResource,useAuthoringMutation,authoring/feedback,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-02 | Startup preference confirmation (C03) | Only a matching later read clears the notice; exactly one PUT. Core run; V-FEAT-18 to V-FEAT-22 carry the detail. | REG criteria-p15-c03-s02; [C03-S02 plan](p15-c03-s02-startup-preference-plan.md) §6 A1, A2, A11 | browser | J, D, S | M2.a (S02-T04) | api:user_preferences, session read; ui:SettingsPage,CampaignStartupForm,useSaveCampaignStartupPreference,useSessionBootstrap,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-18 | Edits and failed checks keep the unconfirmed episode and the page (from V-FEAT-02) | Editing the radio or select keeps the notice and Check my session. A failed check keeps Settings mounted (no "Portal unavailable"), the draft, the notice and focus on the button, and says once that the settings still could not be confirmed. A double press sends one session read. No further PUT. | REG criteria-p15-c03-s02; [C03-S02 plan](p15-c03-s02-startup-preference-plan.md) §6 A6, A7, A9 | browser, ax | J, S | M2.b (S02-T04) | api:user_preferences, session read; ui:SettingsPage,CampaignStartupForm,useSaveCampaignStartupPreference,useSessionBootstrap,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-19 | A matching check with a newer draft confirms once and restores focus (from V-FEAT-02) | The notice goes and "Startup preference saved." is heard once. A different newer draft stays selected with Save enabled; a draft equal to the saved value is dropped and Save is disabled. If the check button had focus, focus moves to the checked radio; focus moved elsewhere by the person is not taken. A different value or another user's read never confirms (A3 is J). No further PUT. | REG criteria-p15-c03-s02; [C03-S02 plan](p15-c03-s02-startup-preference-plan.md) §6 A3, A8, A10, A11 | browser, ax | J, S | M2.c (S02-T04) | api:user_preferences, session read; ui:SettingsPage,CampaignStartupForm,useSaveCampaignStartupPreference,useSessionBootstrap,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-20 | Overlapping saves keep the earlier operation's result (from V-FEAT-02) | A rejected newer save leaves the earlier unconfirmed episode open and confirmable. If the earlier value is confirmed while a newer save is pending, the page says once "Your earlier startup preference change was confirmed." and never presents it as the newer save's success; the newer save's own result shows unchanged. If focus was on Check my session while every control is locked, it lands on the status region. Only the person's two Saves send PUTs. | REG criteria-p15-c03-s02; [C03-S02 plan](p15-c03-s02-startup-preference-plan.md) §6 A4, A5; §11.4 S02-R1 and §11.6 F-S02-1 with corrections and confirmations §11.5–11.8 | browser, ax | J, S | M2.d (S02-T04) | api:user_preferences, session read; ui:SettingsPage,CampaignStartupForm,useSaveCampaignStartupPreference,useSessionBootstrap,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-21 | An account change carries nothing over (from V-FEAT-02) | When a read shows a different user, the previous user's notice, draft and status are gone and the new user's own saved value shows. No PUT is sent for either account. | REG criteria-p15-c03-s02; [C03-S02 plan](p15-c03-s02-startup-preference-plan.md) §6 A8a; §8 | browser | J, S | M2.e (S02-T04) | api:user_preferences, session read; ui:SettingsPage,CampaignStartupForm,useSaveCampaignStartupPreference,useSessionBootstrap,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-22 | Lost campaign access or an ended session during recovery (from V-FEAT-02) | If the submitted campaign is no longer the caller's, the notice stays without naming it, it is not offered and Save stays disabled until another choice. A check on an ended session goes to sign-in and claims neither saved nor refused. No PUT. | REG criteria-p15-c03-s02; [C03-S02 plan](p15-c03-s02-startup-preference-plan.md) §6 A8b, A12; §8 | browser | J, S | M2.f (S02-T04) | api:user_preferences, session read; ui:SettingsPage,CampaignStartupForm,useSaveCampaignStartupPreference,useSessionBootstrap,useRetryFocus | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-03 | Account creation route (C04) | List state retained; credentials never in URLs or persistent storage. | REG criteria-p15-c04-s01, ADR16 | browser | J, D, S | S02-T04 | ui:CreateAccountPage,AdminAccountsPage | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-04 | Staged system-role changes (C04) | Honest partial results; self-role loss handled; last-admin removal refused. | REG criteria-p15-c04-s02 | browser | J, D, S | S02-T04 | cmd:system_roles; ui:SystemRolesPanel | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-05 | Sharing panels (C05) | Panels reflect current permission; no added account discoverability. | REG criteria-p15-c05-s01 | browser | J, D, S | S02-T04 | ui:WorldSharingPage | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-06 | Ownership transfer feedback (C05) | Last-owner invariant holds; unknown outcome stated; a confirmed transfer is not repeated. | REG criteria-p15-c05-s02 | browser | J, D, S | S02-T04, TC-53 | api:world_sharing; cmd:world_access | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-07 | Worlds filter (C06) | Active-plus-archived filter keeps campaign-visible active worlds, marked view only and never archived. Core run; V-FEAT-23 to V-FEAT-29 carry the detail. | REG criteria-p15-c06-s01; [C06 plan](p15-c06-s01-worlds-filter-plan.md) §3.2 items 1–2; §6 F1, F2, F14 | browser, ax | J, D, S | M3.a (S02-T04) | api:worlds; q:worlds; ui:WorldsPage,CampaignSetupPage,HierarchyContextPanel,navigation/contextOptions,utils/worldAccess,useAuthoringResource,usePageArrival | none | H: CI 48933446871 attempt 1 failed F8 focus, attempt 2 passed |
| V-FEAT-23 | A world that is explicit and campaign-visible appears once (from V-FEAT-07) | Checked and unchecked, the world is listed once with its explicit `/worlds/{id}` link, not the campaign's World Explorer link. | REG criteria-p15-c06-s01; [C06 plan](p15-c06-s01-worlds-filter-plan.md) §3.2 item 2; §6 F3 | browser | J, S | M3.b (S02-T04) | api:worlds; q:worlds; ui:WorldsPage,CampaignSetupPage,HierarchyContextPanel,navigation/contextOptions,utils/worldAccess,useAuthoringResource,usePageArrival | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-24 | The filter lives in the address and survives Back and Forward (from V-FEAT-07) | Checking writes `?archived=1` and unchecking removes it, both by replacing history. `?archived=1` and the legacy `?status=archived` open checked; `?status=active` and no parameter open unchecked; other parameters are kept. Back and Forward restore checkbox and list. | REG criteria-p15-c06-s01; [C06 plan](p15-c06-s01-worlds-filter-plan.md) §3.2 item 3; §6 F4–F6 | browser | J, S | M3.c (S02-T04) | api:worlds; q:worlds; ui:WorldsPage,CampaignSetupPage,HierarchyContextPanel,navigation/contextOptions,utils/worldAccess,useAuthoringResource,usePageArrival | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-25 | Focus stays on the checkbox and each settled change is announced once (from V-FEAT-07) | Arrival focuses the heading once and announces nothing. A change keeps focus on the checkbox and announces the listed count once, only from the fresh read of the latest choice: "Showing n worlds, including archived." or "Showing n active worlds." (singular for one). A cached list is never announced as the result. | REG criteria-p15-c06-s01; [C06 plan](p15-c06-s01-worlds-filter-plan.md) §3.2 item 4; §6 F7, F8; §11.4 C06-1 with correction and confirmation §11.5, §11.6 | browser, ax | J, S | M3.d (S02-T04) | api:worlds; q:worlds; ui:WorldsPage,CampaignSetupPage,HierarchyContextPanel,navigation/contextOptions,utils/worldAccess,useAuthoringResource,usePageArrival | none | H: CI 48933446871 attempt 1 failed F8 focus, attempt 2 passed |
| V-FEAT-26 | Stale reads never replace or announce over the latest choice (from V-FEAT-07) | A held answer for a superseded choice changes neither list, address nor announcement. A failed fresh read announces no count, even when an earlier list for that choice had loaded. | REG criteria-p15-c06-s01; [C06 plan](p15-c06-s01-worlds-filter-plan.md) §3.2 item 5; §6 F9; §11.4 C06-1 with §11.5, §11.6 | browser | J, S | M3.e (S02-T04) | api:worlds; q:worlds; ui:WorldsPage,CampaignSetupPage,HierarchyContextPanel,navigation/contextOptions,utils/worldAccess,useAuthoringResource,usePageArrival | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-27 | Loading, empty and failed states in both filter positions (from V-FEAT-07) | Loading says "Loading worlds…" with the checkbox usable. Checked and empty says "You do not have access to any worlds yet."; unchecked keeps its existing empty text. Denied, unavailable, error and expired states appear in both positions and announce no count. | REG criteria-p15-c06-s01; [C06 plan](p15-c06-s01-worlds-filter-plan.md) §3.2 item 5; §6 F10, F12 | browser | J, S | M3.f (S02-T04) | api:worlds; q:worlds; ui:WorldsPage,CampaignSetupPage,HierarchyContextPanel,navigation/contextOptions,utils/worldAccess,useAuthoringResource,usePageArrival | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-28 | First-100 notice (from V-FEAT-07) | The notice appears only when the server reports more, with one list request per state: "Only the first 100 worlds are shown.", adding "Archived worlds count toward this limit." when checked. The accepted extra sentence about campaign-visible worlds may also appear. | REG criteria-p15-c06-s01; [C06 plan](p15-c06-s01-worlds-filter-plan.md) §3.2 item 6; §6 F11; §11.3 residual wording accepted in §11.6 | browser | J, S | M3.g (S02-T04) | api:worlds; q:worlds; ui:WorldsPage,CampaignSetupPage,HierarchyContextPanel,navigation/contextOptions,utils/worldAccess,useAuthoringResource,usePageArrival | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-29 | Picker eligibility and disclosure are unchanged by the filter (from V-FEAT-07) | Campaign setup requests only active worlds and never offers an archived one, whatever the Worlds filter is. The hierarchy picker's world choices do not change with the checkbox. No identifier, inaccessible world or world the caller has no access to is listed; Create world still needs `world.create`. | REG criteria-p15-c06-s01; [C06 plan](p15-c06-s01-worlds-filter-plan.md) §3.3, §6 F13, F14; [ADR 0019](../adr/0019-world-visibility-and-viewer-role.md) | browser | J, S | M3.h (S02-T04) | api:worlds; q:worlds; ui:WorldsPage,CampaignSetupPage,HierarchyContextPanel,navigation/contextOptions,utils/worldAccess,useAuthoringResource,usePageArrival | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-08 | Planned-session order (C07) | Default order by planned start, stable across ties; user sort respected. | REG criteria-p15-c07-s01, PB | browser | J, D, S | S02-T04 | ui:SessionsPage | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-09 | Child places navigation and area scalars (C08) | Hidden names, ids and counts excluded before paging; deterministic keyboard paging; supported scalars save through current commands. | REG criteria-p15-c08 | browser, ax | J, D, S | S02-T04 | api:world_explorer,dungeon_authoring; ui:DungeonAuthoringPages | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-10 | Record-time entry (C09) | Creating a point leaves the campaign clock unchanged; dirty-close asks; focus returns. | REG criteria-p15-c09-s01 | pilot-time | J, D, S | S02-T04 | api:world_time; ui:WorldTimesPage | none | H: slice reviews and checkpoint CI at merge |
| V-FEAT-11 | Quest objective and completion (C10) | Management separate from disclosure; cancel discards; history separates confirmed changes from unapplied rewards. | REG criteria-p15-c10 | browser | J, D, S | S02-T04 | api:quest_runtime; ui:QuestDetailPage | none | H: slice reviews and checkpoint CI at merge |

## CTL: Control assignment and controller profile (C11, C12)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-CTL-01 | Assign, replace, revoke | One live primary per campaign and character; replace leaves co-controllers; revoke promotes nobody; already-revoked revoke writes nothing. | ADR21 §2.3, §2.7; AC §3z | actor-b | J, D, S | L1 | api:control_assignments; cmd:control_assignments | none | H: slice reviews and checkpoint CI at merge |
| V-CTL-02 | In-effect rule | Ongoing needs no clock; dated is start inclusive, end exclusive, nothing without a clock; branches inherit nothing. | ADR21 §2.4 (OD-14) | actor-b | D, S | L1 | domain:access; q:control_assignments | none | H: slice reviews and checkpoint CI at merge |
| V-CTL-03 | What control confers | Discovery, controller view, inventory and player profile only; never canon edit, private view, knowledge perspective or assignment authority. | ADR21 §2.5; AC §3y | actor-b, deny-matrix | D, S | L1 | domain:access,authorization | none | H: slice reviews and checkpoint CI at merge |
| V-CTL-04 | Assistant-GM delegation | Owner or GM delegates to an assistant GM; no redelegation; revocation keeps assignments already made. | ADR21 §2.7 (OD-4a); AC §3aa | actor-b | D | L2 | api:assign_control_delegations | none | H: slice reviews and checkpoint CI at merge |
| V-CTL-05 | Controller player profile | Live primary and co-controllers read and edit the campaign profile; versioned; no canon, portrayal or other-campaign write; ends with control. | ADR21 §7; AC §3x | actor-b, profile-authority | D, S | L3 | api:player_profiles; cmd:player_profiles | none | H: C12 §10.7 evidence at 9a8b2777 |
| V-CTL-06 | Profile writer enablement (gate) | Production enablement is a separate operational event; whether actor-b needs it under A-2 is Q-3. | REG profile-authority, ADR21 §4.10 | profile-authority, actor-b | O | S05-T03 | none (decision) | Q-3 | H: implementation verified 9a8b2777 |

## AUT: Authoring responsibility and actor consumers (C13, C14)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-AUT-01 | Fresh character origin | A new player character without world authority is a draft visible and editable only to the origin campaign; origin rights end at first publication. | ADR21 §4.4, §4.9 (OD-C13-7) | actor-c | D, S | L4 | cmd:npcs,character_authoring; q:pc_visibility,character_authoring | none | H: slice reviews and checkpoint CI at merge |
| V-AUT-02 | Authoring delegations | Grant needs world review plus campaign canon edit; no one delegates more than held; revocation keeps history. | ADR21 §4.2, §4.3; AC §3ab | actor-c | D | L4 | api:authoring_delegations | none | H: slice reviews and checkpoint CI at merge |
| V-AUT-03 | Build scope | world_shared needs stewardship; campaign builds are visible only in their origin campaign; unknown and hidden answer alike. | ADR21 §5; AC §3ac | actor-c | D, S | L5 | api:character_builds; q:character_builds | none | H: slice reviews and checkpoint CI at merge |
| V-AUT-04 | Common portrayal | Canon edit required; player-character read is the per-character private read; control alone grants nothing; never reaches a player. | AC §3ad (OD-C14-3) | actor-c | D | L5 | api:character_portrayal | none | H: slice reviews and checkpoint CI at merge |
| V-AUT-05 | Retained adapters and historical roles | Legacy /npcs and /player-characters routes keep contracts and re-check current authority; stored participation roles unchanged. | ADR21 §1, §8(5), A-1 | actor-c | D | L5 | api:npc_authoring,player_character_authoring,sessions | none | H: slice reviews and checkpoint CI at merge |

## MEC: Campaign mechanical state and controller operations (C15 to C20)

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-MEC-01 | Cross-campaign isolation of character core | Hit points, temporary HP, builds, conditions and resources differ per campaign on a shared timeline; no read or write crosses. | ADR21 §3.1, §3.5; AC §3ac | actor-s | D, S | L6 | q:campaign_character_core; cmd:character_state | none | H: g1-live PASS with limits; C17 and C18 isolation reviews |
| V-MEC-02 | Item state, ownership and possession per campaign | Use changes campaign state only, never legal ownership; corrections restore only the event's campaign. | ADR21 §3.1.1, §3.3, §4.11 | actor-s, pilot-item | D, S | L6 | cmd:item_operations,event_corrections; q:inventory | none | H: C19 CI 14/14 |
| V-MEC-03 | Controller hit points and temporary HP | Controller adjusts within 0 to maximum and sets temporary HP with a stale check; attributed to this campaign; no canon edit gained. | ADR21 §2.5a; AC §3ac | actor-b | J, D, S | L7 | api:controller_character_state; ui:CharacterDetailPage | none | H: C20 CI 48809791055 |
| V-MEC-04 | Controller resources | Spend and recover within bounds (out of bounds refused, never clamped); never create or change a maximum; untracked is not found. | ADR21 §2.5a; C20 §4.1 | actor-b | J, D, S | L8 | api:controller_character_state; cmd:controller_character_state | none | H: slice reviews and checkpoint CI at merge |
| V-MEC-05 | Self-manageable conditions | Only conditions designated for this campaign; no designation means none; designation needs canon edit. | ADR21 §2.5a (OD-10); C20 | actor-b | J, D, S | L8 | api:self_manageable_conditions,controller_character_state; ui:ControllerConditionsSection | none | H: slice reviews and checkpoint CI at merge |
| V-MEC-06 | Controller equipment and attunement | Equip, unequip, attune, end attunement for items possessed here; attunement limit and definition-version rule; ownership never changes. | ADR21 §2.5a, §3.7 (ED-12) | actor-b | J, D, S | L9 | api:controller_items; cmd:controller_items | none | H: slice reviews and checkpoint CI at merge |
| V-MEC-07 | Never granted through control | Encounter commands, narrative changes, transfers, canon authoring, maxima and other actors are refused. | ADR21 §2.5a | actor-b | D | L9 | cmd:_controller_operations | none | H: slice reviews and checkpoint CI at merge |
| V-MEC-08 | Disabled cross-campaign operations | Lineage seeding and cross-campaign copy refuse as not enabled. | ADR21 §3.6, §4.11 (OD-21) | actor-s | D | L6 | api:character_state | none | H: slice reviews and checkpoint CI at merge |
| V-MEC-09 | Interim material-state limitation recorded | Acceptance records that Phase 15 does not certify shared material-history consistency. | ADR21 §4.11 | actor-s, p15-owner | O | S05-T03 | none (record) | none | H: slice reviews and checkpoint CI at merge |

## ACC: Access loss and revocation

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-ACC-01 | Controller revocation | After revocation the next operation and profile edit are refused, including a keyed replay; committed operations remain history. | ADR21 §2.8, §2.9 | actor-b, browser | J, D, S | L10 | cmd:control_assignments,_controller_operations; ui:ControllerMechanicsSections | none | H: slice reviews and checkpoint CI at merge |
| V-ACC-02 | Operation-specific and whole-character denies against control | A whole-character view deny suppresses every source; an operation deny blocks only that operation. | ADR21 §2.9 | actor-b, deny-matrix | D, S | L10 | domain:access | none | H: slice reviews and checkpoint CI at merge |
| V-ACC-03 | Membership end and role loss | Authority ends on the next request; rendered forms do not grant; private content cleared. | AC authorization timing, ADR20 | browser, member-time | J, D, S | K6 | cmd:memberships,membership_end_plans; ui:terminal recovery | none | H: slice reviews and checkpoint CI at merge |
| V-ACC-04 | Effective membership across reads (member-time) | Join inclusive, leave exclusive, no branch inheritance, nothing current without a clock, across selectors, bootstrap and all reads; denies and other sources still apply. | REG member-time (R04a) | member-time | D, S | S02-T04 | q:party_membership_period,parties,bootstrap | none | H: DEF-007 B1-DEF7a to 7c, awaiting acceptance |

## EVT: Events and explanations

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-EVT-01 | Origin-aware event visibility (C16) | Another campaign's mechanical or knowledge effects are absent from lists, counts, links, detail, preview and correction; hidden events answer as missing. | ADR21 §3.3; AC §3ae | actor-s, browser | D, S | L11 | q:effect_disclosure,event_explanations,world_explorer,summary | none | H: g4-live PASS (C16 §10.23) |
| V-EVT-02 | Event overview (event-overview) | Record route, persona, data and observed state for the reported blank overview; a selected event shows its title, time and summary, or the stated no-description text. | PB detail panel, REG event-overview | event-overview | S | S02-T03 | ui:RecentEventsSection,CampaignHomePage | none | H: report only |
| V-EVT-03 | Home event tile and detail (event-case) | Audience-safe explanation; GM-only reasons hidden from members; correction history shown; reproduction first. | REG event-case (DR-4/6) | event-case | S, D | S02-T03 | q:summary,event_explanations; ui:RecentEventsSection | none | H: slice reviews and checkpoint CI at merge |
| V-EVT-04 | Cause and build explanations | Build label for full-tier readers and GM, otherwise build changed; undiscovered characters unnamed; correction reason editor-only. | REG DR-4, DR-6; PB | event-explain | J, D, S | S02-T04 | q:event_explanations; api:event_explanations | none | H: slice reviews and checkpoint CI at merge |

## REL: Scope items tested against accepted contracts

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-REL-01 | Branch state of dungeon and quest readers | Parent history only up to the branch point across nested forks, divergence, before, at and after, per audience. | CLAUDE rule 7, ADR03 | branch-state | D | S02-T01 | q:dungeon,quest,quest_runtime | none | H: Fable C1 observation |
| V-REL-02 | Access-group deactivation races | Both orders: a late writer is refused as group not active (not missing), no partial grant, audit and receipt consistent. | REG group-race (R03), DEF DEF-017 note | group-race | D | S02-T01 | cmd:access_groups,access_group_plans | none | H: registration observed at 8c60e93 |
| V-REL-03 | Deny matrix classification | Each family and actor classified preserve, fixed, mismatch or unresolved against A/B/C/S, citing a test. | REG deny-matrix, ADR21 §2.9, §3.3 | deny-matrix | D | S02-T02 | domain:access,authorization; q:effective_access | none | H: DEF-016 registration |
| V-REL-04 | Branch campaign mechanical state | No parent mechanical state is read; lineage seeding stays refused. | ADR21 §3.4, §3.6 | actor-s, branch-state | D | S02-T01, K3 | q:campaign_character_core | none | H: C17 isolation review |
| V-REL-05 | Timeline placeholder hover | Unreproduced report. No accepted source states the hover behavior: record OS, theme, focus, disabled state and observed result (ambiguity F-C22-006). | REG hover-case (no behavior rule) | hover-case | S | S02-T03 | ui:TimelinePage,TimelineTree | owner disposition | H: I01/P02 report |
| V-REL-06 | GM quest-party availability | Unreproduced report. No accepted source states the expected availability: record role, fixture, eligibility and observed UI (ambiguity F-C22-007). | REG quest-party (no behavior rule) | quest-party | S | S02-T03 | ui:CampaignQuestDetailPage; q:quest_runtime | owner disposition | H: A02 report |
| V-REL-07 | Party travel membership instant | Not settled: whether party travel expands by action time or another rule, and what happens when the committed set differs from preview (ambiguity F-C22-005). | REG travel-policy (unresolved) | travel-delivery, travel-policy | O | S05-T03 | cmd:travel; ui:TravelSection | Q-4 | H: DEF-007 U1 |
| V-REL-08 | Run Session log handoff and layout | Unsaved log input survives section changes. The passive versus explicit handoff, focus, scroll and narrow layout rule is not stated (ambiguity F-C22-008). | GUIDE H2 (TC-23); REG run-log | run-log | S, H | S02-T03 | ui:SessionRunPage,sessionRun | owner disposition | H: R10/P09 report |

## ENC: Encounter references

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-ENC-01 | Encounter audience projection | Members see started encounters only, no GM prose, hidden participants or unstarted preparation. | DEF DEF-009 fix, ADR16 | encounter-refs | D, S | I10, S02-T04 | api:encounters; q:encounter | none | H: automated test of fix; scripted retest pending |
| V-ENC-02 | Sync-state by encounter id and active_encounter_id | Record the disposition. Whether sync status for an encounter id is member-readable is not settled (ambiguity F-C22-009); character detail must not disclose a hidden encounter id. | DEF DEF-009 follow-up; REG encounter-refs | encounter-refs | D | S02-T04 | api:integration,characters; q:integration | owner disposition | H: DEF-009 follow-up note |
| V-ENC-03 | Dungeon area in World Explorer | Record the known limitation as observed. | REG encounter-refs | encounter-refs | S | S02-T04 | ui:CampaignWorldDetailPage | owner disposition | none |

## PIL: Pilot adoption

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-PIL-01 | Encounter audience pilot | Visibility loss handled in the encounter workflow with a safe receipt. | REG pilot-encounter | pilot-encounter | S | I10, S02-T04 | ui:EncounterPages | none | H: pilot implemented |
| V-PIL-02 | Item save pilot | Confirmed-but-unread shown without replaying the write. | REG pilot-item, DEF DEF-001 | pilot-item | J, S | I8, S02-T04 | ui:ItemWorkspacePage,ItemPages | none | H: pilot implemented |
| V-PIL-03 | Record-time dialog pilot | Dirty-close asks, focus returns, receipt and fresh picker. | REG pilot-time | pilot-time | J, S, H | E6, S02-T04 | ui:WorldTimesPage | none | H: C09 review |

## DEF: Open defects for DR-9 (every open Medium) and unscored open items

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-DEF-01 | DEF-001 (4, Medium): confirmed write with failed follow-up read | One write, saved-but-behind notice, no premature done, read-only Load latest, across the listed operations. | DEF DEF-001 and §5 | risk | J, S | RC-04 to RC-10 | ui:useAuthoringMutation callers | none | H: scripted retest at 38d2865; closure not recorded |
| V-DEF-02 | DEF-005 (4, Medium): second confirmed write loses its notice | Each write's recovery is its own; the second notice appears. | DEF DEF-005 | risk | J, S | RC-10 | ui:useConfirmedRefresh | none | H: fix reviewed at 88ee96a |
| V-DEF-03 | DEF-006 (4, Medium): claim editor replaced after failed authoring read | Editor kept, saved notice and Load latest; Save held while the authoring read is outstanding (PD-1). | DEF DEF-006 | risk | J, S | H4 | ui:KnowledgeClaimPage | none | H: fix reviewed; C03 update |
| V-DEF-04 | DEF-010 (5, Medium): one-time invitation token lost on leaving the page | Settled ([access control §3m](../api/ACCESS_CONTROL.md)): the token is a bearer credential that any authenticated human holding a valid one may redeem; `invited_email` binds no account; the raw token is returned once. Not settled: what the issuer can do after losing the response or panel (recovery, duplicate issue, revoke and reissue; F-C22-003). Record the behavior; fix or risk decision for that recovery question only. | DEF DEF-010; AC §3m | risk, invite-token | S | E4 | ui:CampaignInvitationsPage | owner decision (recovery only) | H: P02-7e review |
| V-DEF-05 | DEF-016 (4, Medium): per-character canon.edit deny not read by view-tier and inventory | Not settled beyond public-profile drafting (ambiguity F-C22-004). Classify in the deny matrix. | DEF DEF-016; AC §3v | risk, deny-matrix | D | S02-T02 | domain:access; q:character,inventory | owner decision | H: registered 2026-11-07 |
| V-DEF-06 | DEF-018 (4, Medium): character denies not creatable | Both character denies are creatable through resource grants with entity_id and deny, and in the Access UI. | DEF DEF-018; AC §3v | risk | D, S | K7, V-PUB-06 | api:access_grants; q:access_overview | none | H: fixed; C02 S04 reviewed |
| V-DEF-07 | DEF-007 (unscored): future membership treated as current | As V-ACC-04. Party travel is excluded (V-REL-07). | DEF DEF-007; REG member-time | member-time | D, S | G4 | q:party_membership_period | none | H: fix awaiting acceptance |
| V-DEF-08 | DEF-008 (unscored): future organization status shown as Now | Not settled: effective-time projection or latest-recorded label (ambiguity F-C22-001). | DEF DEF-008 | org-clock | D, S | G7 (TC-36) | q:organization | Q-1 | H: open for triage |
| V-DEF-09 | DEF-009 (unscored): encounter detail ignores audience | As V-ENC-01. | DEF DEF-009 | encounter-refs | D, S | I10 | q:encounter | none | H: fix implemented |
| V-DEF-10 | DEF-DOC-01 (unscored): relationship restore reason | Not settled: whether a relationship restore collects a reason (ambiguity F-C22-002). G6 stays as written. | DEF DEF-DOC-01; LC restore contracts | restore-reason | S | G6 | api:relationship_authoring | Q-2 | H: open mismatch |
| V-DEF-11 | Remaining Medium decision (DR-9) | Each Medium above is fixed or has an explicit evidence-backed owner risk decision. | REG risk, DR-9; GRADING | risk | O | S05-T01 | none (decision) | owner decision | none |

## INS: Installation, migration, recovery and automated checks

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-INS-01 | Fresh install and migrations | Empty database upgrades to head, alembic check clean, round trip as in CI, seed twice without change, start, bootstrap, one sign-in. | PLAN §7.3; DEV §6 | p15-integration | D | S03-T01 | database/migrations; scripts; compose | none | H: CI 48933446871 on 591a19ba |
| V-INS-02 | Backup and restore | Restored copy matches per-table counts and hashes, passes alembic check, and gives identical persona reads. | RECOVERY; PLAN §7.3; ADR21 A-2 | p15-integration | D | S03-T02 | scripts/operations/database_recovery.py | none | H: exact-snapshot rehearsal 2026-10-24 |
| V-INS-03 | Full automated suites and CI | Every CI job passes on the exact final head; failures and reruns recorded separately. | DEV §11.3 | p15-integration | J, D | S01-T03, C22 PR | .github/workflows/ci.yml; all code | none | H: 48928225132, 48933446871 |
| V-INS-04 | Checks CI omits | Documentation checker, uv lock check and diff whitespace checks pass on the head. | DEV §11.3 | p15-integration | D | S01-T03, S05 | docs; uv.lock | none | none |
| V-INS-05 | Clean installation journey (TC-56) | The separate clean installation completes its companion scenario. | GUIDE companion TC-56 | p15-integration | S, H | TC-56 | compose; bootstrap | none | H: CP-11 ledger rows Unexecuted; scripted notes at older SHAs |

## AX: Accessibility and human checks

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-AX-01 | B20 keyboard activation | Each primary action activates with Enter and Space, with stated focus and result. | REG b20; PLAN §8.3 | b20, ax | H | S04-T02 | portal primary actions | Q-5 | H: P02 attempts blocked or partial |
| V-AX-02 | B9 Escape and backdrop | For each dialog family, physical Escape and backdrop are recorded separately with focus return. | REG b9; PLAN §8.3 | b9, ax | H | S04-T02 | portal dialog components | Q-5 | H: P02 attempts partial |
| V-AX-03 | B16 actual zoom | 200% and 400% browser zoom and 320 CSS px reflow without horizontal scrolling; headings and focus visible. | REG b16; PLAN §8.3 | b16, ax | H | S04-T02 | portal layout | Q-5 | H: not measured |
| V-AX-04 | Screen reader and TC-55 | Titles, headings, labels, errors, save, refusal and recovery announcements, Knowledge filters and return focus, controller controls are spoken correctly. | REG ax; PLAN §8.3; companion TC-55 | ax | A | S04-T02 | portal shell; Knowledge; controller sections | Q-5 | H: none |
| V-AX-05 | Viewports | Guide widths render usably, scripted with human spot checks. | GUIDE §5 | ax, browser | S, H | S04-T01 | portal layout | none | H: C01 reflow at 61da59e |
| V-AX-06 | B21 deferred browser case | Not executed; carried as owner-deferred. | REG b21 | b21 | O | S05-T03 | none | none | H: owner deferral |

## GATE: Release records and acceptance decisions

| ID | Check | Expected | Source | Record | Evidence | Task | Impact set | Depends | History |
|---|---|---|---|---|---|---|---|---|---|
| V-GATE-01 | p15-scope | Every admitted or conditional record has a disposition by destination. | REG p15-scope; PLAN §3.3 | p15-scope | O | S05-T03 | none | Q-1, Q-2, Q-3, Q-4 | none |
| V-GATE-02 | p15-integration | Final head: clean journey, install, recovery, automated checks and CI; guide, defects and coverage reconciled. | REG p15-integration | p15-integration | D, S, O | S05 | all | none | none |
| V-GATE-03 | browser | Clean GM and player loop, access loss, save recovery, snapshots, DR-1, DR-3, DR-4/6 at the final head, scripted and human kept apart. | REG browser | browser | S, H | S02-T04, S04-T02 | portal | Q-5 (human part) | H: C01 61da59e, actor-a f262d5c2 |
| V-GATE-04 | ax | Screen reader, keyboard, viewport, zoom and separate B9/B16/B20/B21 outcomes. | REG ax | ax | H, A | S04 | portal | Q-5 | H: none |
| V-GATE-05 | release-review | Reviewer, exact range, disposition and limits at the release head. | REG release-review | release-review | R | S05 review | none | none | none |
| V-GATE-06 | p15-owner | Owner decision at an exact SHA with fixture, risk, exceptions, obligations and the interim limitation. | REG p15-owner; PLAN §9 | p15-owner | O | after merge | none | owner decision | none |
| V-GATE-07 | Fixture substitutions (DR-8) | Actual values recorded and reruns run; owner states equivalence. | REG fixture, DR-8 | fixture | S, O | S02-T04 | none | owner decision | none |
| V-GATE-08 | actor-a | Already owner accepted (scoped); its human, AT, zoom and responsive limits are carried to browser and ax. | REG actor-a; C12 §10.12 | actor-a | O | S05-T03 | none | none | H: accepted 2026-12-02 |
| V-GATE-09 | actor-b | Owner records allow-list, named intents, isolation, revocation and the profile-writer gate. | REG actor-b | actor-b | O | S05-T03 | none | Q-3 | H: C20 merged |
| V-GATE-10 | actor-c | Owner accepts per-character responsibility, build scope, portrayal, roles and adapters on fresh evidence. | REG actor-c | actor-c | O | S05-T03 | none | owner decision | H: C13, C14 merged |
| V-GATE-11 | actor-s | Owner reviews isolation, attribution at write, DR evidence and the interim limitation. | REG actor-s | actor-s | O | S05-T03 | none | owner decision | H: g1-live PASS with limits |
| V-GATE-12 | travel-delivery disposition | A recorded disposition; no check in C22. | REG travel-delivery; PLAN §5.4 | travel-delivery | O | S05-T03 | none | Q-4 | none |
| V-GATE-13 | invite-role disposition | A recorded disposition; no check in C22. | REG invite-role | invite-role | O | S05-T03 | none | Q-4 | none |
| V-GATE-14 | duration-work disposition | A recorded disposition; no check in C22. | REG duration-work, duration-policy | duration-work, duration-policy | O | S05-T03 | none | Q-4 | none |
| V-GATE-15 | Carried non-blocking records | Listed in the dossier with their register status; no new deferral. | PLAN §3.4 | R01 residuals and others | O | S05-T03 | none | none | none |

## Row count

| Area | Rows |
|---|---|
| SET | 18 |
| BLD | 22 |
| RUN | 11 |
| REV | 9 |
| MNT | 8 |
| PUB | 6 |
| KNW | 5 |
| FEAT | 29 |
| CTL | 6 |
| AUT | 5 |
| MEC | 9 |
| ACC | 4 |
| EVT | 4 |
| REL | 8 |
| ENC | 3 |
| PIL | 3 |
| DEF | 11 |
| INS | 5 |
| AX | 6 |
| GATE | 15 |
| **Total** | **187** |

## Ambiguities

Listed for the owner, not resolved here. Each blocks only the part of its rows that depends on the answer; the rest of the row runs.

| ID | What no accepted source settles | Decision | Rows |
|---|---|---|---|
| F-C22-001 | Organization status at Now for a future-dated status: effective-time projection or latest-recorded label. | Q-1 | V-DEF-08, V-BLD-11 |
| F-C22-002 | Whether restoring a relationship must collect a reason. | Q-2 | V-DEF-10, V-BLD-10 |
| F-C22-003 | Issuer recovery, duplicate handling and revoke/reissue after a lost invitation response or panel. Redemption authorization is settled by access control §3m (bearer token). | owner decision (DEF-010) | V-DEF-04 |
| F-C22-004 | Whether a per-character `canon.edit` deny narrows the view tier and inventory. Access control §3v limits it to public-profile drafting; DEF-016 is held for a separate decision. | owner decision (DEF-016) | V-DEF-05, V-REL-03 |
| F-C22-005 | The membership instant for party travel, and behavior when the committed travellers differ from the preview. | Q-4 (travel-policy) | V-REL-07, V-RUN-04 |
| F-C22-006 | The intended behavior of the timeline placeholder hover. | owner disposition after S02-T03 | V-REL-05 |
| F-C22-007 | The intended GM quest-party availability. | owner disposition after S02-T03 | V-REL-06 |
| F-C22-008 | The intended Run Session log handoff, focus, scroll and narrow layout (draft retention is settled). | owner disposition after S02-T03 | V-REL-08 |
| F-C22-009 | Whether sync status for an encounter id is readable under `campaign.view`. | owner disposition (encounter-refs) | V-ENC-02 |
