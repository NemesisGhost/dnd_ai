# Entity Lifecycle

## 1. Purpose

This document defines how entities are created, classified, approved, activated, changed, branched, superseded, archived, restored and deleted within the D&D AI World Platform.

The lifecycle applies to all important world objects that use `core.entities`, including characters, NPCs, locations, organizations, item instances, quests, events and knowledge items.

## 2. Lifecycle dimensions

An entity has several independent lifecycle dimensions. They must not be collapsed into one status field.

### 2.1 Canon status

Canon status answers: **How authoritative is this definition?**

Recommended values:

- `draft`
- `proposed`
- `approved`
- `canon`
- `superseded`
- `rejected`
- `deprecated`

`superseded` and `deprecated` are distinct: a superseded definition was *replaced* by a specific newer one, while a deprecated definition is discouraged from new use but has no designated replacement. The state diagram in [§3](#3-lifecycle-state-diagram) does not yet draw `deprecated`'s transitions.

### 2.2 Operational lifecycle status

Lifecycle status answers: **Is this entity currently usable by the platform?**

Recommended values:

- `pending`
- `active`
- `inactive`
- `archived`
- `deleted`

`deleted` is reserved for controlled administrative deletion and should be uncommon.

### 2.3 Timeline state

Timeline state answers: **What is currently true about this entity in a particular timeline?**

Examples:

- alive or dead
- open or sealed
- active or destroyed
- friendly or hostile
- owned or unclaimed
- discovered or unknown

Timeline state is not stored in `core.entities`.

### 2.4 Knowledge state

Knowledge state answers: **Who knows or believes what about this entity?**

Discovery and belief changes do not alter the entity definition or objective world state.

## 3. Lifecycle state diagram

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Proposed: submit for review
    Draft --> Rejected: abandon
    Proposed --> Draft: request revision
    Proposed --> Approved: approve
    Proposed --> Rejected: reject
    Approved --> Canon: publish
    Approved --> Draft: reopen
    Canon --> Superseded: replace with newer definition
    Canon --> Archived: retire from active use
    Superseded --> Archived: close lifecycle
    Rejected --> Draft: explicitly reopen
    Archived --> ActiveRestore: restore
    ActiveRestore --> Canon: restored as authoritative
    Archived --> Deleted: administrative purge
    Draft --> Deleted: discard unreferenced draft
    Rejected --> Deleted: discard unreferenced proposal
```

The diagram describes definition authority. Timeline events such as death or destruction do not normally move an entity from `canon` to `archived`.

### 3.1 Accepted transitions (Phase 14)

The shared commands implement exactly this table (`dnd_ai.domain.entity_lifecycle`), enforced by one pure policy that both the commands and the portal's `available_actions` / `blocked_actions` read model consult:

| From | Action | To |
|---|---|---|
| draft | submit for review | proposed |
| draft | reject (abandon) | rejected |
| proposed | return to draft | draft |
| proposed | approve | approved |
| proposed | reject | rejected |
| approved | publish | canon |
| approved | return to draft | draft |
| rejected | return to draft | draft |
| canon | supersede (replacement `approved` or `canon`, same world and type; an `approved` replacement is published by the call and must pass the same type-specific publish preconditions as ordinary publish, see §3.1a) | superseded |
| any canon status except proposed/approved | archive | lifecycle `archived` (canon status unchanged) |
| lifecycle `archived` | restore (reason required) | lifecycle `active` (canon status unchanged; a superseded entity restores to superseded) |
| draft or rejected, unreferenced | delete draft (reason required) | physically deleted |

`deprecated` has no transitions yet. Every transition other than restore and delete requires lifecycle `active`. **Publish and restore require the subtype chain to be complete**, because the database verifies that a subtype row matches its entity's type but not that one exists. Approval and publish bind to the `row_version` the reviewer saw, so a draft edited after review cannot be approved by mistake. There is no separation of duties: the same `canon.edit` holder may author, approve, and publish (accepted limitation).

### 3.2 Which records use canon lifecycle (eligibility registry)

Canon lifecycle applies to `core.entities` *definitions* only, and only to the types in `ENTITY_LIFECYCLE_ELIGIBLE_TYPE_CODES`: the place types (`location`, `settlement`, `building`, `plane`, `continent`, `nation`, `region`, `district`, `geographic_feature`, `realm`), the organization types (`organization`, `business`, `government`, `religious_organization`, `military_unit`, `political_faction`), `religion`, and, since Phase 15.1, `npc` (NPC identity, with an archive guard while a user is linked), since Phase 15.2B-1 `player_character` (identity only; the same archive guard, and a draft or unpublished character confers no perspective even when a relationship exists), `quest` (a definition lifecycle; progress stays timeline state), `dungeon` and `dungeon_area` (since Phase 15.3A-1; runtime state and discovery stay timeline state and knowledge), `item_instance` (since Phase 15.3B-1b; where it is, who owns and carries it, and its condition stay timeline state), and `knowledge_item` (the claim; who knows it stays per-knower state). Excluded types (`ENTITY_LIFECYCLE_EXCLUDED_TYPE_CODES`) and why: the bare `character` supertype (no authoring surface; NPC and player-character identity are the eligible subtypes) and `event` (own draft/recorded/voided/corrected machine; 15E). Since Phase 15.3A-1 `dungeon` and `dungeon_area` are eligible (see section 23 on dungeon authoring). Worlds, timelines, and campaigns do **not** use canon lifecycle; they use only operational `active`/`archived`.

**Adding a type to the registry is a reviewed change**: it must also extend read-side visibility gating (`dnd_ai.queries.entity_lifecycle.lifecycle_hidden_entity_ids` and the World Explorer) to every surface the type appears on, and its deletable-reference classification must be reviewed (§14). A catalog test fails when a new foreign key to a definition is unclassified.

### 3.1a Editing a definition (Phase 15.1; [ADR 0015](adr/0015-typed-world-content-authoring.md))

Type-specific `update_*` commands mutate a definition in place, **only while lifecycle is `active` and canon status is `draft` or `canon`**. `proposed` and `approved` records are not editable (return to draft first), so an approved record cannot change before publish; `rejected` and `superseded` report `wrong_canon_status`, and archived records report `entity_archived`. The check is the pure `content_edit_blocked_reason` policy that the read model's `update` action also uses. A real edit bumps `row_version` through the root UPDATE (even for subtype-only changes) and writes one `updated` audit row with bounded `{field: {from, to}}`; an identical resubmission is a no-op (`changed: false`, no version bump, no audit). Entity type is immutable after creation; a change of meaning on canon is a new draft that supersedes the old record. Type-specific **publish** and **archive** preconditions (a canon parent, origin, target or subject; the NPC user-relationship guard) are a hook consulted by both the commands and `blocked_actions`. **Supersession publishes an `approved` replacement, so it enforces the same hook** (`quest_definition_incomplete`, `reference_not_published`) after locking the replacement's references `FOR SHARE` in the same ascending-id pass as the pair, and refuses a replacement that depends on the record being superseded; a failure mutates nothing, writes no audit row, and leaves no idempotency reservation. A `canon` replacement is already published and is not re-validated (existing-reference policy). `replacement-candidates` omits an `approved` record that supersession would refuse.

### 3.2a Who may perform a transition ([ADR 0020](adr/0020-scoped-system-world-and-campaign-roles.md))

Shared world canon belongs to the world, so a transition needs a *world* capability in addition to campaign `canon.edit` on the route campaign: `world.canon.edit` for `submit_for_review`, `return_to_draft` and `delete_draft`, and `world.canon.review` for `approve`, `reject`, `publish`, `supersede`, `archive` and `restore` (those change what every campaign on the world sees). An Owner holds both; a user may hold Editor and Reviewer together and approve their own submission. A campaign GM without the capability gets 403 `world_authority_required`. The records that are campaign-originated rather than shared canon (item instances) follow campaign `canon.edit` alone, lifecycle included. A player character follows its own rule since the P15-C13-S02-T03 cutover (stewardship, a live delegation to the route campaign, or its origin campaign before first publication; [ACCESS_CONTROL](api/ACCESS_CONTROL.md#3ab-player-character-authoring-delegations-p15-c13-s02-t02) and ADR 0021 §4.2–§4.4), and its eligibility fields are resolved per character. Authorship is untouched by any of this: the author of a revision stays credited whoever approved it.

The lifecycle read model offers only what the caller holds: `available_actions` and `blocked_actions` both exclude an action whose world capability the caller lacks (the informational `all` entry for a record that is not lifecycle-managed stays), and the response carries `authoring` - `{campaign_originated, can_read_private, can_edit, can_review}` - which the World Explorer, character, knowledge and quest detail reads carry too. `dnd_ai.domain.record_authoring` is the single statement of the action-to-capability mapping and of the campaign-originated exceptions; the commands, the read models and these fields all use it, and `tests/unit/test_world_gate_registry.py` pins that every action is mapped. The fields are previews for presentation, never authority: the command re-checks under its lock, and `tests/database/test_scoped_roles_current_surfaces.py` pins that `can_edit` and `can_review` agree with the commands for otherwise valid requests.

### 3.3 Read-side visibility

A caller without `canon.edit` sees only published definitions in browse lists (`canon` and `active`); detail routes, relationship participants, and event participants/locations additionally resolve `superseded`, `deprecated`, and archived definitions so history stays referenceable. Drafts, proposals, approved-but-unpublished, and rejected definitions are the same 404 as a nonexistent record. A caller who holds campaign `canon.edit` **and** `world.canon.read_private` on the world sees everything (except deleted) in detail (a GM of *another* campaign on the same world sees published canon only, and the authoring views, review queue, revisions, provenance and sources are 403 `world_authority_required` for them; a player character's revisions, provenance, lifecycle panel and authoring view follow its per-character private-read rule instead, authorized and read by one statement, [ACCESS_CONTROL](api/ACCESS_CONTROL.md#3ab-player-character-authoring-delegations-p15-c13-s02-t02)) and may preview drafts and archived records in lists with `include_noncanon` / `include_archived`; those flags are ignored for everyone else.

**Archive browsing (CP-7, decision DR-5).** The Knowledge list takes an explicit `lifecycle=active|archived|all` (default `active`, which is the behavior above unchanged). `archived` lists operationally archived claims whose canon status is `canon`; `all` lists published history in either operational state: canon status `canon`, `superseded` or `deprecated`, lifecycle `active` or `archived` (the two are independent, so an active superseded claim is included and an archived one too). Unlike `active`, `all` does not carry the editor's unpublished claims: drafts, proposals, approved-unpublished and rejected claims never appear in archive browsing whatever their lifecycle, since they live in the review views, and deleted claims never appear. Eligibility is the **baseline** campaign `canon.edit` and `world.canon.read_private` on the campaign's world; a claim-targeted grant is never baseline and never opens it. Unlike the `include_noncanon`/`include_archived` flags above, an explicit non-`active` value from an ineligible caller is **rejected** (403 `archive_browse_forbidden`), not ignored, so a client can never label active results as archived; an unknown value is a 422. The list response carries the server-computed `archive_browse_available`, which the Member preview always reports `false` (it has no `lifecycle` parameter). The filter runs in SQL before keyset paging and the cursor is bound to it, and since P15-C21 to the whole request (below): a cursor issued under another `lifecycle` is a 400 `cursor_filter_mismatch`, a malformed one the usual 422 `invalid_cursor`. Browse eligibility is independent of the historical direct read (DR-1): a caller who may not browse archives still opens a published-history claim by id wherever the claim is already visible to them, and archived claims still reject new learn/tell/belief writes. Restore stays on the claim page, offered only when the lifecycle read model's `available_actions` includes it.

**Publication filter (P15-C21).** The Knowledge list also takes an optional `publication=published|unpublished`, for the authors who already see unpublished claims on the default `active` list mixed in with published ones (the editor's draft, proposed, approved and rejected claims; see above). `published` keeps the claims whose canon status is `canon`, `superseded` or `deprecated`; `unpublished` keeps `draft`, `proposed`, `approved` and `rejected`. Both are an item-level predicate inside the list statement, applied before the `q` search, the keyset cursor and the page limit, in every view; it only narrows what the caller may already list and changes no visibility rule, deny, ground-truth decision or subject/source redaction. Unpublished claims come only from the canonical projection, so `unpublished` with a party pair, `character_private`, `recent` or `public` is a normal, empty page. Eligibility is exactly archive-browse eligibility, one shared predicate: the baseline campaign `canon.edit` and `world.canon.read_private`. An ineligible caller who sends *any* value is refused with a fixed 403 `publication_browse_forbidden`, identical whether or not the world has unpublished claims, and a value is never silently ignored; an unknown value is a 422. **Combinations (DR-5 kept):** under `lifecycle=archived|all`, `published` is the same request as no filter, and `unpublished` is a 422 `publication_lifecycle_conflict` (archive browsing is published history; archived drafts stay in the review queue's Archived view). **Check order:** query validation, then eligibility (`archive_browse_forbidden` for a lifecycle, then `publication_browse_forbidden`), then the combination, then the cursor, so an ineligible caller never reaches the combination check. The response carries `publication_browse_available`, computed by the same predicate as `archive_browse_available`; the Member preview has no `publication` parameter, ignores one if sent and always reports both flags `false`. There is no count, and nothing hidden is reflected in any page, flag or error.

**Cursor identity (P15-C21).** A Knowledge cursor's keyset name is `{knowledge_by_statement|knowledge_recent}:v2:{digest}`, where the digest is the first 16 hex characters of SHA-256 over the canonical JSON of the surface (the list, or one member's preview), the campaign, `view`, the received `character_id` and `party_id`, `q` (`""` is `null`), `type`, `include_public`, `lifecycle` and the normalized `publication`. It holds no user, role or authorization result, and a cursor carries no authority: every page re-runs every decision, so a permission lost between pages is a 403 (eligibility) or fewer rows (deny, lifecycle), and a claim published, archived or denied between two pages leaves the filtered list with no duplicate and no gap among the rest. A well-formed cursor of either Knowledge family under any other name (another filter, campaign or surface, or a name from before P15-C21) is a 400 `cursor_filter_mismatch`; anything else malformed, or another endpoint's cursor, stays a 422 `invalid_cursor`. Cursors issued before P15-C21 are therefore refused once, and the client restarts from the first page.

The campaign-originated type is the exception to the `world.canon.read_private` conjunction: for an item instance the campaign `canon.edit` alone shows the unpublished version (`lifecycle_hidden_entity_ids` applies the campaign capability to it), as it alone authors it. A player character's unpublished version shows, with the campaign `canon.edit`, to its origin campaign before first publication, to a world private reader once it is submitted, and otherwise to a world private reader or a campaign holding a live delegation of it (P15-C13-S02-T03); other campaigns neither see nor reference a pending draft. An item instance's GM-only `origin_notes` are shown only in the context that holds the item (a recorded state, inventory entry or owner on the caller's timeline, or the caller created it and it has not yet been awarded anywhere) or to a holder of `world.canon.read_private`; an edit that could not read them leaves them unchanged.

## 4. Creation workflow

All entity creation should occur through an application command or database function that performs the full class-table inheritance chain in one transaction.

Example command:

```text
CreateNpc
```

Transactional steps:

1. Validate the target world.
2. Resolve the requested entity type.
3. Validate the caller's permission.
4. Create a provenance source when needed.
5. Insert `core.entities` with `draft` or `canon` status according to policy.
6. Insert the required subtype chain.
7. Insert canonical and alternate names.
8. Insert initial tags and relationships.
9. Insert optional baseline definition records.
10. Create initial timeline state only when a timeline is explicitly supplied.
11. Record the operation in `audit.change_log`.
12. Commit atomically.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Application Service
    participant DB as PostgreSQL
    participant AUD as Audit

    C->>API: CreateNpc(command)
    API->>API: Validate permissions and type
    API->>DB: Begin transaction
    API->>DB: Insert core.entities
    API->>DB: Insert character.characters
    API->>DB: Insert character.npcs
    API->>DB: Insert names, tags and provenance
    API->>AUD: Record creation
    API->>DB: Commit
    API-->>C: entity_id
```

## 5. Class-table inheritance integrity

An entity subtype is complete only when every required table in its inheritance path exists.

Example NPC chain:

```text
core.entities
  -> character.characters
      -> character.npcs
```

Required rules:

- The same UUID is used at every level.
- The entity type must match the subtype path.
- Subtype creation is atomic.
- Direct inserts into subtype tables are blocked or restricted.
- Validation detects missing, duplicate or conflicting subtype rows.

An entity cannot simultaneously be an NPC and an unrelated location subtype unless the domain model explicitly defines a composite type.

## 6. Definition versus timeline state

Entity definitions are world-scoped and mostly stable.

Examples of definition data:

- canonical name
- species
- dungeon layout
- item identity
- quest objective definition
- organization purpose

Timeline state is mutable and historical.

Examples of timeline state:

- current location
- hit points
- alive/dead status
- door open/closed state
- quest progress
- organization control

```mermaid
flowchart LR
    DEF[World Entity Definition] --> T1[Timeline A State]
    DEF --> T2[Timeline B State]
    T1 --> E1[Timeline A Events]
    T2 --> E2[Timeline B Events]
    T1 --> K1[Timeline A Knowledge]
    T2 --> K2[Timeline B Knowledge]
```

A change in one timeline does not modify the shared definition and does not affect another timeline after a branch point.

## 7. Mutation workflow

Persistent mutations should use domain commands rather than direct table updates.

General flow:

```text
Command
-> authorization
-> validation
-> interaction or administrative cause
-> event
-> typed state transition
-> quest, knowledge and relationship reactions
-> audit
-> commit
```

```mermaid
flowchart TD
    CMD[Domain Command] --> AUTH[Authorization]
    AUTH --> VAL[Domain Validation]
    VAL --> EVT[Create Event]
    EVT --> STATE[Close Old State and Insert New State]
    STATE --> REACT[Evaluate Quest, Knowledge, Goals and Relationships]
    REACT --> AUDIT[Write Audit Records]
    AUDIT --> COMMIT[Commit Transaction]
```

Events and resulting state changes must commit atomically.

## 8. Versioning and correction

### 8.1 Definition revisions

Minor corrections may update a draft directly. Canonical changes should create traceable revisions.

A canonical definition should be superseded when:

- its meaning changes materially
- a replacement definition becomes authoritative
- an import is corrected after publication
- a ruleset version changes the referenced mechanical definition

Supersession should retain a link from the old entity or definition version to the replacement.

**Built (Phase 15, checkpoint 15.2R):** every real change to a typed definition (create, edit, quest stage/objective change) and every lifecycle transition writes a snapshot to `core.entity_revisions` (see DATABASE_MODEL §5.3a). Edits made before that checkpoint have no snapshot. There is no read path or comparison view until checkpoint 15.3C-2.

### 8.1.1 Provenance and sources (Phase 15.3C-1)

Every authored entity cites the source it was created from (a `gm_entry`, `core.entities.source_id`). A GM can write further world-owned sources of the closed types `gm_entry`, `published_reference`, `homebrew_document` and `session_notes` (a title and a GM-only reference text; no upload and no URL fetch), attach them to an entity and detach them (`create_source`, `attach_source`, `detach_source`). Attaching and detaching keep their history in `core.entity_source_links` and change nothing about the definition, so they do not move the entity `row_version` or add a revision. The provenance view (`GET /campaigns/{id}/entities/{id}/provenance`, `canon.edit`) shows the creator and creation source, the sources attached now and detached, the lifecycle transitions with their actors and times (from the audit rows of the lifecycle commands: action, statuses, actor and time only, never the reason or the changed fields), and the supersession links in both directions. Audit rows for source commands redact the title and the reference text. Import-batch provenance is Phase 18.

### 8.1.2 Review queue and revision comparison (Phase 15.3C-2)

The review queue (`GET /campaigns/{id}/review-queue`, `canon.edit`) lists the world's lifecycle-managed definitions by where they stand: drafts, in review (`proposed`), approved, rejected, or archived, with `pending` (the default) meaning every one of those that is still active and not yet canon. It filters by kind of record, pages by keyset (newest change first), says who made each record's latest change and whether that was the viewer, and counts each status. It is read only. **Self-approval (decision D-25):** approving one's own work is allowed in a self-hosted world and is audited: the approve audit row carries `self_approved` when the approver is the author of the latest revision before the approval (the submission or the last edit). History (`GET .../entities/{id}/revisions`) lists the revisions of a record, and a comparison (`.../revisions/compare?from=&to=`) reads the authored snapshot at each version: a `lifecycle` revision holds only statuses, so it stands for the latest authored snapshot at or before it. A comparison is a path-by-path difference (added, removed, changed), matching list items by their identifier where they have one; long values are cut at 2,000 characters and say so. Authored snapshots include GM-only fields and are shown only to people who can edit canon.

### 8.2 Historical corrections

A historical correction does not erase the original event. Use one of:

- correction event
- voiding event
- superseding event
- administrative state repair with explicit provenance

Since Phase 15.2E-1 (decision D-15) the first two are implemented as `void_event` and `correct_event` over `narrative.event_corrections`. A correction records a *correcting event* (`administrative_correction`, at the original event's own world time, citing it as its cause) that carries a compensating `narrative.event_effects` row for every reversed effect, applies the reversals, optionally records a replacement event (a correction), links everything, and moves the original from `recorded` to `voided` / `corrected`, in one transaction (the deferred trigger refuses the status change without the link). The original is never edited or deleted, and `campaign.effective_events()` already ignores events that are not `recorded`. The compensation is applied only when the state the original effect produced is still there; otherwise the command refuses with `correction_not_reversible`. Reversals exist today for what the knowledge runtime records (learning and telling remove the belief and the transfer, a public record and a party reveal are removed, a belief change restores the previous values; since 15.2E-3), quest and objective status (`quest_status_id`, `objective_status_id`; since 15.2E-2b, restoring the earlier status or removing the state a first write created), hit points (`current_hit_points`), the active build (`character_build_id`) and party membership (`party_membership`: a join is removed, a leave reopens the membership unless it would overlap); an event with any other effect kind (location, conditions, resources, the campaign clock, relationships) refuses until its writer gains a reversal. A correction cannot itself be corrected, and an event is corrected at most once.

**Campaign-keyed character-core corrections (P15-C17-S02-T01).** A `current_hit_points` or `character_build_id` effect is assessed and reversed on the route campaign's `campaign.campaign_character_state` row only (the gate below makes it the effect's origin campaign); the legacy timeline row is never read or written. With no campaign row the effect is not reversible (`state_changed`). Per the owner's OD-C17-1 option (a) decision, reversibility requires both `last_event_id` to equal the corrected event and the component to equal that effect's `new_value`. Because the token is shared by HP and builds, a later HP change makes an earlier build activation non-reversible; a GM can activate the earlier build directly ([C17 plan §3.7](delivery/p15-c17-character-core-cutover-plan.md#37-corrections)).

**Origin-aware corrections (P15-C16-S02-T03).** Preview, void and correct first require the event to be *fully visible* to the route campaign: every effect is visible to it, so every campaign-mechanical or shared-knowledge effect carries that campaign's origin attribution. The check runs after the event row is located (and, for void and correct, locked `FOR UPDATE`) and before its status, type, name, effects or reversibility are read. An event that fails it answers exactly as a missing one (404), ahead of `event_already_corrected` and every other 409, and nothing is written. So another campaign's mechanical, knowledge or mixed event, and any event with a withheld effect (unattributed history or an unregistered code), cannot be corrected by anyone, the origin campaign's GM included. Seeing a mixed event through its narrative effect never authorizes correcting its hidden effects. A narrative-only event stays correctable by any campaign on the timeline, as before. The compensating mechanical and knowledge effects of a correction are attributed to the correcting campaign; the original attributions never change. [ACCESS_CONTROL §3ae](api/ACCESS_CONTROL.md#3ae-origin-aware-event-visibility-p15-c16-s02-t02)

Audit records must preserve both the erroneous and corrected records.

## 9. Branching timelines

**Implemented.** Branch creation records lineage and a branch point. Events and clocks have ancestry-aware reads; since P15-C22-S02-T26 (F-C22-037) that includes the World Explorer's event search, counts, detail and discoverability for a branch campaign ([access control §3ae](api/ACCESS_CONTROL.md#3ae-origin-aware-event-visibility-p15-c16-s02-t02), "Inherited events"). Character core (hit points and the active build) does not: since P15-C17-S01-T02 it is the route campaign's own state, so a campaign on a branch timeline starts uninitialized until its GM initializes it there, and never inherits a parent timeline's or another campaign's build (ADR 0021 §3.4, T24; lineage seeding stays disabled). Dungeon and quest readers join typed state on the requested timeline. Creating a child after a change on its parent can therefore yield a default dungeon state or missing quest progress. Branch creation does not copy those rows. Membership has its own non-inheritance rule. **Phase 15 limitation (owner decision D-8, C22, 2026-12-13; F-C22-015):** a branch does not show typed state its parent held at the branch point; nothing after the branch point leaks. The remaining inheritance is Phase 16 scope ([roadmap 16G](delivery/roadmap.md#16g-carried-from-phase-15-c22-decisions)). Narrative-event inheritance (above), campaign-local routine mechanics and material history ([roadmap 16F](delivery/roadmap.md#16f-material-timeline-history-and-canonization)) are separate concerns. [Dungeon reader](../src/dnd_ai/queries/dungeon.py) · [Quest reader](../src/dnd_ai/queries/quest.py)

**Accepted branching contract.** The following includes the unresolved typed-state requirement (Fable C1).

1. The new timeline records its parent.
2. The branch point records an event or world time.
3. Entity definitions remain shared through the world.
4. Parent events through the branch point are inherited.
5. Parent events after the branch point are excluded.
6. The branch creates new typed state only when it diverges or when materialized for performance. *(Not delivered in Phase 15; see the limitation below.)*
7. New events belong only to the branch.

```mermaid
flowchart LR
    W[World Entity] --> P[Primary Timeline]
    P --> E1[Events through branch point]
    E1 --> B[Branch Timeline]
    P --> E2[Later Primary Events]
    B --> E3[Branch Events]
    E2 -. not inherited .-> B
```

### 9.1 Branch creation through `create_timeline_branch` (Phase 14)

The branch command offers exactly two kinds of branch point:

- **`existing_world_time`** — the world time of a *recorded* event in `campaign.effective_events(parent)` (inherited ancestor history counts). It must not precede the parent's own branch point: `effective_events` caps each ancestor at the *next timeline down's* branch point, so branching earlier than one's parent's branch point would let the child see ancestor events newer than its own branch point.
- **`latest`** — "branch from the present state of the parent's history". Creates a new narrative `core.world_times` row (no calendar or year, a required label) with `sort_key` one past the parent's whole effective history (never before the parent's own branch point). That history includes events hidden from the caller's campaigns, so the new key may expose a chronology bound derived from hidden history; nothing else of a hidden event is returned (owner decision OD-C16-2, 2026-12-04; [ACCESS_CONTROL](api/ACCESS_CONTROL.md)). On an event-less timeline that is `sort_key = 0`, so a brand-new world can branch without SQL.

Nonexistent, other-world, not-in-history, and draft-event-only world times are the same `branch_point_invalid` error. `branch_event_id` stays NULL in Phase 14 (attaching a causal event arrives with event authoring, Phase 15E). The parent timeline and its world must be active; a new branch is never primary. Lineage (`parent_timeline_id`, `branch_world_time_id`) is immutable after creation.

**Inheritance is by world-time position**, exactly as `effective_events` computes it: a parent event recorded *later* at a world time at or before the branch point is pre-branch history by definition and is inherited. Branch-point options expose only world-time labels, never event names or IDs.

## 10. AI-generated entities and changes

AI generation follows a proposal lifecycle.

```mermaid
stateDiagram-v2
    [*] --> Generated
    Generated --> Proposed: persist proposal
    Proposed --> Validated: automatic checks pass
    Proposed --> Rejected: validation fails
    Validated --> Approved: GM or policy approves
    Validated --> Rejected: reviewer rejects
    Approved --> Applied: domain command succeeds
    Applied --> [*]
```

Rules:

- Generated text is not canon.
- A proposal references its source context and model output.
- Validation checks world ownership, type compatibility, permissions and contradictions.
- High-impact changes require explicit approval.
- Applying a proposal uses the same domain command path as human-authored changes.
- Applied changes create normal events, state rows and audit records.

## 11. Import lifecycle

Imported campaign material follows a staged workflow.

```text
Source document
-> extraction
-> staged candidate
-> entity matching
-> validation
-> human review
-> promotion batch
-> normal entity creation or update command
-> canon decision
```

Imported candidates must not write directly into `core.entities` or typed state tables.

Possible outcomes:

- create a new entity
- attach evidence to an existing entity
- propose a correction
- create a knowledge item
- reject as duplicate or unsupported

## 12. Archival

Archival removes an entity from ordinary active use while retaining its history.

Archive when:

- a draft is abandoned but should be retained
- a deprecated definition has been superseded
- an organization or location is removed from future authoring menus
- a test or prototype entity must remain traceable

Do not archive an entity merely because it is dead, destroyed, closed or completed in a timeline. Those are timeline-state conditions.

Archived entities remain available to:

- historical queries
- event references
- audit records
- timeline reconstruction
- knowledge and relationship history

## 13. Restoration

Restoration requires:

1. Permission check.
2. Validation that subtype rows still exist.
3. Resolution of name or uniqueness conflicts.
4. A restoration reason and source.
5. Audit entry.
6. Optional reactivation of supporting definitions.

Restoring an archived entity does not automatically reverse timeline-state events.

Phase 14 implements restoration as `restore_entity`: `canon.edit`, a required reason, the legal-transition check, and subtype-chain completeness; canon status is unchanged and `archived_at` is cleared. Archive is `archive_entity`; it is refused while an entity is in review (`proposed`/`approved`) — reject or return it to draft first.

## 14. Physical deletion

Physical deletion is exceptional.

Allowed cases:

- unreferenced draft created by mistake
- failed test fixture
- data that must be removed for legal or security reasons
- administrative cleanup before production use

Phase 14 implements the first case as `delete_draft_entity`: only a never-canon (`draft`/`rejected`) entity with a reason, and only when nothing references it. What counts as a reference is the reviewed `ENTITY_REFERENCE_CLASSIFICATION` (`dnd_ai.commands.entity_lifecycle`): the subtype chain, names, and tags are owned and go with the definition; any other foreign key (events, relationships, grants, state, children) blocks the deletion with `entity_referenced`. The audit row survives the delete.

Deletion constraints:

- No immutable events may reference the entity.
- No canonical knowledge, relationship or audit record may require it.
- A privileged administrative command is required.
- The deletion reason must be recorded.
- Cascades may remove subtype rows but must not silently remove unrelated history.

## 15. Event entity lifecycle

**P16 material-history boundary.** The lifecycle below describes current event recording and correction. [P16](delivery/roadmap.md#16f-material-timeline-history-and-canonization) will evaluate proposed material effects against shared timeline history before applying them. Entity canon, event status and effect application status are design inputs. The current fields alone provide no automatic canonization or conflict resolution.

Implementation note (Phase 15.2E-1): `void_event` and `correct_event` carry out the `recorded -> voided | corrected` transitions below; see §8.2 for the compensation rules and the supported effect kinds.

Events are entities but follow stricter rules.

Recommended statuses:

- `draft`: assembled but not committed as history
- `recorded`: accepted historical event
- `voided`: retained but excluded from effective state
- `corrected`: superseded by a correction event

Recorded events are immutable. Corrections create new records.

## 16. Quest lifecycle

Quest definition lifecycle:

- draft
- proposed
- canon
- superseded
- archived

Quest progression lifecycle is separate and timeline-scoped:

- unavailable
- available
- active
- suspended
- completed
- failed
- abandoned

A completed quest remains a canonical entity. Its timeline state changes; the quest definition is not archived merely because one party completed it.

**Runtime commands (Phase 15.2E-2b, decision D-16).** Only explicit GM commands change quest and objective progress; nothing cascades, so completing every required objective does not complete the quest (the read model reports `all_required_complete` as a hint). `change_quest_status` runs `activate` (from no state, `available` or `unavailable`), `complete`, `fail` and `suspend` (from `active`), `resume` (from `suspended`) and `abandon` (from `active` or `suspended`); `completed`, `failed` and `abandoned` are terminal. `set_objective_status` moves one objective of an `active` quest to `available`, `active`, `completed`, `failed` or `skipped`. Each records one causal event (`quest_activated|completed|failed|suspended|resumed|abandoned`, `objective_activated|completed|failed|skipped`), the matching `narrative.event_effects` row (`quest_status_id` on the quest entity, `objective_status_id` on the objective) and the state row, atomically, at the caller's world time or the campaign clock's. Progress is per timeline and optionally per party (`party_id`); the caller names the status it saw (`expected_status`) and a quest that moved is a stale write. The quest must be a published, active definition. The scope is serialized by an advisory lock, so the first write of a scope, a quest change and an objective change cannot race, and the quest entity is held `FOR SHARE` so a structural edit cannot interleave. The adapter route `advance_objective` is kept and refuses progress for a quest that is suspended or finished for that audience; a quest with no state row is untracked and still accepts it. Event correction (section 8.2) reverses these effects while the state row is still the one the event last wrote.

**Definition freeze (Phase 15.1; extended in 15.2E-2a).** Objective dependencies are structural and freeze with the rest, while participants, outcomes, rewards and GM notes stay editable (dependencies themselves are not progress). Once any `campaign.quest_state` or `campaign.objective_state` row exists for a quest in any timeline, removing a stage or objective, reordering stages, and changing an objective's type, target, completion mode, requirement level, quantity, or completion rule are refused with `quest_has_progress`. Wording and visibility stay editable; structural change after progress is supersession.

## 17. Knowledge lifecycle

Knowledge items represent claims and may evolve through versions.

Definition statuses may include:

- proposed claim
- accepted claim
- disputed claim
- superseded wording
- rejected claim

Phase 15.1 authors the *definition* (the claim) as a lifecycle-managed `knowledge_item` draft; publishing it makes it visible in audience-filtered reads, and an unpublished claim is the same non-disclosing "not found" to anyone without ground truth for that claim (a baseline `canon.edit` holder or a targeted `canon.edit` allow, never a targeted deny). Who knows or believes it is per-knower state, written only by the reveal and belief commands (Phase 15.2), which take the claim's entity row `FOR SHARE` so they serialize against a statement edit.

Per-knower states may include:

- unaware
- suspected
- believed
- known
- disbelieved
- forgotten

Changing what a character believes does not change the claim's objective truth status.

**Runtime commands (Phase 15.2E-3, decision D-17).** Who knows a claim is recorded through explicit GM commands on the audiences the schema already has, with no new audience type: a party (`reveal_knowledge_to_party`, the existing writer now behind a route), a character, NPC or organization (`record_character_knowledge`, `knowledge.entity_knowledge`), one knower telling another (`record_knowledge_transfer`: a `knowledge.information_transfers` row plus the recipient's belief, carrying the interpretation actually conveyed), a revised belief (`change_belief`: awareness, confidence, interpretation, willingness to share) and everyone at a location (`make_knowledge_public`, `knowledge.public_knowledge`). Each records one causal event (`knowledge_revealed|learned|transferred|made_public`, `belief_changed`), its effect rows and the state rows, atomically, at the caller's world time or the campaign clock's. The claim and every knower must be published, active definitions of the world; there is one current belief per knower and claim (a second learning is `knower_already_knows`; later changes are belief changes) and one public row per claim and location. A belief change names the event that last wrote the belief it saw (`expected_last_event_id`), and a belief that moved is a stale write. A belief never changes the claim's truth, and a false belief is valid data. The first learning takes the claim `FOR SHARE`, so the statement freeze cannot race it. Event correction (section 8.2) removes what a learning, telling, public record or party reveal added, and restores the previous values of a belief change, while the belief row is still the one the event last wrote; the audience read for editors is `GET /campaigns/{id}/knowledge/{id}/audience`, and players keep seeing knowledge only through the perspective-scoped reads.

**Statement freeze (Phase 15.1).** Once any per-knower, party, discovery, public-knowledge, knowledge-version or event-effect row references a knowledge item (a recorded telling always writes the recipient's own belief), changing its statement, knowledge type, or subject is refused with `knowledge_already_known`, because it would silently rewrite what knowers learned. `truth_status` and `sensitivity` stay editable and audited.

**Archive and supersede with existing knowledge.** Archiving or superseding a claim leaves its knowledge rows untouched and still readable by id, and browse lists hide it. Every new knowledge write (tell a party, record who learned it, record a telling, make public) and every belief change is refused as not found, because they need a `canon` and `active` claim. Restoring an archived claim allows them again. Superseding moves nothing to the replacement: record new knowledge on the replacement claim. The portal's Who knows this roster explains this in place and offers no write for such a claim.

## 18. Concurrency and idempotency

All write commands should support an idempotency key when invoked by external integrations or asynchronous workers.

**Adopted in Phase 14.** Optimistic concurrency uses a numeric `row_version` on worlds, timelines, campaigns, and entities (DATABASE_CONVENTIONS §26.3); every edit, archive, restore, reactivate, and lifecycle transition carries an `expected_row_version` and a stale write is HTTP 409 `stale_write`. Idempotency uses three stores chosen by route scope (§26.4); replay is answered before the version check so a retried success is not reported as stale.

Concurrency rules:

- Use optimistic version columns on mutable current-state rows.
- Lock the current state row before closing and replacing it.
- Enforce one current row with a partial unique index.
- Reject stale version updates.
- Return the already-created result for a repeated idempotency key.

## 19. Required audit data

Every lifecycle transition should record:

- actor user or service identity
- operation
- entity identifier
- previous status
- new status
- source or reason
- correlation identifier
- command identifier
- related event identifier
- AI proposal identifier when applicable
- system timestamp

## 20. Lifecycle invariants

1. Canon status and operational status are independent.
2. Timeline state never overwrites world definition data.
3. Discovery never creates the object being discovered.
4. Class-table subtype chains are complete and type-correct.
5. Canonical changes retain provenance.
6. Recorded events are not edited in place.
7. AI proposals cannot bypass domain commands.
8. Import promotion cannot bypass validation.
9. Archived entities remain referenceable.
10. Physical deletion cannot silently destroy history.
11. Branch timelines inherit only through the branch point.
12. Every current-state transition has a cause or explicit administrative source.

## 21. Service commands

### 21.1 Accepted Phase 14 commands

Delivered commands (each intent-specific, `expected_row_version`-guarded, idempotent, and audited; see [SYSTEM_ARCHITECTURE.md §5.3](architecture/SYSTEM_ARCHITECTURE.md)). **Built** unless marked **Planned**:

| Command | Status |
|---|---|
| `create_world` (creator eligibility per [ADR 0018](adr/0018-world-creation-eligibility.md), then world, allow-listed rulesets and default, owner membership, primary timeline — one transaction) | Built |
| `update_world`, `archive_world`, `restore_world` | Built |
| `claim_unowned_world` (trusted infrastructure only, never over HTTP) | Built |
| `create_timeline`, `update_timeline`, `create_timeline_branch`, `archive_timeline`, `restore_timeline` | Built |
| `update_campaign`, `archive_campaign`, `reactivate_campaign` (and `create_campaign` extended with world-owner authorization) | Built |
| `submit_entity_for_review`, `return_entity_to_draft`, `approve_entity`, `reject_entity`, `publish_entity_as_canon`, `supersede_entity`, `archive_entity`, `restore_entity`, `delete_draft_entity` | Built (eligible types only; see §3.2) |

Phase 15.1 typed content commands ([ADR 0015](adr/0015-typed-world-content-authoring.md)); status is updated as each checkpoint lands:

| Command | Status |
|---|---|
| `create_location`, `update_location` (ten place categories; reparent with cycle prevention) | Built (backend) |
| `create_organization` / `update_organization` (six kinds, parent/headquarters/religion references, hierarchy-cycle prevention), `create_religion`, `update_religion` | Built (backend) |
| `create_npc`, `update_npc` (identity only; archive guarded while a user is linked) | Built (backend) |
| `void_event`, `correct_event` (a correcting event with compensating effects, a link in `narrative.event_corrections`, and the original moved to `voided` / `corrected`, atomically; refused with `correction_not_reversible` when what the event changed has changed since or has no reversal yet), plus the read-only `assess_event` behind the correction preview; a recorded narrative event is recorded through the existing `POST /campaigns/{id}/events` | Built (Phase 15.2E-1) |
| `start_session` (one in progress per campaign; the time is the caller's or the campaign clock's), `add_session_participant` / `remove_session_participant` (published, active characters of the world, with a role that fits the character's kind or `guest`; until the session ends), `record_session_log_entry` (a `session_narrative` event; entry campaign-visible, details GM-only; session must be in progress), `end_session` (hardened: needs the version and a session in progress, strictly later than its start) | Built (Phase 15.2D-2) |
| `schedule_session` (server-assigned number), `update_session` (title, planned start, summary; the planned start is frozen once the session starts), `archive_session` (refused while in progress), `restore_session` (a reason is required) | Built (Phase 15.2D-1) |
| `create_party` (creates the world-level party and attaches it to the campaign atomically), `update_party`, `archive_party`, `restore_party` (a reason is required; an archived party takes no new membership or knowledge writes) | Built (Phase 15.2C-1) |
| `add_party_member`, `end_party_membership` (a published, active NPC or player character joins at a chosen world time; each records a `party_member_joined` / `party_member_left` event and effect, bumps the party version, and an overlap is `party_membership_overlap`; adding needs an active party, ending does not) | Built (Phase 15.2C-2) |
| `create_character_build` (immutable snapshot of ability scores, class levels, proficiencies, features, spellcasting with known/prepared spells; NPC or player character; options must be canon content of the campaign's ruleset version), `initialize_character_state` (administrative starting hit points, once per timeline), `activate_character_build` (first activation administrative; later ones are `character_build_activated` events and need a published character and a campaign clock; optimistic token is the active build the caller saw) | Built (Phase 15.2B-2) |
| `save_character_public_profile_draft` (creates or updates a campaign's public-profile draft of a canon, active character against `expected_row_version`, `null` for the first save; partial fields; requires role `canon.edit` with no whole-character or `canon.edit` deny on the character) and `release_character_public_profile` (an immutable snapshot of the draft at the version the releaser reviewed, versioned 1..n; requires `character.reveal` authority re-judged at a fresh instant, and no whole-character deny; a retry of a released draft version returns that release). Neither writes the world definition, the legacy description rows or a revision; both audit field names and versions, never text (P03-A A2a). A4a adds to the save the optional strict-boolean `publish_species` and `publish_size` (null is 422, absent is untouched, one `row_version` bump with any text change), and to the release `expected_character_row_version`: required (422 `public_profile_identity_version_required`) only when the draft publishes species or size, compared with the `core.entities.row_version` read under the entity lock (409 `stale_write`), with the snapshot read in one statement after every lock wait; the retry key is the draft version plus that character version | Built (P03-A A2a) |
| `create_character_revelation` (reveals a released canon character to a member, an access group, the campaign's current members as a snapshot, or its current and future members; requires `character.reveal` authority re-judged under lock at a fresh instant, no whole-character deny, a release in this campaign and an active target; one live row per audience, a repeat is a natural retry; one audit row per real create), `revoke_character_revelation` (closes it as `revoked`; an already-closed one reports `revoked: false`; one audit row per real revoke). `end_campaign_membership` closes the member-target revelations of the membership it ends (`target_membership_ended`) and marks its snapshot rows removed, and `deactivate_access_group` closes the group's revelations (`access_group_deactivated`); neither closure is undone by a reopen or a reactivation | Built (P03-A A3a) |
| `copy_legacy_text_to_public_profile_draft` (copies one legacy description field, `appearance` or `background`, of an NPC or player character into the draft field of the same name, against `expected_row_version`, `null` when no draft exists; requires the D8 edit rule and the character kind's source-read rule: role `canon.edit`, plus world `world.canon.read_private` for an NPC; reads the entity's `row_version` and the description text consistently under the entity `FOR SHARE`; replaces the whole target field, keeps the other, records the origin, the source `row_version` and a restriction watermark equal to the new draft `row_version`, and always writes, identical text included; never writes the description rows; audits the field, origin and versions, never text) (P03-A A2b-2) | Built (P03-A A2b-2) |
| `copy_player_profile_field_to_public_profile_draft` (copies one of the nine copy-eligible fields of the campaign player-profile version the caller read into `public_appearance` or `public_background`, against `expected_row_version` (`null` when no draft exists) and the profile `expected_player_profile_row_version`; requires the D8 edit rule and the player-profile GM read rule (effective character-scoped `canon.edit`); takes the character entity then the profile head `FOR SHARE` (a moved head is `player_profile_source_changed`, nothing written), reads the immutable version, then the draft `FOR UPDATE`; writes the text, the `player_profile` origin, the version and field cited and a restriction watermark equal to the new draft `row_version`, and always writes; never writes the profile and publishes nothing; audits fields, origin and versions, never text) (P03-A A5c) | Built (P03-A A5c) |
| `create_player_character`, `update_player_character` (identity only, through the same shared command as the NPC; `character.player_characters.player_user_id` is never set, so who plays a character is expressed only by character relationships; publish waits for a published origin; archive refused while any current user relationship exists) | Built (Phase 15.2B-1) |
| `create_quest`, `update_quest`, `add_quest_stage`, `update_quest_stage`, `reorder_quest_stages`, `remove_quest_stage`, `add_quest_objective`, `update_quest_objective`, `remove_quest_objective` (definition aggregate; structure freezes once progress exists) | Built (backend) |
| `add_objective_dependency`, `remove_objective_dependency` (structural: refused with `quest_has_progress`; prerequisite edges between objectives of the one quest cannot form a loop, `objective_dependency_cycle`), `add_quest_participant`, `remove_quest_participant` (a published character or an organization, one row per participant and role), `add_quest_outcome`, `update_quest_outcome`, `remove_quest_outcome` (code is immutable and unique per quest; removal deletes its rewards), `add_quest_reward`, `remove_quest_reward` (a knowledge reward must name a usable knowledge item); `update_quest` also edits GM-only `gm_notes` | Built (Phase 15.2E-2a); free of the progress freeze except dependencies |
| `change_quest_status` (`activate`, `complete`, `fail`, `suspend`, `resume`, `abandon`), `set_objective_status`, plus the read-only quest progress query (explicit GM commands only, per-party scope, event and effect per change; D-16) | Built (Phase 15.2E-2b) |
| `reveal_knowledge_to_party` (route), `record_character_knowledge`, `record_knowledge_transfer`, `change_belief`, `make_knowledge_public`, plus the read-only knowledge audience query (explicit GM commands, an event and effects per change, belief tokens by last event; D-17) | Built (Phase 15.2E-3) |
| `create_dungeon`, `update_dungeon`, `create_dungeon_area`, `update_dungeon_area`, `add_connection`, `update_connection`, `remove_connection`, `add_area_child`, `update_area_child`, `remove_area_child` (feature, hazard, interactable), and `set_dungeon_state` (decision D-31: the dungeon root version covers every structural child, an area versions its own fields; state changes record an event) | Built (Phase 15.3A-1) |
| `create_relationship` (family, employment, ownership, political or a plain connection, with participants and typed fields), `update_relationship`, `end_relationship`, `archive_relationship`, `restore_relationship` (which requires a reason, at most 1000 characters, kept in its audit row), `set_relationship_perspective` (ADR 0017, decision D-18: a version and an archive lifecycle, no canon status; readers see only active, fully visible, public edges; `evolve_relationship_reaction` refuses an archived edge). `create_relationship` also validates the type, role and entity-subtype compatibility ([DOMAIN_MODEL.md §11.5](DOMAIN_MODEL.md)) and refuses an incompatible participant with `participant_incompatible`; the later commands do not re-check it, so an existing record the policy would now refuse can still be corrected, ended, archived and restored | Built (Phase 15.3A-2a); compatibility added after |
| Organization membership and offices through the relationship commands (kind `membership`: member, organization, required start, `role`, `rank`, `is_public`; one stint at a time per member and organization, `membership_overlap`), the roster read, a hardened `update_organization_status` (`expected_status` token, no repeat of the current status; D-19), and `change_membership_office` (`POST …/relationships/{id}/change-office`, `canon.edit`, versioned and idempotent: ends the open stint at an effective time and starts a successor stint of the same member with the new office, rank and visibility in one transaction, two audit rows; refuses an unchanged office, a time not after the start, an ended or archived stint; a correction of a mistake is `update_relationship` and a departure is `end_relationship`) | Built (Phase 15.3A-2b) |
| Routes through the relationship commands (kind `route`: origin, destination, distance, travel time, mode, `is_hidden`) and `record_travel` (several characters or a party's members, one event, optional route; D-20). Travel recorded through Run Session (`POST /campaigns/{id}/sessions/{session_id}/travel`, `canon.edit`) takes an optional `session_id` and links the event to that session in the same transaction as the location history: the session must be in the campaign, `active`, started and not ended (the rule behind the `log` available action, `lock_session_in_progress`, locked `FOR SHARE` before the party, destination and traveler locks, so an end either waits or makes the travel fail), checked before the no-op test. `POST /campaigns/{id}/travel` stays standalone and unlinked. Recorded events are immutable and no command edits `session_id`, so travel recorded before this link existed stays unlinked (it is not inferred from timestamps, participants or history); `current_location_id` effects are not reversible by correction | Built (Phase 15.3A-2c; session link added in the session travel fix) |
| `update_npc_detail_level` (against the NPC `row_version`) and `save_npc_portrayal_profile` (appends the next version against the version seen; D-21), and the GM runtime controls for an NPC (hit points, conditions, resources, location) over the existing character-state and travel commands | Built (Phase 15.3A-3) |
| `create_item_definition` and `update_item_definition` (world-owned homebrew only; the code is derived from the name and fixed; an update is against the definition `row_version`; status is `draft` or `canon`; seeded generic definitions are read-only; archive deferred; D-22) | Built (Phase 15.3B-1a) |
| `create_item_instance` (a draft; the definition must be a published one the world can use and is fixed) and `update_item_instance`; the eleven item operations `change_item_ownership` (the shared owner alone, its own ownership token, P15-C19), `award_item`, `transfer_item_possession` (the existing adapter command, now one implementation with the rest), `equip_item`, `unequip_item`, `consume_item`, `damage_item`, `repair_item`, `destroy_item`, `attune_item` and `end_item_attunement`. Each needs the item (and any character, container item or place it names) published, takes the item's last-event-seen token (award and transfer also take an explicit ownership intent and, to assign the owner, the separate ownership token), records one event with the effect of every component it changed, and an event correction can reverse it while it is the item's latest event in force | Built (Phase 15.3B-1b) |
| `create_encounter` (a `pending` encounter in an active session, at the explicit time or the campaign clock), `update_encounter` (place, summary), `add_encounter_participant`, `update_encounter_participant` (side, initiative) and `remove_encounter_participant`; each needs the encounter pending, participants are published characters of the world (D-23), and none records an event | Built (Phase 15.3B-2a) |
| `start_prepared_encounter` (pending to active; needs a participant and published participants; one event), `abort_encounter` (pending or active to aborted; an event only when it had started), and the turn and end commands the portal and the Foundry sync share (`resolve_combat_turn` with an optional round, order and time, `end_encounter` with outcomes; both now on the campaign idempotency store with an audit row) | Built (Phase 15.3B-2b) |
| `create_source` (a world-owned source of an authorable type), `attach_source` and `detach_source` (the link state is the guard: attaching what is attached or detaching what is not is a conflict; history is kept) | Built (Phase 15.3C-1) |
| `create_knowledge_item`, `update_knowledge_item` (the claim only: statement, type, truth status, sensitivity, optional subject; statement, type, and subject freeze once any knower, party, discovery, public-knowledge, version, or event-effect row refers to the claim, with `knowledge_already_known`; truth status and sensitivity stay editable and audited) | Built |
| Sessions and events | Built. Schedule, start and end sessions, record events and correct eligible effects. |
| Dungeon state and quest progress | Built on the selected timeline. See [branching limitations](#9-branching-timelines). |
| Revelation and relationships | Built for the scoped audience and operation. See [revelation](api/ACCESS_CONTROL.md#3w-character-revelations-p03-a-a3a) and the [operation catalog](api/operations.md). |

Subtype-specific create/revise commands (`CreateLocation`, `CreateNpc`, …) are implemented by subtype and deliberately **not** shared: subtype invariants (containment, organization kind, religion fields) make a generic writer unsafe, and nothing in the database checks that a subtype row exists. **Contract every subtype create command must satisfy:** authority `canon.edit`; insert the `core.entities` root at `draft` with `row_version`, `created_by_user_id`, and a `gm_entry` `core.sources` row; insert the complete subtype chain in the same transaction; write an audit `created` row; support idempotency; and register the type in the eligibility registry only together with its read-side gating. Source attachment beyond that (imported or homebrew sources) is Phase 15/18. There are no bulk lifecycle commands.

### 21.2 Recommended lifecycle commands (design catalog)

Recommended lifecycle commands:

- `CreateEntity`
- `CreateCharacter`
- `CreateNpc`
- `CreatePlayerCharacter`
- `CreateLocation`
- `CreateDungeon`
- `CreateQuest`
- `SubmitEntityForReview`
- `ApproveEntity`
- `PublishEntityAsCanon`
- `SupersedeEntity`
- `ArchiveEntity`
- `RestoreEntity`
- `DeleteDraftEntity`
- `ApplyTimelineStateChange`
- `RecordEvent`
- `VoidEvent`
- `CorrectEvent`
- `CreateTimelineBranch`
- `SubmitAiProposal`
- `ApproveAiProposal`
- `RejectAiProposal`
- `PromoteImportBatch`

## 22. Acceptance tests

The lifecycle implementation is acceptable when automated tests prove:

- Creating an NPC creates the complete entity/character/NPC chain atomically.
- A failure in any subtype insert rolls back the base entity.
- A canonical entity can be superseded without losing historical references.
- Killing an NPC changes timeline state without archiving the NPC definition.
- A branch before the death event sees the NPC alive.
- Discovering a secret door changes party knowledge without creating a second door.
- An AI proposal cannot mutate state before approval.
- An imported candidate cannot become canon without promotion.
- An archived entity remains queryable through historical events.
- A recorded event cannot be edited directly.

## 23. Dungeon authoring and runtime state (Phase 15.3A-1, decision D-31)

A dungeon (`world.dungeons`) and each of its areas (`world.dungeon_areas`) are lifecycle-managed location definitions: created as drafts, published separately (an area only after its dungeon, a dungeon only after its parent location), and read by players only once published (an unpublished area, or one under an unpublished dungeon, is the same not-found; a connection to an area the reader may not see is not listed). A dungeon cannot be archived while it has active areas.

**Aggregate versioning (option a).** The dungeon's `row_version` covers every structural child of every one of its areas: connections between areas and the features, hazards and interactables in an area. Each of those commands names the dungeon version the editor saw, locks the dungeon `FOR UPDATE` and bumps it; an area's own name, summary and typed fields are versioned by the area entity. A connection's endpoints never change (to rewire, remove it while the dungeon is a draft and add another); authoring joins areas of one dungeon, though the schema still allows a teleportation link across dungeons. A child is removed only while the dungeon is a draft; afterwards it is edited in place. `is_hidden` is a fact about the object itself, never about whether anyone found it.

**Runtime state.** `set_dungeon_state` is the GM's explicit command for what is currently true in the campaign timeline: an area searched, destroyed or on alert, a connection's status, a hazard's status, an interactable's status, a feature destroyed. It writes the matching `campaign.*_state` row and records one `dungeon_state_changed` event with one effect per changed component, atomically; the caller names the event that last wrote the state it saw (`expected_last_event_id`) and a row that moved is a stale write. The area, its dungeon and a connection's two areas must be published. Event correction (section 8.2) reverses these effects, and the existing interaction effects on the same rows, while the state row is still the one the event last wrote.
