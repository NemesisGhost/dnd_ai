# System Architecture

## 1. Purpose

This document defines the application, service, data, AI, integration and operational architecture for the D&D AI World Platform.

The platform is a persistent-world system in which PostgreSQL is the source of truth, integrations communicate through application services, and AI produces controlled proposals rather than directly owning canonical state.

The runnable system consists of PostgreSQL, the migration job and API, a separately served portal and an optional Foundry client. Diagrams include target components. The outbox worker, general rules engine, campaign import pipeline, Discord adapter and MCP server are planned. [Deployment](../operations/deployment.md) · [Runtime configuration](../reference/runtime.md)

## 2. Architectural goals

The architecture must support:

- multiple worlds
- multiple timelines per world
- multiple campaigns sharing a timeline
- alternate timeline branches
- shared NPC and player-character mechanics
- event-assisted state management
- party-specific knowledge and discovery
- dungeon and quest progression
- FoundryVTT and Discord integrations
- AI-assisted NPC portrayal and world management
- future campaign-data imports
- auditability, validation and replayable history
- future rulesets beyond D&D 5e

## 3. Context diagram

```mermaid
flowchart LR
    GM[Game Master]
    PLAYER[Players]
    ADMIN[Platform Administrator]
    DEV[Developer or MCP Client]

    WEB[Web and Admin Client]
    FOUNDRY[FoundryVTT Module]
    DISCORD[Discord Bot]
    MCP[MCP Interface]

    PLATFORM[D&D AI World Platform]

    MODELS[AI Model Providers]
    POSTGRES[(PostgreSQL)]
    OBJECTS[(Document or Object Storage)]

    GM --> WEB
    GM --> FOUNDRY
    PLAYER --> FOUNDRY
    PLAYER --> DISCORD
    ADMIN --> WEB
    DEV --> MCP

    WEB --> PLATFORM
    FOUNDRY --> PLATFORM
    DISCORD --> PLATFORM
    MCP --> PLATFORM

    PLATFORM --> POSTGRES
    PLATFORM --> OBJECTS
    PLATFORM --> MODELS
```

## 4. Container diagram

```mermaid
flowchart TB
    subgraph Clients
        WEB[Web and Admin UI]
        FOUNDRY[FoundryVTT Module]
        DISCORD[Discord Bot]
        MCP[MCP Server or Adapter]
        CLI[Administrative CLI]
    end

    subgraph Edge
        GATEWAY[API Gateway or Reverse Proxy]
        AUTH[Authentication and Authorization]
    end

    subgraph Application
        API[REST Application API]
        COMMANDS[Command Handlers]
        QUERIES[Query Services]
        JOBS[Background Workers]
        EVENTS[Internal Event Dispatcher]
    end

    subgraph DomainServices[Domain Services]
        ENTITY[Entity Service]
        TIMELINE[Timeline and State Service]
        CHARACTER[Character and NPC Service]
        DUNGEON[Dungeon Service]
        QUEST[Quest Service]
        KNOWLEDGE[Knowledge Service]
        RULES[Rules and Check Service]
        INTERACTION[Interaction Service]
        AIORCH[AI Orchestration Service]
        IMPORT[Import Service]
        INTEGRATION[Integration Service]
    end

    subgraph Data
        DB[(PostgreSQL)]
        VECTOR[(pgvector or Vector Index)]
        OBJECTS[(Object Storage)]
        CACHE[(Optional Cache)]
    end

    subgraph External
        MODEL[AI Model Providers]
        FOUNDRYAPI[FoundryVTT Runtime]
        DISCORDAPI[Discord API]
    end

    WEB --> GATEWAY
    FOUNDRY --> GATEWAY
    DISCORD --> GATEWAY
    MCP --> GATEWAY
    CLI --> GATEWAY

    GATEWAY --> AUTH
    AUTH --> API
    API --> COMMANDS
    API --> QUERIES
    COMMANDS --> ENTITY
    COMMANDS --> TIMELINE
    COMMANDS --> CHARACTER
    COMMANDS --> DUNGEON
    COMMANDS --> QUEST
    COMMANDS --> KNOWLEDGE
    COMMANDS --> RULES
    COMMANDS --> INTERACTION
    COMMANDS --> AIORCH
    COMMANDS --> IMPORT
    COMMANDS --> INTEGRATION

    COMMANDS --> EVENTS
    EVENTS --> JOBS

    ENTITY --> DB
    TIMELINE --> DB
    CHARACTER --> DB
    DUNGEON --> DB
    QUEST --> DB
    KNOWLEDGE --> DB
    RULES --> DB
    INTERACTION --> DB
    AIORCH --> DB
    IMPORT --> DB
    INTEGRATION --> DB

    QUERIES --> DB
    QUERIES --> CACHE
    AIORCH --> VECTOR
    AIORCH --> MODEL
    IMPORT --> OBJECTS
    INTEGRATION --> FOUNDRYAPI
    INTEGRATION --> DISCORDAPI
```

