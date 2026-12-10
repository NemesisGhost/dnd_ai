# P15-C20-S01 plan: controllers adjust their character's hit points and temporary hit points

**Status (2026-12-10, later): S01 implemented and independently reviewed, PASS WITH VERIFICATION LIMITS (§10.11). C20's delivery structure, S02, S03 and the single C20 PR are governed by the [C20 checkpoint plan](p15-c20-controller-mechanics-plan.md); there is no S01-only PR (§10.12).** This plan remains the authority for S01's contracts (§3), acceptance cases (§6) and evidence (§10). Earlier status (2026-12-10): Planned (Opus); ready for Sonnet. T01 is first. No owner decision blocks any task. Routine choices in §4.2 may be overridden by the owner before the task that uses them starts.

**Baseline:** `phase15/completion` at `452aca8f0f23e611e90afcca4687bacd907cdb17`, the C19 merge (PR #89), equal to `origin/phase15/completion` and `origin/main`. Migration head: `164_retire_timeline_mech_state`. Untracked and preserved: `.g4-live-ids.json`. The merge and its CI are recorded in [C19 plan §10.21](p15-c19-item-state-cutover-plan.md#1021-merge-verification-and-bookkeeping-opus-2026-12-10).

**Register rows:** [P15-C20](work-register.md#p15-c20), [S01](work-register.md#p15-c20-s01), [S01-T01](work-register.md#p15-c20-s01-t01), [S01-T02](work-register.md#p15-c20-s01-t02), [S01-T03](work-register.md#p15-c20-s01-t03). Downstream: [actor-b](work-register.md#actor-b). Siblings planned separately: [S02](work-register.md#p15-c20-s02), [S03](work-register.md#p15-c20-s03).

**Governing sources:**
- [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md): §2.4 (clock and assignment kinds), §2.5 (capability routing), **§2.5a (OD-3 allow-list and bounds)**, §2.8 (controller-operation lock order and named intents), §2.9 (revocation and denies), §3.1 and §3.3 (campaign-keyed state, attribution), A-1 (§4.9), A-2 (§4.10) and **§4.11 (material timeline history)**.
- The [C11 plans](p15-c11-s01-assignment-storage-plan.md) (assignment storage and resolver) and the [C12 plan](p15-c12-s01-controller-profile-plan.md) §2.5–§2.7 (the controller lock prefix and fresh re-judgement this slice reuses).
- The [C16 plan](p15-c16-origin-aware-event-visibility-plan.md) §3.3–§3.6 (effect classes, attribution, correction gate) and the [C17 plan](p15-c17-character-core-cutover-plan.md) §3 (campaign-keyed HP).
- [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification), [test grading](test-grading.md), [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md) (lookups, migrations, comments, grants, §34), [ACCESS_CONTROL](../api/ACCESS_CONTROL.md) and the [operation catalog](../api/operations.md).

## 1. Outcome, selection and boundaries

### 1.1 Why S01 is next

The register's current execution sequence (2026-12-09) plans C20-S01 and C20-S02 now and puts routine C20-S03 after the C19 merge. S01's prerequisite, [g1-live](work-register.md#g1-live), is met (PASS with verification limits, C17 §10.18–§10.19). S02's prerequisite (the C18 merge) is also met, and S03's (the C19 merge) became met with PR #89. S01 stays first because it is first in the order, and because it builds the controller-operation scope, allow-list and read affordance that S02 and S03 then extend rather than rebuild. The C19 merge does not change that order.

### 1.2 User outcome

A player who controls a character in a campaign (a live, in-effect primary or co-controller assignment, ADR 0021 §2.4–§2.5) can, from that character's page in that campaign:
- apply damage or healing to the character's current hit points, bounded to `0..maximum`;
- set or clear the character's temporary hit points.

The change affects only that campaign's state, is recorded as an event attributed to that campaign and to the player, and is refused once control is revoked, ended or denied. The GM keeps every existing authority and gains a canonical command for temporary hit points, which no client could set until now.

### 1.3 Exact scope

| In S01 | Not in S01 |
|---|---|
| Two named controller intents: `controller_adjust_hit_points` and `controller_set_temporary_hit_points` | Maximum hit points, builds, death saves, exhaustion, initiative, transformation |
| The closed `CONTROLLER_OPERATIONS` allow-list with S01's two codes, and the controller-operation lock scope of ADR §2.8 | Resources and conditions (S02), equipment and attunement (S03) |
| The canonical `set_temporary_hit_points` command and route (`canon.edit`), sharing one internal implementation with the controller intent | Death, revival, unconsciousness or any condition applied at 0 HP (P16 material history, ADR §4.11) |
| Revision 165: the `temporary_hit_points_set` event type and the `temporary_hit_points` effect component, classed `campaign_mechanical` | Automatic absorption of damage by temporary hit points (§4.2 R3) |
| Correction support for a temporary-hit-points effect (GM only) | Encounter HP, combat turns and combat sync (never a controller operation, ADR §2.5a) |
| A server-resolved `controller_operations` list on the character read | Foundry access to the new routes (§4.2 R6) |
| A portal control on the character's Current state panel | Canonization, historical replay, shared-material conflict handling or any P16 dependency |

The existing canonical `adjust_hit_points` command and route keep their `canon.edit` requirement, their Foundry scope and their behavior unchanged. They are never widened, given a capability parameter or reached with a controller scope (ADR §2.8).

### 1.4 Architecture boundary (ADR 0021 §4.11)

- Ordinary HP damage and healing and temporary HP are campaign-local. Two campaigns on one timeline may hold different values, at the same or different world times, and that is never a conflict. Nothing in S01 reads another campaign's state or enters shared-history conflict evaluation.
- HP reaching 0 is a number, not a death. S01 writes no condition, death-save or lifecycle change at 0 and offers no revival. Those are material changes for the Phase 16 consistency contract.
- Legal ownership and possession are untouched; C19's corrected item behavior is unchanged.
- No retired legacy storage is read or recreated (A-1, A-2). No activation, drill or recovery gate applies (A-2).

## 2. Inventory at the baseline

### 2.1 State and writers

| Item | Current fact | Source |
|---|---|---|
| Storage | `campaign.campaign_character_state`, keyed `(campaign_id, character_id)`: `current_hit_points`, `maximum_hit_points`, `temporary_hit_points` (`core.nonnegative_integer`, default 0, no upper bound), `last_event_id` | `persistence/tables/campaign.py` |
| Starting state | `initialize_character_state` (GM, `canon.edit`) creates the row; `temporary_hit_points` starts at 0. There is no default row: a missing row is 409 `character_state_not_initialized` | `commands/character_builds.py`, `commands/character_state.py` |
| Current-HP writer, outside combat | `_adjust_hit_points_impl`: signed `delta`; locks the route campaign's row `FOR UPDATE`; `new = max(0, min(maximum, current + delta))`, a silent clamp; no change is a no-op (no event, no audit); event `hit_points_adjusted`; effect `current_hit_points`; `record_effect_attributions` for the route campaign | `commands/character_state.py` |
| Current-HP writer, combat | `_resolve_combat_turn_impl` writes `current_hit_points` for the encounter's campaign | `commands/encounters.py` |
| Temporary-HP writer | **None.** No command, route or correction writes `temporary_hit_points`, and no path consumes it when damage is taken | repository-wide search |
| Absolute HP assignment | None after initialization. Every HP change is a delta | as above |
| Maximum HP | Set only by initialization; never by a delta | as above |

### 2.2 Routes and clients

| Route | Authorization | Clients |
|---|---|---|
| `POST /campaigns/{id}/characters/{cid}/hit-points` (`adjust_hit_points`) | Campaign `canon.edit`; Foundry with `character_state_sync` | GM NPC runtime panel (`NpcRuntimePanel`), Foundry module |
| `POST …/state/initialize` | Campaign `canon.edit` | GM authoring |
| `GET` character read (`CharacterResponse`) | View tiers; full tier carries HP, maximum and temporary HP | Portal `CharacterPanels` (campaign world page and sheet route), `CharacterSheetPage` |

The canonical HP route takes a caller-supplied `world_time_id`, an optional `session_id` and `details`, an optional `Idempotency-Key`, writes one `audit.change_log` row when something changed, and finishes with `plan.finalize`.

### 2.3 Control and authorization

- `CONTROL_ASSIGNMENT_CAPABILITIES` (`domain/access.py`) gives primary and co-controllers the same set, including `character.edit_mechanical_state` and `character.control`, which have **no consumer** yet. `tests/unit/test_control_assignment_matrix.py` pins both as reserved for later checkpoints.
- `AccessContext.control_assignments` holds the caller's in-effect assignments by character, judged at one clock (`control_clock_key`, a sort key, `None` without a clock). Legacy relationship rows, roles and resource-grant `allow` rows never confer an assignment capability.
- `character.edit_mechanical_state` is a `character_id` resource-grant target, so a `deny` on the character is possible today; an `allow` is possible too and must confer nothing here.
- C12's `lock_controller_profile_scope` (`commands/player_profiles.py`) is the working precedent for ADR §2.8: `lock_campaign_actor_prefix` (no capability), the character's entity `FOR SHARE`, the caller's live assignment rows `FOR SHARE`, a **fresh** `resolve_access_context`, the rule judged on it and registered as an `AuthorizationPlan` requirement, then the lifecycle check. Its refusal shape: whole-character deny → 404; reader without the right → 403; otherwise 404.
- `lock_operation_scope` raises unless the capability is `canon.edit`, so it cannot serve a controller.

### 2.4 Events, effects, corrections

- The effect registry (`campaign.effect_component_classes`, revision 159) is a foreign-key target of `narrative.event_effects.target_component`. A new component needs a registry row before any effect can use it.
- Correction (`commands/event_corrections.py`) reverses a `current_hit_points` effect when the state row's `last_event_id` is the event and the value still equals its `new_value`. Any component outside `REVERSIBLE_COMPONENTS` is assessed `unsupported` (not reversible, no failure). Correction is GM-only.
- Reads in another campaign do not disclose a `campaign_mechanical` effect attributed elsewhere (C16).

### 2.5 Findings

| ID | Finding | Effect on the plan |
|---|---|---|
| F-1 | No canonical temporary-HP command exists, yet ADR §2.8 requires every controller intent to call the internal function the canonical command uses | T01 adds the canonical command first |
| F-2 | No supported rule consumes temporary HP on damage, in combat or outside it | No absorption in S01 (R3) |
| F-3 | The canonical HP route takes no controller-style locks; it relies on its route dependency and `plan.finalize` | The controller path takes ADR §2.8's locks; the canonical path is unchanged. The two meet only on the state row `FOR UPDATE`, so no lock cycle arises (controller: entity share then state row; revocation: entity update, no state row; GM: state row only) |
| F-4 | `AccessContext` carries the judged clock's sort key, not its world time | The command resolves the clock once and refuses if it no longer matches (§3.4) |
| F-5 | The portal has no controller-facing play control; the character read tells the client nothing about controller rights | T02 adds a server-resolved affordance; T03 consumes it |

## 3. Contracts

### 3.1 Allow-list and rule (T02)

- A new domain module (`domain/controller_operations.py`) owns `CONTROLLER_OPERATIONS: Final[frozenset[str]] = frozenset({"adjust_hit_points", "set_temporary_hit_points"})`. S02 and S03 extend this set in their own tasks; nothing else may.
- **The rule**, judged on one `AccessContext`, for `(character_id, operation_code)`:
  1. a whole-character `campaign.view` deny → the non-disclosing 404;
  2. the operation is in `CONTROLLER_OPERATIONS`, **and** the caller holds an in-effect assignment of the character whose matrix entry holds `character.edit_mechanical_state`, **and** no `deny` of `character.edit_mechanical_state` targets the character → allowed;
  3. otherwise, a caller who may still discover the character → 403 `controller_operation_denied`;
  4. otherwise → the non-disclosing 404.
- The rule reads only `control_assignments`, the matrix, the operation set and grant denies. A role, a legacy relationship row (any type), a revelation or a resource-grant `allow` confers nothing. `canon.edit` confers nothing on the controller route: a GM uses the canonical route.
- A deny of `character.edit_mechanical_state` blocks every controller mechanical operation on that character; it is the finest deny the grant model has (ADR §2.9 "operation-specific" maps to this capability). It does not affect reads, the profile edit, or the GM's canonical commands.
- The character read gains `controller_operations: list[str]` on the summary and full tiers (not the public tier): the codes in `CONTROLLER_OPERATIONS`, sorted, for which step 2 holds on the read's own context; `[]` otherwise. It discloses only the caller's own rights.

### 3.2 The controller-operation scope (T02, ADR §2.8)

`lock_controller_operation_scope(connection, *, campaign_id, character_id, actor_user_id, operation_code, plan) -> ControllerOperationScope(world_id, timeline_id, access)`, in a new `commands/_controller_operations.py`:

1. `lock_campaign_actor_prefix` (world `FOR SHARE`, role rows, membership, account, plan evidence, campaign `FOR KEY SHARE`, lifecycle checks);
2. the character's `core.entities` row `FOR SHARE`, refusing a character outside the campaign's world with the non-disclosing 404;
3. the caller's live assignment rows for the character in the route campaign `FOR SHARE`, ordered by id;
4. a fresh `resolve_access_context`, never one resolved before the waits;
5. the §3.1 rule on that context, raised on refusal and registered once as a named requirement of the request's `AuthorizationPlan`;
6. the canon-and-active lifecycle check C12 applies (a draft or archived character is refused as it is there).

The state row is locked afterwards, by the shared implementation, `FOR UPDATE`. `lock_controller_profile_scope` is not refactored in S01 (R8).

### 3.3 The intents

| Intent and route | Body | Effect |
|---|---|---|
| `controller_adjust_hit_points`: `POST /campaigns/{campaign_id}/characters/{character_id}/controller/hit-points` | `delta: int` in `-10000..10000` (`MAX_HIT_POINTS`); `session_id: uuid \| null`; `details: str \| null`, at most 1,000 characters | Calls `_adjust_hit_points_impl` unchanged: clamped to `0..maximum`; equal result is a no-op |
| `controller_set_temporary_hit_points`: `POST …/controller/temporary-hit-points` | `temporary_hit_points: int` in `0..10000`; `expected_temporary_hit_points: int` in `0..10000`, **required**; `session_id`, `details` as above | Calls `_set_temporary_hit_points_impl`; 0 clears |
| `set_temporary_hit_points` (canonical, T01): `POST /campaigns/{campaign_id}/characters/{character_id}/temporary-hit-points` | `world_time_id`; `temporary_hit_points`; `expected_temporary_hit_points` (required); `session_id`; `details` | Same implementation; `canon.edit`; OIDC only |

Responses: the HP intents return the canonical `AdjustHitPointsResponse` shape (`event_id`, `previous_hit_points`, `new_hit_points`, `changed`). Both temporary-HP routes return `event_id`, `previous_temporary_hit_points`, `new_temporary_hit_points`, `changed`. Unknown body fields are rejected (422). The controller body has no `world_time_id`, no maximum, no character other than the path's, and no other parameter.

### 3.4 World time and the request clock

A controller intent records its event at the route campaign's effective clock (`resolve_effective_clock` for the campaign's timeline, branch fallback included), resolved **once**, after the scope. If its sort key differs from `access.control_clock_key`, the clock moved between the authority decision and the write: refuse with 409 `stale_write` and write nothing; a retry judges afresh. With no effective clock, refuse with 409 `clock_required` (the existing code): an ongoing assignment still authorizes, but an event needs a world time. The caller never chooses the time, so a controller cannot place an event at an arbitrary point. A clock change committed after the final statement does not retract a committed write (the C12 R-D1 residual, documented, not tested).

### 3.5 Bounds and semantics

- **Adjustment, not assignment, for current HP.** Only signed deltas exist for current HP, matching every existing path. A heal past maximum caps at maximum; damage past zero stops at zero; the response reports the actual previous and new values, so the client can show what happened.
- **Absolute set for temporary HP**, as ADR §2.5a states ("set or clear"). No stacking or "keep the higher" rule is applied by the server; the controller sets the value the table agreed. 0 clears.
- **No absorption.** Damage through `controller_adjust_hit_points` changes current HP only; temporary HP is changed only by its own intent (R3). The portal says so (§3.10).
- **Maximum** is read, never written. Temporary HP has no relation to maximum beyond the shared `0..10000` bound.
- **Missing state:** 409 `character_state_not_initialized`, from the shared implementation, after authorization; nothing is created. The controller may already read the character's state, so naming the cause discloses nothing.
- **At 0 HP** nothing else happens (§1.4).

### 3.6 Concurrency

| Case | Result |
|---|---|
| Two HP deltas (controller and GM, or two controllers) at once | Serialized on the state row `FOR UPDATE`; both apply. Clamped deltas do not in general commute (for example, at 5 of 10, +8 then -8 ends at 2, while -8 then +8 ends at 8), so concurrent operations serialize and the result must match the actual valid serialization order; each event records its own previous and new values, which expose that order |
| Two temporary-HP sets from the same read | The first commits; the second's `expected_temporary_hit_points` no longer matches: 409 `stale_write`, nothing written |
| A temporary-HP set racing an HP delta | Independent: the compare is on the temporary value only, so an HP change never makes a temporary-HP set stale |
| Operation holding its locks, then revocation or replacement | The revocation waits on the entity row; the operation commits; the committed change remains history |
| Revocation committed first | The operation's fresh context has no assignment: refused (403 or 404 by §3.1), nothing written |
| Dated assignment ending at the clock | Not in effect at the judged clock: refused |
| Co-controller while the primary is revoked or replaced | Unaffected; still allowed (OD-2) |

### 3.7 Idempotency and replay

Each route accepts the optional `Idempotency-Key` with its own command name (`controller_adjust_hit_points`, `controller_set_temporary_hit_points`, `set_temporary_hit_points`) and the path character plus body as the fingerprint. On the controller routes the §3.1 rule is judged **before** the idempotency lookup, as C12 does, so a caller who lost control cannot replay a stored receipt; a replay then returns the stored receipt and writes nothing. A refusal (403, 404, 409) rolls back with its reservation, so the same key works after the cause is fixed. `plan.finalize` is the last statement on every path.

### 3.8 Events, attribution and audit

- Current HP: event `hit_points_adjusted`, effect `current_hit_points`, exactly as today. Temporary HP: event `temporary_hit_points_set` and effect `temporary_hit_points` (previous and new values), both from revision 165.
- Participants: the character, role `actor`, as today. `session_id`, when given, must belong to the route campaign (`validate_session_campaign`).
- `record_effect_attributions(event_id, campaign_id=route campaign, actor_user_id=caller)`: one `authorized_at_write` attribution per effect. The deferred authoring rule (revision 160) refuses a commit that lacks it.
- One `audit.change_log` row per call that changed something: table `campaign_character_state`, `entity_id` the character, `command_name` the intent's name, the caller as actor, no Foundry fields on the controller routes. A no-op writes neither event nor audit.
- Correction: a `temporary_hit_points` effect is reversible when the state row's `last_event_id` is the event and the value still equals `new_value`, mirroring `current_hit_points`. Correction stays `canon.edit` only; a controller cannot correct.

### 3.9 Disclosure

- A character the caller cannot discover, a whole-character deny, a character in another world and a nonexistent id all give the same 404 body as the character read.
- 403 `controller_operation_denied` only to a caller who can already discover the character.
- No refusal carries an HP value, a maximum, another campaign's state or the existence of another campaign's assignment. `stale_write` carries no current value; the client reads the character again.
- `controller_operations` lists only the caller's rights for that character in the route campaign.

### 3.10 Portal (T03)

In `CharacterPanels`' Current state panel (the campaign world page and the sheet route both render it), when the character read's `controller_operations` includes a code:

| Situation | Behavior |
|---|---|
| Offered | "Damage" and "Heal" with one positive amount field for `adjust_hit_points` (the client sends the signed delta); "Set temporary hit points" with a number field prefilled from the read for `set_temporary_hit_points`, sent with `expected_temporary_hit_points` equal to the value the page last read. A note that damage does not reduce temporary hit points automatically |
| Not offered | Nothing rendered; no disabled controls and no explanation of another player's rights |
| Pending | Controls busy; a second change is held until the character is read again (the `NpcRuntimePanel` rule), so no change is typed against stale numbers |
| Success | The character is read again; the new values show; a polite announcement states the actual result, including a clamp ("Hit points 0 of 30") |
| `stale_write` | "Temporary hit points changed since you last looked; the current value is shown." The page reads again; the typed value is kept for a deliberate resubmit |
| `controller_operation_denied` or 404 | "You no longer control this character here." The page reads again, and the controls disappear when the read no longer offers them |
| `character_state_not_initialized` | "This character has no starting hit points in this campaign yet; ask your GM." |
| `clock_required` | "This campaign has no current time yet; ask your GM." |
| Network failure or unresolved attempt | The existing `useAuthoringMutation` retry re-sends the same key and body; a confirmed refusal is not retried |

Validation mirrors the server bounds (whole numbers, `1..10000` for an amount, `0..10000` for temporary HP); the server remains authoritative. The control is keyboard-operable with labelled fields and the existing announcer. No new page, route or navigation entry.

### 3.11 Schema, documentation and registries, by task

| Task | Changes |
|---|---|
| T01 | Revision `165_temporary_hit_points_effect` (§5); `_set_temporary_hit_points_impl` and the canonical route; correction support; `docs/api/operations.md`, ACCESS_CONTROL (the canonical route), the effect-registry documentation and table inventory where they list components or event types; R01 route plans and manifest, world-gate registry and scenario route manifest |
| T02 | `domain/controller_operations.py`, `commands/_controller_operations.py`, the two intents and routes, `controller_operations` on the character read; ACCESS_CONTROL (new controller-operation section), `operations.md`; the route registries above; the reserved-capability pin updated for `character.edit_mechanical_state` only (`character.control` stays reserved) |
| T03 | Portal: `CharacterPanels` control, `types/character.ts`, API helper, tests; `docs/reference/portal-behavior.md` |

## 4. Decisions

### 4.1 Already decided (reused, not reopened)

OD-3 allow-list and bounds (ADR §2.5a); OD-2 co-controllers; OD-14 assignment kinds; §2.8 lock order and named intents; §4.11 campaign-local routine HP; A-1 and A-2; OD-C18-1 and C17's missing-state rule (no default row).

### 4.2 Routine choices (made here; the owner may override before the task that uses them)

| ID | Choice | Reason |
|---|---|---|
| R1 | Controller intents use the campaign's effective clock; no caller-supplied `world_time_id` | One request clock (ADR §2.4); a player cannot place events at arbitrary times |
| R2 | Current HP keeps the existing clamp rather than refusing out-of-range results | ADR bound "within `0..maximum`" is met by the shared implementation, which ADR §2.8 requires the intent to reuse |
| R3 | No automatic absorption of damage by temporary HP | No existing path does it; it is a rules interpretation for the rules engine (ADR 0023, Phase 19). Two explicit intents keep the stored result predictable |
| R4 | Temporary HP is an absolute set with a required compare value on the temporary value alone | "Set or clear" is absolute; comparing the value (not `last_event_id`) avoids false conflicts with concurrent HP deltas |
| R5 | The canonical `set_temporary_hit_points` command and route are added | ADR §2.8 requires a shared internal implementation; the GM must not have less authority than a controller |
| R6 | New routes are OIDC-only; no Foundry scope | No Foundry client calls them; a device surface is added with a consumer |
| R7 | `controller_operations` is a server-resolved read field | The portal never infers rights from roles or relationship labels |
| R8 | C12's profile scope is not refactored onto the new scope | Avoids changing reviewed lock code outside the slice |
| R9 | `details` bounded to 1,000 characters on controller routes | Player-supplied text gets an explicit bound; the canonical route is unchanged |

No genuine owner decision remains open for S01. Whether damage should consume temporary HP first is the one rules question; R3 records the default and the owner may reverse it before T02.

## 5. Revision 165

`165_temporary_hit_points_effect` (31 characters; `alembic_version.version_num` is `varchar(32)`), after `164_retire_timeline_mech_state`:
- **Upgrade:** insert `narrative.event_types` `temporary_hit_points_set` ("Temporary Hit Points Set", the next free sort order after `hit_points_adjusted`'s family; `ON CONFLICT (code) DO NOTHING`); insert the registry row `temporary_hit_points` → `campaign_mechanical` in `campaign.effect_component_classes`. Grants and comments follow revision 159's registry conventions; no table changes.
- **Downgrade:** refuse by name when an event of the type or an effect with the component exists; otherwise delete both rows.
- Pinned registry counts in tests (revision 159's 35 rows) are adapted with a test-grading line. Never edit a merged migration.

## 6. Tasks

Each task: Sonnet implements and records; Luna reviews (no separate plan-review round). T02 starts after T01's review; T03 after T02's review. One C20 PR follows later (§7.3). *(This per-task review flow is how S01 ran and stays as its history. Later C20 work reviews once per slice, with task-sized commits between: [checkpoint plan §1](p15-c20-controller-mechanics-plan.md#1-delivery-structure-owner-direction-2026-12-10).)*

### 6.1 <a id="c20-s01-t01"></a>T01: canonical temporary hit points

**Baseline:** the commit that adds record §10.1 (the planning correction). **Files:** revision 165; `commands/character_state.py` (`_set_temporary_hit_points_impl`, `TemporaryHitPointsStaleError` or the existing `StaleWriteError`); `api/character_state.py` (route); `commands/event_corrections.py`; the docs and registries in §3.11.

**Acceptance cases** (`tests/database/test_temporary_hit_points.py`, plus additions to `test_api_character_state.py` and the correction tests):

| ID | Case |
|---|---|
| H1 | GM sets 0 → 7: event `temporary_hit_points_set`, effect previous 0 / new 7, attribution to the route campaign, one audit row; current HP unchanged |
| H2 | Equal value: no event, no audit, `changed=false` |
| H3 | Wrong `expected_temporary_hit_points`: 409 `stale_write`; nothing written |
| H4 | No state row: 409 `character_state_not_initialized`; nothing written, key reusable |
| H5 | Bounds: 10,001, -1, a missing expected value or an unknown field → 422 |
| H6 | Two campaigns on one timeline: a set in A leaves B's value and reads unchanged |
| H7 | Without `canon.edit` → refused as the canonical HP route refuses; a Foundry principal → refused |
| H8 | Correction reverses H1 when nothing later changed the row; after a later HP delta the effect is not reversible (row's `last_event_id` moved) |
| H9 | Revision 165 upgrade, downgrade refusal with a typed event present, clean downgrade without one, `alembic check` |
| H10 | Idempotent replay returns the stored receipt and writes nothing |

**Probes:** (1) drop the compare from the implementation → H3 fails; (2) skip `record_effect_attributions` → H1 fails at commit; (3) remove `temporary_hit_points` from the correction's reversible set → H8 fails.

### 6.2 <a id="c20-s01-t02"></a>T02: controller HP intents

**Baseline:** T01's review record commit. **Files:** `domain/controller_operations.py`, `commands/_controller_operations.py`, `commands/controller_character_state.py`, `api/controller_character_state.py` (or the existing character-state router, kept separate from the canonical handlers), the character read, ACCESS_CONTROL, operations.md, the route registries, the reserved-capability unit pin.

**Acceptance cases** (`tests/database/test_controller_hit_points.py`, `test_controller_hit_points_races.py`, a unit structure test):

| ID | Case |
|---|---|
| C1 | Primary controller damages 30 → 22 and heals 22 → 30; heal past maximum caps; damage past 0 stops at 0 with no condition, death-save or lifecycle write |
| C2 | Co-controller has the same rights; revoking or replacing the primary leaves the co-controller allowed |
| C3 | Controller sets temporary HP with the right expected value; stale value → 409 `stale_write` |
| C4 | Event at the campaign's effective clock (and the inherited branch clock on a branch campaign); no clock → 409 `clock_required`; clock moved between decision and write → 409 `stale_write` (deterministic: patch the clock resolver in a focused test to return another sort key; no sleep) |
| C5 | Attribution `authorized_at_write` to the route campaign with the controller as authorizing user; audit `command_name` is the intent; event participant is the character |
| C6 | Cross-campaign: an assignment in A gives nothing in B on the same timeline (403 when B lets the caller discover the character, else 404); A's change is invisible in B's reads |
| C7 | Another actor: a controller of X acting on Y → 403/404 by visibility; a character in another world → 404 |
| C8 | No assignment, a revoked assignment, a dated assignment not in effect at the clock, a legacy `primary_controller` row, a resource-grant `allow` of `character.edit_mechanical_state`, and a GM with `canon.edit` → each refused (403 or 404 by §3.1); nothing written |
| C9 | A `deny` of `character.edit_mechanical_state` → 403; reads and the profile edit unaffected; a whole-character deny → 404 |
| C10 | Draft, archived or non-canon character → the C12 lifecycle refusal |
| C11 | Missing state → 409 `character_state_not_initialized` after authorization |
| C12 | Idempotent replay after revocation → refused, no receipt returned; replay while still in control → stored receipt, nothing written |
| C13 | Race, revocation first: revocation commits, then the operation → refused |
| C14 | Race, operation first: the operation holds its locks, revocation observed waiting on the entity row (pg_locks), operation commits, revocation then commits; the change remains |
| C15 | Race: controller delta and GM delta concurrently → both applied, final value is the clamped sum in serialization order |
| C16 | `controller_operations` on the read: both codes for a controller; `[]` for a GM, a viewer, a revoked controller, under an edit deny; absent from the public tier |
| C17 | Structure: `CONTROLLER_OPERATIONS` is exactly the two codes; controller modules never call `lock_operation_scope`, the canonical public wrappers or `require_campaign_capability("canon.edit")`; canonical routes still require `canon.edit` (unchanged pins pass) |
| C18 | Body bounds and unknown fields → 422; Foundry principal → refused |

**Probes:** (1) drop the assignment-row `FOR SHARE` → C14's observed wait disappears; (2) judge the rule on the pre-lock context instead of the fresh one → C13 fails; (3) accept a resource-grant `allow` in the rule → C8 fails; (4) move the rule after the idempotency lookup → C12 fails.

### 6.3 <a id="c20-s01-t03"></a>T03: portal control

**Baseline:** T02's review record commit. **Files:** the `CharacterPanels` Current state section (or a new `ControllerHitPointsSection` component it renders), `types/character.ts`, an API helper, component tests, `portal-behavior.md`.

**Acceptance cases** (vitest, PowerShell from a `C:\` path):

| ID | Case |
|---|---|
| P1 | Offered only when the read lists the code; nothing rendered for `[]` or the public tier |
| P2 | Damage 8 sends `delta: -8` to the controller route; Heal 5 sends `delta: 5`; the success announcement states the server's new value, including a clamp |
| P3 | Temporary HP sends the value and `expected_temporary_hit_points` from the last read |
| P4 | `stale_write`: message shown, character re-read, typed value kept |
| P5 | 403 and 404: message shown, character re-read, controls gone when the read drops the code |
| P6 | `character_state_not_initialized` and `clock_required` messages |
| P7 | Busy while pending and until the re-read completes; a second change is held |
| P8 | Unresolved network attempt retried with the same key and body; a confirmed refusal is not retried |
| P9 | Field validation and accessible names; keyboard submission |

**Probe:** render the control when `controller_operations` is `[]` → P1 fails.

## 7. Testing, review and checkpoint

### 7.1 Per task (DEVELOPMENT §11.3)

- The task's new files and the existing files it adapts or names; `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`; `alembic check` on a throwaway database for T01; the documentation checker and `git diff --check`; portal vitest, lint and build for T03.
- Probes restored byte-identically, each with its hash recorded.
- Races observe the wait; never sleep.
- No local full suite, broad reruns or harness work. One recorded rerun for an apparent intermittent failure; failures and reruns recorded separately.
- Multi-campaign fixtures pin each campaign's ruleset version explicitly.

### 7.2 Review gates

*(S01 history; later slices follow the [checkpoint plan's slice review](p15-c20-controller-mechanics-plan.md#92-luna-slice-review-prompt-once-per-slice-again-for-a-correction).)* Luna reviews each task at its records head: ancestry, scope (only the planned files; canonical routes unchanged), the contract in §3, policy (A-1, A-2, §4.11: no P16 behavior, no other-campaign read), the tests and at least one probe rerun. Verdict recorded as a dated §10 subsection with the register row updated. T03's review also covers the combined slice.

### 7.3 Checkpoint

*(Superseded 2026-12-10 by the [C20 checkpoint PR gate](p15-c20-controller-mechanics-plan.md#5-checkpoint-pr-gate): one C20 PR covering S01–S03, opened only after every slice is independently reviewed; §10.12.)* S01 is one slice of the C20 PR. ~~The PR may open once S01 is reviewed (register: "the PR can start with G1");~~ it merges only after every included slice is independently reviewed, the acceptance cases pass, and CI passes on the exact final head, with the checks CI omits (documentation checker, PR-range `git diff --check`, `uv lock --check`) recorded. ~~The owner decides whether S02 and S03 join the same PR.~~ Merge is not acceptance: [actor-b](work-register.md#actor-b) records the shipped allow-list, intents, isolation and revocation separately, and browser, accessibility and persona checks keep their own gates. No activation or drill (A-2).

## 8. Stop conditions (every task)

- HEAD, origin or the worktree differs from the task's baseline, or another writer is active.
- A change appears necessary to a canonical command's authorization, a merged migration, C19 item behavior, the encounter path, or C12's profile scope.
- The work would need another campaign's state, a legacy table, a default state row, a death or condition write at 0 HP, or any P16 material-history behavior.
- A lock order other than §3.2 appears necessary, or a race test can only pass with a sleep.
- An acceptance case can pass only by weakening a production assertion, or a test outside the task fails twice.
- Any operation against a non-test database would be needed.

## 9. Prompts

### 9.1 Sonnet implementation prompt (run once per task)

> You are implementing **P15-C20-S01-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md` and `docs/delivery/p15-c20-s01-hit-points-plan.md` (§1–§5, your §6 subsection, §7, §8 and every §10 record so far). Also read ADR 0021 §2.4, §2.5, §2.5a, §2.8, §2.9, §3.3, §4.9–§4.11, the C12 plan §2.5–§2.7, and the C16 plan §3.3–§3.6.
>
> **Gate.**
> - **Baseline:** the commit named in your §6 subsection. HEAD must equal it and `origin/phase15/completion`, and the worktree must be clean apart from preserved untracked files such as `.g4-live-ids.json`. Otherwise stop.
> - Check `git log` and running processes for another active writer before starting and before each commit. Never run `uv run --python X` in the main checkout.
>
> **Implement your §6 task exactly as planned.**
> - **Scope:** only the files and behavior your subsection and §3.11 name. The canonical `adjust_hit_points` command and route, C12's profile scope, encounters, items and every merged migration stay unchanged. No maximum, death, condition, resource, equipment, Foundry or P16 behavior.
> - **Data:** A-1 and A-2. No legacy table, fallback, default row or implicit creation. Tests run only on per-session or throwaway databases. Never touch the development database, the owner's servers (8000/5173), port 5433's project or any other database, and never run a migration, reset or restore against them.
> - **Tests:** implement every acceptance case and probe in your subsection. Restore each probed file byte-identically and record its hash. Make only necessary adaptations, each with a test-grading line. Races observe the wait; never sleep. Run §7.1's checks. No local full suite, broad reruns or harness work.
> - **Commits:** an implementation commit and a records commit, each pushed to `origin/phase15/completion`, ending with the co-author line. Never open a PR or merge. In the records commit, add a dated §10 subsection: baseline and implementation SHAs; every command with pass and fail counts; probes and hashes; failures and reruns kept separate; adaptations; deviations; open items. Set the task's register row to "⟨task⟩ ready for Luna".
>
> Stop on any §8 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items.

### 9.2 Luna review prompt (run once per task; T03's review also covers the combined slice)

> Review **P15-C20-S01-⟨task⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the records HEAD Sonnet reported. Read `docs/delivery/p15-c20-s01-hit-points-plan.md` (§1–§8 and the §10 records), ADR 0021 §2.4–§2.9, §3.3 and §4.11, the C12 plan §2.5–§2.7 and DEVELOPMENT §11.3.
>
> 1. **Ancestry.** Baseline → implementation → records; clean worktree apart from preserved untracked files; HEAD equals origin; no concurrent writer.
> 2. **Scope.** Only the planned files changed; canonical HP route, C12 scope, encounters, items and merged migrations unchanged.
> 3. **Contract.** T01: compare-on-value, attribution, correction, revision 165 round trip. T02: the §3.1 rule reads only assignments, matrix, allow-list and denies; §3.2 lock order with a fresh context; clock rule; pre-lookup authorization; cross-campaign and another-actor refusals; non-disclosure. T03: offered only from the read; stale, refusal and retry behavior; accessibility basics.
> 4. **Policy.** A-1, A-2 and §4.11: no other-campaign read, no P16 behavior, no operation on any non-test database.
> 5. **Tests.** Run the task's files and the existing files it names. Judge each adaptation against the rubric. Rerun at least one probe yourself.
>
> Record a verdict (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED, with scored findings) as a dated §10 subsection, update the register row, and commit and push the record. Do not fix code, open a PR, merge, reset or touch any non-test database.

## 10. Records

### 10.1 Planning commit and its message correction (Opus, 2026-12-10)

The planning commit is `ede20a75bddf1dc3673f2ab9d07532cacaf304a6` (parent `452aca8f0f23e611e90afcca4687bacd907cdb17`). It adds this plan, records the C19 merge in [C19 plan §10.21](p15-c19-item-state-cutover-plan.md#1021-merge-verification-and-bookkeeping-opus-2026-12-10) and updates the register. Its commit message is wrong: a stale message file from the C19 planning commit (`1e2354cf`) was reused, so it describes the C18 merge, amendment A-2 and the C19 plan. The content is as stated here. The pushed history is not rewritten. **T01's baseline is the commit that adds this record**, not `ede20a75`.

### 10.2 T01 implementation record (Sonnet, 2026-12-10)

**Ready for Luna. Not reviewed, accepted, merged or activated.**

**SHAs.** Baseline (the §10.1 record commit, equal to `origin/phase15/completion` at the start): `79db89d620de2a5190296fc54b6af91c791f8b35`. Implementation: `693c8a11a40eeee26ce1f6a4768974585e72d50d` (pushed). The records commit is the one that adds this section; its SHA is in the handoff report because a commit cannot name itself. Pushed history was not rewritten, and the §10.1 correction stands. No other writer or test process was running at the start or before either commit.

**Migration head.** Verified from the files before work began: `164_retire_timeline_mech_state` (file `164_retire_timeline_mech_state.py`, `down_revision` `163_item_ownership_event_type`). The new revision is `165_temporary_hit_points_effect` (30 characters, within `varchar(32)`). It is a new file; no merged migration changed.

**Implemented.**
- `_set_temporary_hit_points_impl` and `set_temporary_hit_points` in `commands/character_state.py`. The value is `0..10000`. The state row is locked `FOR UPDATE`. A missing row is 409 `character_state_not_initialized` and no row is created. The expected value is compared under the lock, before the no-op test, and a mismatch is `StaleWriteError` (409 `stale_write`, fixed message, no value). An equal value writes no event, effect or audit row. Current and maximum HP are untouched. `last_event_id` moves to the new event. The effect is attributed to the route campaign.
- Route `POST /campaigns/{campaign_id}/characters/{character_id}/temporary-hit-points` in `api/character_state.py`: `canon.edit`, no `allow_foundry_access`, request model with `extra="forbid"` and both numbers `0..10000`, optional `Idempotency-Key` with command name `set_temporary_hit_points`, one audit row per change, `plan.finalize` last. The existing `hit-points` route and `_adjust_hit_points_impl` are unchanged.
- Correction: `temporary_hit_points` added to `REVERSIBLE_COMPONENTS`; assessment and reversal in `commands/event_corrections.py` use the same two guards as `current_hit_points`.
- Revision 165 and the effect-registry mirror (`domain/effect_classes.py`, `campaign_mechanical`). Its downgrade has two named refusals (events of the type; effects with the component). The registry is append-only for every role (revision 159), so the downgrade disables the one row trigger `tr_effect_component_classes_append_only` inside its own transaction, deletes the row, and enables it again. Its test asserts the guard is enabled after the downgrade and that `app_read_write` still cannot delete the row.
- Documentation: `play-and-integrations.md` (route row and paragraph), `ACCESS_CONTROL.md` (state bullet), `DATABASE_MODEL.md` (registry count 36, 9 mechanical). `operations.md` is a hub with no per-route list, so it has no entry to change; the documentation checker's API operation coverage passes. The R01 manifest and `r01_pending_routes.py` were regenerated with `python -m tests.r01_manifest`; the new route is `route_capability_only` and finalized.
- Planning clarification (this plan, §3.6, first row): the claim that clamped HP deltas commute is replaced by "concurrent operations serialize and the result must match the actual valid serialization order", with a worked example. T02 was neither implemented nor tested.

**Deviations.** None from the plan's contract. Three points of interpretation: (1) the plan names the Foundry refusal as "refused", and the test asserts 401 or 403 (it observed the route's existing refusal) and checks the same principal is still admitted on `hit-points`; (2) sort order 178 for the event type follows revision 163's 177 and is not pinned by a test; (3) H9's effect guard is tested with a retained-shape effect written with triggers bypassed for that one statement, because a normal effect of an attributed class cannot commit without an attribution.

**Commands, each recorded separately.** All database runs used the per-session or throwaway databases that `tests/conftest.py` and the migration tests provision on the local PostgreSQL 18 server. No development, owner or other database and no server on 8000, 5173 or 5433 was touched. No broad suite was run.

| # | Command | Result |
|---|---|---|
| 1 | `pytest tests/database/test_temporary_hit_points.py` (first run) | **4 failed, 20 passed.** All four were defects in the new tests, not in production code: H2 compared the idempotency reservation count after a keyed no-op (it completes its own receipt); H3 searched the body for the digit 7 and matched a correlation id; one H5 case sent the string `"7"`, which the standard integer coercion accepts and the plan does not forbid; the attribution test expected a 5xx, but the harness runs the deferred commit check after the response is built and rolls the request back. An earlier first attempt failed on a wrong table name (`narrative.participant_roles` should be `event_participant_roles`). |
| 2 | the same file after fixing those tests | 23 passed |
| 3 | `pytest tests/database/test_temporary_hit_points_migration.py` | 4 passed |
| 4 | `pytest tests/unit/test_r01_route_manifest.py test_r01_pending_routes.py test_r01_s4b_route_shape.py test_effect_registry_coverage.py test_foundry_scope_route_mapping.py test_r01_authorization_structure.py test_r01_o2_structure.py` | **8 failed, 73 passed** (count pins and the pinned route families, all caused by the new route, producer and code) |
| 5 | the same seven files after adapting the pins | 82 passed |
| 6 | `pytest tests/unit/test_r01*.py test_effect*.py test_foundry_scope_route_mapping.py test_control_assignment_matrix.py` | **4 failed, 498 passed** (E2, E4 and S5-E6 finalized-route pins; the producer inventory) |
| 7 | the same set after adapting those pins | **1 failed, 501 passed** (`test_effect_attribution_producers.py` still pinned the total of 25 sites) |
| 8 | `pytest tests/unit/test_effect_attribution_producers.py` after changing the total to 26 | 2 passed |
| 9 | `pytest` on `test_api_character_state`, `test_api_event_corrections`, `test_character_core_campaign_isolation`, `test_effect_classification_schema`, `test_effect_classification_migration`, `test_effect_authoring_rule_migration`, `test_item_ownership_event_type_migration`, `test_r01_s4b_routes`, `test_event_corrections_migration` | 118 passed in 3 min |
| 10 | `ruff format --check`; `ruff check`; `mypy src`; `uv lock --check`; documentation checker | The first `ruff format --check` named four test files whose comment lines I had lengthened; I ran `ruff format` on exactly those four and the check then passed (1119 files). The others passed: ruff check, `mypy src` (321 files), lock resolved, "Local Markdown links, API operation coverage and declared table names agree." |
| 11 | `git diff --check` | No whitespace findings; only the repository's usual line-ending warnings. |
| 12 | `alembic check` | Run inside test 3's round trip (after `upgrade head`, on a throwaway database): return code 0. |

The scenario files and the Foundry module were not run: no scenario exercises the new route, and the existing `hit-points` route and its Foundry mapping are covered by items 5 and 9.

**Probes (plan §6.1).** Each probe edited one file in place, ran `tests/database/test_temporary_hit_points.py`, and restored the exact bytes; the restored hash equals the original in every case. The probe script is in the session scratchpad and is not committed.

| Probe | File and edit | Original and restored SHA-256 | Result |
|---|---|---|---|
| 1 | `commands/character_state.py`: `if previous_temporary_hit_points != expected_temporary_hit_points:` replaced by `if False:` | `a54d4274e59657a5cc048d731a3945740e04a23e50f13144ee48ee1837be3364` (identical) | `test_h3_a_wrong_expected_value_is_stale_and_writes_nothing` failed; 22 passed |
| 2 | the same file: the `record_effect_attributions(...)` call inside `_set_temporary_hit_points_impl` made a no-op | `a54d4274e59657a5cc048d731a3945740e04a23e50f13144ee48ee1837be3364` (identical) | 11 failed, 12 passed: every test that commits a change (H1, H2, H3, H4, H6, H8, H10), because the deferred attribution rule refuses the commit |
| 3 | `domain/event_corrections.py`: `"temporary_hit_points"` removed from `REVERSIBLE_COMPONENTS` | `996146cdd6905e3e902af423578a1cd2f53f64afaafed597825cb303e8a35ca1` (identical) | the three H8 tests failed; 20 passed |

The probes were not run against the migration file. After the probes `git diff` for the two source files was the committed implementation only.

**Test adaptations (test-grading).** Each is a count or inventory pin that the new route, producer or code makes true; none weakens an assertion.
- `tests/r01_manifest.py`, `tests/r01_route_manifest.json`, `src/dnd_ai/api/r01_pending_routes.py`: the route is added to the S4b `route_capability_only` inventory and regenerated.
- `test_r01_route_manifest.py` (ROUTE_CAPABILITY_ONLY +1), `test_r01_pending_routes.py` (finalized 197 to 198, S4b and capability-only 21 to 22), `test_r01_s4b_route_shape.py` (22 handlers, 22 commands), `test_r01_authorization_structure.py` (159 to 160 post-write routes), `test_r01_e2_route_shape.py`, `test_r01_e4_route_shape.py`, `test_r01_s5e6_route_shape.py` (finalized 197 to 198).
- `test_effect_registry_coverage.py` (insert sites 25 to 26 and the mirror's 36 codes, 9 mechanical), `test_effect_attribution_producers.py` (`character_state.py` 4 to 5, total 26), `test_effect_classification_schema.py` (registry 36 rows, 9 mechanical).
- Neither the route's authorization requirement nor any Foundry-route pin changed; `test_foundry_scope_route_mapping.py` passed unmodified.

**Not done, by design.** No controller intent, read affordance, portal control, absorption, lifecycle or P16 behavior, no T02 test or code, no change to the current-HP command or route, encounters, C12's profile scope, C19 item behavior or any merged migration, no PR, no merge. The CI omitted-checks list (documentation checker, `uv lock --check`, PR-range `git diff --check`) is owned by the C20 PR.

**Remaining limits.** (1) The brief-race coverage is single-session: H3 proves the compare under the lock by a sequential stale read; no concurrent race test was written because the plan assigns races to T02 (C15) and says races must observe a wait, not sleep. (2) The Foundry refusal test accepts 401 or 403. (3) The downgrade relies on the migration owner being able to disable a trigger; that is the role every migration here runs as. (4) Library-level `set_temporary_hit_points` (own transaction) has no direct test beyond the shared implementation.

### 10.3 Independent review of T01 (Codex, 2026-12-09)

**Reviewed chain and checkout.** Baseline `79db89d620de2a5190296fc54b6af91c791f8b35` is the parent of implementation `693c8a11a40eeee26ce1f6a4768974585e72d50d`; both are ancestors of records head `500270196ea3c275a353638f3b7c25f0e08d88af`. HEAD was that records commit on `phase15/completion`, tracking `origin/phase15/completion` at 0 ahead / 0 behind. The worktree was clean before review. The only later changes were records at `50027019`; no production code changed after the implementation. The review left no test or production file modified.

**Verdict: PASS WITH VERIFICATION LIMITS.** No implementation defect or scored finding was demonstrated (no product finding score applies). T02 is eligible to start under §6.2. This verdict reviews T01 only; it does not accept the checkpoint, authorize a PR or activate anything.

**Implementation review.** H1–H10 were traced through the command, route, correction, migration and tests. The implementation sets or clears the route campaign's temporary HP within `0..10000`, compares the required expected value after `FOR UPDATE` and before no-op handling, and leaves current and maximum HP unchanged. Stale and missing-state refusals use fixed safe errors, create no state row, and roll back request writes. An unchanged value creates no event, effect or audit; a keyed no-op may complete its idempotency receipt, which is not a gameplay write. The canonical route requires `canon.edit`, omits Foundry access, rejects unknown fields, validates the session against the campaign, and relies on the event insertion path to validate the world time. Its fingerprint covers the character and full body; the request plan is finalized last. The route passes the caller as effect authorizer and writes one audit row only when changed. The shared internal implementation accepts no authorization override, so a later controller caller can reuse it while canonical authorization stays at the route.

Correction classification is `temporary_hit_points`; assessment requires both `last_event_id` and the current value to match the effect. Compensation restores the recorded previous value and advances provenance to the correcting event. A later HP event or changed temporary value refuses reversal. The existing correction path assesses every effect before compensation and requires all effects reversible, preserving atomic refusal for unsupported or mixed non-reversible effects.

Revision 165 follows 164 and its identifier fits `alembic_version.version_num` (`varchar(32)`). It adds the intended event type and `campaign_mechanical` registry mapping; the registry and effect inventory pins matched the tested inventory. Both downgrade guards run before deletion. The toggle names only `tr_effect_component_classes_append_only` on the intended registry table. PostgreSQL's `ALTER TABLE` lock conflicts with application DML locks and remains held to transaction end, so supported application writes cannot enter the disabled interval; rollback also restores the prior trigger state. The clean round trip confirms the trigger is enabled afterwards, and the app-role DELETE refusal is tested. This lock conclusion follows PostgreSQL's documented table-lock conflict and transaction lifetime rules ([explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)).

**Tests and test quality.** The first review command did not collect tests because PowerShell passed an unexpanded wildcard; the corrected explicit selection is reported separately. `uv run pytest` on the new temporary HP and migration tests, existing HP/correction/campaign isolation/classification tests, S4b route tests, and the changed R01/effect/Foundry/control unit inventory passed **647 tests** with one Starlette deprecation warning. A separate compatibility selection for HP, encounter damage/routes, C12 controller profiles, and C19 item isolation/ownership passed **116 tests**, with the same warning. The assertions traverse the real command and authorization route. The Foundry case accepts 401 or 403, which is adequate because the contract requires refusal without specifying one status; it also verifies the state and event/effect/audit/reservation footprint is unchanged, while the same principal remains admitted on the existing HP route.

The request harness releases a per-request savepoint and explicitly evaluates deferred constraints before release. The attribution test therefore proves the deferred authoring rule fires at the request boundary and that missing attribution leaves no request footprint. H1 separately asserts the committed-shape attribution fields and actor. These are not observations of an independent database transaction commit: the harness keeps an outer test transaction. Existing generic attribution tests cover actual transaction commit/rollback, but not this new route's successful commit as a separate transaction. The library wrapper itself uses `engine.begin()` and forwards all arguments, including `actor_user_id`; the route tests exercise the shared implementation directly. Its standalone transaction boundary is the one remaining distinct behavior not directly exercised. No wrapper-only test was added because no further command behavior is hidden in the transparent wrapper.

Route, finalized-route, producer and registry adaptations were checked against the actual inventory and passed; they add the route and one producer/code without weakening assertions. The Foundry route mapping remains unchanged. Initial implementation failures and corrected runs, including fixture repairs, remain separately recorded in §10.2 and were not reclassified as production findings. No broad suite or non-test database/server was used. Current HP, encounter, C12 and C19 compatibility checks passed; no T02 implementation or test was run.

**Independent mutation probe.** Replaced the expected-value comparison with `if False` in `src/dnd_ai/commands/character_state.py`, then ran `uv run pytest tests/database/test_temporary_hit_points.py::test_h3_a_wrong_expected_value_is_stale_and_writes_nothing`. H3 failed as intended (the stale request returned 200 rather than 409). The file was restored byte-identically: original and restored SHA-256 `a54d4274e59657a5cc048d731a3945740e04a23e50f13144ee48ee1837be3364`.

**Limits and next gate.** The standalone library wrapper commit boundary is not directly tested; the route's shared implementation, deferred attribution enforcement at request boundary, and repository-level actual commit rule are covered as described above. No concurrency race was claimed for T01. T02 may begin; checkpoint acceptance, CI, PR preparation, merge and activation remain separate gates.

### 10.4 T02 implementation record (Sonnet, 2026-12-09)

**Chain.** Baseline `92ba7bfd444520951956bd2922fc1809612a317a` (branch `phase15/completion`). Implementation commit `d6879b610c5f71e6a48a9c6d02b46ef7c184093d`, pushed. This record is the next commit. T03 is not started, no PR is open, nothing is merged, activated, reviewed or accepted.

**What changed.**
- `domain/controller_operations.py`: the closed allow-list `CONTROLLER_OPERATIONS = {adjust_hit_points, set_temporary_hit_points}`, `CONTROLLER_MECHANICAL_STATE`, the two intent names, the rule (`controller_holds_operation`, `controller_operation_refusal`, `controller_operations_for`) and its three errors (404, 403 `controller_operation_denied`, 409 `clock_required`).
- `commands/_controller_operations.py`: `lock_controller_operation_scope` (campaign/actor prefix, character entity `FOR SHARE`, the caller's live assignment rows `FOR SHARE` in id order, a fresh access resolution and the rule, lifecycle check), `require_may_operate` (pre-check and final-check registration), `controller_operation_time` (one effective-clock resolution after the scope; none is `clock_required`, a different sort key than the decision's is `stale_write`).
- `commands/controller_character_state.py`: `controller_adjust_hit_points` and `controller_set_temporary_hit_points`, each scope, clock, then the unchanged `_adjust_hit_points_impl` / `_set_temporary_hit_points_impl`. The canonical wrappers and their `canon.edit` authorization are untouched.
- `api/controller_character_state.py`: the two routes under `/controller/`, filter `campaign.view`, `extra="forbid"` bodies, the rule as a dependency before the idempotency lookup and body validation, `start_campaign_idempotency(plan=plan)`, audit named by the intent, the response stored as the receipt, `plan.finalize` the last statement. Registered in `api/app.py`.
- `api/characters.py`: `CharacterResponse.controller_operations` (server-resolved, sorted, `[]` when none and for a Foundry credential); `PublicCharacterResponse` untouched.
- `domain/access.py`: comment only (`character.edit_mechanical_state` now has exactly one consumer; `character.control` stays reserved).
- Registries: `tests/r01_manifest.py` (marker `lock_controller_operation_scope: scope:authoring`, the two routes in `MIGRATED_ROUTES`), regenerated `tests/r01_route_manifest.json` and `api/r01_pending_routes.py`, and the inventory pins listed below. Documentation: ACCESS_CONTROL §3ac (new controller-intent bullet; the "nothing consumes `edit_mechanical_state`" sentence corrected) and play-and-integrations (two route rows and a paragraph).

**Acceptance-case coverage.**

| Case | Where |
| --- | --- |
| C1 primary and co-controller adjust; event at the clock, effect, attribution, audit | `test_c1_…` |
| C2 clamp both ends, no-op writes nothing, nothing else written at 0 | `test_c2_…` |
| C3 exact temporary set, expected value required, stale and equal handling | `test_c3_…` |
| C4 no clock `clock_required`; moved clock `stale_write`; caller world time 422 | `test_c4_…` (two) |
| C5/C18 bounds, unknown fields, missing expected value, `details` length | `test_c18_…` |
| C6/C7 other campaign and other character untouched | `test_c6_…` |
| C8 no assignment, legacy relationship row, resource-grant allow, revoked, dated not in effect, GM with `canon.edit`, a world-editor GM | `test_c8_…` |
| C9 capability deny 403, whole-character deny 404 | `test_c9_…` |
| C10 archived refused; C11 missing state 409 and nothing created | `test_c10_…` |
| C12 keyed replay in control returns the stored receipt and writes nothing; after revocation it is refused | `test_c12_…` |
| C13 revocation first | `test_controller_hit_points_races.py::test_c13_…` |
| C14 operation first, and the wait on the assignment row itself | `…::test_c14_operation_first_…`, `…::test_c14_the_operation_waits_on_the_live_assignment_row_…` |
| C15 controller delta against a GM delta | `…::test_c15_…` |
| C16 read affordance (controller both codes; GM, viewer, plain player, deny: `[]`) | `test_c16_…` |
| C17 allow-list, no canonical authorization reached, canonical routes keep `canon.edit`, plan finalized once and last | `tests/unit/test_controller_hit_points_structure.py` (4) |

**Race observations.** `run_gated` with `StatementGate`, no sleeps. C13: the revocation was held at its audit insert; the controller request was observed blocked on that session, was refused after the commit, and no `INSERT INTO narrative.events` or state `UPDATE` statement ran at all. C14 (operation first): the operation was held at the state-row lock after taking the assignment rows; the revocation was observed blocked on its session; both returned 200 and the value is 7. C14 (assignment row): a raw session held the assignment row `FOR UPDATE`; the request was observed blocked on that pid, and after the revocation committed it was refused with no write. C15: the GM request waited on the controller's state-row lock (observed), the result was 15 (controller then GM), and a GM-first order would give 20, so the clamp pins the order. The deadlock counter did not move in any case.

**Probes (§6.2), each restored byte-identically.**

| Probe | File | sha256 before = after | Probed sha256 | Result |
| --- | --- | --- | --- | --- |
| 1 drop the assignment-row `FOR SHARE` | `commands/_controller_operations.py` | `316f4b7555a80c584320fa259d82abb356e71dc7246275edc60389c2c26538bb` | `f89015b195c76421c558f5420fbb43ff0a94f26b134b1360a44c426f1895a6cd` | the assignment-row wait test fails (no observed block); restored |
| 2 judge the rule on a pre-lock context | same | `316f4b75…538bb` | `7b3ce63b040f9dd0f6bcbb7db7d2adfc828ebc2ff4641ce309b3c7613fe7c361` | C13 fails; restored |
| 3 accept a resource-grant allow | `domain/controller_operations.py` | `1524e9465a2f3c4654f7a81d4fc96ad7a37932e494d872bdc877cfc1a99bb23d` | `08bc45eaafff9206f3f4f6fd9aa5ab41588205c1e3759e9e14636f1c7fbe6f99` | C8 fails; restored |
| 4 skip the rule before the idempotency lookup | `api/controller_character_state.py` | `9f3035e66c408f90ba1f6075c5fd42f118ca116d4e1171ac6e5e720378f43ed7` | `4aa94be32790b6621c46e202fbe4c96792c1e7ce6d0416bf431e5a023922bfc8` | C12 fails; restored |

**Inventory pins adapted from the actual inventories** (no assertion weakened): finalized routes 198 to 200, deferred-reservation routes 132 to 134, `authoring_scope` 76 to 78, family total 134 to 136, post-write routes 160 to 162, in `test_r01_o2_structure`, `test_r01_e1_route_shape`, `test_r01_e2_route_shape`, `test_r01_e4_route_shape`, `test_r01_s5e6_route_shape`, `test_r01_authorization_structure` and `test_r01_pending_routes`; `test_r01_s2_route_shape` and `test_r01_pending_routes` subtract the two T02 routes from their own sets (their shape is checked in the new structure test); `test_control_assignment_matrix` gains a test that `character.edit_mechanical_state` has exactly one consumer and `character.control` none.

**Checks (final tree `d6879b61`).** `ruff format --check` (1126 files), `ruff check`, `mypy src` (325 files), `uv lock --check`, `uv run python scripts/check_documentation.py` and `git diff --check` pass (git prints only line-ending warnings). Tests: `tests/database/test_controller_hit_points.py`, `…_races.py` and `tests/unit/test_controller_hit_points_structure.py` plus `tests/unit/test_r01*.py`, `test_effect*.py`, `test_foundry_scope_route_mapping.py`, `test_control_assignment_matrix.py`: 523 passed. Adjacent database files (`test_api_characters*.py`, `test_character_core_campaign_isolation.py`, `test_api_character_state.py`, `test_temporary_hit_points.py`): 130 passed. R01 and profile route files (`test_r01_actual_types`, `_o1_post_write_opt_in`, `_o2_late_reservation_routes`, `_o2_unreached_adopters`, `_pre_write_catalogue`, `_s4b_routes`, `_s2_profile_routes`, `test_player_profile_controller_edit`): 205 passed. No migration, so no `alembic check`. No broad suite run. Disposable databases only.

**Failures and repairs, kept separate.**
1. Unit run after adding the routes: 9 failures, then 10 after regeneration; all inventory or classification pins. Cause: the routes were first classed route-capability-only (no marker for `lock_controller_operation_scope`), then the counts moved and the S2 shape test needed the handler-level finalize. Repair: the marker, `_C20_S01_T02_ROUTES`, an inline `plan.finalize`, and pins updated from the actual inventory.
2. `ruff check` I001 in `api/app.py` (fixed with `--fix`); a text-mode edit had converted `app.py` from CRLF to LF, restored byte-wise.
3. First database run: C2 asserted a wrong event-type code (`character_hit_points_adjusted`; the real one is `hit_points_adjusted`) and C9 used a nonexistent capability (`character.view`; a whole-character deny is a `campaign.view` deny on the entity). Both were test defects; no production change.
4. **Probe 1 first passed (did not discriminate).** The operation-first race also makes the revocation wait on the character entity lock, so removing the assignment-row lock left that test green. The assertion was not accepted as evidence; the extra test holding the assignment row itself was added and probe 1 then failed it (20.8 s, no observed block).
5. Probe script defects (shell escape handling in a heredoc, a CRLF assumption, a count assertion) before probe 4 ran; the script was fixed and the three finished probes' results above stand (hashes show every file restored).
6. Final `ruff check` reported two lint errors in the new tests (comparison order); fixed with `--fix`, then the 523-test run above.

**Deviations and adaptations.** The route is classified in the `authoring_scope` family with a deferred reservation, as C12's profile edit (a plain keyed reservation would take the campaign's `KEY SHARE` before role rows). The stored receipt is the full response body (not `replay_body`, which filters keys). A Foundry credential is refused on the routes and sees `controller_operations: []`. No plan text was changed.

**Remaining limits.** The clock-change-after-final-statement residual is the C12 R-D1 instant residual (documented, not tested). The hit-point impls' library wrappers are not given a commit-boundary test (T01's limit, preserved). C4's moved-clock case replaces the clock resolver with a stub rather than moving the clock mid-request. The portal (T03) is not started. Luna's T02 review is next.

### 10.5 Independent review of T02 (Codex, 2026-12-09)

**Reviewed chain and checkout.** Baseline `92ba7bfd444520951956bd2922fc1809612a317a`, implementation `d6879b610c5f71e6a48a9c6d02b46ef7c184093d`, and records head `3cd507ce180a9ea998e3e586db7966857cd282a6` are in the required ancestry order. At review start HEAD equaled the records head on `phase15/completion`, tracking `origin/phase15/completion` at 0 ahead / 0 behind; the worktree was clean, with no untracked work. The only changes made by this review are this record and the work-register status. No production or test file was changed.

**Verdict: CHANGES REQUIRED. Finding T02-R1: acceptance evidence for actor attribution and HP non-disclosure is incomplete (test quality, score 7/10).** C1 verifies attribution row count, but does not assert the `authorized_by_user_id` equals the authenticated controller or the `authorized_at_write` basis. C8's HP-disclosure assertion is vacuous (`... or True`), so it cannot fail if an error body includes HP values. The route and command code pass the authenticated actor into the shared writer; `_effect_attribution.py` stores it with the authorized-at-write basis, and refusal helpers return fixed safe errors. No runtime disclosure or attribution defect was demonstrated by code inspection. These are nevertheless explicit acceptance obligations and the current tests do not establish them; close with focused assertions against the database attribution fields and refusal response bodies, retaining the no-write footprint checks. The finding is limited to the test evidence.

**Authorization, scope and commands.** The two-operation allow-list is closed. Controller authority comes from the caller's live effective assignment plus the `character.edit_mechanical_state` matrix capability, with capability denies and whole-character denies applied; roles, legacy relationships, resource-grant allows and `canon.edit` alone do not authorize. Scope follows campaign/actor prefix, character entity, ordered live assignment-row locks, fresh access resolution, registered authorization requirement, then lifecycle validation. The primary/co-controller and dated eligibility paths use fresh resolver state. Another character/campaign refusals are non-disclosing and the cross-campaign test checks the untouched target footprint; a dedicated other-world request assertion is absent, while the scoped row lookup and generic refusal path do not disclose HP. Foundry is excluded by route dependency and receives an empty read affordance. Shared internal HP implementations are reused without altering canonical authorization. Bounds/clamps, temp-HP compare and no-op, session and clock handling, actor/campaign identity, audit intent names, replay fingerprint/body, authorization before receipt lookup, fresh authorization on replay, full stored response safety, and finalization order were traced. The authoring-scope/deferred-reservation classification follows C12/R01 ordering and does not add `canon.edit` or bypass controller authorization.

**Read affordance, inventory and boundaries.** `controller_operations` uses the same rule as writes, is sorted, appears only on the summary/full response type and exposes caller-specific rights; the public response is unchanged. The reserved-capability test accurately pins `character.edit_mechanical_state` as consumed and `character.control` as reserved. Generated route inventory was independently classified: 242 routes total; finalized 200; deferred reservation 134; `authoring_scope` 78. These match the adapted pins (198 to 200, 132 to 134, 76 to 78); the two controller routes are the only additions in the relevant family and Foundry access is false. No weakening of the route, producer or capability inventory assertions was found. Canonical authorization, C12 profile scope, encounter/item behavior, maximum HP, lifecycle/conditions, damage absorption and P16 behavior are unchanged.

**Race evidence and independent probe.** The deterministic coordination observes PostgreSQL blocking and final state/event footprints without using sleeps as race evidence. C13 proves revocation-first freshness; its blocker can be the campaign/entity prefix. Original probe 1 was correctly called nondiscriminating because the entity lock still blocks revocation. The added C14 assignment-row test holds only that row `FOR UPDATE`, observes the request blocked by that holder, commits revocation, and verifies refusal/no write; this isolates the assignment-row `FOR SHARE`. C14 operation-first does not by itself isolate that lock. C15 observes the GM request waiting on the controller's state-row lock and ends at 15, which matches the observed controller-then-GM serialization; clamped deltas need not commute.

Independently removed the assignment-row `FOR SHARE` from `commands/_controller_operations.py` and reran `uv run pytest tests/database/test_controller_hit_points_races.py::test_c14_the_operation_waits_on_the_live_assignment_row_and_is_refused_when_it_was_revoked`. It failed at the observed-block assertion: 0 sessions blocked by the holder pid (expected 1), confirming this test detects the missing lock rather than a setup timeout. The test passed against the unmodified implementation in the bounded race selection. Original and restored file SHA-256: `316f4b7555a80c584320fa259d82abb356e71dc7246275edc60389c2c26538bb`; probed SHA-256: `f89015b195c76421c558f5420fbb43ff0a94f26b134b1360a44c426f1895a6cd`. Restoration was byte-identical. The initial nondiscriminating probe result and implementation-side repairs remain recorded in section 10.4.

**Checks and limits.** Separate bounded selections passed: controller HP and race DB tests, 16; controller structure plus R01/effect/Foundry/matrix unit tests, 507; adjacent character/HP DB tests, 130; R01/C12 route tests, 205; encounter/item compatibility tests, 74. Total 912 across these selections, not a broad-suite result. The race mutation probe failed as intended, separately from passing baseline runs. Disposable test databases only; no owner/development database or server and no broad suite. C4's resolver stub establishes mismatch refusal, not a real concurrent clock move; the documented post-final-statement clock residual remains. T01's library-wrapper transaction-boundary limit remains; controller HTTP tests do exercise shared command behavior, while direct assertions for the persisted attribution actor and basis are absent, as noted in T02-R1. No migration was part of T02.

**Next gate.** T03 is not eligible until T02-R1's focused evidence gap is corrected and independently reviewed. This review does not mark combined S01 reviewed, accept the checkpoint, or authorize a PR, merge, activation or T03 implementation.

### 10.6 T02-R1 correction record (Sonnet, 2026-12-09)

The §10.5 verdict (CHANGES REQUIRED; finding T02-R1, test quality, 7/10) and the §10.4 record stand unchanged as history. This section records the correction only; it does not clear the finding.

**Chain.** Baseline `fc17aeeca271de7eade36875bbfbc9eedfe2cd00` (HEAD equalled `origin/phase15/completion`, worktree clean, `3cd507ce` an ancestor). Correction commit `00a8ff52744d2b8633e93a8fd57fe8d8618dc869` (one file: `tests/database/test_controller_hit_points.py`; SHA-256 `0680a869157b4aa5363e90ca3b52fbeadaeed3c7c2719057e212e9ef819fdc91`). No production code changed: the corrected assertions found no defect. This record is the next commit.

**Assertions added.**
1. *Persisted attribution* (`attributions_of`, `assert_attributed_to`). The rows are read back from `campaign.event_effect_attributions` joined to the effect, its event and `campaign.effect_attribution_bases`, and checked field by field: the authorizing user equals the submitting controller (never NULL, never an owner `g.o1`/`g.o2`, who are distinct from the controllers); the basis code is `authorized_at_write`; the effect's target is the character; the attribution's campaign and the effect's event's campaign are the route campaign; the attribution's event is the effect's event. C1 (adjustment) asserts the actors `[primary, co-controller]` in order; C3 (temporary hit points) asserts one attribution per change (`[controller, controller]`; the stale refusal and the no-op wrote none). C6 asserts campaign B has no attribution for the character.
2. *Refusal disclosure* (`assert_refusal_body`, `distinct_state`). The vacuous `… or True` assertion in C8 is removed. A refusal is checked as a complete structured body: the only top-level key is `error`; its keys are within `code`, `message`, `correlation_id` (so a `detail` is a failure); every value is a string; no key anywhere contains `hit_points`; no value equals a state value; and the message holds no whole-number token equal to a state value. The correlation id and other metadata are not searched for digits. The state is set to the deliberately recognisable values current 13, maximum 37, temporary 11 before the refusals. Applied to: C8 (every refusal of both intents for a plain player, legacy relationship, resource-grant allow, revoked, future-dated, owner and GM; status unchanged at 403 or 404 and the footprint check retained), C9 (the 403 `controller_operation_denied` and the whole-character 404, each for both intents), C12 (the refused replay after revocation) and C6/C7 (other campaign and other character). Status and authorization expectations are unchanged.

**Probes (bounded temporary mutations; disposable databases only).**

| Probe | Mutation | Result |
| --- | --- | --- |
| P1 | `commands/_effect_attribution.py`: authorizing user written as NULL | C1 and C3 fail at the actor-list assertion (`[None, None] == [<controller>]`) |
| P2 | `domain/controller_operations.py`: the 403 message carries `(13 of 37)` | C9 and C8 fail at the whole-number message assertion |
| P3 | same file: 403 `safe_detail = {"current_hit_points": "13"}` | C9 and C8 fail at the error-keys assertion (body shown with `detail`) |
| P4 | same file: 404 `safe_detail = {"temporary_hit_points": "11"}` | C8 and C9 fail at the error-keys assertion |

Hashes (each file restored byte-identically): `_effect_attribution.py` `31e84cee28764501958e93524fec189468465d1d797feb5c96264047419379bc`, probed `fa5646a72b064cb243fdb7fcf348631b353a0cbf273cf71097478ccf7380bd55`; `controller_operations.py` `1524e9465a2f3c4654f7a81d4fc96ad7a37932e494d872bdc877cfc1a99bb23d`, probed P2 `6449a8c468689be9313ae2764c53190edb6372f83a8889ee65b52189e1eba13d`, P3 `8df726198bb869be18f016b8ff406043504455bedc1e385150742f3efb6c0621`, P4 `8187cc40773cf076e724b3507ca8a79e727619a8917ab90b7c82423ddcb2e0a8`.

A wrong basis or a wrong attribution campaign cannot be produced by the writer: the database's attribution trigger refuses any basis other than `authorized_at_write` and any campaign other than the event's, so a production mutation would end in a constraint error and prove nothing. Those two were therefore probed on the persisted rows themselves: a throw-away test (not committed; deleted before the commit) wrote through the real route, then, with `session_replication_role = replica` in the disposable database, rewrote the attribution to an owner as actor, to NULL, to a second seeded basis (`probe_basis`) and to another campaign. `assert_attributed_to` failed each on its intended assertion (actor list for the first two, `'probe_basis' == 'authorized_at_write'`, and an empty route-campaign row list for the last). None failed from setup or a constraint error.

**Failure kept separate.** The first version of the patch applied the C8 and helper changes only; the C9, C12 and C6/C7 disclosure assertions had silently not been written (a replacement step printed success regardless). The first run of probes 2 to 4 exposed it: C9 passed under the injected leaks. The missing assertions were added, the file re-run (12 passed) and all four probes re-run; the results above are from that second run. The first-run probe output is not used as evidence.

**Checks.** `tests/database/test_controller_hit_points.py`: 12 passed. Neighbouring selection (that file, `test_controller_hit_points_races.py`, `tests/unit/test_controller_hit_points_structure.py`, `test_temporary_hit_points.py`, `test_api_character_state.py`): 66 passed. `ruff format --check`, `ruff check` and `mypy src` pass; the documentation checker and `git diff --check` are re-run for the records commit. No migration, no broad suite, no owner database.

**Remaining limits.** Unchanged from §10.4 and §10.5: C4's moved-clock case stubs the resolver; the post-final-statement clock residual; T01's wrapper commit-boundary limit. C8 still accepts 403 or 404 per refused principal (its status expectations were not changed); C9 pins the exact 403 and 404 cases. The attribution probes that rewrite persisted rows prove the assertion discriminates; they are not a claim that production can write a wrong basis.

**Status.** T02-R1 is corrected and ready for independent re-review. It is not closed or passed. T03 remains blocked until that review clears it.


### 10.7 Independent re-review of T02-R1 (Codex, 2026-12-10)

**Chain and checkout.** Baseline `fc17aeeca271de7eade36875bbfbc9eedfe2cd00` -> test correction `00a8ff52744d2b8633e93a8fd57fe8d8618dc869` -> records head `fc19399790c9060060a349dd59b225259241bdad` are in ancestry order. At review start HEAD equaled records head on `phase15/completion`, tracking `origin/phase15/completion` at 0 ahead / 0 behind; the worktree was clean. The correction changes only `tests/database/test_controller_hit_points.py`; no production code changed. This review changed documentation only.

**T02-R1 disposition: CLOSED.** The correction establishes the missing persisted attribution claims on successful C1/C3 writes. Its query reads the attribution, effect, event and basis rows; exact actor lists match the submitting primary/co-controller and exclude the distinct fixture owners; basis is `authorized_at_write`; effect target and event identity match; event and attribution campaign match the route campaign. Exact row-list length catches missing or extra rows for the tested character/campaign. The table schema has a unique attribution per effect and foreign keys for the joined effect, event and basis, so the joins cannot silently discard a valid persisted attribution row. C3's exact two-row list follows two changes and therefore also excludes attribution from the stale refusal and no-op. C6 runs the campaign-B query after a successful campaign-A write, for the same character: an attribution misplaced to B would be returned, so this is not a pre-write/vacuous assertion. The subsequent B refusal also checks its full response body and unchanged state.

The refusal helper removes the prior `or True`; it checks the whole top-level envelope, permits only the refusal keys, rejects additional nested/key/value shapes, rejects HP-bearing keys, and checks numeric values plus whole-number state tokens in the message. Chosen values 13, 37 and 11 distinguish current, maximum and temporary HP; the correlation ID is not searched for incidental digits. C6/C7 also check their refusal bodies with distinct state values. C8 covers both intents across the named unsupported authorities, C9 covers both intents for capability and whole-character denies, and C12 checks the revoked replay. Expected status and no-write assertions remain. The error-key assertion permits a subset of `code`, `message`, and `correlation_id`, rather than requiring all three; current handlers return the documented fields, but missing-field regression sensitivity is not established. This is a narrow response-shape limit, not a remaining HP-disclosure gap. No concrete HP leak encoding was found that passes these assertions on the covered paths.

**Probe evidence.** The initial incomplete patch and its C9 leak-probe failure, followed by corrected probes, remain distinct in section 10.6. The historical source mutation probes exercise production paths; the temporary persisted-row rewrites exercise the row assertions after bypassing trigger enforcement in disposable test data. Those rewrites demonstrate assertion sensitivity, not that supported production writes can bypass the trigger. The throwaway probe test and disposable row artifacts were removed before the correction commit and are unavailable for inspection; the recorded use of `session_replication_role = replica` is therefore not independently reproducible from retained artifacts.

Independently repeated a bounded production-path mutation: changed `_effect_attribution.py` to write NULL as `authorized_by_user_id`, then ran the C1 primary/co-controller test. It failed at the persisted actor-list assertion with NULL actors, as intended. The source was restored byte-identically. Original and restored SHA-256: `31e84cee28764501958e93524fec189468465d1d797feb5c96264047419379bc`; mutated SHA-256: `f1a7b13b70cb140f67986809bb7a99a72b0003a9547e15fab79274c17c0c7f5f`.

One first probe invocation used a stale test node name and collected zero tests (pytest exit 4); it is preserved as a selection error, not mutation evidence. After correcting the node name, the probe failed as intended (pytest exit 1). Both runs restored the file byte-identically. No other temporary probe artifacts were retained.

**Independent checks.** `uv run pytest tests/database/test_controller_hit_points.py`: 12 passed, one Starlette/httpx deprecation warning. Neighboring selection `tests/database/test_controller_hit_points_races.py`, `tests/unit/test_controller_hit_points_structure.py`, `tests/database/test_temporary_hit_points.py`, `tests/database/test_api_character_state.py`: 54 passed, same warning. Together these selections cover the 66 cases listed in section 10.6. Test databases were disposable; no broad suite or live/development database or server was accessed.

**Updated T02 verdict: PASS WITH VERIFICATION LIMITS.** T02-R1 is closed; the earlier CHANGES REQUIRED verdict and score 7/10 remain unchanged as historical evidence in section 10.5. Carry forward the original review limits: C4's resolver stub is not a real concurrent clock-change test; the post-final-statement clock residual remains; T01's standalone library-wrapper commit-boundary limit remains; a dedicated other-world request assertion is absent. The assignment-row race evidence and probe conclusions from section 10.5 remain valid. No production defect was demonstrated. T03 is eligible to start under section 6.3, but this does not mark combined S01 reviewed or accept the checkpoint. PR, merge and activation remain separate gates.

### 10.8 T03 implementation record (Sonnet, 2026-12-10)

The §10.5 to §10.7 reviews, the T02-R1 correction history and every remaining T02 limit stand unchanged. T02 was not reopened and no backend file changed.

**Chain.** Baseline `3a1fd65b6c5f302f46705ad01766888bafb77612` (HEAD equalled `origin/phase15/completion`, worktree clean, no other writer seen). Implementation commit `ac85c1cf20118a822d6b11e6e76d79faed4364bd`, pushed. This record is the next commit. No PR, merge, activation or review status is claimed; T03 and combined S01 are awaiting Luna.

**What changed.**
- `portal/src/types/character.ts`: optional `controller_operations` on the summary/full read.
- `portal/src/api/controllerHitPoints.ts` (new): the two routes' helpers, the server bounds, and `controllerOperationsOf` (the public tier, a missing field, a non-list and unknown codes offer nothing).
- `portal/src/components/characters/ControllerHitPointsSection.tsx` (new): the controls, rendered inside the Current state panel only for a listed code. One `useAuthoringMutation` (same key and body on retry), `useConfirmedRefresh`, the shared announcer and `MutationStatusMessage`.
- `portal/src/pages/CharacterDetailPage.tsx`: `CharacterPanels` and `CharacterDetailPage` take an optional `live` (how the page reads the character again); without it nothing is offered.
- `portal/src/hooks/useCharacter.ts`: `refresh()` (read in place; a failed read keeps the answer and sets `stale`; a 403/404 becomes unavailable; a 401 reloads the session; an answer for another character, campaign or an older read is dropped) and `stale`. `CharacterBoundary` hands `live` to its children as a second argument. Wired into the World reader (`CampaignWorldDetailPage`), the Characters route's summary panels (`CharacterSheetRoutePage`) and the editors' workspace (`WorldRecordWorkspace`, its own `detail.refetch`).
- `docs/reference/portal-behavior.md`: the behavior paragraph.

**Acceptance cases.** All in `portal/src/components/characters/ControllerHitPointsSection.test.tsx` (37 tests) unless noted.

| Case | Coverage |
| --- | --- |
| P1 | each operation offered alone, both, `[]`, no field, non-list, unknown code (7 cases), public tier with operations in the body; also on the Characters route and the workspace in `App.characterRecord.test.tsx` and `WorldRecordWorkspace.test.tsx` |
| P2 | Damage 8 sends `{delta:-8}`, Heal 5 `{delta:5}` (path, CSRF, key, only the `delta` key), re-read, meter value; clamp announcements (below 0, above the maximum) and the unchanged announcement |
| P3 | prefill from the read; body `{temporary_hit_points, expected_temporary_hit_points}` with the read's value; zero clears with the fresh expected value |
| P4 | `stale_write`: message, one re-read, fresh value shown, typed value kept, one POST only; the deliberate resubmit sends the fresh expected value |
| P5 | 403 `controller_operation_denied` and 404: re-read, controls removed when the read drops the code; message with controls kept when the read still offers them; failed re-read holds the controls and only reads again |
| P6 | `character_state_not_initialized` and `clock_required` messages, no retry |
| P7 | busy while pending and until the re-read completes (gated POST and gated GET), a second Damage/Heal/temporary submit held and sent nothing; a failed re-read after a confirmed change keeps holding and **Read the character again** recovers without a second POST |
| P8 | a lost response retried with the same key and body; a confirmed 422 offers no Retry, and a new body gets a new key |
| P9 | invalid amounts (7 values) and temporary values (5) send nothing; labelled fields; Enter in Amount chooses neither Damage nor Heal; the temporary form submits by form submission with `10000` |
| Stale page | an answer for the previous character after navigation never announces, re-reads or touches the new page |
| Hook | `useCharacter.test.ts`: in-place refresh, failed read marks stale, 404 and 401, a late answer for another character is `superseded` |

**Probes (temporary mutations; every file restored byte-identically).**

| Probe | File | Mutation | Result |
| --- | --- | --- | --- |
| P1 (planned) | `api/controllerHitPoints.ts` | offer both operations whatever the read says | 6 of the 8 "what is offered" cases fail (`[]`, absent, non-list, unknown code, and each single operation); the two both-operations cases and the public tier still pass |
| 2 | `ControllerHitPointsSection.tsx` | Damage sends a positive delta | the Damage/Heal and clamp tests fail (2) |
| 3 | same | expected value taken from the typed value | the temporary-value and form-submission tests fail (2) |
| 4 | same | no re-read after a refusal | the stale test and four control-lost tests fail (5) |
| 5 | same | held only while pending (not until the read completes) | the "keeps holding changes" test fails (1); the pending test still passes, because the mutation stays pending through the re-read |

SHA-256, before = after: `api/controllerHitPoints.ts` `2c7aa7c140ddec77d52afa7cca5c633b6b621d2f3d56f7f9ce1ecec06400789b` (probed `ecdb5ebcd17db06d46fbc04f5f74fa9b6eeb1cec7f901df708104333e1cd9105`); `ControllerHitPointsSection.tsx` `2474d87db8dddac91630c5f48d9d4deda5eb2808f122c3902f335c4bd13ebc51` (probed 2 `ef65970a5738e8abd4c1e08658d5391ec330a87754a1f5b0af123003a7bc7826`, 3 `eac99c3f7792f6627d6e5d8d13a46f1d43922c7719056aba48b6c722d771fcbb`, 4 `753b233ca4ed2a9baaeb241fdff330ce5ed7d0105e9eca6b0a3dd20918c17585`, 5 `4065c359e5c038d63a523270a6e4fd2f3cabbc4e61aa2a9fad9463ab5eada5fa`). The hashes are of the committed tree (`ac85c1cf`).

**Checks.** From a `C:\` path: `npx tsc -b` clean; `npx eslint .` clean; `npx vite build` succeeds (only the existing chunk-size warning). Focused vitest, 14 files, 472 passed: `ControllerHitPointsSection`, `useCharacter`, `CharacterBoundary`, `CharacterDetailPage`, `CharacterContextDetails`, `NpcRuntimePanel`, `App.characterRecord`, `App.test`, `WorldRecordWorkspace`, `selectionArrival.integration` and the neighbouring `components/characters` tests. `scripts/check_documentation.py` and `git diff --check` pass (git prints only line-ending warnings). No Python, backend or database file changed, so no Python lint, type, migration or database check applies; no broad suite.

**Failures and repairs, kept separate.**
1. First type check: the `App.test.tsx` `useCharacter` mock lacked `refresh` and `stale` (the new result type), and my result message for temporary hit points read the wrong field name. Fixed both (the mock gained two members; the message uses `new_temporary_hit_points`).
2. First vitest run of the new test file: 2 failures from my assertions on the hit-point text (the panel shows a meter whose text is `aria-valuetext`, not "9 of 12"). Replaced by a helper that reads the meter.
3. The first probe 5 did not fail: the original pending test is satisfied by the mutation's own pending state through the re-read. A test for the case the hold exists for (a failed re-read after a confirmed change) was added; it first failed because the page's stale read left no way to read again, so the section now offers **Read the character again** for a stale page as well as for a failed refusal re-read. All probes were then re-run on the final files; the table above is from that run. An earlier run of probes 1 to 4 on the earlier files is not used.
4. The probe runner first failed on a console-encoding error before running probe 1 (the file was restored; verified by hash) and was rerun.

**Adaptations (each a test-grading line).** `App.test.tsx`: two members added to one `useCharacter` mock (needed by the type; no assertion changed). `CharacterBoundary` gains a second callback argument (existing callers that ignore it are unchanged; its own test still passes unmodified).

**Deviations.** The plan names one Current state panel; it renders on three pages (the World reader, the editors' workspace and the Characters route's summary panels), all wired, and none receives the section without a `live` read. The Characters route shows the **full sheet** (`CharacterSheetPage`) at the full tier when the sheet is offered; that page does not render the Current state panel, so the controls appear there only when the sheet is not offered or falls back to the summary panels. Enter in the Amount field asks the person to choose Damage or Heal instead of picking one.

**Remaining limits.** No real-browser or screen-reader pass was run (jsdom only); focus stays where the person left it after a change (no focus move was added). The announcement uses the maximum from the read before the change, which a concurrent GM change of the maximum could make out of date for one announcement. The controls hold while the page's own read is stale. T02's limits are unchanged (clock stub, post-final-statement clock residual, T01 wrapper commit boundary).

**Status.** T03 is ready for Luna. This record does not mark T03 or combined S01 reviewed or accepted.


### 10.9 Independent review of T03 and combined S01 (Codex, 2026-12-10)

**Chain and checkout.** Baseline `3a1fd65b6c5f302f46705ad01766888bafb77612` -> implementation `ac85c1cf20118a822d6b11e6e76d79faed4364bd` -> records head `48843ce2b0f55c3064030e840c55adabdbf8b50b` are in ancestry order. At review start HEAD equaled records head on `phase15/completion`, tracking `origin/phase15/completion` at 0 ahead / 0 behind; the worktree was clean. The T03 diff contains portal files and its behavior documentation only; no backend or canonical authorization code changed. Review changes are limited to this plan and the work register.

**T03 verdict: CHANGES REQUIRED. Combined S01 verdict: CHANGES REQUIRED. Finding T03-R1 - the normal full-tier Characters route does not offer the controller operation (portal scope gap, 6/10 Medium).** `CharacterSheetRoutePage.tsx` chooses `CharacterSheetPage` when the server offers the sheet; that page renders the HP `StatCard` and a separate `Current State` panel but never mounts `ControllerHitPointsSection` and receives no `CharacterLive`. The operation can be present on the character read and the controller can see current HP, yet cannot use S01 from this normal full-tier Characters route. `App.characterRecord.test.tsx` tests only the sheet route with `/sheet` returning 404, which forces the summary-panel fallback; it does not establish controls on the full-tier sheet. The World reader and editors' workspace do offer controls, so this does not make S01 unusable everywhere, but relying on those alternative surfaces leaves the named character-page outcome incomplete. Score: exposure 2 (ordinary but limited full-tier route); impact 2 (the intended operation is unavailable from that page, with another route as a workaround); triggerability 2 (routine navigation when sheet access is offered); detection/recovery 0 (the missing control is visible and another surface exists); blast radius 0 (bounded to the caller/page). Required correction: offer the server-listed controls on the full-tier character sheet, with its authorized refresh path, or otherwise provide an explicit in-page route to the same action; add route-level coverage where the sheet succeeds. No implementation change was made in this review.

**Surface and P1-P9 review.** The World reader (`CampaignWorldDetailPage` -> `CharacterBoundary` -> `CharacterDetailPage`), editors' workspace (`WorldRecordWorkspace` -> `CharacterPanels` with `detail.refetch`), and Characters-route summary/fallback panels pass a refresh handle and render controls when the exact server code is present. Missing, non-list, unknown and public-tier affordances fail closed in `controllerOperationsOf`; the control component independently checks each code. The full-tier Characters sheet is the exception in T03-R1. The helper uses the controller routes, signed HP deltas, the server's `0..10000` delta/value bounds, and the temporary expected value from the last read. Success messaging uses returned server values and describes clamping. Temporary stale and access refusal paths reread; typed values remain for deliberate correction; confirmed refusals are not retried. Unresolved attempts retain the same body/key through `useAuthoringMutation`, while a new body receives a new key. The helper passes CSRF and idempotency context and does not alter backend or canonical authorization.

The adjustment form's Enter handler asks the user to choose Damage or Heal and sends no request; it does not impose a default. The temporary form submits by Enter. Fields have visible labels, hints and associated validation errors; operation buttons have names, disabled pending states expose `aria-busy`, and outcome/error/recovery text uses alerts or the shared announcer. Keyboard submission and field validation are covered in jsdom. No browser, zoom or screen-reader result is claimed.

`useCharacter.refresh` keeps the last answer during a read, drops superseded refreshes and reads for a route that has since changed, replaces a successful answer wholesale (including a public/unavailable tier), marks failed reads stale, and reloads the session on 401. `CharacterBoundary` removes content on unavailable answers. The workspace reuses its keyed resource's `refetch`, retains its last recognized data only for recoverable failures, and sets `live.stale` so writes stay held. Confirmed-write refresh failure keeps the write confirmed, offers a read-only retry and does not repeat the POST; P7 asserts this. Stale/refusal refresh, type retention, removal of lost controls, idempotency retry identity, and old-character navigation are covered. The component test added after the original pending-only probe covers failed refresh after a confirmed change; the original pending-state probe was correctly nondiscriminating because the mutation remained pending during its read. The earlier failure where a failed refusal reread had no recovery action, and the added `Read the character again` action, remain separately recorded in section 10.8.

The success announcement compares returned HP values against the maximum from the preceding character read. Repository search found only `initialize_character_state` inserts `maximum_hit_points`; it refuses when a state row already exists. Other supported HP writers change current HP, and correction does not change maximum HP. Thus a concurrent supported maximum-HP change is not demonstrated, and the pre-read maximum in the announcement is not a material accuracy defect under the current model.

**Probe and its setup failures.** Repeated the planned P1 mutation in `api/controllerHitPoints.ts`: for non-public reads, return both known operation codes regardless of the read. The focused component file failed 8 of 37 tests (the absent, empty, malformed, unknown and single-operation cases, plus lost-control cases after the refreshed read); the two valid both-operation/public cases passed. Original and restored SHA-256: `2c7aa7c140ddec77d52afa7cca5c633b6b621d2f3d56f7f9ce1ecec06400789b`; probed SHA-256: `94e288ceb625365d2f2b604aff79d221952cf9207af5717166b4511ac90ced60`. Restored byte-identically.

The first probe runner attempt failed decoding Vitest output with the Windows cp1252 console codec; restoration was confirmed separately at the original hash. The second captured output as UTF-8 but failed printing Vitest's Unicode glyphs to cp1252; it also restored the source. The third runner normalized display output to ASCII and completed with the 8 expected assertion failures above. A post-restoration baseline run of the focused component file passed 37 tests. These two runner/setup failures are not counted as probe results.

**Independent checks.** `npx vitest run` on seven changed/neighboring jsdom files (`ControllerHitPointsSection`, `useCharacter`, `CharacterBoundary`, `CharacterDetailPage`, `App.characterRecord`, `WorldRecordWorkspace`, `App.test`) passed 298 tests across 7 files. After the probe and byte-identical restore, the focused component file passed 37 tests. `npx tsc -b` and `npx eslint .` completed cleanly. `npx vite build` passed with the existing chunk-size warning. No broad suite or backend/database/server was run.

**Combined S01 evidence and carry-forward.** T01 remains PASS WITH VERIFICATION LIMITS: its standalone library-wrapper transaction boundary is not directly exercised. T02 and T02-R1 remain PASS WITH VERIFICATION LIMITS: C4 uses a resolver stub rather than a real concurrent clock change; the post-final-statement clock residual remains; there is no dedicated other-world request assertion. T02's observed assignment-row blocking test and independent missing-`FOR SHARE` probe remain valid. This review did not rerun backend evidence. The prior records separately establish backend authorization and `controller_operations` read resolution, while these jsdom tests exercise the portal against equivalent read shapes; they are not one end-to-end server/browser transaction. The summary-panel surfaces connect those contracts, but T03-R1 leaves the normal full-tier Characters route incomplete. No P16 work, production/backend change, broad run or live/development database/server access occurred.

**Next gate.** T03 and combined S01 remain CHANGES REQUIRED until T03-R1 is corrected and independently re-reviewed. The next eligible action is that bounded T03 correction/re-review. S01 PR preparation is not eligible yet; no checkpoint acceptance or owner gate is waived. T01/T02 findings and limits above remain intact.

### 10.10 T03-R1 correction record (Sonnet, 2026-12-10)

The §10.8 record and the §10.9 verdicts (T03 and combined S01 CHANGES REQUIRED; finding T03-R1, 6/10 Medium) stand as history. This section records the correction only and clears nothing.

**Chain.** Baseline `5a4739ea9b101aab41e494816bceb1cc618e8a4b` (HEAD equalled `origin/phase15/completion`, `48843ce2` an ancestor, worktree clean). Correction commit `4858de4379e47ff23bf3fcb10362013f25989a24`. This record is the next commit. No backend, contract or unrelated sheet change.

**Full-sheet wiring.** `CharacterSheetRoutePage` already held the authorized character read and its `live` handle (`CharacterBoundary`); the sheet branch now passes `live` to `CharacterSheetPage` (one argument). `CharacterSheetPage` takes an optional `live` and renders the existing `ControllerHitPointsSection` (unchanged) inside its **Current State** panel with the `character` it already shows. Offer rules, mutation, retry, hold and refusal behavior are the component's; nothing was duplicated. A page given no `live` offers nothing. The summary fallback is untouched.

**Refresh trace.** The sheet read (`useCharacterSheet`) carries no hit points; the shown hit points, temporary hit points and the controller affordance all come from the character read. A change therefore needs only the in-place `useCharacter.refresh()`: the new numbers show when it completes, and the sheet is neither re-read nor remounted (`CharacterSheetBoundary` stays mounted; no loading state), so a sheet answer can never overwrite fresh hit points or lift a hold. Holds, "Read the character again" after a failed read (never a second POST), stale and refusal re-reads with the typed value kept, and superseded answers dropped on a scope change are the component's and the hook's tested behavior (§10.8). When the refreshed read is the public tier or unavailable, the route's own branches replace the sheet with the public/unavailable page, so the protected content and the controls leave together.

**Success-path tests** (`App.characterRecord.test.tsx`, describe "controller hit points on the full-tier sheet", 10 tests; `/sheet` answers 200, nothing forces a 404):
1. the sheet (`Aldric` heading, no fallback note) shows both forms inside **Current State**; Damage 5 sends one POST `{delta:-5}` to the controller route; the character is read once more, the meter shows `4 of 12 hit points`, the sheet is read once only and stays;
2. five affordance cases (temporary only, adjust only, `[]`, no field, unknown code) offer exactly the listed forms;
3. while the re-read is gated both buttons are disabled and the old numbers show; after release the new numbers show and the buttons enable; one POST;
4. a failing re-read after a confirmed change holds the controls, keeps the sheet and shows "Read the character again"; reading recovers; still one POST;
5. a 403 whose next read drops the operations removes both forms and keeps the sheet;
6. a refusal whose next read is the public tier leaves no form, meter or Current State heading and shows the public note; a 404 next read leaves the unavailable page with no form or meter.
The existing summary-fallback tests (sheet 404) pass unchanged.

**Regression probes** (temporary removal of the new wiring; each file restored byte-identically):

| Probe | File | Mutation | Result |
| --- | --- | --- | --- |
| 1 | `pages/CharacterSheetRoutePage.tsx` | the route no longer passes `live` to the sheet | 7 of the 10 new tests fail (every test that needs a control); the 3 no-control cases still pass, as they should |
| 2 | `pages/CharacterSheetPage.tsx` | the sheet page no longer renders the section | the same 7 fail |

SHA-256 before = after: route `8b255abb378a58876175244cbebb04db868e9d2b79a647cc85d2590670905cbd` (probed `d04a16d8e0a63b0a708d5194dc23dfd347b31ff64e93b852ad341028af187f0b`); sheet page `803aa32bd7a4c24dcf2d7a3a779b47e695c9fe30cba72ff8c566854219bf1e7e` (probed `a2d9606e7103db88fcb7c401b1d623654bc8693e9822367d6f13d91fede98db2`).

**Checks.** From a `C:\` path: `npx tsc -b` and `npx eslint .` clean; `npx vite build` succeeds. Vitest over `src/pages`, `src/components/characters`, `CharacterBoundary`, `useCharacter`, `useCharacterSheet`, `WorldRecordWorkspace`, `App.characterRecord`, `App.test` and `selectionArrival.integration`: 109 files, 1825 passed, 1 failed (below). `check_documentation.py` and `git diff --check` pass (line-ending warnings only). No backend, database or server access; no broad suite.

**Failures and reruns, kept separate.**
1. The first probe runner stopped before probing: its pattern for probe 1 matched two places in the route file (the summary fallback also ends in `live={live} />}`), so it asserted and ran nothing. Fixed by anchoring on `sheet={sheet}`; the files had not been touched (verified by hash). The results above are from the corrected run, on the final test file.
2. In the broad vitest run `WorldsPage.filter.test.tsx` failed one test (an announcement count under load; a C06 test this change does not touch). Rerun alone twice: 32 passed each time; with this change stashed: 32 passed. It reads as a load-sensitive intermittent, not a result of this change, and is not claimed as fixed.

**Remaining limits.** jsdom only: no browser or screen-reader pass; focus is not moved after a change. The sheet's own content is not re-read after a change (it carries no hit points). T01, T02 and T03 limits and the earlier §10.8 deviations otherwise stand.

**Status.** T03-R1 is corrected and ready for independent re-review. It is not closed; T03 and combined S01 stay CHANGES REQUIRED until that review, and S01 PR preparation stays blocked.


### 10.11 Independent re-review of T03-R1 and combined S01 (Codex, 2026-12-10)

**Chain and checkout.** Baseline `5a4739ea9b101aab41e494816bceb1cc618e8a4b` -> correction `4858de4379e47ff23bf3fcb10362013f25989a24` -> records head `e27de339a72074cb9fdc87652d167e3962f7ffe0` are in ancestry order. At review start HEAD equaled records head on `phase15/completion`, tracking `origin/phase15/completion` at 0 ahead / 0 behind; the worktree was clean. The correction changes the two sheet route/page files, the route test and portal behavior documentation. No backend or unrelated sheet data code changed. This review changed only records.

**T03-R1: CLOSED. T03 verdict: PASS WITH VERIFICATION LIMITS. Combined S01 verdict: PASS WITH VERIFICATION LIMITS.** The original T03 CHANGES REQUIRED verdict and T03-R1 score 6/10 remain as history in section 10.9. `CharacterSheetRoutePage` now passes the same authorized `character` and `live` handle from `CharacterBoundary` into the successful `CharacterSheetPage` branch; the page mounts the existing `ControllerHitPointsSection` in its Current State panel. No live handle means no control, and the summary fallback continues to pass its own live handle as before. The normal full-tier Characters route now offers the controller operations on the character page when the read lists them.

**Data and refresh consistency.** The actual `CharacterSheet` DTO in `types/characterSheet.ts` has identity/build/ability/skill/proficiency/feature/spell/language/sense/movement data and no current, maximum or temporary HP. `CharacterSheetPage` displays all HP values from the separate character read prop, not from the sheet DTO. The refresh replaces that character read in place. `CharacterSheetBoundary` keeps its successful sheet state mounted, and the stable component/key tree keeps the controller section mounted across an HP read refresh; the unchanged sheet response cannot overwrite the new HP. Tests assert one sheet read, one additional character read, the fresh meter value, and the sheet remaining visible.

The full-sheet tests cover pending and stale holds, failed-refresh read-only recovery with exactly one POST, the lost-operation case where the sheet remains available, and public/unavailable character reads removing the sheet content and controls. Campaign/character scope isolation and superseded requests are carried from the T03 `useCharacter` and component evidence; the full-sheet correction does not add separate campaign-switch cases. Existing sheet routes have a campaign/character key, and `useCharacter.refresh` checks its captured scope and refresh sequence. A successful refreshed character answer controls whether the sheet, summary fallback or unavailable/public view is rendered.

**Correction test assessment and count.** `App.characterRecord.test.tsx`'s successful-sheet describe has exactly 10 collected cases: 1 full both-controls/change case, 5 affordance variants (one operation at a time, empty, absent, unknown), and 4 refresh/revocation/public/unavailable cases. The operation subsets assert only the listed forms. The successful path's `opened()` waits for the full-sheet `Current State` heading (the fallback's summary headings/notice differ), and the test asserts the fallback note is absent; this establishes the `/sheet` success branch rather than a 404 fallback. The change test verifies the controller URL and `{delta:-5}`, one new character read, refreshed `4 of 12` meter, one sheet read, and that the sheet remains. The pending test gates the post-write character read and proves writes stay disabled until it resolves. The failed-read case exposes only a read retry and verifies POST count stays one. Lost operation keeps the sheet while removing forms. Public and unavailable answers remove the meter, protected panel and controls. Existing fallback coverage remains in the same route file and passed in the full-file selection.

**Independent probe.** Removed the route's `live={live}` pass-through to `CharacterSheetPage` and ran the 10 full-tier route cases. Seven failed at the control/amount assertions; the three no-control affordance cases passed. This is the intended discriminating failure. Route file SHA-256 before and after: `8b255abb378a58876175244cbebb04db868e9d2b79a647cc85d2590670905cbd`; probed SHA-256: `d04a16d8e0a63b0a708d5194dc23dfd347b31ff64e93b852ad341028af187f0b`. Restored byte-identically. After restoration, the same filtered route selection passed 10 tests (51 skipped).

**Independent checks.** `npx vitest run` on `App.characterRecord.test.tsx`, `CharacterSheetPage.test.tsx`, `ControllerHitPointsSection.test.tsx` and `useCharacter.test.ts`: 4 files, 145 passed. Separate filtered successful-full-sheet selection before and after the probe: 10 passed, 51 skipped each time. `npx tsc -b` and ESLint on the two changed page files and route test completed cleanly. All portal tests are jsdom; no browser, screen-reader or zoom run is claimed. No backend/database/server or broad suite was run.

**Reported broad failure, kept separate.** Section 10.10 records an implementation-time Vitest run with 1,825 passed and one `WorldsPage.filter.test.tsx` failure (announcement count), plus that test passing alone twice and with changes stashed. Those are implementation-reported results, not this review's run. The isolated and stashed passes do not establish the broad failure's cause, baseline status or load sensitivity. It remains an unresolved verification result for exact-head CI; it was not rerun broadly here and is not represented as fixed.

**Combined S01 and carry-forward.** T01 remains PASS WITH VERIFICATION LIMITS (the standalone library-wrapper transaction boundary is not directly tested). T02/T02-R1 remain PASS WITH VERIFICATION LIMITS (C4 uses a resolver stub rather than a real concurrent clock change; the post-final-statement clock residual remains; no dedicated other-world request assertion). The prior T02 assignment-row race evidence remains as recorded. This review did not rerun backend suites; backend authorization/read evidence and portal shape tests remain separate, not one end-to-end server/browser transaction. T03 is now integrated on the successful full-sheet route, and the reviewed summary surfaces retain their existing behavior.

**Next gate.** T03-R1 is closed. Combined S01 is independently reviewed PASS WITH VERIFICATION LIMITS; no owner acceptance or checkpoint acceptance is implied. Under section 7.3, S01 PR preparation is eligible now, but complete exact-head CI and all owner/checkpoint gates remain required before merge. PR preparation was not performed in this review. No new slice, PR, merge or activation was started.

### 10.12 Delivery-boundary reconciliation (Opus, 2026-12-10)

The owner set C20's delivery boundaries: the checkpoint owns planning and the PR; a slice owns independent review; a task is a commit. The [C20 checkpoint plan](p15-c20-controller-mechanics-plan.md) now governs C20's structure, S02, S03 and the PR gate.

- **Kept as recorded.** §10.1–§10.11, every task review, the T02-R1 and T03-R1 findings and corrections, and the limits carried in §10.11. S01's combined review, PASS WITH VERIFICATION LIMITS, satisfies the slice review gate as it stands. Nothing is rerun to fit the new structure.
- **Superseded prospectively.** §10.11's "S01 PR preparation is eligible now" and the register's "the PR can start with G1". There is no S01-only PR: S01 ships in the single C20 PR, opened after S02 and S03 are independently reviewed ([checkpoint plan §5](p15-c20-controller-mechanics-plan.md#5-checkpoint-pr-gate)). §7.2, §7.3 and §9.2's per-task review and PR text describe how S01 ran and do not apply to later slices.
- **Unchanged.** S01's contracts (§3) and acceptance evidence. S02 and S03 reuse them as the checkpoint plan's §3 states, with one change: S02-T01 makes the `clock_required` message generic.
