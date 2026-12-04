# Persistent World Domain Model

## 1. Purpose

This document defines the conceptual domain model for the persistent world platform. It describes the major domain objects, their responsibilities, their boundaries, and the relationships between them.

For a first encounter with the domain, read [worlds, people and play](explanation/worlds-and-play.md). This model defines vocabulary across implemented and future scope. The [table inventory](reference/tables.md) identifies declared schema objects, and [ADRs](adr/) own accepted decisions.

The model is designed for:

- Persistent game worlds.
- Multiple simultaneous campaigns.
- Shared and branching timelines.
- D&D-compatible character mechanics.
- Rich NPC portrayal and world-management data.
- Dungeon exploration and state changes.
- Quest progression.
- Player and NPC knowledge differences.
- AI-assisted world management.
- Future import of existing campaign material.

---

## 2. Core modeling principles

### 2.1 The world exists independently of a campaign

A campaign is not the owner of the setting. The world contains persistent entities, definitions, history, geography, and lore.

Campaigns operate within timelines of that world.

### 2.2 Timelines own mutable world history

A world may have multiple timelines. Each timeline represents a particular evolving history.

Multiple campaigns may share a timeline. A timeline may branch from another timeline.

### 2.3 Entities identify important things

Anything that requires persistent identity, relationships, history, names, provenance, or cross-domain references should usually be represented as an entity.

Examples:

- characters
- locations
- organizations
- named items
- events
- quests
- religions
- deities
- settlements
- dungeons

Not every lookup or rules definition needs to be a world entity.

### 2.4 Definitions, state, knowledge, and history are separate

For any important object, the model should distinguish:

- **Definition:** What the object fundamentally is.
- **State:** Its current condition in a timeline.
- **Knowledge:** What a character, party, organization, or public group knows or believes.
- **History:** Events that caused change.

### 2.5 Player characters and NPCs share mechanics

Player characters and NPCs derive from the same character model.

NPCs add portrayal, routines, goals, private knowledge, AI assignments, and simulation metadata.

### 2.6 Events cause meaningful change

Events represent significant happenings. They connect actions, state changes, quest progress, discoveries, relationship changes, and world history.

### 2.7 Knowledge is perspective-dependent

Canonical truth and a character's belief are not the same thing.

The model must preserve incomplete, false, outdated, secret, and disputed knowledge.

---

## 3. Top-level domain map

```text
World
├── Timelines
│   ├── Campaigns
│   │   ├── Parties
│   │   └── Sessions
│   ├── Events
│   └── Mutable State
├── Entities
│   ├── Characters
│   ├── Locations
│   ├── Organizations
│   ├── Item Instances
│   ├── Events
│   ├── Quests
│   └── Knowledge Items
├── Rulesets
├── Calendars
├── Relationships
└── Sources and Canon Metadata
```

Supporting domains:

```text
Interaction
Knowledge
Narrative
AI
Audit
Import
Integration
Security
```

---

## 4. World domain

### 4.1 World

A **World** is the persistent setting container.

A world owns:

- entity definitions
- calendars
- default rulesets
- geography
- organizations
- lore
- religions
- named items
- canonical history
- timelines

A world does not directly contain mutable campaign state. Mutable state belongs to timelines.