## 5. Layering

HTTP handlers delegate domain changes to commands. The API also writes infrastructure rows for reservations and responses in `api/idempotency.py` and audit events in `api/audit.py`. These use the owning transaction. They confer no general authority to edit domain tables from a router.

### 5.1 Client and integration layer

Responsibilities:

- user interaction
- FoundryVTT scene and actor integration
- Discord commands and conversations
- administrative workflows
- MCP access for development and tooling

Clients may request commands and queries. They must not write directly to PostgreSQL.

### 5.2 API layer

Responsibilities:

- authentication
- authorization
- input validation
- command/query routing
- correlation and idempotency identifiers
- response shaping
- rate limiting and abuse protection

The API layer should avoid embedding domain rules.

### 5.3 Application layer

Responsibilities:

- coordinate use cases
- open transaction boundaries
- invoke domain services
- enforce command-level authorization
- publish post-commit work
- translate domain results into API responses

Recommended command examples:

- `CreateWorld`
- `CreateTimeline`
- `CreateNpc`
- `StartSession`
- `PerformInteraction`
- `ResolveCheck`
- `ApplyEvent`
- `AdvanceQuest`
- `RevealKnowledge`
- `CreateTimelineBranch`
- `ApproveAiProposal`

#### Authoring command conventions (Phase 14)

Every authoring command (world, timeline, campaign settings, entity lifecycle) follows one shape, and none is generic table CRUD:

- **Intent-specific.** One command per business intent (`archive_world`, `publish_entity_as_canon`), never `update_<table>`.
- **Authority from the database, re-checked under lock.** The route resolves authority (`dnd_ai.api.world_access.require_world_capability`, `dnd_ai.api.access.require_campaign_capability`) from current database state; the command re-checks lifecycle and scope after taking its row locks and never trusts a prior lookup response.
- **Scope-bound targets.** Every path- or body-supplied target is bound to the world/timeline/campaign it must belong to; a mismatch is the same non-disclosing 404 (or the same field-mapped 400) as a missing target.
- **`expected_row_version`** on every edit, archive, restore, reactivate, and lifecycle transition; a mismatch raises `StaleWriteError` (409 `stale_write`). A no-op update writes, bumps, and audits nothing.
- **Durable idempotency** (three stores — DATABASE_CONVENTIONS §26.4). Authorization first, replay second, version check third.
- **Atomic and audited.** One request transaction covers authorization reads, idempotency reservation, the command, one `audit.change_log` row per durable record (sharing the request correlation ID), and idempotency completion.
- **No generalized lifecycle.** Shared canon lifecycle applies only to the eligibility registry in `dnd_ai.domain.entity_lifecycle`; subtype-specific create commands arrive in Phase 15.

### 5.4 Domain layer

Domain logic can require persisted facts. In `src/dnd_ai/domain/`, `access.py`, `context_assembly.py`, `foundry_pairing.py` and `reveal_authority.py` read SQL. The current `authorization.py` also executes decision and locking statements on the caller’s connection. Keep HTTP transport outside these decisions.

Responsibilities:

- enforce invariants
- calculate allowed transitions
- create events and state changes
- evaluate quest completion
- control knowledge visibility
- assemble NPC context
- validate timeline inheritance
- separate rules definitions from instances

### 5.5 Persistence layer

Responsibilities:

- PostgreSQL repositories and query objects
- migrations
- transactional stored procedures where beneficial
- typed state views
- effective timeline-state functions
- full-text and vector-search support

## 6. Command and query separation

The architecture uses pragmatic command/query separation.

Commands mutate state and should:

1. authenticate and authorize
2. validate the requested operation
3. acquire required locks
4. create interactions or administrative causes
5. create events when the mutation is narratively significant
6. close old typed state and insert new typed state
7. evaluate dependent quest, knowledge and relationship changes
8. record audit data
9. commit atomically
10. schedule non-transactional work after commit

