# Read API contracts

Maintained contract reference extracted from the Phase 13D backend readiness record.
The original audit's claims that browsing and pagination were absent were superseded by
its delivered browse work. Current authoring/publication rules in the domain model,
ADR 0020, and [access control](ACCESS_CONTROL.md) qualify access; `canon.edit` alone
does not authorize private shared-world definitions. Known limitations below describe
this read surface, not a claim that later phases remain unimplemented.

## Choosing a read

| User goal | Read boundary |
|---|---|
| Open the portal or switch campaign | Session bootstrap provides available contexts. Campaign Home requests a summary and audience-filtered session and quest lists. |
| Review a session | The session list and detail include campaign-scoped records. Available actions and private detail depend on the principal. |
| Find a quest or knowledge claim | Browse in the active campaign. The list and detail apply tracking, knowledge and perspective restrictions. A hidden search result must not contribute a label or count. |
| Explore a world | World Reader browsing and campaign browsing have distinct authority and projections. See the visibility rules below. |
| Inspect a character | Use the authorized detail tier. The sheet and inventory projections have separate contracts. |

The [operation catalog](operations.md) gives current method/path pairs. The historical Phase 13D audit, including its original list gaps and correction records, is preserved in [the reviewed source](https://github.com/NemesisGhost/dnd_ai/blob/881786c/docs/api/READ_API.md).

## Session and perspective checks

1. **Cookie-session auth through the unified boundary.** `dnd_ai.api.auth.
   get_authenticated_user_id` already resolves the `__Host-dnd_ai_session`
   browser cookie (via `dnd_ai.api.cookies.session_cookie_name`) ahead of
   the OIDC bearer-token path, and every query route in this audit depends
   on it (directly or through `require_campaign_capability`) — there is no
   separate, portal-specific auth path to drift out of sync.
2. **Per-request reauthorization.** `require_campaign_capability` calls
   `dnd_ai.domain.access.resolve_access_context` fresh on every request,
   with no caching; a revoked role, relationship, or grant takes effect on
   the very next call. Every route in this audit uses it.
3. **Perspective as context, not a grant.** `dnd_ai.api.access.
   resolve_party_perspective` requires the caller to independently hold
   `character.view_knowledge` for the named character *and* proves that
   character currently belongs to the named party, before trusting a
   caller-supplied `party_id` for anything — a campaign member cannot
   read through an arbitrary party's eyes merely by supplying its UUID.
   `resolve_character_view_tier` applies the identical discipline for
   character detail.
4. **Non-disclosure.** Every existing detail route (dungeon area,
   character, organization, relationship, quest, knowledge item) raises an
   identical, fixed 404 for "doesn't exist," "belongs to a different
   world/campaign," and "you have no relationship to it" — a caller can
   never distinguish the three. `resource_grant_targets`/`has_capability`
   with a resource-target keyword apply the same deny-overrides-allow-
   overrides-baseline precedence per resource everywhere it's used.
   (Exception found later: the quest **detail** route enforced only the
   *world*, not the campaign timeline — a same-world quest from another
   campaign's timeline leaked through. Corrected in the Phase 13D
   live-verification pass; see §4.2.)
5. **Stable response models.** Every route already returns a typed
   Pydantic model; nothing here is a loosely-typed passthrough of internal
   query dataclasses.
6. **Empty results.** Existing detail queries return `None`/empty
   collections for legitimately-empty sub-resources (e.g. a character with
   no conditions) without raising — confirmed by reading the query modules;
   no change was needed.
7. **Correlation.** `dnd_ai.api.correlation.CorrelationIdMiddleware` applies
   uniformly to every route already; nothing screen-specific was needed.
8. **Reuse of audience-filtered query services.** No screen's existing
   route reimplements authorization or visibility logic — each delegates
   to `dnd_ai.domain.access`/`dnd_ai.api.access` and its own query module.


### 4.1 Session reads

`dnd_ai.api.sessions` previously exposed only `POST .../sessions/{id}/end`
(a GM write). There was no way for the portal's Session detail screen to
read anything at all. Notably, `dnd_ai.domain.access._TARGET_COLUMNS`
already named `session_id` as a resource-grant target column — the
authorization machinery for a per-session grant existed and was already
tested at the domain layer, but no route had ever exercised it.

Added:

- `src/dnd_ai/queries/session.py` — `list_campaign_sessions` and
  `get_session_view`. Session fields carry no GM/player split in this
  schema (same conclusion `dnd_ai.queries.summary`'s own docstring already
  reached); the one split is a per-session `campaign.view` resource-grant
  deny/allow. Session detail additionally returns the session's own linked
  `narrative.events` rows, reusing the *exact* draft/voided visibility
  query `dnd_ai.queries.summary.get_campaign_summary_view` already uses,
  scoped by `session_id` instead of "most recent for the campaign."
- `GET /campaigns/{campaign_id}/sessions` and `GET /campaigns/
  {campaign_id}/sessions/{session_id}` in `dnd_ai.api.sessions`.
- Session travel fix (additive): each event carries `world_time` (in-world display
  text) and the detail adds `travel[]` (`event_id`, `world_time_id`, `world_time`,
  `note`, `legs[]`; a leg is `traveler{entity_id,name}`, `from`, `to` with
  `state` `named`/`unrecorded`/`unavailable`). `travel[]` is built by
  `dnd_ai.queries.session_travel` from the events already returned (so draft, voided
  and denied-session filtering is inherited); travelers and places pass the caller's
  entity discoverability (an undiscoverable traveler's leg is omitted, with no count;
  an undiscoverable place is `unavailable`); `note` is the GM note, `canon.edit` only.
  Limits: no pagination (bounded by 50 travelers per event); the existence, not the
  content, of a hidden-traveler travel event stays visible as a bare entry, like any
  other session event.

### 4.2 Tracked quest list and detail

`GET /campaigns/{id}/quests/{quest_id}` (detail) already existed and was
audience-filtered at the objective level, but nothing could produce the
`quest_id` to call it with — the portal's Home dashboard ("active quests")
and a Quests screen both need a list. (The detail route's *top-level*
campaign scoping had a defect corrected during live verification — see the
**Phase 13D live-verification correction** at the end of this section.)

Added:

- `list_campaign_quests` in `src/dnd_ai/queries/quest.py` — every quest
  with a `campaign.quest_state` row on the caller's timeline. `quest_id`/
  `name`/`status_code` only — the same three fields `get_quest_endpoint`
  already returns unconditionally at the top level of its own response
  (only per-objective `visibility_policy` is audience-split there), so the
  list discloses nothing the existing detail route didn't already.
- `GET /campaigns/{campaign_id}/quests` in `dnd_ai.api.quests`. A caller
  holding baseline `canon.edit` (a GM) never resolves a party perspective
  for this list — the same "GM sees canonical truth, not one party's
  subjective view" rule `get_quest_endpoint`'s own `include_hidden` branch
  already applies, kept consistent here so a GM isn't required to hold a
  `character.view_knowledge` relationship just to view the list.

**Post-implementation review correction.** The initial cut had two
defects, both fixed before merge:

1. **The list never resolved per-quest `campaign.view` resource-grant
   denies.** An incorrect module comment claimed "no per-quest
   resource-grant target exists here" — `quest_id` is, in fact, a valid
   `security.resource_grants`/`AccessContext.has_capability()`/
   `.resource_grant_targets()` target column, exactly like `session_id`
   already is for sessions. `list_quests_endpoint` now resolves
   `access.resource_grant_targets("campaign.view", field_name="quest_id")`
   and passes the denied set into `list_campaign_quests`, which excludes
   those quests in SQL before the response is built — the same pattern
   `dnd_ai.api.sessions` already uses for `denied_session_ids`. The
   **detail** route (`get_quest_endpoint`) had the identical gap from the
   opposite direction: it only ever checked a quest-scoped `canon.edit`
   grant (which correctly gates `include_hidden` — whether every objective
   is returned regardless of `visibility_policy`) but never checked a
   quest-scoped `campaign.view` grant, so a targeted `campaign.view` deny
   had no effect on the route at all. It now checks
   `access.has_capability("campaign.view", quest_id=quest_id)` first and
   returns the standard non-disclosing 404 if denied, kept explicitly
   separate from the `include_hidden` check that follows it.
2. **A quest tracked only through one party's independent
   `campaign.quest_state` row (no campaign-wide row) was silently excluded
   from a GM's own list.** `docs/architecture/DATABASE_MODEL.md` §14:
   campaign-wide (`party_id IS NULL`) and per-party tracking are
   independent — neither implies the other — so a GM (who sees canonical
   truth across every party) needs to see quests tracked exclusively
   through any single party too. `list_campaign_quests` gained an explicit
   `include_all_parties` parameter: `True` for a caller holding baseline
   `canon.edit` (every `campaign.quest_state` row on the timeline counts,
   campaign-wide or any party's own), `False` otherwise (only
   campaign-wide rows plus the caller's own authorized party's rows count —
   preserving cross-party privacy: one party's private tracking is not
   disclosed to a different party's own member). The contract is now
   **"every quest with a `campaign.quest_state` row visible to this
   caller's own perspective (canonical for a GM, own-party-or-campaign-wide
   otherwise)"**, not merely "every quest with a campaign-wide row."

**Phase 13D live-verification correction.** Live verification found that
`get_quest_view` (the detail query) established campaign exposure only from
the quest's *world* — `quest_id` exists and `world_id == expected_world_id`
— and then, when no `campaign.quest_state` row matched the requested
timeline, returned the world-scoped quest definition with a null status
instead of treating it as unavailable. Quest *definitions* are world canon
with no `campaign_id` (`docs/architecture/DATABASE_MODEL.md` §14), and one
world hosts many campaign timelines, so "same world" is **not** "exposed
to this campaign": `GET /campaigns/{campaign_a}/quests/{campaign_b_quest}`
returned Campaign B's quest name, stages, and objectives while inside
Campaign A, even though the same quest never appeared in Campaign A's list
(the list is timeline/audience scoped). List and detail authorization
disagreed.

Fix: campaign exposure is now established the same way for both routes — a
qualifying `campaign.quest_state` row on the campaign's **exact
`timeline_id`**, under the one shared audience predicate
`dnd_ai.queries.quest._QUEST_STATE_MATCHES_AUDIENCE` (campaign-wide row,
the caller's own authorized `party_id`'s row, or — for a GM, baseline
`canon.edit` with no quest target — any party's row on that timeline).
`get_quest_endpoint` passes `get_quest_view(...,
require_campaign_tracking=True, include_all_parties=access.has_capability(
"canon.edit"))`; the AI context/proposal callers
(`dnd_ai.domain.context_assembly`, `dnd_ai.commands.ai_proposals`)
deliberately do not opt in, since they draw quests from
`narrative.quest_participants`, not campaign tracking. A same-world quest
tracked only on another campaign's timeline, only for an unauthorized
party, or not tracked at all now raises the same fixed non-disclosing 404
as a nonexistent or cross-world quest — no response-body difference
reveals which condition occurred. `scripts/setup_phase13c_dev_data.py`'s
read-only production-query verification now actually performs the
cross-campaign lookup (previously it printed the expected URL and the
then-current leaking behavior).

**Quest-targeted `canon.edit` semantics (follow-up correction).** A review
of the fix above found one residual list/detail disagreement: a non-GM
holding only a quest-*targeted* `canon.edit` allow got `include_hidden=True`,
which the detail route used to also skip `resolve_party_perspective` — but
`include_all_parties` stayed `False` (it is derived from *baseline*
`canon.edit`). For a quest tracked only through that caller's own
authorized party, `get_quest_view` then received `party_id=None` and 404'd,
while `list_quests_endpoint` (which resolves the perspective) listed it.

Resolved by fixing the intended semantics explicitly: **a quest-targeted
`canon.edit` grant affects objective visibility (`include_hidden`) only —
it never widens tracking exposure.** `include_all_parties` stays tied to
baseline `canon.edit` (campaign-wide GM standing) for both list and detail.
`get_quest_endpoint` now skips the party perspective only for a baseline GM
*in good standing for the quest* (`is_gm and include_hidden` — i.e. no
quest-targeted `canon.edit` deny); a targeted-allow non-GM, and a baseline
GM specifically denied `canon.edit` for the quest, both resolve an
authorized party perspective. `canon.edit` target precedence is intact: a
targeted deny still strips `include_hidden` from a baseline GM. Another
party's privately-tracked quest remains a non-disclosing 404 for a
targeted-allow holder — the chosen semantics do not permit reaching it.


### 10.1 Owner decision — World Explorer visibility

The schema has **no entity-level discovery/knowledge gating** for world
locations, organizations, items, historical events, relationships, or
religions. Discovery state exists only for dungeon structural children
(`world.*.is_hidden` + `knowledge.party_discoveries`) and
`knowledge.knowledge_items` (the Knowledge screen's own domain). The owner
directed (2026-09-09) that World Explorer visibility **mirror what the
existing single-resource detail endpoints already disclose** rather than
invent a speculative discovery mechanism (this workstream's spec: "derive
nothing speculatively"):

- **Baseline** for every category is `campaign.view` (already required to
  reach any of these routes).
- **Per-resource `campaign.view` deny** (`security.resource_grants`,
  `entity_id`/`event_id`/`knowledge_item_id` target) removes a specific
  record from *both* the list and its own detail route — resolved by the
  caller via `AccessContext.resource_grant_targets(...)` and applied in
  SQL before pagination. No `allow` counterpart (baseline is already
  `True` for every `campaign.view` holder — the same reasoning
  `list_campaign_quests`/`list_campaign_sessions` document).
- **GM-only *fields*** (`world.organizations.internal_description`,
  `campaign.relationship_state` subjective rows, knowledge
  `truth_status`/`sensitivity`) stay gated by `canon.edit` in the reused
  detail queries — unchanged.
- **Characters** are the one category with a stricter existing gate: a
  character appears only when the caller holds one of
  `character.discover`/`.view_summary`/`.view_full`/`canon.edit` for it
  (campaign-wide role capability, per-character
  `security.membership_character_relationships` row, or a
  `security.resource_grants` allow), minus any per-character deny —
  `dnd_ai.api.world_explorer.resolve_world_character_visibility`. A caller
  holding **only** `character.discover` for a character sees the search
  card but a `GET .../characters/{id}` detail 404s — that is the
  documented meaning of "discover" (UI_DESIGN.md §5.5: "Character may
  appear in search or links"), not a list/detail disagreement.
- **Events** additionally honor `narrative.events` timeline scope and the
  `draft`/`voided` split `dnd_ai.queries.summary` established: a `voided`
  event is never listed for anyone; a `draft` event only for a
  `canon.edit` caller (or one holding a `canon.edit` allow targeting that
  `event_id`).

Every rejection path (nonexistent, cross-world, cross-timeline for events,
denied) returns the identical fixed non-disclosing 404 — a caller can
never distinguish which applied. List and detail eligibility agree because
the same SQL predicates are reused; **the pre-existing organization-detail,
dungeon-area-detail, and character-detail (+`/inventory`) routes were
hardened** with the entity-targeted `campaign.view` deny check to preserve
that agreement (the same fix the quest-detail route received — §4.2). For
characters this deny is a coarser gate applied *ahead of* the
`character.discover`/`.view_summary`/`.view_full` tier: it removes the
record entirely (404), where the tier only downgrades or withholds
detail; the tier decisions themselves are unchanged.

### 10.2 Endpoint matrix

| Method + path | Purpose | Backing query |
|---|---|---|
| `GET /auth/session` | +`campaigns[].world_id`/`world_name`; +`campaigns[].character_perspectives[].authorized_parties[]` (`party_id`,`party_name`) — additive, all prior fields/behavior preserved | `dnd_ai.queries.bootstrap.get_session_bootstrap` |
| `GET /campaigns/{campaign_id}/world/search` | Unified type-filtered text search / browse across `location`, `character`, `organization`, `religion`, `item`, `event` | `dnd_ai.queries.world_explorer.search_world_entities` |
| `GET /campaigns/{campaign_id}/world/search/counts` | Complete per-category totals (all six categories, zeros included) plus their sum for the same `q` and `canon.edit`-only preview flags, under the identical visibility filter (one shared SQL fragment) — not affected by `category`, `limit` or `cursor` | `dnd_ai.queries.world_explorer.count_world_entities` |
| `GET /campaigns/{campaign_id}/world/relationships` | Relationship list | `.list_world_relationships` |
| `GET /campaigns/{campaign_id}/world/locations/{location_id}` | Location detail (any `world.locations` row) + containment breadcrumbs | `.get_location_view` |
| `GET /campaigns/{campaign_id}/world/locations/{location_id}/children` | Visible places directly inside a place (cursor-paged), or with `q` the visible places below it; rules in the note after this table | `.list_location_children` |
| `GET /campaigns/{campaign_id}/world/religions/{religion_id}` | Religion detail | `.get_religion_view` |
| `GET /campaigns/{campaign_id}/world/items/{item_instance_id}` | Item-instance detail | `.get_item_view` |
| `GET /campaigns/{campaign_id}/world/events/{event_id}` | Historical-event detail | `.get_event_view` |
| `GET /campaigns/{campaign_id}/knowledge` | Audience-filtered Knowledge-screen list, `?view=` | `dnd_ai.queries.knowledge_browse.list_knowledge` |
| `GET /campaigns/{campaign_id}/knowledge/{knowledge_item_id}` | Existing single-item read — extended (backward-compatibly) for a character-private lookup and a public-lore fallback | `dnd_ai.queries.knowledge.get_knowledge_view` |

**Location children** (`…/world/locations/{location_id}/children`; query `q` ≤ 200 characters, `limit` 1–100
default 25, `cursor`, `include_noncanon`, `include_archived`):

- The parent must pass the detail route's own test (in the caller's world and not denied in reference mode);
  otherwise the same 404 as the detail route.
- A listed place passes `/world/search`'s browse visibility. `include_noncanon` and `include_archived` are
  honoured only for a `canon.edit` holder that also holds `world.canon.read_private`, and are otherwise
  ignored.
- Without `q`: the visible direct children. With `q`: the visible places reachable from the parent through
  visible places only whose name or summary contains `q` (case-insensitive, `%` and `_` literal). Search
  never enters a hidden place, so nothing below one is reached through it (hidden-chain truncation). It
  follows at most 64 levels; a place deeper than that is not returned by search but stays reachable by
  navigation.
- Order `(lower(left(name, 200)), location_id)`, as in search, under the `world_location_children`
  keyset. Hidden places are removed in SQL before the page limit, so a page is never short because of
  them. A cursor only positions within the current filtered set.
- Each item: `location_id`, `name`, `location_type_code`, `summary`, `canon_status`, `lifecycle_status`
  and `path` (the visible places between the parent and the item, top to bottom; empty for a direct
  child). The response is `{items[], next_cursor}`: no totals, no child counts and no "has children" flag.
  A dungeon's areas are its children; an area's structural children stay on `/dungeon-areas/{id}`.

Existing detail routes **reused** for their categories:
`GET /campaigns/{id}/characters/{id}` (+`/inventory`) (deny-hardened),
`GET /campaigns/{id}/organizations/{id}` (deny-hardened),
`GET /campaigns/{id}/relationships/{id}`,
`GET /campaigns/{id}/dungeon-areas/{id}` (deny-hardened). "Deny-hardened" =
gained the entity-targeted `campaign.view` deny check so list and detail
cannot disagree on which resources an audience may see; no other behavior
of these routes changed.

All routes: `campaign.view` required; cookie-session or bearer auth
through the unified boundary; per-request reauthorization; no CSRF header,
no idempotency key, no `audit.change_log` row, no mutation; same-origin
`/api/*`.

### 10.3 Response DTOs

- **`WorldEntityCard`** (search item): `entity_id`, `category`
  (`location`|`character`|`organization`|`religion`|`item`|`event`),
  `entity_type_code`, `name`, `summary`. Uniform and non-sensitive by
  construction — denied records are filtered out entirely, not
  down-projected. `WorldEntitySearchResponse` = `{items[], next_cursor}`.
- **`RelationshipCard`**: `relationship_id`, `relationship_type_code`,
  `description`, `participant_entity_ids[]`. `RelationshipListResponse` =
  `{items[], next_cursor}`.
- **`LocationDetailResponse`**: `location_id`, `name`, `summary`,
  `location_type_code`, `parent_location_id` (null when the parent is
  denied to the caller), `breadcrumbs[]` (`{location_id, name,
  location_type_code}` root → parent, truncated at the first denied
  ancestor), `population`/`building_use`/`danger_level` (subtype fields,
  null when N/A), current `campaign.location_state` (`is_searched`,
  `is_destroyed`, `alarm_level`, `condition_notes` — null when no row).
- **`ReligionDetailResponse`**: `religion_id`, `name`, `summary`,
  `pantheon_structure`, `serving_organization_ids[]` (authorized only).
- **`ItemDetailResponse`**: `item_instance_id`, `name`, `summary`,
  `item_definition_id`, `origin_notes`, the route campaign's current
  `campaign.campaign_item_state` (`quantity`, `condition_percentage`,
  `charges_current`, `charges_maximum`, `is_equipped`, `is_destroyed` — null
  when the campaign has no row; no other campaign's row is read).
- **`EventDetailResponse`**: `event_id`, `name`, `summary`,
  `event_type_code`, `event_status_code`, `world_time_id`, `details`,
  `session_id`, `participants[]` (`{entity_id, role_code}` — each
  independently filtered), `locations[]` (`{location_id, role}` —
  filtered).
- **`KnowledgeListItemResponse`**: `knowledge_item_id`,
  `knowledge_type_code`, `statement` (viewer-safe: the party's/character's
  own `interpretation` when recorded, else canonical; canonical for a GM
  canonical view), `truth_status_code`/`sensitivity` (GM-only — null
  otherwise), `awareness_level`, `confidence`, `willing_to_share` (the
  same belief the `statement` and `scope` came from — never mixed across
  perspectives, nulls preserved; all null for a GM canonical view),
  `scope` (`party`|`character`|`public`|`canonical`),
  `discovery_world_time_id`,
  `source_event_id`, `source_interaction_id`, `subject_entity_id`
  (related-resource link). `KnowledgeListResponse` = `{items[],
  next_cursor}`.

Every response is a typed Pydantic model — no loosely-typed DB rows, no
generic entity DTO for detail.

### 10.4 Search / filter / pagination behavior

- **`/world/search`** query params: `category` (repeatable; omitted = all
  six), `q` (≤200 chars, case-insensitive substring over
  `core.entities.canonical_name` + `summary` — never `core.entity_names`
  aliases, some of which are themselves a disclosure), `limit` (1–100,
  default 25), `cursor`, `character_type` (`npc` or `player_character`; accepted only when `character` is
  the only `category`, otherwise a fixed 422; it narrows the type codes before paging and changes no
  visibility rule).
- **`/world/relationships`** params: `q` (over `description`), `type`
  (`world.relationship_types.code`), `related_entity_id`, `limit`,
  `cursor`.
- **`/knowledge`** params: `view` (default `known`), `character_id`,
  `party_id`, `q` (over the viewer-safe statement), `type`
  (`knowledge.knowledge_types.code`), `include_public`, `lifecycle`
  (`active`, `archived`, `all`), `publication` (`published`, `unpublished`),
  `limit`, `cursor`. `lifecycle` other than `active` and every `publication`
  value need the author-browse eligibility (baseline campaign `canon.edit`
  and `world.canon.read_private`) and are otherwise refused (403
  `archive_browse_forbidden` / `publication_browse_forbidden`); the response
  carries `archive_browse_available` and `publication_browse_available`.
  `publication=unpublished` with `lifecycle=archived|all` is a 422
  `publication_lifecycle_conflict`. See ENTITY_LIFECYCLE "Archive browsing"
  and "Publication filter".
- **Ordering** — deterministic and stable: entity search
  `(lower(left(canonical_name, 200)), entity_id)`; relationships
  `(relationship_id)`; statement-ordered knowledge views
  `(lower(left(statement, 200)), knowledge_item_id)`; `recent`
  `(world_time.sort_key DESC NULLS LAST, party_discovery_id)`. The 200
  **code-point** name/statement prefix is the actual sort key (computed in
  SQL, carried verbatim in the cursor): `(prefix, unique_id)` is still a
  strict total order, so keyset paging over it never skips or repeats a
  row. Records sharing a 200-code-point prefix are ordered by their stable
  id.
- **Cursor** (`dnd_ai.api.pagination`) — an **opaque, strictly-validated**
  base64url(JSON) token: `[version, keyset_name, [sort values]]`. Not
  signed (this app has no signing secret and does not need one): every
  decoded value is bound as a SQL parameter, never interpolated, and the
  keyset predicate only ever *narrows* an already-authorized,
  already-filtered result set. The embedded `keyset_name` binds a cursor
  to the endpoint family that issued it. The JSON is serialized
  `ensure_ascii=False`, so a non-ASCII sort-key code point costs its ≤4
  UTF-8 bytes (or 6 for a JSON-escaped control char) rather than a 12-byte
  `\uXXXX\uXXXX` surrogate pair; a 200-code-point prefix therefore encodes
  to ≲1.7 KB in the worst case, well under the decoder's 2 KB bound, for
  any script — **every server-issued `next_cursor` round-trips**, and
  `encode_cursor` raises rather than emit one that would not. A malformed
  / tampered / wrong-keyset / wrong-arity / over-long cursor → fixed
  **422 `invalid_cursor`**, non-disclosing (never echoes the value).
  A **Knowledge** cursor additionally identifies its whole request scope
  (P15-C21): its keyset name is `{base}:v2:{digest}` over the surface,
  campaign, `view`, `character_id`, `party_id`, `q`, `type`,
  `include_public`, `lifecycle` and `publication`
  (`dnd_ai.api.knowledge.knowledge_cursor_keyset`; no user or role). A
  well-formed cursor of either Knowledge family under another name,
  including every name from before P15-C21, is a fixed **400
  `cursor_filter_mismatch`** (`peek_cursor_keyset` reads the name without
  trusting it); the client restarts from the first page. A cursor of another
  endpoint family stays 422.
- **No total count** on any browse response (UI_DESIGN.md §9). A page
  reports only whether `next_cursor` is non-null (over-fetch `limit + 1`,
  presence of the extra row is the "has next page" signal).
- **Empty result** → `{items: [], next_cursor: null}` — identical for
  "authorized but nothing matches" and "no authorized perspective", never
  an existence hint.
- **Invalid filter value** (bad `category`, `view`, out-of-range `limit`)
  → FastAPI request validation, **422 `invalid_request`**.

### 10.5 Knowledge view semantics

| `view` | Source | Audience |
|---|---|---|
| `known` | `campaign.party_knowledge` (authorized party), `knowledge_type` **not** in the rumor set | the party's settled knowledge |
| `rumors` | `campaign.party_knowledge` (authorized party), `knowledge_type` **in** rumor/belief/misconception/theory/prophecy | the party's unsettled beliefs |
| `party_shared` | `campaign.party_knowledge` (authorized party), every row | the party's collective knowledge (union of the two above) |
| `character_private` | `knowledge.entity_knowledge` where `knower_entity_id` = the authorized character | that character's individual beliefs |
| `recent` | `knowledge.party_discoveries` for the authorized party and/or character, newest discovery-world-time first; every viewer-facing column (statement, scope, awareness/confidence/sharing) resolved through *that discovery owner's own* belief | the audience's discovery stream |
| `public` | `knowledge.public_knowledge` on the timeline | any `campaign.view` caller — **no perspective needed** |

The `known`/`rumors` split is grounded in the seeded
`knowledge.knowledge_types` vocabulary, not an invented flag.

**"Sources" is not a `view`.** The domain model has no standalone
provenance table — `learned_via_*`/`discovered_via_*` live on
`entity_knowledge`/`party_discoveries` themselves. Every list item carries
`source_event_id`/`source_interaction_id`/`discovery_world_time_id` where
authorized; the portal's "Sources" tab is a client-side presentation over
any view (most naturally `recent`).

**"Recently discovered" (`recent`)** is an ordered stream, not a
wall-clock window: newest visible discovery first, ordered by
`core.world_times.sort_key` of `discovered_at_world_time_id`, **NULLS
LAST**, with the immutable `party_discovery_id` as the tie-breaker.
Discoveries with no recorded world time sort after every dated one.

For a **non-GM** caller *every* viewer-facing column of a `recent` row —
`statement`, `scope`, `awareness_level`, `confidence`,
`willing_to_share` — is resolved through the **discovery owner's own**
belief: `campaign.party_knowledge` for a party-owned discovery,
`knowledge.entity_knowledge` for a character-owned one (`scope` `party` /
`character` accordingly). The statement falls back to the canonical text
only when that belief records no interpretation of its own (the identical
rule `character_private`/`party_shared`/the detail route apply); a `NULL`
in the owning belief's metadata is preserved, never borrowed from the
other perspective, so a card can never mix one belief's statement with
another's confidence, and it is stable whether or not the request also
carries the unrelated (authorized) perspective. The `q` substring match
runs against that same viewer-safe statement expression, so a
canonical-only search term cannot surface a distorted belief. A discovery
whose matching belief row does not exist at all is **omitted** — `recent`
never falls back to a bare canonical statement and never lists an item the
matching detail route would 404 on.

**GM (baseline `canon.edit`)** sees the canonical statement (`scope`
`canonical`) with **no** party/character belief metadata
(`awareness_level`/`confidence`/`willing_to_share` are `null`) — identical
to `known`/`rumors` canonical, which also carry `truth_status`/
`sensitivity`. A GM who wants one perspective's belief metadata queries
`party_shared`/`character_private` with that perspective. With no
perspective every discovery on the timeline is in scope; with one, only
that party's/character's. For `known`/`rumors` a GM with no perspective
sees `knowledge.knowledge_items` in the world; `party_shared`/
`character_private` still require the GM to supply an authorized
party/character perspective for their audience-specific records; without
one they carry only public knowledge (see §10.6). A non-GM never receives
`truth_status`/`sensitivity` unless a targeted `canon.edit` allow grants it
for that item.

### 10.6 Perspective resolution (Phase 13D §4)

- A caller-supplied `character_id`/`party_id` **never** grants access.
  `dnd_ai.api.access.resolve_party_perspective` (unchanged) re-proves, per
  request: the caller holds `character.view_knowledge` for `character_id`,
  `party_id` is associated with the campaign, and `character_id` is a
  **current** `campaign.party_memberships` member of `party_id` on the
  campaign's own timeline. Any failure → fixed non-disclosing 404 (not a
  silent downgrade).
- **Ambiguous multi-party membership** is handled deterministically by
  requiring the portal to name the `party_id` explicitly — it is never
  guessed from `character_id`. `/auth/session` now hands the portal the
  exact set it may choose from:
  `campaigns[].character_perspectives[].authorized_parties[]` — the
  parties each authorized character is a current member of, campaign-
  associated, recomputed every bootstrap. Parties/characters the user
  cannot select never appear.
- `character_private` needs only `character_id` (with
  `character.view_knowledge` held for it). `recent` accepts either or
  both. `public` needs neither.
- **Public knowledge is additive** (2026-10-06 correction — it was
  originally a mutually exclusive view, so a player with no perspective got
  an empty default `known` page despite public lore existing). Every view
  includes the timeline's `knowledge.public_knowledge` items that fit it,
  with or without a perspective; a perspective only adds its audience's
  records. `include_public=false` is the explicit opt-out and `view=public`
  the public-only filter. An item both public and audience-known is listed
  once, in the audience's own projection (party/character belief, or the
  canonical projection for a caller with ground truth) — the same
  precedence the detail route applies — resolved before `q` and the cursor.
  See `dnd_ai.queries.knowledge_browse`.
- The existing `GET .../knowledge/{id}` detail route is unchanged for its
  GM and `(character_id, party_id)` callers, and additionally: a non-GM
  who supplies **only** `character_id` and holds `character.view_knowledge`
  for it gets that character's own `entity_knowledge` belief
  (`knower_entity_id`); any caller gets the public-lore fallback
  (`allow_public`) for an item published in `knowledge.public_knowledge` —
  so `character_private` and `public` lists agree with detail.
- `GET /campaigns/{id}/characters/{id}` and `.../inventory` now reject an
  entity-targeted `campaign.view` deny for that `character_id` with the
  same fixed non-disclosing 404 the World Explorer search applies (§10.1),
  so a character hidden from `/world/search?category=character` can no
  longer be reopened by its retained URL. The per-character
  `character.view_*` tier is a separate, finer decision and is unchanged.

### 10.7 World Explorer category coverage

| UI_DESIGN.md §5.4 category | Covered by |
|---|---|
| locations and dungeons | `/world/search?category=location` (all `world.locations` kinds incl. dungeon/dungeon_area) + `/world/locations/{id}` + `/world/locations/{id}/children` (places below a place); dungeon-area *structural children* stay on `/dungeon-areas/{id}` |
| NPCs and player characters | `/world/search?category=character` (bare `character`, `npc`, `player_character`) + existing `/characters/{id}` (+`/inventory`), now honoring the entity-targeted `campaign.view` deny so list and detail agree |
| organizations, factions, governments, religions, cultures | `category=organization` (business/government/religious_organization/military_unit/political_faction) + `category=religion`; existing `/organizations/{id}` + `/world/religions/{id}`. ("cultures" — `world.cultures` was never built; no schema exists, so no endpoint — see §10.8.) |
| items and artifacts | `category=item` + `/world/items/{id}` |
| historical events | `category=event` + `/world/events/{id}` |
| relationships | `/world/relationships` + existing `/relationships/{id}` |
| approved lore and knowledge | the `/campaigns/{id}/knowledge` list (`view=public` for lore) + `/knowledge/{id}` |

### 10.8 Known intentional limitations

1. **Relationship edges *are* hidden by participant visibility** (corrected
   — §10.12 Issue 1). A `/world/relationships` list card, and the
   `/relationships/{id}` detail, are returned only when the caller can
   independently discover **every** participant; a relationship with any
   inaccessible participant is suppressed whole, never returned with an id
   redacted. The remaining limitation is narrower: a relationship
   participant of an entity type the World Explorer does not browse (a
   quest, a knowledge item) makes the relationship un-listable even if the
   caller could reach that entity through another screen — the
   discoverability check is World-Explorer-scoped. In practice
   `world.relationships` connect characters / organizations / locations /
   religions / items, all browsable.
2. **No `cultures` endpoint.** UI_DESIGN.md §5.4 lists "cultures" but no
   `world.cultures` table (or any culture concept) exists in the schema.
   Not built — deriving one would be new domain vocabulary ahead of the
   phase that needs it.
3. **Archived entities are not filtered** from World Explorer lists —
   consistent with "mirror existing detail endpoints" (the reused detail
   queries do not filter `core.entities.archived_at` either). If the
   product wants archived records hidden from browse, that is a
   cross-cutting change to every world read, tracked separately.
4. **Item detail carries state only, not ownership/inventory** (who
   currently holds it). That needs its own audience design (§9.3) and no
   §5.4 bullet requires it for the MVP.
5. **`recent` requires a recorded belief row.** A discovery is listed only
   when the discovery owner (party or character) has a matching
   `campaign.party_knowledge` / `knowledge.entity_knowledge` row; the
   statement shown is that belief's interpretation (or the canonical text
   it points at when the belief records no distortion). A discovery with
   no belief row is omitted rather than shown with a bare canonical
   fallback — this keeps `recent` in agreement with the detail route but
   means a discovery event that was never followed by a belief update does
   not appear in the stream. (Earlier revisions of this workstream leaked
   the canonical statement here for a character-only perspective — fixed.)
6. **`/world/search` `q`** matches `canonical_name` + `summary` only, not
   `core.entity_names` aliases (secret/mistaken alias types would be a
   disclosure risk).
7. **Session detail's participants/locations/state-change sections**
   (§9.4) remain deferred — untouched by this workstream.


### 11.1 Related-resource identifier disclosure

**Relationships.** `list_world_relationships` and `get_relationship_view`
returned a relationship and its `participant_entity_ids` regardless of
whether the caller could discover each participant. Now a relationship is
returned only when **every** participant is independently discoverable
under the World Explorer's own rules — the shared
`dnd_ai.queries.world_explorer._entity_discoverable_expr` /
`discoverable_entity_ids`, identical to what `search_world_entities`
applies (browsable type in the caller's world, not `campaign.view`-denied,
characters gated by the discover tiers, events timeline-scoped with the
draft/voided split). Any inaccessible participant — including a
cross-world/wrong-timeline event or an entity of a non-browsable type —
suppresses the **whole** relationship: absent from the list (filtered in
SQL *before* `LIMIT`, so keyset pagination stays exact), and the same fixed
non-disclosing 404 a nonexistent id gives on the detail route. List and
detail apply the one rule and agree. `world.relationships` has no
`security.resource_grants` target column, so suppression is entirely
participant-driven; campaign and timeline scoping are unchanged.

**Knowledge related ids.** `KnowledgeListItemResponse.subject_entity_id` /
`source_event_id` / `source_interaction_id` were returned without proving
the referenced resource is independently visible. Now
(`dnd_ai.api.knowledge._resolve_related_id_redaction`, applied to the list
response — the detail DTO exposes none of these): `subject_entity_id` and
`source_event_id` are returned only when discoverable under the same World
Explorer rule; `source_interaction_id` only when the interaction is on the
caller's own campaign timeline (interactions have no browse/detail
endpoint and no resource-grant target — and the schema's own
`enforce_party_discovery_source_world` /
`enforce_entity_knowledge_source_world` triggers already guarantee any
interaction a belief/discovery references is timeline-co-located, so this
check is a defensive floor rather than a case that can otherwise arise). A
redacted id is `null`; the knowledge item itself stays visible with its
own content. The DTO docstrings previously implied these ids were safe to
return because a caller "re-authorizes them later" — corrected: returning
the id is itself the disclosure.

*Phase 15 follow-up (subject forward links).* The list and the detail now
both return an optional `subject` summary (id, name, category, entity type)
for display and navigation, under one decision
(`dnd_ai.api.knowledge.resolve_subject_summaries`): a World subject must be
discoverable as above; a quest subject — previously always redacted, as a
non-browsable type — is returned when the quest detail route would show it
to the same audience (no per-quest deny, lifecycle-visible, tracked on the
timeline for the caller's authorized party or campaign-wide; any party for
a GM). The list's `subject_entity_id` now equals `subject.entity_id`, so it
too names an authorized quest. Anything else is `null`, indistinguishable
from no subject. See docs/reference/portal-behavior.md §5.6.

### 11.2 Bootstrap advertised unusable party perspectives

`get_session_bootstrap` attached a character's current party memberships
to `authorized_parties` for every character with *any* relationship
capability. `resolve_party_perspective` additionally requires
`character.view_knowledge` for the character, so a discover-only character
was advertised with parties the resolver then rejected with a 404. Now
`authorized_parties` is populated only for characters the user holds
`character.view_knowledge` for (`access.has_capability("character.
view_knowledge", character_id=...)` — the resolver's own gate); every other
character still appears in `character_perspectives` with
`authorized_parties = ()`. Re-resolved every request, so a revoked
capability or relationship takes effect on the next bootstrap. No
authorization state was added to the browser-session row.

### 11.3 Malformed typed cursor values now return 422, not 500

Endpoint code converted decoded cursor components with bare `uuid.UUID(...)`
/ `int(...)`, so a structurally valid opaque cursor carrying a non-UUID
string, a non-integer, a `null` where a value is required, or a shape for
the wrong view/category raised `ValueError` -> 500. Added
`dnd_ai.api.pagination.decode_typed_cursor(raw, *, keyset, fields)`: it
runs `decode_cursor` (unchanged — opaque envelope, keyset, arity, scalar
types, size bound, Unicode-safe byte length) and then validates/converts
each component against the calling endpoint's declared schema
(`"str"` / `"int_or_none"` / `"uuid"`; `bool` rejected as an int). Every
structural or type error raises the existing `InvalidCursorError` -> fixed
**422 `invalid_cursor`**, never echoing the value. The three browse
endpoints (`/world/search` `("str","uuid")`, `/world/relationships`
`("uuid",)`, `/knowledge` `("int_or_none","uuid")` for `recent` else
`("str","uuid")`) use it. Valid cursors, ordering, the opaque format, and
the encoded/decoded size limits are unchanged; pagination never silently
restarts from page one.

### 11.4 Knowledge item visibility separated from `canon.edit` field visibility

`GET /campaigns/{id}/knowledge` folded `campaign.view` **and** `canon.edit`
targeted denies into one `denied_item_ids` exclusion set, so a targeted
`canon.edit` deny made an item vanish from **every** caller's list —
including a player with no `canon.edit` at all whose party legitimately
believes the item — and disagreed with the detail route, which only ever
404s on a `campaign.view` deny. Now two independent decisions, matching the
detail route and `AccessContext.has_capability`'s own precedence:

- **item visibility** = `campaign.view` (a targeted deny -> item removed
  from list and detail, identically);
- **ground-truth-field visibility** = `canon.edit`, resolved **per item**
  by `dnd_ai.queries.knowledge_browse._GROUND_TRUTH_EXPR` (baseline
  `canon.edit` OR a targeted `canon.edit` allow for that item, and never a
  targeted `canon.edit` deny). A `canon.edit` deny only nulls that item's
  `truth_status`/`sensitivity` and, where a view would show the canonical
  statement (`known`/`rumors` canonical, `recent`), drops it back to the
  belief projection; it never removes an otherwise-visible item. A
  targeted `canon.edit` allow reveals only its own item's canonical view,
  never campaign-wide authority. `public`/`known`/`rumors`/`party_shared`/
  `character_private`/`recent` keep their established audience semantics;
  list and detail agree. `_row_to_item` reads a per-row
  `caller_sees_ground_truth` column instead of one global `gm` flag.


## Character detail tiers (P03-A A4)

`GET /campaigns/{campaign_id}/characters/{character_id}` answers `CharacterResponse | PublicCharacterResponse`.

- **Tiers:** none (404) < `public_profile` < `summary` < `full`. `CharacterResponse` gains `view_tier` (`summary` or `full`) and `public_profile` (the latest release of this campaign for a reader who may read it, else `null`); `sections` gains `public_profile`.
- **`PublicCharacterResponse`:** `view_tier: "public_profile"`, `character_id`, `name` (canonical), `character_kind`, `sections`, `public_profile`. It never carries `authoring`, canon or lifecycle status, the live `species_code` or `size_category`, hit points, death saves, exhaustion, location, `active_encounter_id`, conditions or resources.
- **`public_profile`:** `summary`, `appearance`, `background` (the release's own text, `null` when absent; never the canonical summary, the draft or legacy text), `species` and `size` (`{code, label}` or `null`, from the snapshot). No release id, version, time, releaser, note, origin, draft version, species id or entity row version is returned.
- **Sections at the public tier:** `details` and `public_profile` true, `sheet` and `relationships` false, `inventory` and `parties` as their own endpoints decide.
- **Portal consumption (P15-C01-S01-T01):** the portal reads the answer as one of three recognized shapes. The public tier is rebuilt from exactly the keys above, so a key the contract does not define never reaches a component, and it renders only the released `summary`, `appearance`, `background`, `species.label` and `size.label` (a null field is omitted, with no fallback value and no explanation of what was withheld). Summary and full render as before, plus a separately headed, read-only "Public profile" panel when `sections.public_profile` is true and `public_profile` is non-null. A summary/full answer whose section is false or whose profile is null shows nothing about a public profile, because a deny and an unreleased profile are indistinguishable by design. An unknown `view_tier`, a public tier without its `public_profile` object, or a body that is neither tiered nor a recognized pre-tier body is refused as a read error. A body without `view_tier` is read as summary/full only when it is the recognized pre-tier shape: `character_id`, `name`, a known `character_kind`, `species_code` and `size_category` as text, `conditions` and `resources` each present as an array or `null`, and no `public_profile` key. A summary-tier body must carry none of the live fields the server nulls for that tier (hit points, death saves, exhaustion, location, encounter, conditions, resources); one that does is contradictory and is refused. The editors' workspace and the NPC runtime panel recognize the answer by the same rules (there is no separate permissive reader): an unrecognized answer shows "unavailable" with no character content, and the runtime panel offers its controls only for a full-tier or recognized pre-tier answer, never for a public-tier, summary-tier or unrecognized one. Every new answer replaces the previous one; the portal infers a tier from nothing but the latest response.

## Source and deferred work

The original audit, implementation file list, fixture creation, and execution evidence are
available in [delivery history](../delivery/history.md). Remaining read-surface limitations
must be checked against the current route/query and tracked in [BACKLOG](../delivery/work-register.md),
not inferred from the earlier audit's unresolved-gaps section.