**System, world and campaign authority ([ADR 0020](adr/0020-scoped-system-world-and-campaign-roles.md); world authority introduced by Phase 14, [ADR 0014](adr/0014-world-authoring-authority.md)).** Authorization has three independent scopes and none implies another. **System roles** (`admin`, `gm`, `player`, `observer`; `security.user_system_roles`) govern the platform: managing accounts and system roles (`admin`), and creating worlds, hosting campaigns and managing worlds (`gm`). **World roles** (Owner, Editor, Reviewer, Reader; `security.world_memberships`) govern one world's settings, sharing and shared canon, and a separate **world-use grant** lets a game master host campaigns on it. **Campaign roles** (the full existing model) govern everything inside one campaign. A user may hold several roles in each scope, and may be GM in one campaign and Player or Observer in another, including on a shared world. The closed capability mappings live in application code (`dnd_ai.domain.system_authority`, `dnd_ai.domain.world_authority`), not in `security.capabilities`. A system GM is not a GM in anyone's campaign, a world Owner is not a member of its campaigns, a campaign GM is not a world Editor, and an Administrator has no world or campaign access. Authorship (`created_by_user_id`, revision authors, audit rows) is provenance, never authority: ending a role or transferring ownership changes who may act, not who is credited. Shared world canon is written only with the world capability (`world.canon.edit`, `world.canon.review`) *and* campaign `canon.edit`; the three campaign-originated records that live in world tables (world-time points, item instances, player-character identity) stay campaign-authorized. Foundry device principals and machine principals never hold authority. A world created before the ownership model has no owner and cannot be authored until an operator claims it. **World visibility ([ADR 0019](adr/0019-world-visibility-and-viewer-role.md)).** The read-only `world_viewer` world role carries `world.view` only: read-only access to a world, its timelines and its calendars outside any campaign, with no world or timeline action offered or accepted (the `world_reader` role of ADR 0020 additionally reads the world's published canon). Separately, `campaign.view` in a campaign lets its member read that campaign's world through the campaign's audience-filtered World Explorer; it is not world authority and never grants a world route or action. A campaign is offered to a user (session bootstrap, startup, stored preferences) only while they hold `campaign.view` in it. Ownership granted before ADR 0018 to an account that is not a system GM is remediated by an explicit operator transfer (`scripts/manage_world_membership.py`), never by deleting the world. Worlds are archived and restored, never deleted; archiving is refused while any non-archived campaign exists on its timelines.

### 4.2 Entity

An **Entity** is the universal identity record for a significant world object.

Core properties include:

- immutable identifier
- world
- entity type
- canonical name
- display summary
- lifecycle status
- canon status
- provenance
- creation and update metadata

An entity may have:

- aliases
- tags
- relationships
- images or assets
- notes
- embeddings
- external identifiers

### 4.3 Entity type

An **Entity Type** identifies the conceptual subtype of an entity.

Examples:

- character
- NPC
- player character
- location
- settlement
- dungeon
- organization
- business
- item instance
- event
- quest
- knowledge item

Entity types may form a metadata hierarchy, but subtype tables remain the authoritative implementation of inheritance.

### 4.4 Entity name

An **Entity Name** represents an alternate or historical name.

Name types include:

- canonical
- common
- title
- nickname
- alias
- secret identity
- former name
- translated name
- disguise

Names may have visibility and temporal validity.

### 4.5 Source

A **Source** records provenance.

Examples:

- GM-authored entry
- imported campaign document
- player submission
- FoundryVTT actor
- Discord interaction
- rulebook
- AI-generated proposal
- migration seed

### 4.6 Canon status

Canon status describes whether content is accepted into the authoritative world.

Typical states:

- draft
- proposed
- approved
- canon
- superseded
- rejected
- deprecated

---

## 5. Timeline and campaign domain

### 5.1 Timeline

A **Timeline** is one evolving history of a world.

A timeline may:

- be the primary history
- have a parent timeline
- branch at a specific event or world time
- contain one or more campaigns
- contain timeline-specific state and events

A timeline inherits parent history only up to the branch point.

Timelines are created and branched through authoring commands (Phase 14; [ENTITY_LIFECYCLE.md §9.1](ENTITY_LIFECYCLE.md)). A branch point is either an existing world time in the parent's effective history or a labeled "latest" point; lineage is immutable once created, and a primary timeline cannot be archived. Archiving a timeline is refused while a non-archived campaign uses it and does not affect child branches.

### 5.2 Campaign

A **Campaign** is an organized game running within one timeline.

**Creation and lifecycle (Phase 14).** A campaign is created by (A) an active world owner (world capability `campaign.create`, no bootstrap grant), (B) a caller who already holds `access.manage` in a campaign on the same timeline, or (C) a caller holding a live bootstrap grant for an unclaimed timeline. Whatever the path, the creator becomes the campaign's first `campaign_owner`; a world owner receives no membership in campaigns they did not create. Creation is refused for an archived world or timeline, checked only *after* authorization so an unauthorized caller learns nothing about lifecycle. Settings (name, description) are edited with `update_campaign`. `archive_campaign` takes a campaign out of service: it stops authorizing every campaign route except reading its settings and reactivating it, drops out of the session bootstrap, and refuses invitation acceptance, while memberships, roles, grants, and invitations stay untouched. `reactivate_campaign` restores it exactly as it was, provided its world and timeline are active and a non-expiring `access.manage` holder survives.

A campaign includes:

- participants
- parties
- sessions
- campaign-specific configuration
- ruleset configuration
- campaign notes

A campaign does not duplicate world entities.

### 5.3 Party

A **Party** is an organized group of characters.

The party itself is a stable identity within a world. Its membership is mutable timeline state: branches may inherit the same party identity while diverging on who belongs to it.

A party can:

- exist across sessions
- participate in more than one campaign
- change membership over time
- possess shared knowledge
- possess shared inventory or resources
- have faction reputation

### 5.4 Party membership

A **Party Membership** relates a character to a party during a period of time.

Membership is scoped to a timeline. A character's membership change in one branch must not silently change the party in another branch.

It supports:

- joining
- leaving
- temporary guests
- missing characters
- retainers
- companions
- leadership roles

### 5.5 Session

A **Session** is a unit of play within a campaign.

A session records:

- real-world start and end time
- in-world start and end time
- participating characters and users
- events
- interactions
- summaries
- state checkpoints where needed

A session is organizational context; timeline events remain the authority for world changes.

**Participation role (Phase 15 CP-1; P15-C14).** A session participant is a character, and its *participation role* says how it takes part; the role is not the character's identity (the entity kind `player_character`, `npc` or the bare `character`). Since P15-C14 (ADR 0021 §1.4; OD-C14-2, owner-approved 2026-12-03) eligibility is by lifecycle, not kind: any `canon`, `active` character entity of the session's world may take part, and the GM may choose `player_character`, `npc` or `guest` for it, so a player-controlled NPC can sit in a session as a player character and a GM-run player character as an NPC. The chosen role is recorded as chosen, independently of who controls the character: no command or reader derives it from the kind or from current control, and a control assignment or revocation neither rewrites a participant row nor recreates the character. The policy lives in `domain/session_participation.py`; the add command enforces it and the session read model publishes it to editors as `participant_role_options` (character kind to roles, the kind's own role first, `npc` first for a bare character), so the Run Session form offers nothing the server would refuse. Observer, controller and GM are account roles in the access model and are never participation roles. An unknown, unpublished, inactive or foreign character is refused with `session_participant_invalid` (which never says which) and changes neither participant rows nor the session version; `session_participant_role_mismatch` remains a defined code, but no participation role is refused for a usable character.

**Participant audience (Phase 15 CP-8, DR-3).** Who is in a session is information about characters, so it follows character discovery, not the session. An editor (`canon.edit`) reads every participant stint, present or gone. Any other member who may read the session reads every stint, present or left (a rejoin is two rows), of only those participants whom they may discover, by the same rule the World Explorer uses (`resolve_world_character_visibility`: a baseline discover-tier capability less per-character denies, or a per-character discover-tier path, plus entity-level `campaign.view` denies and unpublished definitions). A participant outside that set is omitted before serialization: no id, name, placeholder or hidden count appears in the response, and every count a client shows describes the visible rows. Each visible row says whether the reader may open that character's page (`can_open_character`, the character route's own gate), because discovering a character is weaker than viewing it. Participation never grants character access, control, perspective or any session permission; it is a record of who took part, not a capability.

---

## 6. Time domain

### 6.1 Calendar

A **Calendar** defines a fictional time system.

It may include:

- eras
- years
- months
- weeks
- days
- named periods
- leap rules
- display formatting

### 6.2 World time

A **World Time** represents a point or approximate period in fictional chronology.

It supports:

- exact date and time
- partial date
- approximate date
- relative narrative label
- sortable value
- calendar reference

### 6.3 System time versus world time

The platform tracks two types of time:

- **System time:** when a record was created, changed, or observed by the software.
- **World time:** when an event or state was effective in the fictional world.

These must not be conflated.

---

## 7. Rules domain

### 7.1 Ruleset and ruleset version

A **Ruleset** identifies a game-system family, such as D&D 5e. A **Ruleset Version** identifies a reproducible edition or release within that family, such as 2014 or 2024. Homebrew is represented either as its own family or as an explicitly sourced version of a family, depending on whether it remains compatible with that system.

A world allows one or more ruleset families and may select a family default. A campaign pins one specific ruleset version so later versions cannot silently change its mechanics.

### 7.2 Rule definition

Rule definitions are reusable mechanical concepts.

Examples:

- ability
- skill
- class
- subclass
- feature
- feat
- spell
- condition
- damage type
- item definition
- creature type
- language

Rule definitions are not timeline entities unless a particular instance becomes relevant in the world.

### 7.3 Homebrew definition

A **Homebrew Definition** is a rules definition with explicit source and canon metadata.

Homebrew must use the same structures as official rule definitions.

---

## 8. Character domain

### 8.1 Character

A **Character** is a mechanically represented actor.

Characters include:

- player characters
- NPCs
- companions
- retainers
- major monsters
- intelligent creatures

Shared character data includes:

- species or ancestry
- size
- ability scores
- classes and levels
- skills and proficiencies
- features
- spells
- languages
- senses
- movement
- inventory
- conditions
- current resources

### 8.1a Public profile (P03-A A2a)

A **public-profile draft** is a campaign's working copy of what an audience may eventually be told about a character: two text fields, `public_appearance` and `public_background`, each with a **field origin** (authored by a GM, copied by the server from a legacy description field, or, from A5b, copied from a campaign player profile by the GM-selected copy, A5c). A **release** is an immutable, numbered snapshot of the draft at a draft version, made by someone holding `character.reveal` (an owner or a delegated GM) and recording which authority they used. The latest release is the profile's current public text. Text copied from a character's legacy description is **restricted**: it keeps the source-read restriction (for an NPC, campaign `canon.edit` and the world capability `world.canon.read_private`) until a release covers it. Each draft field carries a **restriction watermark**, the draft version at which its copied content last changed; a release **covers** a field when it snapshots the draft at or after that version. A restricted field is **withheld** from a reader who may not read the source: the read shows that it is withheld and where it came from, never the text. A draft and its releases belong to a campaign: another campaign has its own, and nothing written in one changes the other. A release makes nothing visible by itself; an audience sees it only through a revelation (A3). The definition, the draft, the release and the revelation stay four separate concerns.

A draft can also choose to publish the character's **actual species and size** (two separate controls, both off by default; P03-A A4, decision D6). A release snapshots the selected definition values, with their labels and the character's `row_version`, and a later definition or ruleset change never alters it; a later release may withhold either. There is no apparent-species or apparent-size override, and publication opens no mechanics and no other section.

### 8.1b Character revelation (P03-A A3a)

A **character revelation** makes one character discoverable, and its latest released public profile readable, to an **audience**: one campaign member, one access group, the campaign's *current* members (a **snapshot** taken when the revelation is created, so later joiners and returning members are not in it), or its *current and future* members. A character must have a release in the campaign first. A revelation is created and revoked by someone holding `character.reveal` authority, survives that person losing it, and is closed by the system when its target membership ends or its target group is deactivated; a closed revelation is history and is never reopened. Revoking it is independent of every other capability source. A revelation confers `character.discover` and `character.view_public_profile` for that character only, as a source of its own beside roles, relationships and grants (A3b): it adds the character to the audience's discoverable set across every discovery surface, shows a reader whose only path is a revelation the latest *released* summary and never the canonical one, and opens nothing else (no detail, sheet, inventory, Knowledge perspective or control). A whole-character deny from any source suppresses it. The party roster separately names a party's current members to that party's current controllers; that is not discovery and not a revelation.

**The public tier (P03-A A4).** A revelation now opens the character's detail at a distinct **public-profile tier**: the canonical name, the kind and the latest release of this campaign (summary, appearance, background and the published species and size), and nothing else. A reader with the summary or full tier keeps that tier and also receives the same latest release as a `public_profile` section. A `character.view_public_profile` deny withholds the section on every path and removes no other tier; a `character.discover` deny hides discovery only. A revealed character therefore opens (`can_open`) wherever a link names it, except for a paired Foundry credential, which is never served the public tier.

### 8.1c Player profile (P03-A A5a)

A **player profile** is narrative a character's controllers write, per campaign, for the campaign's GMs and the character's eligible controllers: portrayal guidance, personality, ideals, bonds, flaws, goals, fears, loyalties, boundaries, speech patterns, and **profile notes**. It is campaign-scoped (campaign B has its own profile of the same character), player-authored, and **never canon**: it is neither the character's world description nor a GM-private portrayal. Each edit is an immutable **profile version** attributed to the editing member; the head names the current one. A field that is **copy-eligible** may later be copied into a public-profile draft by a GM; `boundaries` and `profile_notes` are not. **Profile notes** are "Notes for the GM and controllers": shared with the profile's readers, not a private notebook (private notes and collaboration are Phase 16B/16C and need separate storage with no automatic GM access). Nothing prevents a reader from retyping a field into a public profile by hand. Only a campaign's GMs (effective character-scoped `canon.edit`) can read a profile today; the character's own controllers will read it independently once P03-B exists. No production path writes a profile yet. A public-profile field may be marked as **copied from a player profile** (the `player_profile` origin, with the profile version and field it came from; A5b): it is restricted exactly as legacy-copied text is, judged by its own **per-origin source rule** (the player-profile read rule, not the legacy kind-based rule), so a draft mixing both origins is evaluated field by field. `boundaries` and `profile_notes` can never be the origin of a public field. See [ACCESS_CONTROL §3x](api/ACCESS_CONTROL.md) and [DATABASE_MODEL §6.5a](architecture/DATABASE_MODEL.md).

### 8.2 Character build

A **Character Build** is a versioned mechanical configuration.

It includes:

- ruleset version
- level
- classes
- ability scores
- features
- proficiencies
- spellcasting

A character may have different builds in different timelines.

### 8.3 Character state

**Character State** is mutable timeline-specific condition.

Examples:

- current hit points
- temporary hit points
- current location
- active conditions
- exhaustion
- expended spell slots
- resource usage
- current transformation

### 8.4 Character controller

In the implemented access model, a campaign membership can have a relationship to a character. Read and action permissions depend on the relationship, current roles, explicit grants or denies and the requested operation. The accepted control model adds explicit campaign-scoped assignments and bounded player operations. Assignments are stored as marked rows of the human-to-character relationship table (`is_control_assignment`, with a primary or co-controller type, an `ongoing` or `dated` period and at most one live primary per campaign and character), which retires the earlier `character_controllers` proposal ([ADR 0021 §2.1](adr/0021-shared-actor-identity-control-and-authoring-responsibility.md)). A controller can contribute under those rules without becoming the author of a shared definition. [Actor decision](adr/0021-shared-actor-identity-control-and-authoring-responsibility.md)

### 8.5 Player character

The current PC authoring command creates a typed draft. The owning user is not stored on the character. Publication and character relationships control the available perspective. Shared identity and narrative include canonical location and ownership. The accepted design separates campaign-specific mechanical possession, builds and other mechanical state. It requires reviewed migration and scoped player contributions. [Delivery boundaries](delivery/work-register.md#maintained-work-register)

### 8.6 NPC

The current NPC subtype supports identity, a detail level and versioned GM-private portrayal. Goals, routines, preferences and agent assignments are design subjects with separate implementation gates. Under ADR 0021 the same shared actor can have different controllers in different campaigns. Portrayal and canonical authorship remain separate from campaign control.

### 8.7 NPC portrayal profile

An **NPC Portrayal Profile** provides versioned performance guidance.

It may include:

- voice
- speech style
- vocabulary
- mannerisms
- emotional baseline
- conversational rhythm
- social behavior
- roleplay instructions
- topics avoided
- disclosure restrictions

### 8.8 NPC characteristic

An **NPC Characteristic** is a structured portrayal or personality element.

Types include:

- personality trait
- ideal
- bond
- flaw
- fear
- motivation
- bias
- preference
- aversion
- habit
- mannerism
- speech pattern

### 8.9 NPC goal

An **NPC Goal** represents a desired outcome.

A goal has:

- priority
- status
- target entities
- progress
- dependencies
- secrecy
- initiating event
- completion or failure event
- world or timeline scope

### 8.10 NPC routine

An **NPC Routine** describes expected activity over time.

A routine may contain:

- schedule
- locations
- activities
- participants
- exceptions
- priority
- active period

A routine is a planning aid, not immutable truth. Events and active goals may override it.

---

## 9. Location and geography domain

### 9.1 Location

A **Location** is a spatial entity.

Location subtypes include:

- plane
- realm
- continent
- nation
- region
- settlement
- district
- building
- dungeon
- dungeon area
- geographic feature

Locations may be nested through containment.

### 9.2 Settlement

A **Settlement** is a populated location.

It may have:

- population
- government
- districts
- economy
- defenses
- services
- factions
- timeline-specific control and damage state

### 9.3 Building

A **Building** is a constructed location.

Examples:

- tavern
- temple
- government hall
- residence
- shop
- warehouse

### 9.4 Dungeon

A **Dungeon** is a location composed of connected areas and stateful gameplay elements.

A dungeon may include:

- areas
- connections
- hazards
- interactables
- mechanisms
- power states
- encounter definitions
- environmental state machines

### 9.5 Dungeon area

A **Dungeon Area** is a room, chamber, corridor, platform, cavern, or similar navigable unit.

An area has:

- parent dungeon
- description
- dimensions
- environmental properties
- features
- hazards
- interactables
- spawn definitions
- connections

### 9.6 Area connection

An **Area Connection** links two areas.

Connection types include:

- door
- secret door
- passage
- portal
- stair
- ladder
- bridge
- pit
- teleportation link

A connection has a definition and timeline-specific state.

### 9.7 Area feature

An **Area Feature** is a notable but not necessarily interactive part of an area.

Examples:

- mural
- blood trail
- altar
- broken machinery
- drag marks
- statue

### 9.8 Hazard

A **Hazard** is a dangerous environmental object or condition.

Examples:

- trap
- collapsing floor
- electrical arc
- poisonous gas
- magical ward

Hazards have timeline state and may produce interactions and events.

### 9.9 Interactable

An **Interactable** is an object or mechanism intended to receive actions.

Examples:

- lever
- control panel
- lock
- pylon
- puzzle component
- sealed hatch

---

## 10. Organization and society domain

### 10.1 Organization

An **Organization** is a persistent group with identity, membership, goals, and relationships.

Organization subtypes include:

- government
- business
- guild
- military unit
- religious organization
- criminal organization
- political faction
- secret society

### 10.2 Organization membership

An **Organization Membership** is a specialized relationship between an entity and an organization.

It supports:

- role
- rank
- status
- influence
- public or secret membership
- joining and leaving
- multiple memberships over time

### 10.3 Business

A **Business** is an organization engaged in trade, services, or production.

It may have:

- business type
- locations
- employees
- owners
- inventory
- prices
- operating status
- reputation

### 10.4 Government

A **Government** is an organization that governs one or more entities or territories.

It may include:

- government form
- jurisdiction
- offices
- leaders
- laws
- agencies
- political relationships

### 10.5 Religion

A **Religion** is a belief system, theology, or doctrine.

It is distinct from a religious organization.

A religion may have:

- deities
- doctrines
- rituals
- sacred texts
- holy sites
- symbols
- traditions

### 10.6 Religious organization

A **Religious Organization** is an organization affiliated with a religion.

Examples:

- church
- temple
- order
- monastery
- cult

### 10.7 Personal religious affiliation

A **Character Religious Affiliation** represents a character's personal relationship with a religion.

It includes:

- devotion
- belief status
- practice
- interpretation
- conflicts
- public display

Clergy office and organizational rank remain organization memberships.

---

## 11. Relationship domain

### 11.0 Terminology: four things called "relationship" or "member"

- A **relationship** (§11.1) is a fictional, world-scoped connection between entities. It never grants access.
- **Character access** is the user-to-character relationship in the security domain: which campaign member may see, play or portray a character. The portal calls it *Character access*; it is not a relationship in this section.
- **Organization membership** (§10.2) is a specialized relationship (a Membership) between an entity and an organization; the portal manages it in the organization's *Members and offices*.
- **Party membership** is timeline state with events, not a relationship: a party is not an entity.

**Character access tiers and sections.** Character access resolves to two reading tiers for one character: the *summary* tier (`character.view_summary`: the audience-safe record and its relationships) and the *full* tier (`canon.edit`, or `character.view_full` from a role, a character relationship or a resource grant; the owner, a controller, a portrayer or a direct grantee all reach it this way). An explicit deny of a capability for that character, a revoked or ended relationship, and an entity-level `campaign.view` deny remove what they cover; a character of another world or timeline does not exist for the caller. The character read reports which reader **sections** the caller may open (`sections`: details, sheet, relationships, inventory, parties), computed with the same checks as the endpoint behind each one: the sheet needs the full tier, the details and relationships either tier, the parties `character.view_knowledge` for that character, and the inventory the **inventory access** below.

**Inventory access (CP-6 / DR-2).** A character's inventory resolves to `full`, `inventory_only` or `none` (`resolve_character_inventory_access`, the one decision the inventory endpoint and `sections.inventory` share). An entity-level `campaign.view` deny removes it; `canon.edit` and `character.view_full` give `full` (unchanged); `character.view_inventory` (default for `viewer`, `observer_approved_viewer` and, for explicitness, the owner, controllers and portrayer; never `former_controller`; also grantable to a plain player directly) gives `inventory_only`; the summary tier alone gives nothing; and an explicit deny of `character.view_inventory` wins over every relationship source and over `view_full`. `inventory_only` is read-only and grants no sheet, no party inventory, no transfer, equip, consume, quantity or award, and no control or perspective. The flags only decide which links a client offers; every section endpoint still authorizes its own request. Reading a character never selects it as a perspective and grants nothing.

### 11.1 Relationship

A **Relationship** connects two or more entities through a meaningful association.

Examples:

- family
- employment
- membership
- ownership
- alliance
- rivalry
- war
- control
- worship
- adjacency

A relationship's recorded period is a fact of the record; whether the campaign clock currently sits inside it is a derived read for editors. The period is read as half-open `[start, end)` over `core.world_times.sort_key` against the timeline's effective clock, giving *undated*, *not started*, *in effect*, *ended*, or *campaign time not set*. It is distinct from the lifecycle (archived), a political relationship's *in force* flag, and the event-driven `campaign.relationship_state` status, and it never changes what readers are shown.

### 11.2 Relationship participant

A **Relationship Participant** identifies an entity's role in a relationship.

Participant roles allow asymmetric relationships, such as:

- parent and child
- employer and employee
- owner and property
- ruler and territory

### 11.3 Relationship perspective

A **Relationship Perspective** stores a participant's subjective view.

It may include:

- trust
- affinity
- respect
- fear
- obligation
- emotional tone
- private interpretation

Shared relationship facts and subjective perceptions must remain separate.

### 11.4 Specialized relationship

A specialized relationship extends the base relationship with domain-specific details.

Examples:

- membership
- employment
- ownership
- family
- political control

### 11.5 Relationship type compatibility

A relationship type does not connect just any entities. Which entities may take which role in which type is **application policy**, applied when a relationship is created. Participants and type are fixed afterwards (ADR 0017), so no later command re-checks it. The code source of truth is `RELATIONSHIP_TYPE_POLICIES` in `src/dnd_ai/domain/relationship_authoring.py`; the Add form reads the same policy from the options endpoint, so the form and the server cannot disagree. There is no database trigger or constraint for it.

**Entity groups** (subtype codes from `core.entity_types`): *person* = `npc`, `player_character`; *organization* = `organization`, `business`, `government`, `religious_organization`, `military_unit`, `political_faction`; *religion* = `religion`; *place* = `location`, `plane`, `realm`, `continent`, `nation`, `region`, `district`, `geographic_feature`, `settlement`, `building`, `dungeon`, `dungeon_area`; *polity place* (a place that can act politically) = `nation`, `region`, `realm`, `settlement`, `district`, `location`. The generic `location` counts as any place subtype, so a place without a more specific subtype is never locked out. Items and events are not participants.

| Type | Direction | Role: allowed entities | Participants |
|---|---|---|---|
| `family` | by role | `parent`, `child`, `subject`, `object`, `other`: person | 2 to 20 |
| `employment` | employer to employee | `employer`, `employee`: person, organization | one each, different |
| `ownership` | owner to property | `owner`: person, organization, religion; `property`: person, place, organization | one each, different |
| `membership` | member to organization | `member`: person, organization; `organization`: organization (added only in Members and offices) | one each |
| `route` | origin to destination | both: place | one each, different |
| `alliance`, `rivalry` | symmetric | `ally` / `rival`: person, organization, religion, polity place | 2 to 20, one role |
| `war` | side A and side B | `subject` (side A), `object` (side B), `other` (third party): person, organization, religion, polity place | 2 to 20, at least one `subject` and one `object` |
| `control` | controller to controlled | `ruler`: person, organization, religion, polity place; `territory`: place; `object`: person, organization | 2 to 20, at least one `ruler` and one `territory` or `object` |
| `worship` | worshipper to worshipped | `subject`: person, organization, place; `object`: religion, person, place, organization | 2 to 20, at least one of each |
| `adjacency` | symmetric | `subject`, `object`: place except `dungeon_area` (dungeon areas use `world.area_connections`) | exactly two, different |
| `capital_of` | capital to governed place | `subject`: `settlement`, `location`; `object`: `nation`, `region`, `realm`, `continent`, `plane`, `location` | exactly two, different |
| `parent_of` | parent to child | `subject`, `object`: religion, organization or place, both sides the same group; never a person (Family is the home for that, and containment and parent bodies have their own fields) | exactly two, different |
| `other` | any | `subject`, `object`, `other`: any participant | 2 to 20 |

**People.** An NPC or a player character may be the owner or the owned, the controller or the controlled, the worshipper or the worshipped, in every pairing and from either record's page. A worshipped character needs no religion, deity flag or classification. **These relationships are fictional.** Creating one writes no `security.*` row, capability, perspective eligibility, controller assignment, event or `campaign.*_state` row; who may see or play a character is Character access, and no relationship grants a mechanical effect.

**Refusals.** A usable participant that cannot take the role is refused with `participant_incompatible` (400). A role, count or pairing that does not fit the type (a `ruler` in an alliance, a war without a second side, two capitals) is `relationship_invalid`. A participant that does not exist, is in another world or is archived is still `participant_invalid`, indistinguishable from one another, and route and membership keep that code. A type whose lookup row is no longer active is `relationship_invalid` and is no longer offered.

**Existing records.** The policy is never applied retroactively and nothing is rewritten: a record the policy would now refuse stays readable (editors, readers and NPC portrayal), and can be corrected, ended, archived, restored and given perspectives. The editor shows the reasons as `policy_conflicts`; the way to connect different records is to end or archive it and add a correct one. A label never reinterprets a record. `scripts/audit_relationship_compatibility.py` lists such records read-only.

---

## 12. Item domain

### 12.1 Item definition

An **Item Definition** is a reusable rules concept.

Examples:

- longsword
- healing potion
- rope
- spell scroll

### 12.2 Item instance

An **Item Instance** is a specific object in the world.

Examples:

- a particular healing potion in a chest
- a named legendary sword
- a damaged shield used to repair a machine

### 12.3 Item state

**Item State** is timeline-specific and includes:

- location
- possessor
- container
- quantity
- charges
- condition
- equipped state
- attunement
- destruction status

### 12.4 Ownership versus possession

Ownership and possession are separate.

An item may be:

- owned by a noble
- stolen by a rogue
- stored in a guild vault
- temporarily carried by a party member

### 12.5 Item identification

**Item Identification** is knowledge about an item.

Different characters may know different properties of the same item.

---

## 13. Event domain

### 13.1 Event

An **Event** is a significant occurrence in a timeline.

An event includes:

- timeline
- world time
- optional campaign and session
- type
- title
- summary
- details
- status
- source

### 13.2 Event participant

An **Event Participant** relates an entity to an event.

Roles include:

- actor
- target
- witness
- victim
- beneficiary
- organizer
- location controller

### 13.3 Event location

An **Event Location** identifies where an event occurred or what locations it affected.

### 13.4 Event cause

An **Event Cause** links an event to prior events, interactions, decisions, or conditions.

### 13.5 Event effect

An **Event Effect** describes a change caused by an event.

It identifies:

- target entity
- affected component
- previous value
- new value
- application status
- effective time

### 13.6 Event observation

An **Event Observation** records what an observer perceived.

This is separate from the event's objective facts.

---

## 14. Narrative and quest domain

### 14.1 Story arc

A **Story Arc** groups related quests, events, themes, and outcomes.

### 14.2 Quest

A **Quest** is a structured narrative challenge or objective set.

A quest may be persistent world content, while its active progress is scoped to a timeline, campaign, or party.

### 14.3 Quest stage

A **Quest Stage** groups objectives into a phase.

Stages can be:

- sequential
- optional
- conditional
- mutually exclusive

### 14.4 Quest objective

A **Quest Objective** defines a completion or failure condition.

Types include:

- reach a location
- acquire an item
- defeat or protect an entity
- activate mechanisms
- discover knowledge
- persuade an NPC
- survive a condition
- complete before a deadline

Objectives may be required, optional, or hidden.

### 14.5 Objective dependency

An **Objective Dependency** defines prerequisite, blocking, exclusion, or branching relationships between objectives.

### 14.6 Quest state

**Quest State** tracks active progress for a timeline, campaign, or party.

### 14.7 Objective state

**Objective State** includes:

- hidden
- available
- active
- completed
- failed
- skipped
- superseded

Transitions must reference a triggering event or GM decision.

### 14.8 Quest outcome

A **Quest Outcome** defines meaningful resolutions and downstream effects.

Outcomes may activate new quests, alter relationships, change organizations, reveal knowledge, or update world state.

---

## 15. Knowledge domain

### 15.1 Knowledge item

A **Knowledge Item** is a specific claim, belief, secret, rumor, memory, instruction, or theory.

It includes:

- canonical statement
- knowledge type
- truth status
- sensitivity
- subject entities
- temporal validity
- provenance

### 15.2 Knowledge version

A **Knowledge Version** represents a changed or distorted form of a knowledge item.

This supports rumor mutation and incomplete reports.

### 15.3 Entity knowledge

**Entity Knowledge** records what an entity knows or believes.

It includes:

- knower
- knowledge item or version
- awareness level
- belief strength
- confidence
- interpretation
- source
- learned time
- sharing rules

### 15.4 Party knowledge

**Party Knowledge** records knowledge shared at the party level.

It does not imply every member has identical understanding unless the application explicitly promotes it to individual knowledge.

### 15.5 Discovery

A **Discovery** records the moment knowledge was acquired.

It links:

- recipient
- knowledge
- interaction or event
- source
- world time
- session

### 15.6 Information transfer

An **Information Transfer** records communication between entities.

It supports:

- dialogue
- written messages
- public announcements
- rumors
- telepathy
- magical visions

### 15.7 Expertise

**Expertise** represents knowledge capability in a subject area, not possession of a specific fact.

Examples:

- arcana
- local history
- poison crafting
- Inquisition procedures

---

## 16. Interaction domain

### 16.1 Interaction

An **Interaction** is a structured attempt by one or more actors to affect or examine the world.

Examples:

- move
- search
- persuade
- attack
- cast a spell
- use an item
- activate a mechanism
- pick a lock
- rest

### 16.2 Action

An **Action** is an individual operation within an interaction.

A complex interaction may contain multiple actions.

### 16.3 Target

An **Interaction Target** identifies entities, components, areas, or abstract objectives affected by an action.

### 16.4 Check request

A **Check Request** describes a required rules resolution.

It includes:

- actor
- ability or skill
- difficulty
- advantage or disadvantage
- modifiers
- stakes

### 16.5 Check result

A **Check Result** records:

- roll
- modifiers
- total
- degree of success
- visibility
- external system source

### 16.6 Consequence

A **Consequence** is a proposed or resolved outcome of an interaction.

Consequences may create:

- observations
- events
- state changes
- discoveries
- quest changes
- relationship changes

---

## 17. Encounter domain

### 17.1 Encounter

An **Encounter** is an organized tactical or social conflict.

Examples:

- combat
- chase
- negotiation
- environmental survival sequence

### 17.2 Encounter participant

An **Encounter Participant** is a character, creature, hazard, or faction involved in the encounter.

### 17.3 Round and turn

Rounds and turns organize tactical sequence when required by the ruleset.

### 17.4 Encounter outcome

An **Encounter Outcome** summarizes persistent results such as:

- defeated
- escaped
- surrendered
- captured
- rescued
- mechanism disabled

Detailed tactical logs may remain in FoundryVTT or interaction records. Persistent consequences become events and state changes.

---

## 18. State domain

### 18.1 Typed state

Frequently queried mutable data uses typed state records.

Examples:

- character state
- location state
- connection state
- hazard state
- item state
- organization state
- relationship state
- quest state

### 18.2 Effective state

**Effective State** is the result of resolving:

1. current timeline state
2. inherited parent-timeline state up to the branch point
3. canonical entity definition
4. ruleset defaults

### 18.3 State history

State history is preserved through:

- events
- temporal state rows
- audit records

Current-state rows optimize reads but must retain the event that established them.

### 18.4 Generic overrides

A generic override mechanism may support experimental properties, but typed state is preferred for important or frequently queried data.

---

## 19. AI domain

### 19.1 AI agent

An **AI Agent** is a configured model-backed service with a defined role.

Agent roles may include:

- NPC portrayal
- quest management
- dungeon state
- rules assistance
- world simulation
- lore consistency
- session summarization
- rumor propagation

### 19.2 Agent assignment

An **Agent Assignment** links an agent to an entity, campaign, timeline, or responsibility.

### 19.3 Context request

A **Context Request** records what information an agent requested and why.

### 19.4 Context snapshot

A **Context Snapshot** is the structured and rendered context supplied to an agent.

It should record:

- included entities
- state version
- knowledge filtering
- prompt template
- token estimates

### 19.5 Prompt fragment

A **Prompt Fragment** is a derived or curated text component used during prompt assembly.

Structured records remain authoritative.

### 19.6 Generated output

A **Generated Output** records an agent response before any resulting changes are applied.

### 19.7 Proposed change

A **Proposed Change** is a structured mutation request from an agent.

It includes:

- target
- proposed command or payload
- reason summary
- confidence
- risk classification
- approval status

### 19.8 Change review

A **Change Review** records automatic policy evaluation or human approval.

---

## 20. Audit domain

### 20.1 Change log

The **Change Log** records durable changes to important records.

### 20.2 State transition

A **State Transition** records movement between controlled statuses.

### 20.3 Approval history

**Approval History** records who approved, rejected, or modified proposed content.

### 20.4 Validation failure

A **Validation Failure** records rejected commands, imports, or AI proposals.

### 20.5 Agent activity

**Agent Activity** records agent executions, inputs, outputs, costs, and applied effects.

---

## 21. Import domain

### 21.1 Import job

An **Import Job** represents ingestion of one or more source documents.

### 21.2 Staged entity

A **Staged Entity** is an extracted candidate that has not yet become canon.

### 21.3 Entity match

An **Entity Match** links staged content to a possible existing entity.

### 21.4 Staged relationship, event, and knowledge

These records hold extracted facts for review.

### 21.5 Approval batch

An **Approval Batch** groups reviewed staged records before commands create canonical data.

---

## 22. Integration domain

### 22.1 External identifier

An **External Identifier** maps an internal object to an external system object.

Examples:

- Foundry actor ID
- Foundry scene ID
- Discord channel ID
- Discord message ID
- S3 document key

### 22.2 Sync state

**Sync State** tracks synchronization status, version, timestamps, and conflicts.

### 22.3 Integration event

An **Integration Event** records incoming or outgoing activity with external systems.

---

## 23. Security domain

### 23.1 User

A **User** represents an authenticated person or service identity.

### 23.2 Role

Roles may include:

- administrator
- GM
- assistant GM
- player
- observer
- integration service
- AI service

### 23.3 Permission

Permissions must support:

- world access
- campaign access
- GM-only content
- player-character ownership
- AI proposal approval
- import approval
- source-document access

### 23.4 Visibility policy

A **Visibility Policy** controls who may see a record or field.

Common scopes:

- public
- GM only
- specific campaign
- specific party
- specific character
- specific organization
- conditionally shareable

Visibility is especially important for knowledge, NPC secrets, hidden dungeon features, and quest objectives.

---

## 24. Cross-domain gameplay example

A party searches a dungeon chamber.

```text
Character
    performs Interaction: Search Area
        creates Check Request: Investigation
            produces Check Result: Success
                creates Discovery: Concealed Hatch
                grants Party Knowledge
                updates hidden Objective visibility
```

The party forces the hatch open.

```text
Interaction: Force Hatch
    -> Event: Hatch Forced Open
    -> Connection State: Closed/Locked to Open/Damaged
    -> Noise Event
    -> Item becomes accessible
    -> NPC routine or encounter may react
```

The party retrieves a key and activates a mechanism.

```text
Interaction: Activate Pylon
    -> Event: Pylon Activated
    -> Dungeon Power State changes
    -> Quest Objective progress 1/3 to 2/3
    -> Hazard State changes
    -> AI dungeon agent receives updated context
```

Another campaign on the same timeline later sees the open hatch and activated pylon, but does not automatically receive the first party's private discoveries or interpretations.

---

## 25. Aggregate and transaction boundaries

The domain is relational and interconnected, but write operations should use clear aggregate boundaries.

Suggested command aggregates:

- world and entity creation
- character creation
- dungeon creation
- session lifecycle
- interaction resolution
- event application
- quest advancement
- knowledge revelation
- relationship change
- timeline branching
- AI proposal approval

A single command may update multiple tables atomically.

Do not treat every table as an independently writable API resource.

---

## 26. Domain invariants

Key invariants include:

- An entity belongs to exactly one world.
- A subtype row must match its entity type.
- A timeline belongs to one world.
- Timeline state may reference only entities in its world.
- A campaign belongs to one timeline.
- An event belongs to one timeline.
- A branch timeline must share its parent's world.
- A character's PC or NPC subtype must reuse the character ID.
- A hidden feature's existence is independent of discovery.
- Knowledge truth is independent of belief.
- Quest progress changes must reference a cause.
- Current state must reference the event or command that established it.
- AI-generated proposals cannot silently bypass canon and approval policy.

---

## 27. Intentionally deferred domain areas

The following are recognized but will receive dedicated design later:

- detailed economy and markets
- weather and climate simulation
- law and crime systems
- travel and route planning
- mass combat
- crafting and production
- downtime activities
- procedural generation
- detailed settlement population simulation
- graph-analysis projections
- cross-world travel

These areas must extend the existing entity, relationship, event, state, and knowledge foundations rather than creating incompatible parallel models.

## 28. Modeling decision checklist

Before adding a field, decide whether it describes stable identity/definition, time-scoped
state, a knower's belief/discovery, or historical causality. Put each in its own domain.
A global `is_discovered` flag cannot express per-character knowledge. Use typed state
and atomic event/state commands instead of a generic JSONB state bag. JSONB is appropriate
for bounded flexible payloads, not a substitute for relational identities and constraints.
Use class-table inheritance for a subtype's additional structured data; a classification
with no additional fields need not create an empty subtype table. Consult the database
conventions and current schema before inventing a name or column.

### 28.1 Effective-time membership

Resolve the campaign timeline's effective clock once per request (once per campaign in
bootstrap) and reuse it for membership decisions. Intervals are half-open: join included,
leave excluded. A finite interval containing Now is current; an open-ended future join is
not. With no effective clock, membership status is undetermined (`clock_unset`), not ended
or upcoming, and current-membership-derived authority is not granted. Independent GM,
public, character and direct-grant authority remains, with denies still enforced.

A root with no clock can be undetermined. A branch uses its own clock or bounded inherited
clock/branch point. Clock inheritance does not inherit membership rows: evaluate only the
branch's own timeline-scoped memberships. As-of queries retain their requested time.
Travel candidate semantics are a separately tracked policy question in BACKLOG; this
description does not silently change travel commands or previews.