Queries should use optimized views and read models without mutating domain state.

## 7. Transaction boundary

A persistent world change should generally use one PostgreSQL transaction.

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Service
    participant DB
    participant Worker

    Client->>API: Command with idempotency key
    API->>Service: Authorized command
    Service->>DB: Begin
    Service->>DB: Validate and lock current state
    Service->>DB: Insert interaction/event
    Service->>DB: Close old state
    Service->>DB: Insert new state
    Service->>DB: Update quest/knowledge reactions
    Service->>DB: Insert audit record
    Service->>DB: Commit
    Service-->>API: Domain result
    API-->>Client: Response
    DB-->>Worker: Outbox item available
```

External calls to AI providers, Discord or FoundryVTT should not normally occur inside the database transaction.

### 7.0 The request transaction ends before the response (P03-A P3)

In the API, `get_connection` opens one connection and one transaction per request, and `commit_request_transaction` ends it. That dependency is installed once, app-wide (`create_app` passes it as a function-scoped dependency, so it is first in every route's effective list, included routers too). It exits after the handler's result has been validated and serialized and **before the response is sent**:

- **Success:** the transaction is committed, then the connection is returned to the pool, then the response is sent. A 2xx therefore means the writes, the audit row and the idempotency receipt are committed and visible, and P2's key lock is released.
- **Any exception** (a handler or command error, a serialization or response-validation error, a cancellation): the transaction is rolled back and the original exception is re-raised unchanged, so the usual error mapping applies.
- **A COMMIT that fails** (a deferred trigger, a deadlock or serialization failure at commit, a lost connection) gets the response the same exception would get inside the handler. It is never a 2xx.
- **The dependency is an async generator and runs the COMMIT or ROLLBACK in a worker thread inside a shielded cancel scope.** A cancellation cannot abandon either half done, and the connection is closed (returned to the pool) only after the operation has returned. After a successful commit a pending cancellation surfaces at once, so no response is sent for it. If a rollback itself fails, the failure is logged by exception class only, the connection is invalidated (the pool drops it and PostgreSQL aborts the transaction when the session ends), and the original exception still propagates.
- **An uncertain commit** (the COMMIT reached PostgreSQL but its acknowledgement was lost) is a 500 and may have committed. A keyed request resolves it by retrying with the same key: the stored receipt is replayed with no second mutation or audit row. An unkeyed request has no such protection.

**Engine-backed routes.** Eight routes (the NPC turn, proposal review, synthesis, Foundry combat sync and four reference-corpus routes) carry a request transaction for authentication and authorization only; their command opens its own transactions on the engine. Each calls `end_request_transaction(request)` after its authorization and before its first engine-side effect. No database transaction is then open across a provider call, a failed authorization commit precedes every engine effect, and the commands keep their own retry contracts. For a cookie session, the idle-window extension that authentication writes now commits once authorization succeeds, even if the engine work then fails.

### 7.1 Global lock order (Phase 14)

Phase 15.2B-2 note: build and state commands (`create_character_build`, `initialize_character_state`, `activate_character_build`) take the operation scope, then the character's `core.entities` row `FOR SHARE`, then the character's `campaign.campaign_character_state` row `FOR UPDATE` (activation and initialization only).

Commands that lock more than one row take locks in this order, so two commands that share rows can never deadlock on each other:

```text
core.worlds
  -> campaign.timelines          (parent before child; several timelines by timeline_id ascending)
  -> security.timeline_bootstrap_grants
  -> campaign.campaigns
  -> security.*memberships
  -> core.entities               (several entities by entity_id ascending)
  -> per-world advisory locks    (taken inside triggers or commands, e.g. location containment)
```

ADR 0020 adds one step to that sequence without changing its order: `lock_authoring_scope` resolves the caller's **world** authority (`world.canon.edit` for definition writes, `world.canon.review` for the canon lifecycle, or none for the D8 campaign-originated records) after the campaign capability check and under the same world `FOR SHARE` lock, which a concurrent `end_world_role`, ownership transfer or recovery (each taking the world `FOR UPDATE`) serializes against, so a role ended mid-command is honoured. Phase 15.1 typed content commands and the canon-lifecycle commands (entity transitions) both take, in order: world `FOR SHARE`, the actor's open campaign membership and unrevoked membership-role rows `FOR SHARE` (and the actor's account row), campaign `FOR KEY SHARE` (required `active`; DEF-014), then entities by `entity_id` ascending (the target `FOR UPDATE`, referenced records `FOR SHARE`), then any per-world advisory lock. Holding the actor's membership and role rows `FOR SHARE` serializes an authoring command against `revoke_membership_role` and `end_campaign_membership`. **The membership rows are taken before the campaign row on purpose:** a role revocation writes the membership-role row and, at commit, its deferred access-manager retention trigger takes the campaign row `FOR UPDATE`; a command holding the campaign lock while waiting on that row deadlocks with it (found and pinned by `tests/database/test_content_authoring_concurrency.py`). **The campaign lock is `FOR KEY SHARE`, not `FOR SHARE` (DEF-014):** it still conflicts with every `FOR UPDATE` taker (archive, reactivate and settings edits, the retention trigger, resource-grant and relationship writes, access-group creation and reactivation), so an archive still serializes with a write, but it does not conflict with `recover_campaign_access_manager`'s `FOR NO KEY UPDATE`. Recovery takes the campaign before the membership it promotes, the reverse of this sequence, so a campaign `FOR SHARE` held beside the member's own membership lock deadlocked with it (pinned by `tests/database/test_authoring_scope_recovery_locks.py`). See [ADR 0015](../adr/0015-typed-world-content-authoring.md).

**Clock advance cause (CP-9b).** `advance_campaign_clock(cause_event_id=None, explanation=None)` validates the cause after the stale-version and strictly-later checks, under the same operation scope and clock-row lock, and reads the cause event `FOR SHARE` (so a concurrent void waits for the commit). **The acting editor must also be able to read the cause:** the API resolves the editor's `campaign.view` denies (entity- or event-targeted, via `resolve_world_entity_visibility`, the same set the event pages use) and passes them to both the picker query and the command, which treat them as part of eligibility, so a denied event is omitted from the picker and refused exactly like a missing one, before timing is compared (an editor holding `canon.edit` gains no read access from this). A missing, denied, foreign, ancestor-timeline, clock-chain, voided, corrected or correction-bookkeeping event is one safe `422 clock_cause_invalid`; an eligible cause that takes effect after the new time is `422 clock_cause_after_target`. The cause row, the `clock_advance_details` row, the event, its effect, the clock row, the audit row and the idempotency receipt commit together; the receipt is unchanged (ids, version, flags). Both inputs are part of the request fingerprint (unset ones are left out so a retry of a request made before the fields existed still matches).

**Campaign operations (Phase 15 completion).** Operation commands (world time, the clock, and later sessions, parties, events, and state) start with `dnd_ai.commands._operations.lock_operation_scope`, which delegates to the 15.1 sequence above (world, the actor's membership/role/account rows, campaign) and adds the campaign's own timeline (no timeline row lock: archiving a timeline already refuses while a campaign is active). After the campaign, operations lock in this order: sessions (by id) → parties (by id) → `core.entities` (by id) → `world.relationships` (by id) → typed state rows in table order — `timeline_clocks`, `party_memberships`, `session_participants`, `character_state`, `character_conditions`, `character_resources`, `character_location_history`, `quest_state`, `objective_state`, `party_knowledge`, `entity_knowledge`, `item_state`, `item_ownership`, `inventory_entries`, `item_attunements`, `organization_state`, `relationship_state`, then the five dungeon-state tables — each by key → `narrative.event_corrections` (insert) → per-world advisory locks (for example `core.world_times.sort:<world>`). A command that locks several rows of one table takes them in key order.

Writers of a row take `FOR UPDATE`. A command that only needs a parent to *stay active* for its duration (create timeline, branch, create campaign, reactivate, entity transitions) takes `FOR SHARE` on the parent, which conflicts with the parent's `FOR UPDATE` archive. The campaign row is the exception for `lock_authoring_scope` and `lock_operation_scope`: they take it `FOR KEY SHARE`, which conflicts with the same `FOR UPDATE` archive but not with administrative recovery's `FOR NO KEY UPDATE` (DEF-014). `add_access_group_members` follows the same rule (DEF-015): the group, then the added members' memberships `FOR NO KEY UPDATE`, then the acting membership and the campaign `FOR KEY SHARE`, so access-group member additions serialize with an author at the member's membership row, not at the campaign row. Reservation inserts also participate in foreign-key locking. The scoped deferral, late reservations and remaining immediate-key routes are described in [the locking contract](../api/ACCESS_CONTROL.md#locking-of-keyed-authoring-operation-and-reveal-routes-r01-o-2). Deferred constraint triggers (world-owner and campaign access-manager retention) take their own `FOR UPDATE` at commit on the world/campaign row respectively; commands pre-check these invariants so callers get a classified 409 instead of a raw integrity failure.

## 8. Event-assisted state architecture

The platform is not pure event sourcing.

```mermaid
flowchart LR
    ACTION[Interaction or Command] --> EVENT[Historical Event]
    EVENT --> STATE[Typed Current State]
    EVENT --> QUEST[Quest Progress]
    EVENT --> KNOW[Knowledge Changes]
    EVENT --> REL[Relationship and Goal Changes]

    STATE --> READ[Effective Read Model]
    QUEST --> READ
    KNOW --> READ
    REL --> READ
```

Events answer why and when. Typed state answers what is true now.

## 9. Effective timeline state

The composition below is the accepted model. [Branching timelines](../ENTITY_LIFECYCLE.md#9-branching-timelines) specifies the current dungeon and quest exceptions.

An effective read combines:

```text
world definition
+ parent timeline history through branch point
+ local timeline events and state
+ campaign participation and permissions
+ party or character knowledge
```

The Timeline and State Service owns this resolution logic. Individual clients and domain services should not independently reinvent it.

## 10. Internal event dispatcher and outbox

Planned. There is no general outbox table or deployed consumer.

The platform should use a transactional outbox for post-commit work.

Typical outbox consumers:

- update embeddings
- refresh caches
- notify FoundryVTT
- send Discord notifications
- generate session summaries
- evaluate low-priority NPC routines
- update search indexes

Outbox consumers must be idempotent.

## 11. AI orchestration architecture

```mermaid
flowchart TD
    REQUEST[AI Request] --> POLICY[Agent and Permission Policy]
    POLICY --> CONTEXT[Structured Context Assembly]
    CONTEXT --> RETRIEVE[Approved Semantic Retrieval]
    RETRIEVE --> PROMPT[Prompt Assembly]
    PROMPT --> MODEL[AI Provider]
    MODEL --> OUTPUT[Generated Output]
    OUTPUT --> CLASSIFY{Output Type}
    CLASSIFY -->|Dialogue or Summary| RETURN[Return Derived Content]
    CLASSIFY -->|Suggested Mutation| PROPOSAL[Create Proposed Change]
    PROPOSAL --> VALIDATE[Validate Invariants and Impact]
    VALIDATE --> REVIEW{Approval Policy}
    REVIEW -->|Automatic low risk| APPLY[Execute Domain Command]
    REVIEW -->|GM review| QUEUE[Review Queue]
    REVIEW -->|Reject| REJECT[Record Rejection]
    QUEUE --> APPLY
    APPLY --> EVENT[Event and Typed State]
```

AI context must be constrained by:

- world
- timeline
- campaign
- portrayed entity
- entity knowledge and beliefs
- disclosure rules
- current location and state
- approved source material
- user permissions

AI outputs are derived content unless promoted through the proposal workflow.

## 12. Rules engine

Accepted future design. Current rules tables and bounded checks support specific commands. The general calculation engine has separate delivery gates.

The rules engine should be ruleset-aware and deterministic where possible.

Responsibilities:

- ability and skill checks
- saving throws
- attack and damage resolution
- conditions and durations
- resource consumption
- spell and feature validation
- movement and senses
- ruleset version selection

Random results should record their inputs, roll expression, outcome and source so that session history can be audited.

## 13. Dungeon and quest services

The Dungeon Service owns:

- area containment and connections
- feature, hazard and interactable definitions
- current connection and hazard state
- area discovery
- travel and entry validation

The Quest Service owns:

- quest availability
- stage transitions
- objective dependencies
- event-evaluable completion
- GM-confirmed progress
- outcomes and rewards

The two communicate through events and explicit application orchestration rather than by directly editing each other's tables.

## 14. Knowledge service

Responsibilities:

- claim creation and versioning
- objective truth status
- per-entity awareness and belief
- party discovery
- information transfer
- sharing and disclosure policy
- public knowledge
- knowledge-filtered AI context

Discovery changes the knower's state, not the existence of the underlying entity or feature.

## 15. Integration architecture

### 15.1 FoundryVTT

Foundry is a client and visualization surface, not the authoritative database.

Integration responsibilities:

- map Foundry actors, scenes, journals and tokens to internal UUIDs
- submit interactions and checks
- receive state updates
- synchronize selected character and scene fields
- tolerate offline or delayed synchronization

Delivered (Phase 11 workstream 7, revised by Phase 11R workstream 11R): `foundry-module/` — a real, installable FoundryVTT module (dnd5e-only; FoundryVTT minimum `13`, verified `13.351`) implementing the client half of this section, over the adapter-facing API contract [§19.1](DATABASE_MODEL.md#191-identity-and-login) and [DATABASE_MODEL.md §19](DATABASE_MODEL.md) already establish. Combat-turn/condition/resource submission is always an explicit GM/player action (its own "D&D AI Sync" panel), never inferred from FoundryVTT's dnd5e-system-specific chat-card/damage-application internals; HP synchronization alone is automatic, wired to Foundry's `updateActor` hook with a self-updating guard so the module's own confirmed write-back never re-triggers a second submission. Each browser/device pairs itself individually against the hybrid Foundry pairing model ([DATABASE_MODEL.md](DATABASE_MODEL.md)'s Foundry hybrid pairing section) — replacing the single shared `FoundrySystem` credential the original workstream delivered, now retired and rejected unconditionally at the authentication boundary (a High-severity correction closing a gap where the legacy scheme remained permanently acceptable alongside the new one) — so any campaign member, not only the GM, can pair their own client. Every paired-device route additionally enforces the closed `FOUNDRY_SCOPES` a connection was actually granted at pairing time (a second High-severity correction; scope was persisted but not enforced in the original pairing delivery). See `foundry-module/README.md` for the pairing flow (`scripts/foundry_provision.py`'s `register`/`pairing-code` subcommands, a diagnostic CLI over the same public pairing API standing in for the portal UI Phase 13 will eventually provide) and `tests/scenario/test_foundry_adapter_e2e.py` for the reproducible harness proving the exit criterion this integration exists to satisfy.

### 15.2 Discord

Planned adapter. The Discord setting has no runtime consumer.

Discord integration may support:

- out-of-session NPC conversation
- campaign notifications
- quest reminders
- downtime actions
- session summaries

Discord messages should be stored with provenance when they create interactions or knowledge transfers.

### 15.3 MCP

Planned interface.

MCP exposes controlled development and GM tooling. It must follow the same authorization and domain-command pathways as other clients.

## 16. Import architecture

Planned campaign import pipeline. The implemented reference corpus serves authorized retrieval.

```mermaid
flowchart LR
    DOC[Campaign Documents] --> STORE[Object Storage]
    STORE --> EXTRACT[Extraction Worker]
    EXTRACT --> STAGE[Import Staging]
    STAGE --> MATCH[Entity Matching]
    MATCH --> VALIDATE[Validation]
    VALIDATE --> REVIEW[GM Review]
    REVIEW --> PROMOTE[Promotion Commands]
    PROMOTE --> DB[(Canonical PostgreSQL Data)]
```

The import subsystem is intentionally isolated from canonical tables until promotion.

## 17. Deployment topology

**Self-hosted Docker Compose is the officially supported deployment topology** ([ADR 0012](../adr/0012-self-hosted-docker-deployment-and-ci-verification.md)), superseding the AWS-only model ADR 0008 originally described. A modular monolith is preferred initially because the domains require strong transactional consistency and are still evolving; service boundaries can become process boundaries later when operational evidence justifies it.

| Deployable | Self-hosted target | Notes |
|---|---|---|
| PostgreSQL | `db` service in `compose.yaml`, PostgreSQL 18, persistent named volume | Source of truth (§2) |
| Migrations and batch jobs | `migrate` service in `compose.yaml`, built from the shared `Dockerfile` | Runs today |
| Application API | `api` service in `compose.yaml`, FastAPI under Uvicorn, built from the shared `Dockerfile` | Runs today; publishes no host port by default (compose.override.yaml adds one for local development); production ingress still requires the reverse proxy described in PLAN.md §32 |
| Background worker | Not yet built | Drains the outbox (§10), delivers integrations, processes AI proposals, once built |
| Discord adapter | Not yet built | Outbound gateway connection, once built |
| Object storage | Not yet decided | Import source documents, exports, image layers |
| Secrets | Environment variables / `.env` (gitignored) | No credential in an image, compose file, or source control |
| FoundryVTT module | Runs in the user's Foundry instance | A client, not something this project deploys — built and packaged from `foundry-module/` (`node packaging/package.mjs`), installed manually into the GM's own FoundryVTT instance (§15.1, `foundry-module/README.md`) |

The API, worker, and adapter will share a single container image; the entrypoint selects the role, so there is one artifact to build and promote — see [DEVELOPMENT.md §2](../DEVELOPMENT.md#2-repository-layout) and [§3.6](../DEVELOPMENT.md#36-self-hosted-docker-compose).

**AWS remains an optional, no-longer-continuously-verified deployment path.** `terraform/modules/database`/`secrets` and `terraform/environments/dev` are retained for anyone who chooses to host PostgreSQL on AWS RDS instead; an ECS Fargate/Lambda compute path for the application services remains documented, unbuilt planning material in [PLAN.md §30 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#30-aws-terraform-deployment-plan-for-postgresql)–[§31 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#31-aws-deployment-plan-for-application-services), not something any phase currently deploys to. Nothing in this project's supported, CI-verified path requires AWS.

## 18. Security model

Required controls:

- user and service authentication
- role- and permission-based authorization
- world and campaign access checks
- GM-only approval policies
- secret management outside source control
- least-privilege database roles
- row-level security only where it provides clear value
- audit logging for privileged changes
- strict separation between model-provider credentials and client access

Authorization has three independent scopes ([ADR 0020](../adr/0020-scoped-system-world-and-campaign-roles.md)), each resolved from current database rows on every request and never cached: system authority (`security.user_system_roles`; `dnd_ai.queries.system_authority`), world authority (`security.world_memberships` and `security.world_use_grants`; `dnd_ai.queries.world_authority`, with the world-management capabilities gated on the holder's current system `world.administer`), and campaign authority (`dnd_ai.domain.access.resolve_access_context`, which reads nothing from the other two). An operation checks the scope it acts on: system operations resolve system authority, world operations the target world, campaign operations the target campaign, and an operation crossing scopes (a world-definition write through a campaign route; campaign creation) validates every applicable boundary under its locks. World authority (Phase 14, [ADR 0014](../adr/0014-world-authoring-authority.md)) is held by human principals only (local session or OIDC), and held only by human principals (local session or OIDC). Foundry device principals and machine principals are never granted authoring rights. Archived campaigns stop authorizing campaign routes except an explicit allow-list (settings read and reactivate).
- `Secure`, `HttpOnly`, narrowly scoped authentication cookies and CSRF protection for cookie-authenticated mutations
- reverse-proxy and/or application rate limiting for login and expensive AI endpoints
- no direct public access to PostgreSQL or Uvicorn

## 19. Observability

Every request and background job should carry:

- correlation ID
- causation ID
- user or service identity
- world, timeline and campaign identifiers when applicable
- command or query name
- duration and outcome

Operational telemetry should include:

- API errors and latency
- database transaction failures
- outbox backlog
- integration delivery failures
- AI provider latency, cost and error rates
- proposal approval rates
- validation failures
- import extraction and matching quality

**What telemetry may contain (ADR 0016).** Logs, metrics, traces, and error responses carry identifiers, codes, durations, and outcomes only. They never carry request bodies, field values, narrative, statements, notes, or tokens, and never anything classified `PLAYER_PRIVATE` or `SECRET`. Error handlers log exception class, status, error code, correlation ID, and route template only; `tests/unit/test_privacy_guards.py` pins that a rejected request body is neither echoed nor logged.

## 20. Failure handling

- Domain validation failures return structured errors without partial writes.
- A generic request-validation response never exposes a caller-controlled field *location* (a dynamic dictionary key, a rejected extra-field name, a discriminator value, an input-derived alias, an arbitrary index), and never a pydantic error-*type* string either — only a small, fixed, public vocabulary the API layer owns (`missing`/`invalid_type`/`invalid_format`/`out_of_range`/`invalid`), matched by exact lookup against a closed set of real pydantic type strings, never by regex or character shape; every unmapped or custom type — built-in or `PydanticCustomError`-supplied, however identifier-shaped — falls back to `invalid`. Validation failures are logged through the same sanitized, fixed-shape path as every other API error, never with raw errors, locations, per-error codes, or rejected input.
- Every `ApiError`'s status code, public error code, and public message are fixed, type-level properties of one of a small number of explicit, registered subclasses — never constructor-supplied. The complete `(status, code, message)` triple, not each field independently, is checked against that registry before reaching a response or a log line; an unrecognized subclass or any mismatched/altered field falls back to the fixed internal-error contract. A framework-raised `HTTPException`'s status code is bounded the same way: only a small, explicit set of supported statuses (at minimum routing 404/405) is ever forwarded to a response, and any other status — however HTTP-shaped — gets the identical fixed internal-error fallback rather than being forwarded verbatim. `HTTPException.headers` is never forwarded either — a directly raised instance can carry any header a caller or a careless call site chose — so a 405 response's `Allow` header is instead recomputed by the API layer itself, as the union of declared methods across every application route whose own framework-provided route-matching accepts the request's path (not merely the single route Starlette's router happens to remember on a method mismatch, which under-reports when the same path is registered as more than one route). Every unclassified/fallback path in the API layer (an unrecognized `ApiError`, an unsupported `HTTPException` status, an unclassified `IntegrityError`, an otherwise-unhandled exception) returns and logs the identical fixed 500/`internal_error` contract — one constant, not a separately worded copy per handler. Every handler computes exactly one validated classification and reuses it for both the response and the log line.
- A failure at COMMIT is handled as the same exception would be inside the handler (the request transaction is committed before the response is sent; section 7.0), so it is never reported as success. A lost commit acknowledgement is a 500 that a keyed retry resolves.
- A unique/exclusion-constraint conflict returns a fixed, non-disclosing 409 — a genuine conflict, but not a claim that retrying the same request will succeed; only a command that recognizes a specific, demonstrated optimistic-concurrency or idempotency case may say retrying/re-reading is appropriate, through its own exception type.
- An integrity failure the application layer cannot confidently classify (a missing or unrecognized SQLSTATE) is treated as an internal error (500), not guessed at as a 400 or 409 — that ambiguity itself is evidence of an application/schema/runtime defect.
- External integration failures are retried through durable queues.
- AI failures do not roll back already-committed world changes.
- Failed outbox deliveries remain visible and retryable.
- Import failures remain in staging.
- Administrative repair commands require provenance and audit entries.

## 21. Scalability approach

Scale in this order:

1. correct indexes and query plans
2. optimized effective-state views
3. connection pooling
4. background work and outbox processing
5. read caching for expensive derived views
6. partitioning of large append-only tables
7. read replicas if required
8. process-level service extraction only when justified

Do not prematurely split domains into distributed microservices while core invariants still require cross-domain transactions.

## 22. Testing strategy

### Unit tests

- domain transition rules
- quest objective evaluation
- knowledge visibility
- AI proposal impact classification
- timeline inheritance calculations

### Integration tests

Run against a local/self-hosted PostgreSQL 18 server during development and against a disposable containerized PostgreSQL 18 instance in CI — never against SQLite or a mock ([PLAN.md §24.0 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#240-verification-policy)):

- PostgreSQL constraints and functions
- transactional state/event updates
- idempotent commands
- outbox processing
- effective-state views

### Contract tests

- FoundryVTT adapter
- Discord adapter
- AI provider adapters
- MCP tools
- OIDC bearer-token verification (`dnd_ai.domain.tokens`, `dnd_ai.api.auth`)

No live external dependency is permitted in tests. OIDC verification demonstrates the pattern: rather than a live identity provider or JWKS server, the verifier resolves its signing key through an injected `kid -> key` callable, and tests supply a fake resolver backed by a locally generated keypair. Use the same injectable resolver/client seam for Foundry, Discord, and AI-provider contract tests.

### End-to-end tests

The primary end-to-end scenario is the dungeon/quest flow defined in `docs/architecture/DUNGEON_FLOW.md`.

## 23. Architecture constraints

1. No client writes directly to domain tables.
2. PostgreSQL remains authoritative.
3. AI cannot directly mutate canon.
4. Events and typed state changes commit atomically.
5. External calls occur after commit through durable work where possible.
6. Knowledge-filtered context is mandatory for NPC portrayal.
7. Timeline resolution is centralized.
8. Rules data is versioned and ruleset-scoped.
9. Integrations retain internal UUID mappings.
10. Self-hosted Docker Compose is the deployment topology, and CI verifies against containerized PostgreSQL 18 of the same major version development uses before anything ships. AWS remains an optional, no-longer-continuously-verified path ([ADR 0012](../adr/0012-self-hosted-docker-deployment-and-ci-verification.md), superseding [ADR 0008](../adr/0008-aws-first-deployment-and-verification.md) and [ADR 0011](../adr/0011-local-first-development-aws-verified-delivery.md)).
11. The initial implementation should remain a modular monolith unless evidence supports decomposition.
