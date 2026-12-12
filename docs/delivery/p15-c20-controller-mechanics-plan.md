# P15-C20 checkpoint plan: bounded controller mechanics

**Status (2026-12-11): merged.** [PR #90](https://github.com/NemesisGhost/dnd_ai/pull/90) was merged by the owner as `2ebfbfd8a40e4ce32fec5163946d21a5d6a326f9` (tree identical to the final head `df4a0e9f`); exact-head PR CI `48809791055` and post-merge CI `48843265368` each passed 14/14 ([§10.19](#1019-merge-verification-and-bookkeeping-opus-2026-12-11)). Merged is not accepted: actor-b, browser, accessibility, persona and P15 acceptance keep their gates. This plan governed the whole checkpoint (Opus). S01 is implemented and independently reviewed, PASS WITH VERIFICATION LIMITS ([S01 plan §10.11](p15-c20-s01-hit-points-plan.md#1011-independent-re-review-of-t03-r1-and-combined-s01-codex-2026-12-10)). S02 (F-S02-1 closed, [§10.5](#105-independent-re-review-of-f-s02-1-and-combined-s02-codex-2026-12-10)) and S03 (F-S03-1 to F-S03-3 closed, [§10.13](#1013-independent-re-review-of-f-s03-3-codex-2026-12-11)) are PASS WITH VERIFICATION LIMITS; cross-slice evidence is in §10.15 and G1 is closed in §10.17.

**Baseline:** `phase15/completion` at `9dcac974cd0b94fea4fb59114143b520638c96bc` ("docs: close T03-R1 combined S01 review"), equal to `origin/phase15/completion`; worktree clean apart from ignored local files. Migration head: `165_temporary_hit_points_effect`. `origin/main` is the C19 merge `452aca8f0f23e611e90afcca4687bacd907cdb17`, an ancestor.

**Register rows:** [P15-C20](work-register.md#p15-c20); [S01](work-register.md#p15-c20-s01) and its tasks; [S02](work-register.md#p15-c20-s02), [S02-T01](work-register.md#p15-c20-s02-t01), [S02-T02](work-register.md#p15-c20-s02-t02), [S02-T03](work-register.md#p15-c20-s02-t03); [S03](work-register.md#p15-c20-s03), [S03-T01](work-register.md#p15-c20-s03-t01), [S03-T02](work-register.md#p15-c20-s03-t02), [S03-T03](work-register.md#p15-c20-s03-t03). Downstream: [actor-b](work-register.md#actor-b).

**Document roles.** This plan governs C20's delivery structure, S02, S03 and the checkpoint PR. The [S01 plan](p15-c20-s01-hit-points-plan.md) stays the authority for S01's contracts (§3), acceptance cases (§6) and evidence (§10); it is not repeated here. Where the S01 plan's review, PR or prompt text conflicts with §1 below, this plan wins prospectively (S01 plan §10.12).

**Governing sources:**
- [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md): §2.5, **§2.5a (OD-3 allow-list)**, §2.8 (controller lock order and named intents), §2.9, §3.1.1 (ownership versus possession, OD-20), §3.3, §3.7 (ED-12), A-1, A-2 and **§4.11 (material timeline history)**.
- [ADR 0023](../adr/0023-rules-engine-calculation-validation-and-source-authorization.md) §6 (OD-10: campaign canon editors manage campaign rules).
- The [C18 plan](p15-c18-conditions-resources-cutover-plan.md) §8.6 (the C20 handoff: resource and condition intents, the OD-10 designation, the character anchor lock) and the [C19 plan](p15-c19-item-state-cutover-plan.md) §3 and [OD-C19-2](p15-c19-item-state-cutover-plan.md#c19-owner-decisions) (destroyed items).
- [DEVELOPMENT §11.3](../DEVELOPMENT.md#113-phase-15-verification) (verification and delivery boundaries), [test grading](test-grading.md), [DATABASE_CONVENTIONS](../DATABASE_CONVENTIONS.md), [ACCESS_CONTROL](../api/ACCESS_CONTROL.md).

## 1. Delivery structure (owner direction, 2026-12-10)

| Level | Boundary | In C20 |
|---|---|---|
| Checkpoint | Planning and PR | This one plan covers every remaining C20 slice. One C20 PR, opened only after every slice is independently reviewed (§5). No slice-only PR, and no separate planning gate per slice |
| Slice | Independent review | One independent review (Luna) per completed slice, over the slice's whole commit range. CHANGES REQUIRED leads to correction commits and a re-review of the correction; nothing else of the slice is reopened |
| Task | Commit | Each task is one implementation commit, made in the planned order with no review gate between tasks. After the slice's last task, one records commit adds the slice record and marks the slice ready for review |

Stops between tasks happen only for a §7 stop condition or a repository requirement (for example a failing check that the task cannot fix inside its scope).

**S01 reconciliation.** S01 ran under the earlier per-task review flow: each of T01–T03 was reviewed, two corrections were re-reviewed, and the combined slice passed with verification limits. That evidence is kept at its original scope and is not rerun. S01 satisfies the slice review gate as it stands. Its §10.11 "S01 PR preparation is eligible" and the register's "the PR can start with G1" are superseded: S01 ships only in the single C20 PR. Record: [S01 plan §10.12](p15-c20-s01-hit-points-plan.md#1012-delivery-boundary-reconciliation-opus-2026-12-10).

## 2. Checkpoint scope, order and dependencies

| Slice | Outcome | State | Depends on |
|---|---|---|---|
| S01 | A controller adjusts current HP and sets temporary HP ([S01 plan](p15-c20-s01-hit-points-plan.md)) | Reviewed, PASS WITH VERIFICATION LIMITS | g1-live (met) |
| S02 | A controller spends and recovers tracked resources, and applies or removes conditions the GM designated self-manageable for the campaign | Next; ready for Sonnet | C18 merged (met); S01's controller scope (reviewed) |
| S03 | A controller equips, unequips, attunes and ends attunement for items the character holds in the campaign | After S02's review | C19 merged (met); S01's scope; S02-T01's generic clock message |

S02 goes first because the register orders it first and S03 builds on S02-T01's shared change to the clock message. The slices touch different state families; the only shared code is the allow-list, the controller modules and the character read, which each task extends additively.

**Not in C20:** maxima, builds, death saves, exhaustion, death, revival or any condition written as a consequence of 0 HP; resource creation, deletion or maximum changes; consume, damage, repair, destroy, award, transfer, ownership or `assign_to_holder`; encounter commands; Foundry access to controller routes; canonization, historical replay, shared-material conflict handling or any Phase 16 dependency (ADR §4.11).

## 3. Shared controller contract (reused from S01, unchanged)

Every S02 and S03 intent reuses S01's reviewed mechanism; nothing here changes it.

- **Rule and allow-list:** `domain/controller_operations.py`. `controller_operation_refusal` and `controller_operations_for` judge an allow-listed code against the caller's in-effect assignment, the matrix's `character.edit_mechanical_state`, a whole-character deny (404) and a capability deny. A role, a legacy relationship row, a revelation, a resource-grant `allow` and `canon.edit` confer nothing. S02 and S03 only add codes to `CONTROLLER_OPERATIONS`.
- **Scope:** `lock_controller_operation_scope` (`commands/_controller_operations.py`): prefix, the character's entity row `FOR SHARE`, the caller's live assignment rows `FOR SHARE`, a fresh access context, the rule registered with the request's `AuthorizationPlan`, the canon-and-active check. Family locks come after it, in the order each slice states.
- **Clock:** `controller_operation_time`: the campaign's effective clock, resolved once; none is 409 `clock_required`; a moved clock is 409 `stale_write`. The caller never supplies a world time.
- **Routes:** route dependency `campaign.view`; the rule runs in a pre-check before the idempotency lookup and before body validation; `plan.finalize` is the last statement on every path, replays included; OIDC only (a Foundry principal is refused); unknown body fields are 422; `details` and free-text notes are at most 1,000 characters; one `audit.change_log` row per changed call with the intent's name; no audit or event on a no-op.
- **Attribution:** every effect gets `record_effect_attributions` to the route campaign with the controller as authorizing user (the shared implementations already do this).
- **Read affordance:** `controller_operations` on the character read (summary and full tiers; `[]` for a Foundry principal; absent from the public tier).
- **Refusal shape:** 404 for a caller who cannot discover the character, 403 `controller_operation_denied` otherwise; no refusal carries another campaign's state or another player's rights.

One shared text changes in S02-T01: `ControllerClockRequiredError.safe_message` becomes "Set the campaign time before changing this character." The portal maps `clock_required` by code, so its copy is unaffected.

## 4. Slices

### 4.1 S02: resources and designated conditions

#### 4.1.1 Outcome

A controller in a campaign can, from the character's page there:
- spend or recover a resource the campaign already tracks for the character, within `0..maximum`;
- apply or remove a condition that the campaign's GM has designated self-manageable.

With no designation, no condition is self-manageable. A GM (campaign `canon.edit`) designates and un-designates conditions for the campaign on the campaign settings page. Every change is campaign-local, event-backed and attributed.

#### 4.1.2 Inventory at the baseline

| Item | Current fact | Source |
|---|---|---|
| Resource writer | `_adjust_character_resource_impl`: signed `delta`; locks the route campaign's row `FOR UPDATE`; **no clamp**: an out-of-range result fails the table's CHECK and becomes the generic 400 `validation_failed`; equal result is a no-op; event `resource_adjusted`, effect `current_amount`, attribution | `commands/character_state.py` |
| Untracked resource | `CharacterResourceNotTrackedError`, 404 `not_found`, identical to an unknown definition; rows exist only through the administrative `track_character_resource` (OD-C18-1) | as above |
| Condition writers | `_apply_character_condition_impl` (version check, `condition_ruleset_mismatch`; already applied is a no-op) and `_remove_character_condition_impl` (absent is a no-op); events `condition_applied` / `condition_removed`, effect `condition_id`; a concurrent duplicate apply is the generic 409 (C18 IF-C18-7) | as above |
| Canonical routes | `POST …/characters/{cid}/resources`, `…/conditions`, `…/conditions/{condition_id}/remove`: `canon.edit`, Foundry `character_state_sync`, caller-supplied `world_time_id` | `api/character_state.py` |
| Designation | **None exists.** ADR §2.5a requires it; C18 §8.6 assigns it to C20 | repository search |
| Character read | Conditions carry `condition_code` and `source_description`; resources carry `resource_code`, `current_amount`, `maximum_amount`. **No ids**, so a client cannot name either in a write | `api/characters.py` |
| GM condition list | `GET /campaigns/{id}/authoring/npc-runtime-options` (campaign `canon.edit`) lists the pinned ruleset's conditions and resources | `api/npc_portrayal.py` |
| Portal | Conditions and resources render read-only in both Current state panels (`CharacterPanels`, `CharacterSheetPage`); `CampaignSettingsPage` shows the campaign's ruleset | `portal/src/pages` |
| Exhaustion | A G1 level on `campaign_character_state`, not a condition row; outside the allow-list | C18 §8.6 |

#### 4.1.3 Contracts

**Allow-list codes:** `adjust_character_resource`, `apply_character_condition`, `remove_character_condition` (the canonical command names, as in S01).

| Intent and route | Body | Result |
|---|---|---|
| `controller_adjust_character_resource`: `POST /campaigns/{campaign_id}/characters/{character_id}/controller/resources` | `resource_definition_id: uuid`; `delta: int` in `-10000..10000`; `session_id`; `details` | `event_id`, `previous_amount`, `new_amount`, `changed` (the canonical response) |
| `controller_apply_character_condition`: `POST …/controller/conditions` | `condition_id: uuid`; `source_description: str \| null` (at most 1,000); `session_id`; `details` | `event_id`, `changed` |
| `controller_remove_character_condition`: `POST …/controller/conditions/{condition_id}/remove` | `session_id`; `details` | `event_id`, `changed` |
| `designate_self_manageable_condition`: `POST /campaigns/{campaign_id}/self-manageable-conditions` | `condition_id: uuid` | `condition_id`, `changed` |
| `end_self_manageable_condition_designation`: `POST …/self-manageable-conditions/{condition_id}/end` | empty object | `condition_id`, `changed` |
| `list_self_manageable_conditions`: `GET /campaigns/{campaign_id}/self-manageable-conditions` | none | `[{condition_id, code, name}]`, the campaign's current designations, sorted by name |

The two designation writes need campaign `canon.edit` (OD-10), are OIDC only, accept `Idempotency-Key`, and write one audit row per change. The list needs `campaign.view`: the designation is a campaign rule its players may read, and it names only rules reference data.

**Resource bounds (C20-R10).** `_adjust_character_resource_impl` gains an explicit check after its row lock and before the event insert: a result below 0 or above `maximum_amount` raises `CharacterResourceOutOfBoundsError` (400 `resource_out_of_bounds`, a fixed message with no amount). The status is the same 400 the CHECK gives today; only the code becomes specific, on both routes. Nothing is clamped: a spend the character cannot afford is refused, not reduced. Spends and recoveries are deltas, so concurrent changes serialize on the row and cannot lose an update; no compare value is needed.

**Designation storage (revision 166, C20-R11).** `166_self_manageable_conditions` (30 characters), after `165_temporary_hit_points_effect`. New table `campaign.campaign_self_manageable_conditions`:
- `campaign_self_manageable_condition_id` UUID primary key; `campaign_id` → `campaign.campaigns`; `condition_id` → `rules.conditions`; `designated_by_user_id` → `security.users`, `designated_at` `TIMESTAMPTZ`; `ended_by_user_id`, `ended_at` (both null or both set; `ended_at >= designated_at`).
- A partial unique index on `(campaign_id, condition_id) WHERE ended_at IS NULL`; FK indexes; table and column comments; grants by the conventions (runtime select, insert and update; no delete).
- The V1 version rule of revision 157 (the condition belongs to the campaign's pinned ruleset version) as a trigger backstop, reusing that function pattern.
- Rows are history: a designation is ended by setting `ended_*`, never edited otherwise or deleted. A new designation after an end is a new row.
- It is a campaign rule, not world state: no event, an audit row per change (CLAUDE.md rule 6's administrative source).
- **Downgrade:** refuse by name when any row exists; otherwise drop the table and its function. `alembic check` clean.

**Designation commands.** `lock_operation_scope` (`canon.edit`), then an advisory transaction lock keyed `campaign.self_manageable_condition:{campaign}:{condition}`, then the current row `FOR UPDATE`. Designate: unknown condition 400 `validation_failed`; other version 400 `condition_ruleset_mismatch` (the existing error); already designated `changed=false`. End: none current `changed=false`; ending leaves applied conditions in place (C20-R12).

**Condition intents.** After the controller scope: read the current designation row for `(route campaign, condition_id)` **`FOR SHARE`**. None is 403 `condition_not_self_manageable`, a fixed message; the caller can discover the character and may read the designation list, so it discloses nothing. A nonexistent or other-version id is simply not designated. Then the clock, then the unchanged shared implementation. Designation governs both apply and remove: a designated condition the GM applied may be removed by the controller, and an undesignated condition cannot be removed by the controller even if the controller applied it while it was designated (C20-R12).

**Lock order (S02).** Controller: scope prefix → character entity `FOR SHARE` → assignment rows `FOR SHARE` → fresh context and rule → (conditions) designation row `FOR SHARE` → the state row `FOR UPDATE` inside the shared implementation. Designation writer: canon scope prefix → advisory lock → designation row `FOR UPDATE`. GM canonical writes: the state row only. No path takes these in another order, so no cycle forms: an end that commits first refuses the controller; a controller holding the share lock makes the end wait until it commits.

**Read changes.** `CharacterConditionResponse` gains `condition_id`; `CharacterResourceResponse` gains `resource_definition_id` (additive, same tiers, through `queries/character.py`). `controller_operations` includes the three codes for a controller whether or not any condition is designated; the portal reads the list to decide what to offer.

#### 4.1.4 Portal (S02-T03)

- **Resources.** In both Current state panels, for each resource row when `adjust_character_resource` is offered: an amount field (`1..10000`) with **Spend** and **Recover** buttons (signed delta). `resource_out_of_bounds` shows "Not enough left" or "Already at the maximum", with the fresh value after the re-read. A 404 re-reads and the row disappears if the campaign stopped tracking it.
- **Conditions.** When either condition code is offered, the section reads `GET …/self-manageable-conditions`. **Remove** appears on an applied condition whose `condition_id` is designated. An **Apply** select lists designated conditions not applied. `condition_not_self_manageable` shows "This condition is no longer self-manageable here" and re-reads both the list and the character. Without a designation the section says nothing about conditions.
- **GM designation.** On `CampaignSettingsPage`, only where the page already offers GM-only controls: the current designations with **Stop** per row, and **Add** from the `npc-runtime-options` conditions not yet designated. If the page has no GM gate to reuse, stop (§7). *(F-S02-1 correction, 2026-12-10: the panel lives on its own `canon.edit` page, `/app/:campaignId/player-conditions`, linked from Game master tools on Campaign Home, because Campaign Settings is gated by `access.manage`; see §10.4.)*
- **Shared S01 behavior.** One `useAuthoringMutation` per form (same key and body on retry; a confirmed refusal is not retried), busy and held until the re-read completes, the shared announcer, labelled fields and keyboard submission. No new route or navigation entry. `docs/reference/portal-behavior.md` updated.

#### 4.1.5 Tasks

Baseline for S02-T01: the commit that adds this plan. Each task is one commit; T02 and T03 start from the previous task's commit with no review between.

##### <a id="c20-s02-t01"></a>S02-T01: controller resource spend and recovery

**Files:** `domain/controller_operations.py` (code, intent name, generic clock message), `commands/character_state.py` (`CharacterResourceOutOfBoundsError` and the check), `commands/controller_character_state.py`, `api/controller_character_state.py`, `queries/character.py` and `api/characters.py` (`resource_definition_id`), ACCESS_CONTROL's controller-operation section, the operation catalog (`docs/api/play-and-integrations.md`), the route registries (R01 route plans and manifest, world-gate registry, scenario route manifest), the controller structure test and allow-list pins.

| ID | Acceptance case (`tests/database/test_controller_resources.py` unless noted) |
|---|---|
| RS1 | A primary controller spends 3 → 2 and recovers 2 → 3: event `resource_adjusted`, effect `current_amount`, attribution `authorized_at_write` to the route campaign with the controller, audit `command_name` = the intent, participant the character |
| RS2 | Spending past 0 or recovering past the maximum → 400 `resource_out_of_bounds` with no amount in the body; nothing written. The canonical route gives the same code (an existing test that pinned `validation_failed` is adapted with a test-grading line) |
| RS3 | `delta` 0 → `changed=false`, no event or audit |
| RS4 | An untracked resource, an unknown id and another version's definition → the identical 404 `not_found`; nothing written |
| RS5 | Cross-campaign: an assignment in A gives nothing in B on the same timeline (403 or 404 by visibility); A's spend leaves B's row and reads unchanged |
| RS6 | Refused, nothing written: no assignment, revoked, dated and not in effect, legacy `primary_controller` row, resource-grant `allow`, GM with only `canon.edit`, another character, a `character.edit_mechanical_state` deny (403); a whole-character deny (404) |
| RS7 | Co-controller allowed; still allowed after the primary is revoked |
| RS8 | Race: two concurrent spends of the last unit (controller and GM) serialize on the row (wait observed in `pg_locks`); one succeeds, the other is 400 `resource_out_of_bounds`; no sleep |
| RS9 | Revocation race, both orders, one case each (S01 C13/C14 pattern) |
| RS10 | Idempotent replay returns the stored receipt; replay after revocation is refused |
| RS11 | Event at the effective clock; no clock → `clock_required` with the generic message; moved clock → `stale_write` (resolver stub, as S01 C4) |
| RS12 | Read: `controller_operations` holds `adjust_character_resource` for a controller and `[]` otherwise; resource rows carry `resource_definition_id`; public tier unchanged |
| RS13 | Body bounds and unknown fields (`world_time_id`, `maximum_amount`, `character_id`) → 422; Foundry principal refused |
| RS14 | Structure (unit): allow-list exactly S01's two codes plus this one; controller modules never call `lock_operation_scope`, a canonical public wrapper or `canon.edit`; the canonical resource route keeps `canon.edit` and its Foundry scope |

**Probes:** (1) remove the out-of-bounds check → RS2's code assertion fails; (2) remove the code from the allow-list → RS1 is 403; (3) move the rule after the idempotency lookup → RS10's revoked replay returns a receipt.

##### <a id="c20-s02-t02"></a>S02-T02: designated self-manageable conditions

**Files:** revision 166 and its table definition in `persistence/tables/campaign.py`; a designation command module (`commands/self_manageable_conditions.py`) and route module; `domain/controller_operations.py` (two codes, two intent names, `ConditionNotSelfManageableError`); the controller command and route modules; `queries/character.py` and `api/characters.py` (`condition_id`); the database model, table inventory, ACCESS_CONTROL, operation catalog and route registries.

| ID | Acceptance case (`tests/database/test_self_manageable_conditions.py`, `test_controller_conditions.py`) |
|---|---|
| CD1 | GM designates `prone`: one row, one audit row; again → `changed=false`; end → row ended and kept; designate again → a second row; the history shows both |
| CD2 | Designation refused: without `canon.edit`; Foundry principal; unknown id (400); another version's condition (400 `condition_ruleset_mismatch`); a raw mismatched insert is refused by the trigger |
| CD3 | Two concurrent designations of one condition: the second waits on the advisory lock (observed) and returns `changed=false`; one current row |
| CD4 | List: a campaign member sees the current designations only, sorted; another campaign's designations never appear; a non-member is refused as other campaign reads are |
| CD5 | Controller applies designated `prone`: row, event `condition_applied`, effect `condition_id`, attribution, audit with the intent's name; again → no-op; remove → `condition_removed`; remove when absent → no-op |
| CD6 | Undesignated condition (none designated; or a GM-applied undesignated one; or a nonexistent id) → 403 `condition_not_self_manageable` for apply and remove; nothing written |
| CD7 | Designation in A does not make the condition self-manageable in B; an assignment in A gives nothing in B; A's apply is invisible in B |
| CD8 | Ending a designation leaves the applied condition; the controller's remove is then 403; the GM's canonical remove works |
| CD9 | Race: a controller apply holding the designation `FOR SHARE` makes a concurrent end wait (observed); end committed first → the apply is refused |
| CD10 | The RS6 refusal matrix and RS10 idempotency for apply and remove (one case each where the S01 helper already covers the mechanism) |
| CD11 | Read: conditions carry `condition_id`; both codes in `controller_operations` for a controller; `[]` otherwise |
| CD12 | Revision 166: upgrade; downgrade refused with a row present; clean downgrade without; `alembic check` |
| CD13 | Structure: allow-list is S01 + S02 codes; designation routes in every registry; canonical condition routes unchanged |

**Probes:** (1) skip the designation check → CD6 fails; (2) read the designation without `FOR SHARE` → CD9's observed wait disappears; (3) drop the campaign filter from the designation read → CD7 fails; (4) drop the advisory lock → CD3 ends in a unique-index 409.

##### <a id="c20-s02-t03"></a>S02-T03: portal controls and GM designation

**Files:** new `ControllerResourcesSection` and `ControllerConditionsSection` rendered next to `ControllerHitPointsSection` in both Current state panels; a self-manageable-conditions panel in `CampaignSettingsPage`; `types/character.ts` (ids); API helpers; tests; `portal-behavior.md`.

| ID | Acceptance case (vitest, from a `C:\` path) |
|---|---|
| PS1 | Each control offered only for its listed code, on the detail page, the sheet and the workspace; nothing for `[]` or the public tier |
| PS2 | Spend 2 sends `delta: -2`; Recover 1 sends `delta: 1`, each with `resource_definition_id`; the announcement states the server's new amount |
| PS3 | `resource_out_of_bounds`: message, one re-read, no retry; a 404 re-read drops the row |
| PS4 | Remove offered only on designated applied conditions; Apply lists only designated, not-applied conditions; nothing shown with no designation |
| PS5 | `condition_not_self_manageable`: message, list and character re-read, the control disappears |
| PS6 | GM panel: listed designations, Add from the runtime options, Stop; absent for a non-GM |
| PS7 | Busy and held until the re-read; a lost response retried with the same key and body; refusal and 403/404 handling as S01 |
| PS8 | Labelled fields, keyboard submission, validation of amounts |

**Probes:** (1) render resource controls without the code → PS1 fails; (2) Spend sends a positive delta → PS2 fails; (3) offer Remove on an undesignated condition → PS4 fails.

#### 4.1.6 S02 slice review

After S02-T03's commit, Sonnet adds the slice record (§8) and marks S02 ready for review. Luna reviews the whole S02 range (§9.2): ancestry, scope, the contracts above, policy and tests, rerunning at least one probe per task. CHANGES REQUIRED: Sonnet adds correction commits plus a correction record; Luna re-reviews the correction. S03 starts after S02 is reviewed PASS or PASS WITH VERIFICATION LIMITS.

### 4.2 S03: equipment and attunement

#### 4.2.1 Outcome

A controller in a campaign can equip or unequip an item the character holds there, attune to a held item that needs attunement (within the three-item limit and the campaign's ruleset version), and end that attunement. Ownership never changes. Another campaign's possession, equipment, attunements and limit are untouched.

#### 4.2.2 Inventory at the baseline

| Item | Current fact | Source |
|---|---|---|
| Canonical commands | `equip_item`, `unequip_item` (`_state_operation`), `attune_item`, `end_item_attunement`. Each **public command takes `lock_operation_scope` (`canon.edit`) itself**: there is no internal implementation a controller could call (ADR §2.8 requires one) | `commands/item_operations.py` |
| Locks | Scope; attune: ED-12 check, then the advisory lock `campaign.item_attunement:{campaign}:{character}`; `_begin`: item in world, `require_state_targetable` (entities `FOR SHARE` in id order), item instance `FOR UPDATE`, the route campaign's state, inventory and attunement rows `FOR UPDATE`; then the token compare | as above |
| Preconditions | Equip/unequip: the item has a holder (any holder) and is not destroyed; attune: requires attunement, not attuned, held by the character, under 3 active, same version (ED-12); end: an open attunement and the end time after the start | as above |
| Token | `expected_last_event_id` = the route campaign's `campaign_item_state.last_event_id` (null when none); mismatch 409 `stale_write` (`campaign_item`) | as above |
| Routes | `POST /campaigns/{cid}/items/{iid}/equip`, `unequip`, `attune` (body names `character_id`), `end-attunement`: `canon.edit`; they answer with the GM item-authoring view (`_view_json`) | `api/item_authoring.py` |
| Read | The character inventory read (`GET …/characters/{cid}/inventory`) gives a controller (`view_full`) the full row: `is_equipped`, `is_attuned`, `is_destroyed`, `last_event_id`, identification-gated `properties`. **No `requires_attunement`**: today only GM authoring reads show it | `api/characters.py`, `queries/inventory.py` |
| Identification | `knowledge.item_identification` per knower on the timeline; `fully_identified` reveals the properties | `queries/inventory.py` |
| Destroyed items | OD-C19-2: equip and attune reject a destroyed item; ownership is kept | C19 plan |
| Portal | `CharacterInventoryPanel` lists rows read-only (record-nav section, editors' workspace, the inventory-only route page). The sheet has no inventory | `portal/src/components/InventoryPanels.tsx` |

**Findings.** F-S03-1: an internal implementation must be extracted without behavior change before a controller can reuse it (S03-T01). F-S03-2: the canonical refusals distinguish an item that exists elsewhere (`item_not_held`, `item_destroyed`, `stale_write`) from one that does not exist, so a controller must be judged on possession first (§4.2.3). F-S03-3: offering attunement reveals `requires_attunement`, which identification gates (C20-R13). F-S03-4: the canonical response is the GM view and is not reused.

#### 4.2.3 Contracts

**Allow-list codes:** `equip_item`, `unequip_item`, `attune_item`, `end_item_attunement`.

| Intent | Route (`POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/…`) |
|---|---|
| `controller_equip_item` | `equip` |
| `controller_unequip_item` | `unequip` |
| `controller_attune_item` | `attune` |
| `controller_end_item_attunement` | `end-attunement` |

**Body (all four):** `expected_last_event_id: uuid | null` (required key; null means the campaign has no state for the item yet); `session_id`; `note` (at most 1,000). No `character_id`, holder, container, location, ownership, quantity, world time or amount.

**Response (all four):** `event_id`, `item_instance_id`, `last_event_id` (the new token), `is_equipped`, `is_attuned`. It is a controller receipt, not the GM item view, so no GM-only field can leak.

**Order.**
1. The controller scope on the path character.
2. `validate_session_campaign`.
3. `controller_operation_time`.
4. **The possession pre-check** (no lock): the item is a published (`canon`, `active`) item instance in the campaign's world, and the route campaign's inventory entry has `holder_entity_id` equal to the path character. Otherwise the 404 `not_found` body of a nonexistent item (C20-R15). Only directly held items qualify, as canonical equip already requires a holder (C20-R14).
5. **Attune only:** the character's identification of the item on the campaign's timeline is `fully_identified`; otherwise `attunement_not_allowed`, the same body as an item that needs no attunement (C20-R13).
6. The extracted internal implementation, with `required_holder_id` = the path character. It repeats the holder check under the item locks, **before the token compare**, and raises the same 404, so a race that moves the item away never discloses a stale token or a destroyed flag. For attune, `character_id` is the path character; for end, the open attunement must belong to the path character (else `attunement_not_allowed`).

**Lock order (S03).** Controller: scope prefix → character entity `FOR SHARE` → assignment rows `FOR SHARE` → fresh context and rule → (attune) ED-12 check and the per-(campaign, character) advisory lock → `require_state_targetable` (`FOR SHARE`, id order; the character is already share-locked) → item instance `FOR UPDATE` → the route campaign's rows `FOR UPDATE`. The canonical path is scope → (attune) advisory → the same item locks. Revocation takes the campaign row and the character entity `FOR UPDATE` and no item lock. No cycle forms.

**Semantics.** The canonical preconditions and errors apply unchanged once possession is established: `item_destroyed`; `item_operation_invalid` (already equipped or unequipped); `attunement_not_allowed` (limit, not attunable, already attuned); `item_definition_version_mismatch` (ED-12); `item_operation_invalid` for an end at a time not after the start. The controller cannot choose a time, so attuning and ending at the same campaign time is refused until the GM advances the clock. Ownership and its token are never read or written. A held destroyed item stays refused (OD-C19-2).

**Read changes.** `InventoryItemResponse` gains `requires_attunement: bool | null`: the value for a GM (`reveal_all_properties`) or when the holder's identification is `fully_identified`, otherwise null. The restricted (`inventory_only`) row is unchanged. `controller_operations` gains the four codes.

#### 4.2.4 Portal (S03-T03)

`CharacterInventoryPanel` takes optional `controllerOperations` and `characterLive`. Surfaces that read the character (the record-nav inventory section, the editors' workspace) pass them. The inventory-only route page never reads the character and offers no control. Per row, only for listed codes and never for a destroyed item:
- **Equip** or **Unequip** from `is_equipped`;
- **Attune** when `requires_attunement === true` and not attuned;
- **End attunement** when `is_attuned`.

Each sends `expected_last_event_id` from the row.

| Outcome | Portal behavior |
|---|---|
| Success | The inventory is read again |
| `stale_write` | "This item changed since you last looked"; the inventory is read again |
| 404 | "Your character no longer carries this item"; the inventory is read again |
| `attunement_not_allowed` | "Can't attune: at the limit or not attunable" |
| `item_definition_version_mismatch` | Its own message |
| `item_destroyed` | Its own message |

Busy, hold, retry, announcer and accessibility follow S01. `portal-behavior.md` is updated.

#### 4.2.5 Tasks

S03-T01's baseline is the S02 review record commit (or S02's re-review record).

##### <a id="c20-s03-t01"></a>S03-T01: extract the shared item-operation implementations

A behavior-preserving refactor of `commands/item_operations.py`:
- `_state_operation_impl` (equip and unequip; consume, damage, repair and destroy keep calling it from their public wrappers unchanged), `_attune_item_impl` and `_end_item_attunement_impl` each take the world, timeline, campaign, resolved time and normalized note, plus an optional `required_holder_id` (and `required_attuned_character_id` for end).
- Each public command keeps its order: normalize, `_scope_and_time` (scope, session check, time), then the implementation.
- `_attune_item_impl` begins with the ED-12 check and the advisory lock, exactly where they run today.
- `_begin` gains `required_holder_id`, checked after `_load` and before the token compare, raising the not-in-world `EntityNotFoundError`. Canonical callers pass none.

| ID | Acceptance case |
|---|---|
| IX1 | The existing item-operation command, route, correction, isolation and C19 tests pass **unmodified** (Sonnet lists the files and counts) |
| IX2 | `_begin` with a `required_holder_id` that differs from the holder, together with a stale token, raises the 404, not `stale_write` (database test) |
| IX3 | Structure: each public command calls `_scope_and_time` once and then its implementation; no implementation calls `lock_operation_scope` |

**Probe:** move the holder check after the token compare → IX2 fails.

##### <a id="c20-s03-t02"></a>S03-T02: controller equipment and attunement intents

**Files:** `domain/controller_operations.py` (four codes, intent names), new `commands/controller_items.py` and `api/controller_items.py`, `queries/inventory.py` and `api/characters.py` (`requires_attunement`), ACCESS_CONTROL, the operation catalog, the route registries, structure tests and pins.

| ID | Acceptance case (`tests/database/test_controller_items.py`, `test_controller_items_races.py`) |
|---|---|
| EQ1 | Equip then unequip a held item: `is_equipped` toggles; event and effects as canonical; the token advances; attribution to the route campaign with the controller; audit with the intent's name; `item_ownership` byte-identical |
| EQ2 | Attune a held, fully identified, attunement item: an attunement row; the fourth is refused `attunement_not_allowed`; another version's item → `item_definition_version_mismatch` |
| EQ3 | End attunement: the row is ended at the clock; an item not attuned → `attunement_not_allowed`; same-clock end after attune → `item_operation_invalid` |
| EQ4 | An item held by another character, in a container, at a location, unplaced, nonexistent, in another world or unpublished → the identical 404 body, for all four intents, also with a stale token |
| EQ5 | A stale token on a held item → 409 `stale_write`; nothing written |
| EQ6 | Attune an unidentified or partially identified attunement item → `attunement_not_allowed`, the same body as a non-attunable item; the read shows `requires_attunement` null for it, a boolean when fully identified, and the value to a GM |
| EQ7 | A held destroyed item: equip and attune → `item_destroyed` |
| EQ8 | Cross-campaign: K's equip and attune in A leave B's rows, attunement count and reads unchanged; an assignment in A gives nothing in B; an item K holds in A but not in B is 404 for a B controller |
| EQ9 | The RS6 refusal matrix for one intent of each kind; co-controller allowed |
| EQ10 | Race: controller attune and GM attune for the same character's third and fourth slots serialize on the advisory lock (observed); the limit holds. Revocation race, both orders, one case each |
| EQ11 | Race: controller equip and GM transfer of the same item serialize on the item row; whichever commits second is refused (`item_equipped`, or the 404) |
| EQ12 | Idempotent replay; replay after revocation refused |
| EQ13 | Clock: event at the effective clock; `clock_required`; moved clock `stale_write` |
| EQ14 | Body: unknown fields (`character_id`, `ownership`, `world_time_id`, `holder_entity_id`) → 422; Foundry refused |
| EQ15 | Structure: the allow-list is exactly the nine C20 codes; `controller_items` never calls `lock_operation_scope`, a public item command, `transfer_in_context`, `award_item` or `change_item_ownership`; canonical item routes unchanged |

**Probes:** (1) pass no `required_holder_id` and skip the pre-check → EQ4's other-holder equip succeeds; (2) drop the identification gate → EQ6 fails; (3) drop the assignment-row `FOR SHARE` → EQ10's observed revocation wait disappears.

##### <a id="c20-s03-t03"></a>S03-T03: portal inventory controls

**Files:** `InventoryPanels.tsx`, the record-nav and workspace call sites, an API helper, types, tests, `portal-behavior.md`.

| ID | Acceptance case (vitest) |
|---|---|
| PI1 | Controls only for listed codes and only where the panel gets the character read; none on the inventory-only route, the public tier or `[]` |
| PI2 | Equip/Unequip/Attune/End attunement offered per the row's flags; none for a destroyed row; Attune only when `requires_attunement === true` |
| PI3 | Each request carries the row's `expected_last_event_id` and no other field but `session_id`/`note` |
| PI4 | Success re-reads the inventory and announces the result |
| PI5 | `stale_write`, 404, `attunement_not_allowed`, `item_definition_version_mismatch`, `item_destroyed` messages, with the re-read where §4.2.4 says |
| PI6 | Busy and held until the re-read; retry with the same key and body; a confirmed refusal not retried |
| PI7 | Accessible names and keyboard use |

**Probes:** (1) offer Attune when `requires_attunement` is null → PI2 fails; (2) send a stale token from an earlier read → PI3 fails.

#### 4.2.6 S03 slice review

As §4.1.6, over the S03 range. Its review also checks that S01's and S02's controller behavior is unchanged by S03-T01's refactor (the canonical item tests unmodified, the allow-list pins).

## 5. Checkpoint PR gate

After S02 and S03 are each reviewed PASS or PASS WITH VERIFICATION LIMITS:

1. **Checkpoint preparation (Sonnet, one task commit and a records commit).**
   - **Cross-slice integration acceptance**, `tests/scenario/test_p15_c20_controller_mechanics.py`:
     - X1: one controller in campaign A makes all nine changes (HP, temporary HP, spend, apply, remove, equip, unequip, attune, end). Each is attributed to A, and campaign B on the same timeline reads and stores nothing new.
     - X2: after revocation every intent is refused and the read lists `[]`.
     - X3: a co-controller keeps all nine after the primary is revoked.
     - X4: a `character.edit_mechanical_state` deny blocks all nine and leaves reads alone.
     - X5: the read lists exactly the nine codes for a controller.
     - X6: no controller intent writes ownership, location, lifecycle, maxima or a death-related field; ownership rows are byte-identical across X1.
   - **Changed-module coverage record:** line coverage for each backend module C20 changed, from the targeted runs with `--cov` for those modules (or CI's coverage output if the workflow produces it), read against the >85% floor; gaps named with a disposition.
   - **Checks CI omits:** read the workflow and record which of the documentation checker, PR-range `git diff --check`, `uv lock --check` and `alembic check` it runs; run and record the rest on the final head.
2. **PR.** The owner opens, or asks for, one PR from `phase15/completion` to `main` covering S01–S03. Complete CI must pass on the **exact final PR head**; any head change needs CI again. Failures and reruns are recorded separately and never replaced by a green rerun.
3. **Merge** is the owner's act. Merge readiness means: every slice independently reviewed, the X cases and slice cases passing, the coverage and omitted-check records present, and exact-head CI green.

| Event | What it establishes | What it does not |
|---|---|---|
| PR and merge readiness | The gate above | Acceptance of any kind |
| Merge | C20 is on `main` | Checkpoint or P15 acceptance |
| Checkpoint acceptance ([actor-b](work-register.md#actor-b)) | The owner records the shipped allow-list, named intents, campaign isolation, revocation and the profile-writer gate | Browser, accessibility or persona results |
| Final P15 acceptance ([p15-integration](work-register.md#p15-integration) and the P15 release boundary) | Final-head integration, the First Campaign journey, migration and backup/restore at the phase level | |

Browser, accessibility ([browser](work-register.md#browser), [ax](work-register.md#ax)) and persona checks keep their existing tiers and timing; jsdom results are not claimed as browser or assistive-technology evidence. Under A-2 there is no activation, drill or recovery gate for C20.

## 6. Decisions

### 6.1 Already decided (reused, not reopened)

OD-3 allow-list and bounds; OD-2 co-controllers; OD-10 (campaign `canon.edit` manages campaign rules); OD-20 ownership versus possession; ED-12; OD-C18-1 (resources are tracked administratively; controllers never create them); OD-C19-2 (destroyed items); §4.11 (routine resources, conditions and equipment are campaign-local and never shared-history conflicts); A-1 and A-2; S01's R1–R9.

### 6.2 Routine choices (made here; the owner may override before the task that uses them)

| ID | Choice | Reason |
|---|---|---|
| C20-R10 | Out-of-range resource changes are refused with 400 `resource_out_of_bounds` on both routes, never clamped | ADR "within the resource's bounds"; a spend a character cannot afford should fail visibly. Same status as today; only the code is specific |
| C20-R11 | Designations are history-preserving campaign rows, written by campaign `canon.edit`, audited, readable by campaign members, with no event | OD-10 authority; history instead of in-place edits; a campaign rule is not world state |
| C20-R12 | A designation governs both apply and remove, whoever applied the condition; ending it leaves applied conditions | The ADR designates conditions, not applications; ending a rule should not change the fiction |
| C20-R13 | `requires_attunement` is shown, and controller attunement offered, only for items fully identified by the holder (always for a GM) | It is a hidden item property; identification already gates properties |
| C20-R14 | Controller item intents cover items the character holds directly, not items inside carried containers | Canonical equip already requires a holder; "possesses in the route campaign" read narrowly |
| C20-R15 | An item the character does not hold is the 404 of a nonexistent item, checked before every other item refusal | A controller must not learn where other items are or their state |
| C20-R16 | No GM portal control beyond the designation panel; the GM keeps the existing canonical routes | Scope is controller play; GM surfaces exist |

**Genuine owner decisions:** none block C20. C20-R12 (whether a controller may remove a designated condition the GM applied) and C20-R13 (when a player learns that an item needs attunement) are the two rules-facing defaults the owner may want to confirm before S02-T02 and S03-T02.

## 7. Stop conditions (every task)

- HEAD, origin or the worktree differs from the expected baseline, or another writer is active.
- A change appears necessary to a canonical command's authorization, Foundry scope or response, a merged migration, C19's ownership or destroyed-item behavior, the encounter path, C12's profile scope or S01's reviewed controller code beyond §3's message change.
- S03-T01 cannot keep every existing item test unmodified.
- The work would need another campaign's state, a legacy table, a default row, resource creation, a maximum change, an ownership or location write, a lifecycle or death write, or any Phase 16 behavior.
- A lock order other than §4.1.3 or §4.2.3 appears necessary, or a race test can pass only with a sleep.
- The Foundry module or portal depends on `validation_failed` from the canonical resource route (C20-R10 would break a client).
- `CampaignSettingsPage` has no GM gate to reuse (S02-T03).
- An acceptance case can pass only by weakening a production assertion, or a test outside the task fails twice.
- Any operation against a non-test database would be needed.

## 8. Testing and records

- **Per task:** the task's new and adapted test files and the existing files it names; `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`; `alembic check` on a throwaway database when a revision is added; portal `tsc -b`, `eslint`, vitest and `vite build` for portal tasks; the documentation checker and `git diff --check`. Probes restored byte-identically, with hashes. Races observe the wait; never sleep. No local full suite or broad reruns. One recorded rerun for an apparent intermittent failure; failures and reruns recorded separately.
- **Multi-campaign fixtures** pin each campaign's ruleset version explicitly.
- **Slice record:** after the slice's last task, one records commit adds a dated subsection to §10 with: the baseline; each task's commit SHA; every command with pass and fail counts; probes and hashes; failures and reruns kept separate; adaptations, each with a test-grading line; deviations; open items. It sets the slice row to "ready for independent review" and each task row to "committed".

## 9. Prompts

### 9.1 Sonnet slice implementation prompt (once per slice)

> You are implementing **P15-C20-⟨slice⟩** (all its tasks, in order) in `C:\Users\nemes\dnd_ai` on `phase15/completion`. Read `AGENTS.md`, `CLAUDE.md`, DEVELOPMENT §11.3, `docs/delivery/test-grading.md`, `docs/delivery/p15-c20-controller-mechanics-plan.md` (§1–§3, your slice's §4 subsection, §6–§8 and every §10 record) and the S01 plan's §3 (the reused controller contract). Also read ADR 0021 §2.5, §2.5a, §2.8, §2.9, §3.1.1, §3.3, §4.9–§4.11.
>
> **Gate.** HEAD must equal your slice's baseline (§4.1.5 or §4.2.5) and `origin/phase15/completion`; the worktree must be clean apart from ignored or preserved untracked files such as `.g4-live-ids.json`. Check for another active writer before starting and before each commit. Never run `uv run --python X` in the main checkout.
>
> **Implement each task in order, one commit per task**, with no review between tasks.
> - **Scope:** only the files and behavior each task names. Canonical commands keep their authorization, Foundry scope and responses (S03-T01's extraction changes no behavior). No maximum, resource creation, ownership, location, lifecycle, death, Foundry or Phase 16 behavior.
> - **Data:** A-1 and A-2. Tests only on per-session or throwaway databases. Never touch the development database, the owner's servers (8000/5173), port 5433's project or any other database, and never run a migration, reset or restore against them.
> - **Tests:** every acceptance case and probe of each task. Restore each probed file byte-identically and record its hash. Only necessary adaptations, each with a test-grading line. Races observe the wait; never sleep. Run §8's checks per task.
> - **Commits:** each task's commit message names the task. Push after each commit. After the last task, one records commit adds the slice record (§8) as a dated §10 subsection and updates the register rows. Every commit ends with the co-author line. Never open a PR or merge.
>
> Stop on any §7 condition. **Report** the full SHAs, tests and counts, probes, adaptations, deviations and open items, then stop for the slice's independent review.

### 9.2 Luna slice review prompt (once per slice; again for a correction)

> Review **P15-C20-⟨slice⟩** in `C:\Users\nemes\dnd_ai` on `phase15/completion`, at the slice records head Sonnet reported. Read `docs/delivery/p15-c20-controller-mechanics-plan.md` (§1–§8 and the §10 records), the S01 plan §3, ADR 0021 §2.4–§2.9, §3.1.1, §3.3 and §4.11, and DEVELOPMENT §11.3.
>
> 1. **Ancestry.** Baseline → each task commit → records; clean worktree apart from preserved untracked files; HEAD equals origin; no concurrent writer.
> 2. **Scope.** Only planned files; canonical routes, Foundry scopes, merged migrations, C19 behavior and S01's controller code unchanged except as planned.
> 3. **Contract.** The slice's §4 contract: allow-list codes, lock order with a fresh context, designation or possession checks before any disclosing refusal, clock rule, pre-lookup authorization, cross-campaign and another-actor refusals, non-disclosure, read affordances, portal offer and refusal behavior.
> 4. **Policy.** A-1, A-2, §4.11: no other-campaign read or write, no Phase 16 behavior, no ownership change, no operation on a non-test database.
> 5. **Tests.** Run the slice's files and the existing files it names; judge each adaptation; rerun at least one probe per task.
>
> Record a verdict for the slice (PASS, PASS WITH VERIFICATION LIMITS, or CHANGES REQUIRED with scored findings) as a dated §10 subsection, update the register rows, and commit and push the record. Do not fix code, open a PR, merge, reset or touch any non-test database.

## 10. Records

### 10.1 Checkpoint planning and delivery reconciliation (Opus, 2026-12-10)

Baseline `9dcac974cd0b94fea4fb59114143b520638c96bc`, equal to origin, clean. This plan, its register rows, S01 plan §10.12, the work-register preamble and DEVELOPMENT §11.3's delivery boundaries are added in the commit that adds this record. S01's records (S01 plan §10.1–§10.11), its verdicts and its limits are unchanged. No code, test, migration or database was touched; only documentation checks were run (recorded in the commit's report). **S02-T01's baseline is the commit that adds this record.**

### 10.2 S02 implementation record (Sonnet, 2026-12-10)

**Range.** Baseline `5d4932dd9fc3b4d19506b431397718d7d53ed42a` (equal to `origin/phase15/completion` at the start; no concurrent writer). T01 `49a714d2d66b399e1383fc370b65841a9c459fa5`, T02 `c18eddf004745faf89e884d01e9f2372cd9bce5a`, T03 `282f0db47088e8c75bfd73f42dadac8a46afaf63`; each pushed on its own. This record is the fourth commit. Status: **S02 ready for independent review**; not reviewed, not accepted, S03 not started, no PR.

**What was built.** T01: `controller_adjust_character_resource` (allow-list code `adjust_character_resource`, `POST …/controller/resources`), the shared resource implementation now refuses a result below 0 or above the maximum with 400 `resource_out_of_bounds` (never clamped, for the canonical route too, C20-R10), `resource_definition_id` on the resource read. T02: revision 166 `campaign.campaign_self_manageable_conditions` (history rows, one current designation per campaign and condition, pinned-ruleset trigger, append-only history guard, no delete or truncate), GM designation routes (`canon.edit`, OIDC only, audited, no event) and list route (`campaign.view`), controller apply and remove (`apply_character_condition`, `remove_character_condition`) that read the designation `FOR SHARE` after the controller scope and before the state row, `ConditionNotSelfManageableError` (403 `condition_not_self_manageable`), `condition_id` on the condition read. T03: `ControllerResourcesSection`, `ControllerConditionsSection` and `SelfManageableConditionsPanel`, wired into both Current state panels (so the World reader, the editors' workspace, the sheet route's summary panels and the successful full-tier sheet) and `CampaignSettingsPage` (shown only with the bootstrap capability `canon.edit`, which the server decides again). `portal-behavior.md`, `play-and-integrations.md`, `ACCESS_CONTROL.md`, `tables.md` and `DATABASE_MODEL.md` updated.

**Lock order as built.** Controller scope (campaign actor prefix, character `FOR SHARE`, caller assignment rows `FOR SHARE`, fresh access context) → designation row `FOR SHARE` → state row `FOR UPDATE`. A designation writer takes the canon scope prefix, the advisory lock `campaign.self_manageable_condition:{campaign}:{condition}`, then the current row `FOR UPDATE`.

**Acceptance mapping.** RS1–RS13 `tests/database/test_controller_resources.py` and `test_controller_resources_races.py`; RS14 and CD13 structure in `tests/unit/test_controller_hit_points_structure.py`; CD1, CD2, CD4 `test_self_manageable_conditions.py`; CD5–CD8, CD10, CD11 `test_controller_conditions.py`; CD3, CD9 (both orders) and CD10 revocation (both orders) `test_controller_conditions_races.py` (deterministic: the observed wait via `pg_blocking_pids` at the audit-insert gate, no sleeps); CD12 `test_self_manageable_conditions_migration.py` (upgrade, refused downgrade with a row, clean downgrade, `alembic check`); PS1–PS5, PS7, PS8 `portal/src/components/characters/ControllerMechanicsSections.test.tsx` plus the route-level cases in `App.characterRecord.test.tsx` (successful full sheet, summary panels, World reader) and `WorldRecordWorkspace.test.tsx` (workspace); PS6 `SelfManageableConditionsPanel.test.tsx`. The recorded default (a controller may remove a designated condition the GM applied) is CD8; undesignated conditions are never manageable (CD6, PS4).

**Checks (this machine, disposable databases only; no owner or development database or server touched).**
- Slice integration selection, database: `test_controller_resources(+_races)`, `test_controller_conditions(+_races)`, `test_self_manageable_conditions(+_migration)`, `test_controller_hit_points(+_races)`, `test_api_characters`, `test_api_character_state`, `test_resources_campaign_isolation`, `test_conditions_campaign_isolation`, `test_schema_documentation`, `test_r01_s0_probes`: **149 passed**.
- `tests/unit`: 2150 passed, 2 failed (below). `ruff format --check` (1136 files), `ruff check`, `mypy src` (328 files), `uv lock --check`: clean after the one format correction below. `scripts/check_documentation.py`: clean. `git diff --check`: clean apart from the working-copy line-ending notices.
- Portal (from a `C:\` PowerShell path): `tsc -b` 0, `eslint . --max-warnings 0` 0, `vite build` 0, full `vitest run` **6166 passed, 2 failed** in the first full run; both reran green (below). Focused: the new section tests 32 passed, the panel tests 8, `App.characterRecord` 67, `WorldRecordWorkspace` 138.

**Probes (each failed as intended; the file restored and its SHA-256 equal before and after).**
- T01: (1) remove the bounds check in `commands/character_state.py` (`d6d806e73873c2dd939db430d3e70cee5d5827c5c759679ff4bec1d1c27283c0`) → RS2 fails; (2) remove the code from the allow-list in `domain/controller_operations.py` (`f235046f1176c3daedf3c54847f72516fbf8678e7ba563bcadf0f70744c1ed63`) → 5 fail; (3) skip the rule in the route pre-check in `api/controller_character_state.py` (`6805a632a7e452ab5785677b2303fc5b0077d174e265497c8282f3975689f7d9`) → RS10 fails.
- T02: (1) skip the designation check in apply (`commands/controller_character_state.py`, `d521456a7b16baa2e6b8a9d09e3fd5d928a7577a0ca5271aa6904361fdb9287e`) → CD6 fails; (2) read the designation without `FOR SHARE` (same file) → both CD9 tests fail (the wait disappears); (3) drop the campaign filter → CD7 fails; (4) drop the advisory lock (`commands/self_manageable_conditions.py`, `069a3d3c1f37f7be55092c7046815e737cafeb7c5fa33462ea1a29079e310b2c`) → CD3 fails.
- T03: (1) render resource controls without the code (`ControllerResourcesSection.tsx`, `e77bb51031106e4e928b9c95ab8ffaf55999b77155739ae1603399ef0283ad8b`) → 4 fail; (2) Spend sends a positive delta (same file) → 2 fail; (3) offer Remove on an undesignated condition (`ControllerConditionsSection.tsx`, `e5525c612b6834915f1a20ffaeb0bbfc4a5e883ba43c91a92925561e1d5b6a7b`) → 1 fails.

**Failures, repairs and reruns, kept separate.**
- *Baseline failures from S01, fixed minimally in T01 (not caused by S02):* `tests/unit/test_player_profiles_structure.py` (`CONTROL_ASSIGNMENT_CAPABILITIES` is now also named in `domain/controller_operations.py`) and `tests/database/test_r01_s0_probes.py` (the post-write families now carry `authoring_scope` writing events and effects). S01's verdicts and records are unchanged.
- *Expected adaptations of existing tests:* route-count and registry pins (205 finalized, 139 deferred, 141 families, authoring_scope 81, operation_scope 57, post-write routes 167) and the generated manifest and pending routes; `test_resources_campaign_isolation`, `test_controller_hit_points` (allow-list now five sorted codes), `test_api_characters` (rows now carry an id, which is validated and otherwise ignored), `test_persistence_tables_package` (the new table), and `App.setupAccessNavigation` (a GM's settings page now also reads the designation list and the runtime options once each; the test still asserts nothing else is read).
- *Own errors, repaired before commit:* a fixture used the primary controller for a second assignment while a primary row existed (RS6, now a co-controller); the migration comments needed escaped apostrophes; a campaign fixture for CD7 was pending (now active); the migration file needed `ruff format` (fixed in T02).
- *Pre-existing or environmental, not fixed:* `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production` fails on this machine's `.env` (a configured Cloudflare origin). `tests/unit/test_gate_arrival_deadline.py::test_a_nested_session_leaves_its_outer_sessions_hooks_in_place` is intermittent: it also failed on the clean baseline checkout (one failure and one pass in two runs there) and failed or passed in the slice runs.
- *Apparent intermittents, one rerun each:* CD4 and CD7 failed once inside a larger combined database run and passed alone and in every later combined run, including the 149-test selection above; `CampaignRevealAuthorityPage.write` M9 (reveal delegation, unrelated to this slice) failed in the first full portal run under load and passed on its rerun together with the adapted `App.setupAccessNavigation`. No cause was found for CD4 and CD7; they are an open observation for the reviewer rather than a claimed fix.

**Not run, by policy.** The sharded full suite (CI is the merge gate and the single C20 PR carries it), a completed S01 rerun, and a browser session. The portal was exercised by vitest only.

**Deviations and limits.** None from the contracts. The bootstrap capability `canon.edit` gates the designation panel; `CampaignSettingsPage` itself keeps its `access.manage` gate, so a GM without `access.manage` does not reach the panel from the portal (the routes themselves need only `canon.edit`, so this is a portal reach limit rather than a rights gap). The resource section shows no bound on the server's maximum beyond the amount range; the server's refusal is the authority. Accessibility was verified by role and label in vitest, not with a screen reader.

**Open for the reviewer.** Confirm CD4 and CD7 stability; confirm the settings-page reach limit above is acceptable for this checkpoint; S03 starts only after this slice is reviewed PASS or PASS WITH VERIFICATION LIMITS.

### 10.3 Independent review of S02 (Codex, 2026-12-10)

**Disposition: CHANGES REQUIRED.** Reviewed the complete range `5d4932dd9fc3b4d19506b431397718d7d53ed42a..282f0db47088e8c75bfd73f42dadac8a46afaf63`, comprising T01 `49a714d2d66b399e1383fc370b65841a9c459fa5`, T02 `c18eddf004745faf89e884d01e9f2372cd9bce5a`, T03 `282f0db47088e8c75bfd73f42dadac8a46afaf63`; records commit at review start `126a7de6763ff623a3e8593ce57163b6216a60b4`. The branch is `phase15/completion`, HEAD equals its origin tracking ref and the worktree was clean. The baseline and task ancestry are linear and exact. S01 evidence and limits were carried forward from its record; S01 was not reverified. No S03 implementation, PR, merge, activation, owner/development database or server access occurred.

**F-S02-1 — Campaign designation panel unreachable to canon editors (score 6/10, Medium; blocks this slice).** The plan promises designation on campaign settings for a campaign GM with `canon.edit` (§4.1.1, §4.1.4); ADR 0023 §6 assigns campaign rules management to that authority. `CampaignSettingsPage` sets `allowed` from `access.manage`, returns the unavailable state when false, and only renders `SelfManageableConditionsPanel` inside that allowed branch. `canDesignate` checks `canon.edit` but cannot bypass the page gate. Therefore a supported `canon.edit` GM without `access.manage` cannot reach or use the new panel, despite the designation endpoints accepting `canon.edit`. Score: exposure 2 (normal authorized GM persona), impact 2 (cannot perform the planned campaign-rule management through the portal), triggerability 2 (ordinary capability combination), detection/recovery 0 (visible unavailable page; no data loss), blast radius 0 (bounded campaign/persona). Keep the settings page's broader authorization unchanged; correct reachability through an appropriately scoped surface or equivalent correction, then re-review. This is not an owner-approval request and does not authorize broadening the whole page. Because the planned portal outcome is missing, the slice cannot pass on the available evidence.

**Other contract findings.** No defect found in resource row locking, bound checks before writes, refusal shape, event/effect attribution, resource identity, condition campaign/ruleset scope, designation history constraints, audit/no-event policy, controller designation-before-state lock order, or recorded removal policy (ending a designation leaves applied conditions; controllers may remove a GM-applied condition only while currently designated). Migration 166's dependency protections, fresh-upgrade path, row refusal downgrade and empty downgrade are covered in the recorded migration tests; these database tests were not independently rerun. The ten implementation probe records were inspected. The T01 test edits repair stale structural expectations (`CONTROL_ASSIGNMENT_CAPABILITIES` gains the actual reader; the R01 probe includes the two actual authoring-scope event/effect tables) without weakening an authorization assertion. Their claim that both failures predated this range is preserved as recorded, not independently reproduced here.

**Canonical resource route compatibility.** At baseline, an out-of-range canonical resource update passed the computed amount into the table CHECK, whose mapped response was 400 `validation_failed`; the transaction rolled back. C20-R10 explicitly plans the same 400 with the more specific `resource_out_of_bounds` code on both routes, and T01 raises it under the resource row lock before event, state, effect, attribution or receipt writes. The body envelope and status remain compatible. The portal's canonical NPC resource path and Foundry's `adjustResource`/sync path do not branch on `validation_failed`; Foundry retryability is status-based, and no existing repository client or test was found to rely on that exact code for this route. Thus this is an intended, bounded API error-code contract change, not an unplanned status/body change; external consumers that match the old code would need to accept the new specific code. The existing canonical-route test was deliberately adapted as required by C20-R10.

**Portal paths and coverage.** Source and route tests cover World reader, workspace, summary fallback, and successful full-sheet renderings; controls use the resource/condition IDs supplied by the read, send the planned bodies, key retries by the same operation context, hold pending state through refresh, and refresh after relevant refusals. The settings panel has a separate scope defect as above. No browser or accessibility evidence is claimed. The bounded portal selection `ControllerMechanicsSections`, `SelfManageableConditionsPanel`, `App.characterRecord`, and `WorldRecordWorkspace` passed 245 tests. Unit selection `test_player_profiles_structure.py` plus `test_controller_hit_points_structure.py` passed 157 tests.

**Probe repeated.** A bounded T03 mutation removed the `adjust_character_resource` offer guard. The negative offer cases failed as expected (4 failed, 1 passed, 27 skipped) in `ControllerMechanicsSections.test.tsx`; after restoration the file's Git blob was `e04c9559efe2654e629c4a9e56d07121329a128a`, identical to the S02 T03 blob. This demonstrates the UI allow-list assertion. T01/T02 database probes were not repeated: the only configured `DATABASE_URL` targets the local development PostgreSQL service at `127.0.0.1:5432`, which this review is prohibited from accessing; no separate disposable PostgreSQL 18 target was configured. Consequently persisted attribution/refusal footprints, migration operations and CD4/CD7 were not independently exercised on this review. Review is bounded source/test inspection plus the selections above.

**Failure history and unresolved uncertainty.** Preserve the implementation's first full portal result as **6,166 passed, 2 failed**, separately from its reported green rerun. The S02 record identifies `CampaignRevealAuthorityPage.write` M9 as one first-run failure, but the raw run log and the identity of the second failure were not present in the repository evidence available at review; neither failure is attributed to this slice or labeled load-sensitive. The rerun does not explain either failure. CD4 (member designation-list sorting/campaign isolation/non-disclosure) and CD7 (assignment/designation campaign isolation) each failed once in a larger database run and passed standalone and later combined selections per §10.2. Their assertions are substantive, but no cause, timing mechanism or application defect is established. A targeted diagnostic rerun was not safe without an authorized disposable DB target. Keep both uncertainties open; passing reruns do not establish stability. Keep the `.env`-dependent `test_config` failure distinct from the nested-session baseline timing failure recorded in §10.2.

**S03 eligibility and next action.** S03 is **not eligible**. Complete a bounded correction for F-S02-1 without broadening `CampaignSettingsPage` authorization, then independently re-review the corrected S02 range. No implementation correction was made in this review. The next eligible action is a correction task/commit and re-review; only a PASS or PASS WITH VERIFICATION LIMITS S02 review makes S03 eligible under §4.1.6.

### 10.4 F-S02-1 correction record (Sonnet, 2026-12-10)

**Status: F-S02-1 corrected; S02 ready for re-review.** Not closed, reviewed or accepted. §10.3's CHANGES REQUIRED verdict and F-S02-1 stay as history. Baseline `c8285b9e2285990429b84576544e15e31a8e43c8` (HEAD equal to `origin/phase15/completion`, clean worktree, S02 range an ancestor). Correction commit `7d65599e0702b6eced49e29580cd0d56c19b1d6a`; this record is the next commit. S03 not started, no PR.

**Entry point chosen.** A dedicated page, `/app/:campaignId/player-conditions` (**Conditions players may manage**), linked from **Game master tools** on Campaign Home. That card is already the portal's list of campaign `canon.edit` destinations (World times, Parties, Record an event), and `WorldTimesPage` is already gated the same way. The page reuses `SelfManageableConditionsPanel` and its API helpers unchanged in substance. The panel's optional `headingId` lets the page heading label it. The panel **moved**: Campaign Settings no longer renders it or reads designations, so one surface holds the designation state. Campaign Settings keeps its `access.manage` gate and behavior, and `App.setupAccessNavigation` is back byte-for-byte at its pre-S02 content (no designation reads on settings). The new page offers no membership or access administration. A route-metadata entry (`playerConditions`, root `campaign`) gives it the shared breadcrumb model.

**Hardening in the moved panel.** A designation or withdrawal refused with 403 or 404 reads the list again. A denied or missing list (`denied`/`unavailable`) now shows a permission notice with no designation and no control, where it used to offer "Try again". The page keys the panel by campaign.

**No backend change.** Designation routes, controller-operation behavior, campaign and ruleset scope, withdrawal semantics and migrations are untouched.

**Acceptance coverage (routed, whole App, `portal/src/App.playerConditions.test.tsx`, 8 tests).**
- *canon.edit without access.manage:* follows the Game master tools link from Campaign Home and loads the existing designations. Add sends `POST …/self-manageable-conditions` `{condition_id}` and Stop sends `POST …/{id}/end` `{}`, each with an idempotency key. Campaign Settings shows its permission notice without reading settings, the sidebar has no Access group (Access Management, Invitations, Audit History, Campaign Settings), and no access, membership or audit request is made.
- *access.manage without canon.edit:* no Game master tools card or link. The page shows the permission notice and makes no designation read. Campaign Settings loads with no designation panel and no designation read.
- *both capabilities:* the link and page work, and the Access group and Campaign Settings form are unchanged.
- *neither (campaign.view only):* the page shows the permission notice and makes no request.
- *lost authorization:* Stop is refused 403. The panel re-reads, the list is denied, and no designation, Stop or Add remains. Exactly one write was sent.
- *campaign change:* moving from one campaign's page to another's shows only the second campaign's designations.
- The panel tests (`SelfManageableConditionsPanel.test.tsx`, 8) now render it through `PlayerConditionsPage` on its route. Their non-GM case asserts the page notice, and their confirmed-refusal case uses a 409 (the 403 path is the routed lost-authorization case above).

**Probe.** I restored the inappropriate requirement in `portal/src/pages/PlayerConditionsPage.tsx`: the gate became `canon.edit && access.manage`. The routed file then failed 3 of 8 for the intended reason (the canon.edit-only persona never reaches "Stop Poisoned": the GM-tools reach test, the lost-authorization test and the campaign-change test). I restored the file and checked its SHA-256 before and after: `9dca05e76ad32509ca17fba46d98a37dc3745239a19bbaf8b2bdec87d1ddded5`, identical.

**Checks.**
- Portal from a `C:\` PowerShell path: `tsc -b` 0, `eslint . --max-warnings 0` 0, `vite build` 0.
- Bounded vitest selection, 43 files and **1195 passed**: the new routed file, `components/characters`, `CampaignSettingsPage`, `App.setupAccessNavigation`, `CampaignHomePage`, `App.test`, `navigation`, `PortalSidebar` and `App.characterRecord`. The first run of the four directly affected files had 7 failures. They were the panel tests still rendering Campaign Settings, fixed by moving them to the page.
- `scripts/check_documentation.py` clean, and `git diff --check` clean apart from line-ending notices.
- No database, backend or full portal run. No development database or server was accessed.

**Earlier evidence, preserved and not re-explained.** §10.2's database-verification limits stand, and so do §10.3's (T01/T02 database probes and CD4/CD7 not independently rerun). CD4 and CD7 remain unexplained single failures, so their stability is not established. The first full portal run's result stays **6,166 passed, 2 failed**. For the record, the second failure was `App.setupAccessNavigation`'s "adds no read for the breadcrumb", which failed because T03 added designation reads to Campaign Settings. T03 adapted it at the time, and this correction restores it to its original content. The other failure, `CampaignRevealAuthorityPage.write` M9, remains unexplained. Its passing rerun does not establish a cause. `test_config` (`.env`-dependent) and the nested-session gate test (intermittent, also on baseline) remain distinct and unfixed.

**Deviations.** §4.1.4 placed the panel on Campaign Settings. It now lives on its own page, as amended inline there. No other contract changed.

**Re-review handoff.** Review `c8285b9e..` this record's commit. Check that the canon.edit-only route is reachable, that settings and access authorization are unchanged, and that the panel moved with no duplicate state. Rerun the reachability probe.

### 10.5 Independent re-review of F-S02-1 and combined S02 (Codex, 2026-12-10)

**Disposition: PASS WITH VERIFICATION LIMITS.** Reviewed the correction range `c8285b9e2285990429b84576544e15e31a8e43c8..7d65599e0702b6eced49e29580cd0d56c19b1d6a`; correction commit `7d65599e0702b6eced49e29580cd0d56c19b1d6a`; records baseline `dfb5dcd623850acc656ad3b05423445902be0dc3`. The original whole-slice range remains baseline `5d4932dd9fc3b4d19506b431397718d7d53ed42a` through T01 `49a714d2d66b399e1383fc370b65841a9c459fa5`, T02 `c18eddf004745faf89e884d01e9f2372cd9bce5a`, T03 `282f0db47088e8c75bfd73f42dadac8a46afaf63`, records `126a7de6763ff623a3e8593ce57163b6216a60b4`, and prior review record `c8285b9e2285990429b84576544e15e31a8e43c8`. At review start, branch `phase15/completion` had HEAD `dfb5dcd623850acc656ad3b05423445902be0dc3`, equal to `origin/phase15/completion`; the worktree was clean. The correction is a descendant of the prior records and contains the intended portal correction. S01's evidence and limits are carried forward, not reverified. No S03 work, PR, merge, activation, or database/server access occurred.

**F-S02-1: closed.** The routed flow is Campaign Home → Game master tools → **Conditions players may manage** at `/app/:campaignId/player-conditions`. `GmToolsCard` offers the link under campaign `canon.edit`; `App.tsx` registers the route and `PlayerConditionsPage` gates it on `canon.edit` only. `App.playerConditions.test.tsx` exercises the real `App` via `openApp`, traverses the Game master tools link, reads the designation list, designates and stops conditions with the expected bodies and idempotency keys. This is routed persona evidence, not a direct component mount. `access.manage` without `canon.edit`, and a campaign viewer without either permission, receive no link/control and cause no designation reads. The backend designation routes still enforce `canon.edit` (prior S02 evidence; not rerun here).

**Independent reachability probe.** Temporarily changed `PlayerConditionsPage`'s page gate from `canon.edit` to `access.manage`, then ran `src/App.playerConditions.test.tsx`: **4 failed, 4 passed**. Failures included the canon.edit-only Campaign Home flow, the access.manage-only refusal case, and lost-authorization/campaign-change paths that depend on the page being reachable. After restoring the gate, SHA-256 was `9dca05e76ad32509ca17fba46d98a37dc3745239a19bbaf8b2bdec87d1ddded5`, matching the correction record's pre-probe hash; the Git blob also matches the correction commit (`c0c9dd2adfd1f21e3d79fd71c2afac5cc19d475e`).

**Authorization, state and stale-response checks.** The access.manage-only test confirms Campaign Settings still loads for that persona without rendering or reading designations. The canon.edit-only persona retains the Campaign Settings denial and no settings GET, Access group or link; tests assert no access, membership, invitation or audit request. The panel moved: it has one render site on `PlayerConditionsPage`; `CampaignSettingsPage` no longer imports or renders it, and the settings navigation test again expects one settings read and no additional access/authoring/lifecycle reads. This restores the settings-read contract the S02 T03 adaptation had changed.

Mutation refusals inspect the HTTP status: 403 and 404 each trigger a designation-list refetch. A routed 403 test verifies one POST only, then a denied list clears the displayed designation and all controls. `useAuthoringResource` maps 403 to denied and 404 to unavailable, and `useKept` clears retained rows for either; both branches render no controls. There is no separate routed 404 mutation test in this correction, so that status path is source-verified rather than independently exercised. Confirmed write follow-up and ordinary read retry use separate hooks: `useAuthoringMutation.retry` repeats only an unresolved mutation, while list retry invokes only `list.refetch`; definitive refusals are not retried. Campaign isolation is supported by the panel's campaign-keyed mount, campaign-specific request paths and `useAuthoringResource` path scoping, which aborts superseded loads and applies no response after abort. The App test changes campaign and verifies the new list replaces the old one; it changes after the first list loaded, so a deliberately delayed old-campaign response is source-verified through the abort/apply guard rather than directly tested. The mutation hook is also scoped to campaign and unmount aborts its request; captured commands retain their original campaign path and cannot target the newly selected campaign.

**Checks.** Repeated the bounded affected/neighboring selection: 43 portal test files, **1,195 passed** (the routed persona file, character components, Campaign Settings, settings/navigation, Campaign Home, App shell, navigation and character record). The adverse gate mutation above is recorded separately from this restored-tree pass. No full portal suite was run. `App.setupAccessNavigation`'s historical failure is identified in the correction record as its “adds no read for the breadcrumb” test. The S02 T03 version allowed designation/runtime-options reads on Campaign Settings, while this correction removes those reads and restores the original assertion. The file diff and passing bounded test support that explanation; the original raw 6,166/2 run log is unavailable for independent confirmation.

**Earlier failures and evidence limits.** Keep the original full portal result **6,166 passed, 2 failed** separately from the implementer's reruns and this 1,195-test selection. `App.setupAccessNavigation`'s failure is source-supported as the temporary settings-read contract change described above. `CampaignRevealAuthorityPage.write` M9 remains unexplained; its passing rerun does not close or attribute it. CD4 and CD7 remain unexplained single failures from the earlier larger database run; passing standalone and combined reruns do not establish stability or causation. Keep `.env`-dependent `test_config` and nested-session baseline timing failures distinct. No database tests, migration upgrade/downgrade or database races were rerun; prior implementation-only database/migration evidence and the previous review's reason for not using the configured development database remain the limit. Portal tests do not establish database race behavior. No browser, screen-reader or accessibility evidence is claimed.

**Combined S02 conclusion.** F-S02-1 is closed. No new slice-blocking defect was found in this correction; the prior resource bounds/locking/attribution and refusal-footprint findings, designation scope/audit/replay/migration findings, and canonical-route compatibility assessment remain as recorded in §10.3 and the implementation record. The whole S02 verdict is **PASS WITH VERIFICATION LIMITS**. The original §10.3 CHANGES REQUIRED verdict and F-S02-1 score **6/10 Medium** remain historical; this re-review supersedes their current disposition without erasing them.

**S03 eligibility.** S03 is **eligible to start** under §4.1.6 because S02 now has a PASS WITH VERIFICATION LIMITS review. This does not mark C20 accepted or PR-ready: S03, cross-slice integration, coverage and checkpoint CI remain outstanding. No S03 work was started in this review.

### 10.6 S03 implementation record (Sonnet, 2026-12-10)

**Range.** Baseline `1a39103781eb6a9a17700c820905034bdcf7759d` (the S02 re-review record; equal to `origin/phase15/completion` at the start; no concurrent writer). T01 `76776119d3cd6e59f0e54923a55d9b9026a78002`, T02 `9be28b94eadecbcee3fcbb290f002200d69162e2`, T03 `df346192886b233b3eb07c08eebdc318e8ad33b4`; each pushed on its own after checking that `origin/phase15/completion` still named the previous task. This record is the fourth commit. Status: **S03 ready for independent review**; not reviewed, not accepted, no PR, no checkpoint integration work.

**What was built.**
- T01: `commands/item_operations.py` splits each public command into its wrapper (normalize, `_scope_and_time`, then the implementation) and `_state_operation_impl`, `_attune_item_impl` and `_end_item_attunement_impl`. `_begin` takes an optional `required_holder_id`, checked after `_load` and before the token compare, raising the not-in-world `EntityNotFoundError`. `_end_item_attunement_impl` also takes `required_attuned_character_id`. Canonical callers pass neither; `_attune_item_impl` begins with ED-12 and the advisory lock where they ran before.
- T02: the allow-list is the nine C20 codes (`equip_item`, `unequip_item`, `attune_item`, `end_item_attunement` added) with their intent names. New `commands/controller_items.py`: controller scope → `validate_session_campaign` → `controller_operation_time` → `_require_held` (lock-free: a published, active `item_instance` of the world whose route-campaign inventory entry names the path character as holder; otherwise the not-in-world 404) → for attune only, `_require_fully_identified` (the character's `fully_identified` row on the campaign timeline, else `attunement_not_allowed`) → the shared implementation with `required_holder_id=character_id` (and `required_attuned_character_id=character_id` for end). New `api/controller_items.py`: four routes `POST …/controller/items/{item_instance_id}/{equip|unequip|attune|end-attunement}`, body `expected_last_event_id` (required key, nullable), `session_id`, `note` (≤1000), `extra="forbid"`; response `event_id`, `item_instance_id`, `last_event_id`, `is_equipped`, `is_attuned`; idempotent, audited with the intent's name on `campaign_item_state`. The inventory read carries `requires_attunement`: the boolean for a GM or a fully identified item, `null` otherwise; the inventory-only allowlist is unchanged. `ACCESS_CONTROL.md` and `play-and-integrations.md` updated; route registries regenerated.
- T03: `CharacterInventoryPanel` takes optional `controllerOperations` and `characterLive`; the record's Inventory section (`CharacterRecordSections`, which now takes the page's `live`, on the Characters and World routes) and the editors' workspace Inventory section pass the character read's codes; the inventory-only route passes neither. New `api/controllerItems.ts`; `CharacterInventoryItem` gains `last_event_id` and `requires_attunement`; the four codes join the portal's known controller operations. Per-row controls and refusal handling as §4.2.4; on 403/404 the character is read as well as the inventory, and a failed follow-up read keeps the last list on screen with its controls held. `portal-behavior.md` updated.

**Acceptance mapping.**
- IX1: the existing item tests, unmodified — `tests/database/test_api_item_runtime.py`, `test_item_runtime_concurrency.py`, `test_item_state_campaign_isolation.py`, `test_api_item_corrections.py`, `test_effect_attribution_writers.py`, `test_r01_o2_unreached_adopters.py`, `tests/scenario/test_phase15_completion_flow.py`, `tests/unit/test_effect_attribution_producers.py`, `test_effect_registry_coverage.py`, `test_item_ownership_intent_signature.py`, `test_r01_pending_call_sites.py`, `test_r01_s4_route_shape.py`: **132 passed** on T01. IX2 `tests/database/test_item_operation_implementations.py` (3); IX3 `tests/unit/test_item_operation_implementations_structure.py` (4).
- EQ1–EQ9, EQ12–EQ14 `tests/database/test_controller_items.py` (14 tests; EQ9 as three); EQ10 and EQ11 `tests/database/test_controller_items_races.py` (7 tests: controller-first and GM-first attunement-slot races on the advisory lock, revocation-first and operation-first, a live assignment-row case, equip-first and transfer-first). Races are coordinated deterministically with `run_gated` and `wait_until_pid_blocks` (observed waits via `pg_blocking_pids`), no sleeps. EQ15 `tests/unit/test_controller_items_structure.py` (6) plus the adapted allow-list test in `test_controller_hit_points_structure.py`.
- PI1–PI7 `portal/src/components/InventoryControls.test.tsx` (32), including the record-section wiring through `CharacterSheetRoutePage` and the inventory-only route; workspace wiring in `App.npcAuthoring.test.tsx` (2 new).

**Checks (this machine; one throwaway PostgreSQL 18.4 cluster on port 55437 started for this slice, its data directory confirmed by `SHOW data_directory`; no owner or development database or server touched).**
- T01: IX2+IX3 7 passed; IX1 132 passed; `ruff format --check`, `ruff check`, `mypy src` (328 files), `uv lock --check`, documentation checker, `git diff --check` clean.
- T02 unit layer: `tests/unit` **2161 passed, 1 failed** (`test_config`, below). Focused: `test_controller_items` 14, races 7, `tests/scenario/test_phase15_acceptance_guards.py` 18. `ruff format --check`, `ruff check`, `mypy src` (330 files), `uv lock --check`, documentation checker, `git diff --check` clean.
- T02 bounded database/scenario selection (the controller suites with their races, `test_item_operation_implementations`, `test_self_manageable_conditions`, the characters and inventory reads, `test_character_public_tier`, the canonical item suites, `test_r01_s0_probes`, `test_phase15_acceptance_guards`, `test_item_state_campaign_isolation_flow`): first run **265 passed, 7 failed** (below); after the two adaptations, the same selection on the committed T02/T03 head: **271 passed, 1 failed** (`test_self_manageable_conditions.py::test_cd4…`, below).
- T03: `tsc -b` 0, `eslint .` 0, `vite build` 0. Bounded vitest (from a `C:\` PowerShell path; `InventoryControls`, `InventoryPanels`, `embeddedPanels`, `components/characters`, `App.characterShell`, `App.characterRecord`, `App.npcAuthoring`, `App.playerCharacterAuthoring`, `App.itemsNavigation`, `src/pages`): **112 files, 1719 passed, 1 failed** (below). The new file plus the panel and workspace files: 60 passed.

**Probes (each failed as intended; the file restored byte-identically, SHA-256 equal before and after).**
- T01: move the holder check after the token compare in `commands/item_operations.py` (`3de82528e082b694267ffaebc71e602969eef836616887ff8d85538354459f8b`) → IX2 2 of 3 fail.
- T02 (1): remove `_require_held` and pass no `required_holder_id` (`commands/controller_items.py`, `5be7086c2eea85a84149bb828ed89ecc886d0c3bf76c49a372d995f3be9620cc`) → EQ4 fails (the other holder's equip returned 200). (2) drop `_require_fully_identified` (same file and hash) → EQ6 fails (200 instead of 409). (3) drop the assignment-row `FOR SHARE` in `commands/_controller_operations.py` (`316f4b7555a80c584320fa259d82abb356e71dc7246275edc60389c2c26538bb`, as in S01's record): the first EQ10 revocation tests **did not discriminate** (the character entity lock also serializes them, the same finding as S01's original probe); the EQ10 live assignment-row test was added on S01's C14 pattern, and the probe then fails it (no observed wait) while the other two pass.
- T03 (1): offer Attune when `requires_attunement` is not `false` (`portal/src/components/InventoryPanels.tsx`, `b0563c0b3ea20dae403b893817a399fd2e06bb4eeaac0e73329bbdcf43babbf1`) → PI2, 2 fail. (2) send the token from the first read (same file and hash) → PI3 "sends the token of the latest read", 1 fails.

**Failures, repairs and reruns, kept separate.**
- *Pre-existing failures fixed minimally in T02 (not caused by S03; test grading: pins and classification only, no production change):* `tests/scenario/test_phase15_acceptance_guards.py` had 11 failures at the baseline (confirmed with the source change stashed: 11 failed, 6 passed) — S02's designation routes unclassified, stale pins since S01, and the C20 controller routes classified in the `characters` GM family although they answer players with 404 rather than 403. Fixed: a `self-manageable-conditions` GM family and member read, a `C20_CONTROLLER_ROUTES` controller family (nine routes), pins 262→274 guarded, 1→10 controller, 210→212 GM, 35→36 member reads, the profile-edit test excluding C20 routes, and one new test that every C20 intent is controller-guarded and swept; the file now passes 18. `tests/database/test_character_public_tier.py` had 4 failures at the baseline (confirmed with the source change stashed): S01-T02 added `controller_operations` to the summary and full bodies and the key-set pin was not updated; fixed by adding the key to `LEGACY_KEYS` with a comment.
- *Expected adaptations (test grading: count or allow-list pins that move by exactly the new routes or codes):* route-count pins +4 in `test_r01_authorization_structure` (167→171), `test_r01_e1_route_shape` (139→143), `test_r01_e2_route_shape` (139→143, 205→209), `test_r01_o2_structure` (139→143, 141→145, authoring_scope 81→85), `test_r01_e4_route_shape`, `test_r01_pending_routes` (also unions `C20_S03_ROUTES`) and `test_r01_s5e6_route_shape` (205→209); `test_r01_s2_route_shape` excludes the S03 routes, which `test_controller_items_structure.py` checks; the allow-list tests in `test_controller_hit_points_structure.py` and `test_controller_hit_points.py::test_c16…` (nine sorted codes).
- *Own errors repaired before commit:* the API handlers first used a shared helper and failed the route-shape rules (rewritten inline, manifest regenerated); EQ8 first compared the world-wide audit log (campaign footprint now excludes it); EQ11 transfer-first first watched for an UPDATE where the transfer INSERTs the state row (now asserts state, events and audit); the workspace-wiring test first registered its catch-all route last, shadowing the real reads.
- *Apparent intermittents, kept unexplained:* in the first bounded database run, `test_controller_resources.py::test_rs5…` and `test_controller_conditions.py::test_cd7…` failed (tracebacks not captured, `--tb` off) and both passed on an isolated rerun. **CD7 is the S02 intermittent already recorded in §10.2; RS5 is newly observed.** Neither is claimed explained or fixed. In the bounded vitest run, `ControllerMechanicsSections.test.tsx` "says the condition is no longer manageable…" failed once under the parallel run and passed in three isolated reruns of its file; cause not established. In the rerun of the bounded selection, S02's **CD4** failed again (the other 271 passed); this time the traceback was captured: the test's own designation insert into `campaign.campaign_self_manageable_conditions` was refused by `campaign.enforce_campaign_condition_pinned_version()` ("The condition … belongs to ruleset version …, but campaign … is pinned to ruleset version …"). This is recorded as an observation only: the cause of CD4 (and of CD7) is not claimed explained or fixed, and S03 does not change that test, its fixtures or the trigger. M9 is unchanged and not addressed by this slice.
- *Pre-existing or environmental, not fixed:* `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production` (this machine's `.env`); `tests/unit/test_gate_arrival_deadline.py::test_a_nested_session_leaves_its_outer_sessions_hooks_in_place` failed in one T02 unit run and passed in the next, as recorded since S02.

**Not run, by policy.** The sharded full suite, the full portal vitest run (bounded selection only), and a browser or assistive-technology session; jsdom results are not browser evidence.

**Deviations and limits.**
- EQ11 equip-first: the GM's concurrent transfer is refused `409 stale_write`, not `item_equipped`, because the canonical transfer compares its token before the equipped check; after re-reading, the same transfer is refused `409 item_equipped`. Both are asserted. Transfer-first: the controller's equip is the 404.
- Probe 3 needed the added live assignment-row test (above) to discriminate.
- `attunement_not_allowed` on End attunement shows "Your character is not attuned to this item." rather than the attune message, since §4.2.4's text names attuning.
- The workspace passes the operations of its own character read; the record pages pass the boundary's `live`. Accessibility is verified by role, name and keyboard activation in jsdom only.

**Open for the reviewer.** (Resolved in §10.7.)

### 10.7 Independent review of S03 (Codex, 2026-12-10)

**Reviewed chain and repository state.** Baseline `1a39103781eb6a9a17700c820905034bdcf7759d`; T01 `76776119d3cd6e59f0e54923a55d9b9026a78002`; T02 `9be28b94eadecbcee3fcbb290f002200d69162e2`; T03 `df346192886b233b3eb07c08eebdc318e8ad33b4`; prior records `5303a690155ea3f8a5c5252f42cefa6ed36db47f`. Branch `phase15/completion`; initial HEAD/tracking ref was the records SHA, ancestry was linear, and worktree was clean apart from ignored local files. This review did not alter implementation files. The records commit below is the only subsequent change.

**Disposition: CHANGES REQUIRED. S03 is not eligible for checkpoint integration or PR preparation.** F-S03-1 (T02, score 4/10; exposure 1, impact 2, triggerability 1, detection 0, blast radius 0): attunement authorization can race with a supported GM downgrade of the same character's item identification. `controller_items._require_fully_identified` reads the level without a lock, then `_attune_item_impl` later takes the item lock; the shared `_begin` locks the item and campaign placement rows but does not recheck identification. The GM `identify_item` route is `canon.edit` authorized and its command locks the same item row before updating the identification row; it accepts `partially_identified`/`unidentified` as well as `fully_identified`. Interleaving: controller observes fully identified, GM takes item lock and commits downgrade, controller then takes lock and attunes based on its stale observation. This violates C20-R13's current fully-identified precondition. Recheck identification under a compatible item/identification lock after acquiring the shared item lock, preserving the established item-before-identification order. No code correction was made. The finding is a race; no dedicated reproduction was run, and existing portal success does not cover it.

F-S03-2 (test reliability, score 2/10): CD4's second campaign fixture omits `ruleset_version_id` before designating `cd.prone`, a condition belonging to the first campaign's pinned version. `make_campaign` chooses an arbitrary ruleset version when omitted, and its own docstring directs ruleset-specific tests to pin one explicitly. The recorded captured trigger error says the condition and campaign pinned versions differ. The explicit §8 requirement that multi-campaign fixtures pin each campaign's ruleset is therefore unmet; pass the same intended version explicitly where the test expects the designation to be valid. Focused CD4 rerun passed once, which does not remove the nondeterminism. CD7/RS5 also omit explicit versions in their second campaign setup; their combined rerun passed but does not establish deterministic fixture compatibility.

**Contract and acceptance review.** T01 wrappers preserve canonical implementation call paths and the extraction boundary; IX1’s prior canonical tests are unchanged. T02’s required-holder check occurs under item/placement locks before token comparison; the inspected transfer-first and equip-first outcomes preserve non-disclosure and token precedence. Authorization is capability-gated (`canon.edit` for GM item APIs; controller routes require current assignment) and receipts/audit/idempotency remain transaction-scoped. The inventory query reveals `requires_attunement` only to GM or a fully identified character, and inventory-only restriction drops it. Acceptance guard changes add the intended route families/pins; the public-tier key-set adds `controller_operations` to reflect the S01 public DTO. Those are source- and test-supported corrections, not weakened authorization guarantees. T03 sends selected item identity and current event token, scopes calls to the selected character/campaign, and refreshes reads after mutation/refusal. The bounded affected portal tests below passed. No database race claim is inferred from those tests.

**Database evidence.** Used a task-owned disposable PostgreSQL 18.4 cluster on loopback at port 55439; verified its data directory was the review-created `.tmp/c20-s03-independent-review-pg18`. No configured development or owner database/server was accessed. `CD4` focused test: 1 passed. `CD7`, `RS5`, and the live-assignment-row EQ10 test: 3 passed in one selection. A separate three-case EQ10/EQ11 race selection: 3 passed. For the assignment-row probe, removed only the `FOR SHARE` from the live assignment query in `_controller_operations.py`; the EQ10 live-row test failed at its observed-blocking assertion, as expected. Probe hashes: baseline/restored `316F4B7555A80C584320FA259D82ABB356E71DC7246275EDC60389C2C26538BB`; mutation `3D4BCD93E48F756A277005703D0060E11BAF4B327E1302F4E633B0CD5B5EC5E6`. The unmodified code was restored byte-identically. Keep this discriminating test/probe distinct from T01's historical probe that was nondiscriminating because the entity-row lock serialized both paths.

**Portal and prior failures.** Bounded `InventoryControls`, `InventoryPanels`, and `ControllerMechanicsSections` selection: 3 files, 75 tests passed. Acceptance/public-tier selection (`test_phase15_acceptance_guards.py`, public-tier structure and controller-item structure tests, and `test_character_public_tier.py`): 55 passed. An initial attempt at this selection was interrupted when the review-owned database was stopped before the test process finished; its connection/teardown errors are discarded, and the complete rerun above passed against the restarted review-owned cluster. The T03 historical broader vitest result remains 1,719 passed/1 failed; the failure was `ControllerMechanicsSections.test.tsx`'s “says the condition is no longer manageable…” case. Passing reruns do not explain it or establish stability. The original full portal result remains 6,166 passed/2 failed: `App.setupAccessNavigation` (“adds no read for the breadcrumb”) is source-supported as the temporary settings read change and subsequent removal; raw original log is unavailable. `CampaignRevealAuthorityPage.write` M9 remains unexplained. CD4's captured version mismatch is explained by the omitted pinned fixture version described above, but the historical failed run and current passing rerun remain separate evidence. CD7 and RS5's prior failures had no captured traceback; passing reruns do not establish cause/stability. `.env`-dependent `test_config` and the nested-session baseline timing failure remain distinct and unresolved. No full suite, migration upgrade/downgrade, browser or assistive-technology run was performed. S01/S02 evidence and their verification limits are carried forward from prior records, not reverified here.

**Checks, limits, and next action.** The implementation/migration acceptance mapping was inspected; this review does not independently certify database migration upgrade/downgrade or all race cases. The review correction should address F-S03-1 and the multi-campaign fixture pinning, then S03 requires independent re-review. Checkpoint integration, PR preparation, merge, and activation remain outstanding and ineligible. The checkpoint owner may correct these items through the task/commit workflow; no owner approval is invented by this finding.

### 10.8 F-S03-1 and F-S03-2 correction record (Sonnet, 2026-12-10)

**Status: F-S03-1 and F-S03-2 corrected; S03 ready for independent re-review.** Not closed, passed or accepted. §10.7's **CHANGES REQUIRED** verdict and its finding scores (F-S03-1 4/10, F-S03-2 2/10) stay as history. Baseline `5ec4dd56933881b5b2cf3b3d4cc8e1964b420831` (the S03 review record; HEAD equal to `origin/phase15/completion`, linear over the S03 records `5303a690`, worktree clean apart from ignored files). Correction commits: F-S03-1 `9479988afbe3aa384812629b421b05bef0903be4`, F-S03-2 `9e8e29cd6d65731013865b67ca1f79b48369019f`; this record is the next commit. Re-review range `5ec4dd56..` this record (the whole slice stays `1a391037..`). No PR, checkpoint integration, merge or activation.

**F-S03-1 correction (`9479988a`).**
- *Paths inspected.* Controller: `controller_attune_item` ran `_require_fully_identified` (a plain read) after `_prepare` and before `_attune_item_impl`, whose `_begin` takes the item instance `FOR UPDATE` and the route campaign's rows, and never re-read the identification. Canonical GM identification: `POST …/items/{id}/identify` (`canon.edit`) → `_identify_item_impl`, which locks `world.item_instances` `FOR UPDATE`, then the identification row `FOR UPDATE`, then inserts or updates it (any level, including a downgrade). `_identify_item_impl` is the only writer of `knowledge.item_identification` in `src/`.
- *Change.* The identification query moved to one shared helper, `item_operations.require_full_identification` (no lock clause). `_attune_item_impl` takes `required_identified_knower_id` (controller only; canonical callers pass none) and calls the helper **immediately after `_begin`**: so under the item instance `FOR UPDATE`, after the holder check and the token compare, and before `_require_live`, the attunability and limit checks and any write. `controller_attune_item` passes the path character. The lock-free pre-check stays as an early refusal and calls the same helper.
- *Lock reasoning.* Every identification write takes the item instance row `FOR UPDATE` before it touches the identification row, and the recheck reads while holding that row. A downgrade that committed before the controller obtained the row is visible to the recheck (READ COMMITTED, a new statement). One that starts later waits on the row until the attunement commits. No lock was added, so the documented order is unchanged: controller scope (prefix, character `FOR SHARE`, assignment rows `FOR SHARE`), ED-12, the attunement advisory lock, named entities `FOR SHARE`, item instance `FOR UPDATE`, the route campaign's rows `FOR UPDATE`. The writer's identification row is never locked by the attune path, so no new cycle exists.
- *Preserved.* The direct-possession recheck and the token compare are still in `_begin` before the identification recheck. The refusal is the same `attunement_not_allowed` body as a non-attunable item. The GM's identification authority and levels are unchanged (the controller-first race shows the GM downgrade applying after the attunement). Canonical `attune_item` passes no knower and is unchanged, as are the event, effects, attribution, audit name and replay.
- *Deterministic races* (`tests/database/test_controller_items_races.py`). Each uses a `StatementGate` at the audit insert, `wait_until_blocked` (`pg_blocking_pids`), and a check that the waiting session's statement is `SELECT … FROM world.item_instances … FOR UPDATE`. No sleeps; the deadlock counter is unchanged.
  - **Downgrade first.** The GM downgrades a fully identified ring to `partially_identified` and is held before commit. The controller's attune passes the early check, waits on the item row, and after release re-reads the identification (two identification reads observed). It is refused 409 `attunement_not_allowed`. The item's token is unchanged (the downgrade does not move it), so the refusal is C20-R13 and not `stale_write`. Possession, state and attunement rows are byte-identical and the attunement count is unchanged; the only new audit row is the GM's `identify_item`.
  - **Controller first.** The controller has rechecked and attuned and is held before audit. The GM's downgrade to `unidentified` waits on the item row. After release the attunement commits (200) and the downgrade then applies (200).
- *Structure* (`tests/unit/test_controller_items_structure.py`). A new test asserts that the recheck runs after `_begin` and before `_require_live` and `_record`, that its SQL takes no lock, and that the writer locks the item instance before the identification row. The existing assertion on the identification SQL now reads the moved helper (an adaptation: same assertions, new location), and the call passes `required_identified_knower_id=character_id`.
- *Probes* (`src/dnd_ai/commands/item_operations.py`, SHA-256 `32f613a82354b9216612c24676ca517fd43df1af54e433964db167a27cf6844e` before and after each, restored byte-identically).
  - A, the recheck removed: the downgrade-first case fails with the controller's **200 attunement receipt** (stale authorization accepted), and the controller-first case fails its read count.
  - B, the old ordering (the same check moved before the advisory and item locks): the downgrade-first case fails with the 200 receipt; the controller-first case passes, as it should.
  - Probe setup issue kept separate: in the first probe runs the downgrade-first test asserted the read count before the outcome, so A was caught by the read count rather than the outcome, and B's 200 body raised a `KeyError` in `error_code`. The assertions were reordered (status first) before the recorded runs. No assertion was weakened.
- API docs (`ACCESS_CONTROL.md`, `play-and-integrations.md`) state that the check is early and then repeated under the item lock.

**F-S03-2 correction (`9e8e29cd`).** The fixtures `cd` and `rs` each create a `foreign` condition or resource definition with `make_ruleset_version_for_world`, which adds a second ruleset to the gate's world. `make_campaign` without `ruleset_version_id` takes the current version of whichever world ruleset `SELECT … FROM rules.world_rulesets WHERE world_id = :w LIMIT 1` returns, which has no order. Campaign B in CD4 (`test_self_manageable_conditions.py`), CD7 (`test_controller_conditions.py`) and RS5 (`test_controller_resources.py`) is now pinned explicitly to campaign A's version: `cd.version`, or A's `ruleset_version_id` for RS5. Each scenario intends B to share A's rules: the same designated condition, the same tracked resource. Setup only; no assertion changed.
- *Inspected, unchanged.* EQ8 (`test_controller_items.py`) already pins `it.version`; IX2's `_held` pins its own world's version. Campaign A (`Gate`) is created before any second ruleset exists in its world. S01's C6 (`test_controller_hit_points.py`) leaves its campaign B unpinned but writes only character hit-point state, which no ruleset trigger checks. It is outside this slice's fixtures and was left as it is. No deliberate different-ruleset scenario was changed: the `foreign` rows and the ED-12 cases still use their other version.
- *Evidence.* CD4, CD7 and RS5 together: 5 of 5 runs, 3 passed each, so CD4 reaches and passes its listing assertions with valid setup. Probe: pinning CD4's campaign B to the `foreign` condition's version reproduces the captured failure exactly, `IntegrityConstraintViolation` from `enforce_campaign_condition_pinned_version` ("The condition … belongs to ruleset version …, but campaign … is pinned to ruleset version …"). File `tests/database/test_self_manageable_conditions.py` SHA-256 `fe262660bd87cb260902d2937b082f530ec8d701d191c8d6d05a11c4096bffd3` before and after, restored byte-identically. This supports the omitted pin as the mechanism of the **captured** CD4 failure. The earlier CD7 and RS5 failures had no traceback and **remain unattributed**: they share the omission, but that is not shown to be their cause. No claim is made that every intermittent failure is explained.

**Checks (one task-owned throwaway PostgreSQL 18.4 cluster on 127.0.0.1:55437, data directory confirmed by `SHOW data_directory` as the scratchpad `pgtmp/pgdata`; no development or owner database or server was touched).**
- F-S03-1 races alone: 2 passed (and after the assertion reordering, 2 passed).
- Bounded item, identification and race selection (`test_controller_items`, `test_controller_items_races`, `test_item_operation_implementations`, `test_api_items`, `test_item_domain`, `test_api_item_runtime`, `test_item_runtime_concurrency`, `test_item_state_campaign_isolation`, `test_api_item_corrections`, `test_effect_attribution_writers`, `test_api_characters_inventory`, `test_api_characters_inventory_only`, plus the unit structure tests `test_controller_items_structure`, `test_item_operation_implementations_structure`, `test_effect_attribution_producers`, `test_r01_pending_call_sites`): **168 passed**.
- Bounded fixture selection (`test_self_manageable_conditions`, `test_controller_conditions(+_races)`, `test_controller_resources(+_races)`): **35 passed**.
- `ruff format --check`, `ruff check`, `mypy src` (330 files), the documentation checker and `git diff --check` are clean. No failure occurred in these recorded runs.
- Not run, by policy: the sharded suite, the full unit layer and any portal run (no portal file changed), and a browser session.

**Limits carried forward, unchanged.** CD7's and RS5's earlier failures stay unattributed (above). The `ControllerMechanicsSections` portal intermittent and M9 remain unexplained. `test_config` (`.env`) and the nested-session timing test remain distinct and unresolved. The S01 and S02 limits and §10.6's other limits stand. The T01 historical non-discriminating assignment-row probe remains distinct from the discriminating EQ10 live-row test.

**Open for the re-reviewer.** Confirm that the recheck's position under the item lock closes F-S03-1 without a new lock or cycle. Confirm the pins match each scenario's intent. Confirm that C6's unpinned campaign (state only) needs no change in this slice.

### 10.9 Independent re-review of F-S03-1 and F-S03-2 (Codex, 2026-12-10)

**Reviewed chain and checkout.** Whole-slice baseline `1a39103781eb6a9a17700c820905034bdcf7759d`; review-record baseline `5ec4dd56933881b5b2cf3b3d4cc8e1964b420831`; F-S03-1 `9479988afbe3aa384812629b421b05bef0903be4`; F-S03-2 `9e8e29cd6d65731013865b67ca1f79b48369019f`; prior correction records `49c53dc0263c688540fe4cfe4d1403567b7ed896`. Branch `phase15/completion`; initial HEAD and `origin/phase15/completion` both equaled the records SHA, all commits were ordered ancestors, and the tracked worktree was clean. No later code changes were present at review start. This review changed only the checkpoint plan and work register.

**F-S03-1: CLOSED.** T02 now has an authoritative C20-R13 check on the intended controller path. `_attune_item_impl` calls `require_full_identification` after `_begin`, which has taken the `world.item_instances` row `FOR UPDATE`, rechecked direct holder, and compared the expected token. The check precedes `_require_live`, the attunability/limit checks, event/effect writes and final receipt. The lock-free controller precheck calls the same helper but is only an early refusal. Canonical `attune_item` calls the shared implementation without `required_identified_knower_id`, so canonical behavior is unchanged. Inspection of all production `knowledge.item_identification` writes found only `_identify_item_impl`; it locks the same item instance `FOR UPDATE` before locking or inserting/updating the identification row. The protected read adds no lock. Thus downgrade-first is visible to the recheck under PostgreSQL READ COMMITTED; controller-first holds the item row and makes the GM writer wait. Both paths retain item-before-identification order, with no new lock cycle or inversion.

**Race evidence.** On restored code, the two deterministic F-S03-1 race cases passed. Each waits through `pg_blocking_pids` and checks the waiter’s statement is the `world.item_instances ... FOR UPDATE` query. Downgrade-first produced 409 `attunement_not_allowed`; the item token was unchanged (`None` before and after), distinguishing the C20-R13 refusal from `stale_write`. Campaign item rows and open attunements were unchanged, and the new audit action was only the GM's `identify_item`; the controller produced no attunement receipt/effect. Controller-first attuned successfully, the GM downgrade was observed blocked on the same item row, and the downgrade then applied successfully after the controller committed.

**Independent discriminating mutation.** Removed only the protected recheck from `src/dnd_ai/commands/item_operations.py`, retaining the early precheck, then reran downgrade-first. The test failed at `assert code(mine) == 409`: the stale authorization was accepted and returned **200**. It did not fail merely on a read-count assertion. The file's SHA-256 was `32F613A82354B9216612C24676CA517FD43DF1AF54E433964DB167A27CF6844E` before and after restoration; mutated SHA-256 `13F8D3DDDC6A2CA5D29FF5D3C707633522A5E08B0142CA90F8DEF0346E2AB2A2`. Restored byte-identically. Keep the implementer's earlier probe setup failures (assertion order caused read-count/`KeyError` failures) separate; this independent probe used the status assertion as the deciding outcome and reproduced stale attunement acceptance.

**F-S03-2: CLOSED for CD4, CD7 and RS5.** The correction pins CD4 and CD7's campaign B to `cd.version`; RS5 obtains campaign A's `ruleset_version_id` and passes it to B. Source confirms their foreign condition/resource setup deliberately creates another ruleset version, while each campaign-B scenario intends the same rules as A. The assertions are unchanged. The helper's omitted-version path selects `rules.world_rulesets ... LIMIT 1` with no ordering, confirming why an omitted pin could select the foreign version. The bounded independent selection of both race tests and the three corrected tests passed **5/5**. The correction record's foreign-version probe supports the captured CD4 trigger failure; I did not repeat that fixture-only mutation. CD7/RS5's earlier failures still have no traceback, so their corrected passes do not explain those historical failures.

**C6 residual plan-conformance finding F-S03-3 (0/10).** `test_c6_a_controller_of_one_campaign_changes_nothing_in_another...` creates campaign B without `ruleset_version_id`. Its observed operation writes only campaign-scoped HP state, and the fixture does not add a foreign ruleset; no ruleset-specific production invariant or runtime defect is established. However, C20 plan §8 explicitly says, without a ruleset-specific qualifier, “Multi-campaign fixtures pin each campaign's ruleset version explicitly.” This is a multi-campaign fixture and does not meet that test-policy requirement. The correction's decision to leave it unchanged therefore does not satisfy the explicit policy even though the HP-only assertion itself is not ruleset-sensitive. Pin B to campaign A's version in a test-only correction; no implementation change is implicated. Numeric score is zero because there is no demonstrated product consequence; the finding remains slice-blocking solely because it violates an explicit acceptance/testing requirement. S01's previous review and evidence are otherwise carried forward, not reverified.

**Whole-slice disposition: CHANGES REQUIRED.** F-S03-1 and F-S03-2 are closed; retain the original §10.7 CHANGES REQUIRED verdict and F-S03-1 4/10 and F-S03-2 2/10 scores as history. F-S03-3 must be corrected before S03 can receive PASS or PASS WITH VERIFICATION LIMITS. Checkpoint integration and PR preparation are therefore ineligible. No implementation or fixture change was made by this review.

**Verification facility and limits.** Used the prior review's task-owned PostgreSQL 18.4 cluster, restarted only after verifying its data directory as `C:/Users/nemes/dnd_ai/.tmp/c20-s03-independent-review-pg18` and server version 18.4. It listened on loopback port 55439; no development URL, implementer's stopped cluster, owner database or owner server was used. Stopped the task-owned cluster after tests. No portal rerun, full suite, C6 test rerun, migration upgrade/downgrade, browser or accessibility run. The original 6,166/2 portal result, M9 and navigation failure attribution, the 1,719/1 T03 portal result, CD7/RS5 historical failures, `.env`-dependent configuration test and nested-session timing failure retain their prior classifications; passing tests here do not resolve their causes. S01 and S02 outcomes and verification limits are carried forward rather than broadly reverified.

### 10.10 F-S03-3 correction record (Sonnet, 2026-12-10)

**Implementation record (Sonnet): claimed correction, not independently accepted.** The focused re-review in §10.11 finds that the explicit creation-time pin for campaign A is still missing. The test-only commit `17e6dca80f0e59196f893eb6fcd7ca6279ec54f2` corrects B's pin but does not close F-S03-3. Original baseline `cbae26d77453aed67bc854bbbb0a2fe6a4c73394`; this record's submitted review baseline was `5edebbd260a14a0f8b1ed4edadbbd7dcf7f2134c`. The original review-chain, C6/C6-file test results and implementation author's initial precondition failure remain recorded below as historical evidence. No production code or race finding was changed. No PR, checkpoint integration, merge or activation.

**Fixture correction** (`tests/database/test_controller_hit_points.py`, `test_c6_a_controller_of_one_campaign_changes_nothing_in_another_and_c7_nothing_on_another_character`).
- *Campaign A.* The shared `Gate` fixture creates A in a fresh world. Its `make_campaign` call provisions the world's first and only ruleset at that point, so A's version is the one ruleset that existed. `Gate` was not changed (it is shared infrastructure). The test now states A's pin explicitly: it reads A's `ruleset_version_id` and asserts it differs from the NPC's species ruleset version.
- *Campaign B.* The `npc` fixture runs after `Gate`. Its `make_character` provisions the species under a **second** ruleset of the world (`make_ruleset_version_for_world`). C6's campaign B was created after that without a version, so its pin depended on `make_campaign`'s unordered `LIMIT 1` lookup. B is now created with `ruleset_version_id=` **campaign A's version** (the version the scenario intends: identical rules, only the campaign differs), and a setup assertion checks that B carries it.
- *Preserved.* Only the `make_campaign` argument line was replaced and setup lines were added. Every existing assertion, the cross-campaign scenario (B's state untouched, no attribution, the controller refused in B, nothing on another character of A) and C7 are unchanged. Test grading: a setup pin required by §8; it neither weakens nor adds a behavioral assertion.
- *Own error, repaired before commit.* My first precondition asserted that the world had exactly one ruleset at C6 time. It failed (2 == 1) in the first C6 run and in the first file run (11 passed, 1 failed), because the NPC's species ruleset had already been added. That premise was wrong, not the product. It was replaced with the species-version comparison above, and that finding also showed that the unpinned B could take the species ruleset.

**Checks.** One task-owned throwaway PostgreSQL 18.4 cluster on 127.0.0.1:55437; its data directory was confirmed by `SHOW data_directory` as the scratchpad `pgtmp/pgdata`. No development or owner database or server was touched.
- C6 alone: **1 passed**.
- `tests/database/test_controller_hit_points.py`: **12 passed**.
- The failed first runs with my wrong precondition (C6 1 failed; file 11 passed, 1 failed) are recorded above, separately.
- `ruff format --check`, `ruff check`, the documentation checker and `git diff --check` are clean.
- Not run, as directed: a broad suite, a portal run, attunement probes.

**Limits carried forward unchanged.** As §10.9 lists: CD7's and RS5's historical failures remain unattributed. The portal intermittent, M9, `test_config` (`.env`) and the nested-session timing failure remain open. The S01 and S02 verification limits stand.

**Focused re-review handoff.** Confirm that C6's two campaigns now meet §8's explicit-pin requirement with the version the scenario intends. Confirm that the `Gate`-created campaign A is acceptable as stated in-test rather than by changing shared infrastructure.

### 10.11 Independent re-review of F-S03-3 (Codex, 2026-12-10)

**Reviewed chain and checkout.** Review baseline `cbae26d77453aed67bc854bbbb0a2fe6a4c73394`; correction resolved from the authoritative prefix `17e6dca8` to `17e6dca80f0e59196f893eb6fcd7ca6279ec54f2` (the supplied longer SHA did not resolve); correction records `5edebbd260a14a0f8b1ed4edadbbd7dcf7f2134c`. Whole-slice baseline remains `1a39103781eb6a9a17700c820905034bdcf7759d`. Branch `phase15/completion`; initial HEAD and origin both matched the records SHA, ancestry was verified, and tracked worktree was clean. This review changed only the plan and work register.

**F-S03-3: OPEN (0/10, explicit plan-conformance requirement).** The correction explicitly supplies campaign A's version to campaign B's `make_campaign` call and asserts B carries that version. That part is correct. But campaign A is the campaign created by shared `Gate.__init__`, whose call remains `make_campaign(connection, self.timeline_id, "Owner Gate", lifecycle_status_code="active")` without a `ruleset_version_id`. C6 later reads A's resulting version into `version`, compares it with the NPC's species version, and uses it for B. Those post-creation checks describe/validate the resulting A version; they do not make A's creation-time selection explicit. The factory's omitted-version behavior selects from `rules.world_rulesets ... LIMIT 1`; even if only one ruleset exists then and the outcome is deterministic, §8 literally requires each campaign in a multi-campaign fixture to pin its version explicitly. Apply that wording consistently. No exception is stated for the HP-only C6 behavior, and the deterministic default or inequality check is not a waiver. The score remains zero because no product/runtime failure is demonstrated; this is a blocker solely for the explicit fixture-policy acceptance condition.

**Smallest necessary correction.** Ensure campaign A's version is explicitly selected and passed at its creation in `Gate.__init__` for this test's fixture path, while retaining B's explicit same-version argument and the existing assertions. A test-specific Gate creation path is also acceptable if it genuinely creates A with an explicit version. The C6 setup assertion that A differs from the species version is useful for the scenario, but it cannot substitute for that creation-time argument. Do not change product code or weaken behavioral assertions. This review made no such correction.

**Checks.** On a task-owned disposable PostgreSQL 18.4 instance, I verified `SHOW data_directory` was `C:/Users/nemes/dnd_ai/.tmp/c20-s03-independent-review-pg18` and server version `18.4`, on loopback port 55439. No development URL, implementer's cluster, owner database or owner server was accessed. Independent C6 run: **1 passed**. Independent containing file `tests/database/test_controller_hit_points.py`: **12 passed**. The correction record's failed first precondition runs (C6 1 failed; file 11 passed/1 failed) remain distinct and were caused by its incorrect “exactly one ruleset” premise; the corrected `species_version` comparison makes that premise unnecessary but still does not satisfy explicit creation-time selection. Stopped the review-owned cluster after the runs. No broad suite or portal run.

**Conclusions.** F-S03-3 is **not closed**. Whole-slice P15-C20-S03 remains **CHANGES REQUIRED**; checkpoint integration and PR preparation remain ineligible. F-S03-1 and F-S03-2 remain closed based on §10.9 and are not re-reviewed here. Preserve the original 4/10 and 2/10 findings and the 0/10 F-S03-3 score. CD7/RS5 prior failures remain unattributed; portal/`M9`, `.env` configuration and nested-session timing failures remain open as previously recorded. No passing rerun resolves those causes. Other S01/S02 evidence and limits are carried forward without broad reverification.

### 10.12 F-S03-3 creation-time pin record (Sonnet, 2026-12-10)

**Status: F-S03-3 corrected; S03 ready for focused independent re-review.** Not closed, passed or accepted. All prior verdicts stay as history: §10.7 (CHANGES REQUIRED; F-S03-1 4/10, F-S03-2 2/10), §10.9 (F-S03-1 and F-S03-2 closed; F-S03-3 **0/10**), §10.10's partial correction and §10.11's finding that campaign A's creation was still unpinned. Baseline `55a71348fd9ca13afdc275ca67ffb5e37650b081` (the §10.11 review record). HEAD equalled `origin/phase15/completion` and the tracked worktree was clean. Correction commit `4304c82e1c462a0c9879464e693ba6350b42bfe1` (test fixtures only); this record is the next commit. Focused re-review range `55a71348..` this record. No production code changed; no PR, checkpoint integration, merge or activation.

**Creation-time pin.**
- *Gate's existing ruleset setup.* `Gate.__init__` creates a fresh world (`make_world` provisions no ruleset) and a timeline, then called `make_campaign(..., "Owner Gate", lifecycle_status_code="active")` without a version. The factory's omitted-version path then ran `make_ruleset_for_world(connection, world_id)` (the world's first ruleset, made the world default) and returned that ruleset's current version through its `world_rulesets … LIMIT 1` lookup.
- *Change* (`tests/database/test_campaign_owner_gate.py`). `Gate.__init__` now makes that same `make_ruleset_for_world(connection, self.world_id)` call itself and keeps the returned `ruleset_id`. It selects that ruleset's version by identity: `SELECT ruleset_version_id FROM rules.ruleset_versions WHERE ruleset_id = :r AND is_current`, with `:r` the ruleset just created and `is_current` its single `v1` row. It then creates campaign A with `make_campaign(connection, self.timeline_id, "Owner Gate", ruleset_version_id=self.ruleset_version_id, lifecycle_status_code="active")`. The version is kept as `Gate.ruleset_version_id` and the class docstring documents it. No unordered lookup, default or post-creation comparison is involved: the version is passed at creation.
- *Smallest change.* No optional parameter was needed. The constructor signature and both construction sites (the `g` fixture and `test_character_reveal_delegation.py`'s second gate) are unchanged. The data produced is the same as before: one ruleset, one current version, the world default, the campaign pinned to it.
- *C6* (`tests/database/test_controller_hit_points.py`). Campaign B's version is now `g.ruleset_version_id`, the name `Gate` passed at A's creation, rather than a read of A's row. It is passed at B's creation as `ruleset_version_id=version`. §10.10's setup assertions are kept: A's version is not the NPC's species ruleset version, and B carries the version. Every behavioral assertion and the same-rules, different-campaign scenario are unchanged. The deliberate foreign-ruleset fixtures (`cd`, `rs`, `it` and the species ruleset from `make_character`) are untouched.
- *Inspected creation calls* (the evidence; passing tests alone do not show the pin): `Gate.__init__`, lines 72–86 of the committed file, and C6's `make_campaign(..., ruleset_version_id=version, ...)` with `version = g.ruleset_version_id`.

**Checks.** One task-owned throwaway PostgreSQL 18.4 cluster on 127.0.0.1:55437; its data directory was confirmed by `SHOW data_directory` as the scratchpad `pgtmp/pgdata`. No development or owner database or server was touched.
- C6 alone: **1 passed**.
- `tests/database/test_controller_hit_points.py`: **12 passed**.
- Directly affected `Gate` callers: **105 passed**. The selection is `test_campaign_owner_gate.py` (Gate's own suite) and `test_character_reveal_delegation.py` (the second `Gate` construction), plus every `Gate`-importing module that touches ruleset data: `test_controller_conditions.py`, `test_controller_items.py`, `test_controller_resources.py`, `test_public_profile_identity_api.py` and `test_self_manageable_conditions.py`. The other importers (55 modules in all) use no ruleset data, and the change produces the same rows as before.
- `ruff format --check`, `ruff check`, the documentation checker and `git diff --check` are clean. No failure occurred.
- Not run, as directed: a broad suite, a portal run or an attunement probe.

**Limits carried forward unchanged.** CD7's and RS5's historical failures remain unattributed. The portal intermittent, M9, `test_config` (`.env`) and the nested-session timing failure remain open. The S01 and S02 verification limits stand.

**Focused re-review handoff.** Confirm that campaign A is created with an explicit `ruleset_version_id` selected by its ruleset's identity. Confirm that campaign B is created with the same named version. Confirm that the bounded caller selection is sufficient for a fixture change that produces the same data.

### 10.13 Independent re-review of F-S03-3 (Codex, 2026-12-11)

**Reviewed chain and checkout.** Baseline `55a71348fd9ca13afdc275ca67ffb5e37650b081`; correction `4304c82e1c462a0c9879464e693ba6350b42bfe1`; correction records `36c1c8648cf7896dc6e022c2e5ca29f507e09a00`. Whole-slice baseline remains `1a39103781eb6a9a17700c820905034bdcf7759d`. Branch `phase15/completion`; at review start HEAD and origin both matched the records SHA, ancestry was verified, and the tracked worktree was clean. No unrelated work was present. This review changed only planning and review records.

**Fixture-policy assessment: F-S03-3 CLOSED.** `Gate.__init__` creates a fresh world and timeline, calls `make_ruleset_for_world` once and keeps its returned `ruleset_id`, selects `ruleset_version_id` with both that identity and `is_current`, then passes the value explicitly to `make_campaign` for campaign A. The helper inserts the ruleset's current v1 and associates it with the world; with `is_default=None`, it sets `core.worlds.default_ruleset_id` because this fresh world has no default. The former `make_campaign` omitted-version path performed the same helper call on a fresh world before campaign creation, so moving that exact setup earlier and supplying the resulting version explicitly preserves the intended ruleset, world default and fixture rows without duplicate creation.

The selection is identity-scoped. The helper creates one current version for the newly-created ruleset; schema index `ux_ruleset_versions_one_current_per_ruleset` is unique on `ruleset_id` where `is_current`, so at most one row can qualify. `scalar_one()` requires exactly one qualifying row at runtime. A version belonging to another ruleset cannot satisfy the query. The constructor signature `Gate(connection, slug)` did not change; the `g` fixture and `test_character_reveal_delegation.py`'s second direct Gate construction remain compatible.

In C6, campaign B now receives `ruleset_version_id=g.ruleset_version_id` at its `make_campaign` creation. Both campaign creation calls therefore explicitly select the same named version. C6 keeps its setup assertions (A's version differs from the NPC species version; B carries A's version) and every prior behavioral assertion: B's HP state and attribution stay untouched, the controller is refused in B, and a different character in A remains refused. C7 is unchanged. The deliberate foreign-ruleset condition/resource/item and species fixtures are unchanged; this commit only adjusts Gate setup and C6 setup.

**Bounded verification.** Used a task-owned disposable PostgreSQL 18.4 cluster on loopback port 55439; verified `SHOW data_directory` as `C:/Users/nemes/dnd_ai/.tmp/c20-s03-independent-review-pg18` and version 18.4. No development/owner database or server was used; stopped the cluster after testing.
- C6 alone: **1 passed**.
- Containing file `tests/database/test_controller_hit_points.py`: **12 passed**.
- Bounded affected-caller selection: **105 passed** across `test_campaign_owner_gate.py` (Gate suite), `test_character_reveal_delegation.py` (the second direct constructor), and ruleset-sensitive callers `test_controller_conditions.py`, `test_controller_items.py`, `test_controller_resources.py`, `test_public_profile_identity_api.py`, and `test_self_manageable_conditions.py`. This covers the changed shared setup at both direct construction sites plus the selected consumers that exercise ruleset data. It does not require every file importing Gate solely because of that import; the remaining Gate importers do not exercise the ruleset setup changed here. Tests passed with one Starlette/httpx deprecation warning.

**Disposition.** F-S03-3 is closed; its original **0/10** score and earlier CHANGES REQUIRED verdicts remain history. Whole-slice P15-C20-S03 is **PASS WITH VERIFICATION LIMITS**. F-S03-1 and F-S03-2 remain closed on their prior evidence. The unresolved CD7/RS5 historical failures, portal intermittent/M9, `.env` configuration dependence and nested-session timing result remain unattributed or unresolved; these focused fixture tests do not explain them. Earlier S01/S02 and remaining S03 verification limits are carried forward, not broadly reverified.

Under checkpoint plan §5, checkpoint preparation is eligible now that S01, S02 and S03 have PASS or PASS WITH VERIFICATION LIMITS dispositions. This review did not begin cross-slice integration or checkpoint preparation, and did not prepare or open a PR, merge or activate. Next eligible action is the single checkpoint preparation task: run and record cross-slice acceptance, changed-module coverage and checks CI omits, then proceed under §5 to the one checkpoint PR gate.

### 10.14 Checkpoint preparation record (Sonnet, 2026-12-11)

**Scope and state.**
- **Starting state.** Baseline `2372c650fb47bca022932acc71d2eb69d6bb2518` on `phase15/completion`. HEAD equalled origin and the worktree was clean. `origin/main` is `452aca8f0f23e611e90afcca4687bacd907cdb17` (the C19 merge), an ancestor of the baseline.
- **Range.** The unmerged C20 range at the baseline was `452aca8f..2372c650`, 41 commits.
- **Existing PRs.** None open (`gh pr list` returned `[]`); the last merged PR is #89 (C19). No unrelated work was present.
- **Commits.**
  - Preparation task: `a43376df8845d248f9260e070e30bfd0e73baa47`.
  - Checkpoint test correction: `36f9c87b4eda7b9305fc329f2db166e471c94d93`.
  - This records commit follows them.
- **Not changed.** No production, migration or portal file. No PR was opened.

**Database.** A task-owned disposable PostgreSQL 18.4 cluster on loopback port 55437. `SHOW data_directory` was verified as the session scratchpad `pgtmp/pgdata`, at version 18.4. No development or owner database or server was used.

**Cross-slice acceptance: `tests/scenario/test_p15_c20_controller_mechanics.py` (preparation task `a43376df`).**

One composed fixture serves every case:
- one clock;
- the NPC's hit points (10 of 20) and a tracked resource (3 of 7) in campaign A;
- a condition designated through the real route by the campaign GM. The GM's template role holds `canon.edit` and not `access.manage`; the fixture asserts this from `security.role_capabilities`. This is designation reachability without `access.manage`;
- a plain sword, a fully identified attunement ring and a partially identified ring, all held directly;
- campaign B on the same timeline, created with `ruleset_version_id` explicitly equal to A's `Gate.ruleset_version_id`. Campaign A's own creation pin comes from `Gate` (§10.12). B holds its own state, resource and possession rows for the NPC.

Every request is real HTTP. Controllers are real control-assignment rows, and revocation goes through the real revoke route. The slice suites already prove each intent in depth, so this module adds only handoffs and combined invariants.

| Case | What it proves |
|---|---|
| X1 | One controller makes all nine changes: HP, temporary HP, spend, apply, remove, equip, unequip, attune and end (after a clock move). The A read shows the combined end state. Every attribution in A is that controller's, `authorized_at_write`, on events in A, targeting the NPC, sword and ring. The nine `controller_*` audit commands appear in order. B's state, resource, condition and item rows, events, effects, attributions, receipts and B read are unchanged. A keyed replay returns the stored body, writes nothing new and changes nothing in B. |
| X2 | After the revoke route, all nine are refused with 403/404 and the structured `code`/`message`/`correlation_id` body. No hit-point value appears in the body. Neither campaign gains a row or audit entry, and the read lists `[]`. The receipt stored before revocation is not replayed. |
| X3 | With the primary revoked, its nine intents are refused without trace. The co-controller then makes all nine, every attribution is the co-controller's, and the read lists the nine codes. |
| X4 | A `character.edit_mechanical_state` deny gives 403 `controller_operation_denied` for all nine, with no trace. The character read's mechanics and the inventory read are unchanged, and `controller_operations` is `[]`. |
| X5 | The inventory is derived, not assumed. `CONTROLLER_OPERATIONS`, the nine driven intents, the app's OpenAPI paths containing `/controller/`, and `C20_CONTROLLER_ROUTES` all agree on 9. Only the controller is offered the codes; an owner, the GM, a plain member and the B read get `[]`. `requires_attunement` is `true` for the fully identified ring, `false` for the sword and `null` for the partially identified ring. Attuning the partial ring gives 409 `attunement_not_allowed`, the same body as for the non-attunable sword, and no write. |
| X6 | Across all nine, these are unchanged: item ownership rows (byte-identical text), core entity canon/lifecycle ids, item placement (holder, location, container), the whole state row apart from current and temporary hit points, and the resource maximum. Death saves, exhaustion, location, lifecycle and maximum HP are unchanged in the read. |
| Stale and refresh | After the GM's canonical temporary-hit-points set (S01-T01 route), the controller's old expected value gives 409 `stale_write`. The body is non-disclosing (no 10, 20 or 4) and nothing is written. A fresh read gives 4 and the retry succeeds. An item token from before the controller's own equip is 409 `stale_write`; the inventory read's `last_event_id` (equal to the stored token) recovers. |
| Binding | An A assignment gives nothing in B for any of the nine (403/404) and writes nothing in B. |

Runs:

| Run | Result |
|---|---|
| The new file, first run | **7 passed, 1 failed.** X5's route probe read `create_app().routes` and found no controller path; the probe was wrong, not the product. It now reads the OpenAPI path table, as `test_phase15_acceptance_guards.py` does. No assertion was weakened. |
| The new file, after that change | **8 passed** (21 s). |
| With the scenario neighbours: `test_phase15_receipt_guard_isolation.py`, `test_phase15_acceptance_guards.py`, `test_phase15_completion_flow.py` | **33 passed**. The receipt guards found no leaked receipt. |

**Changed-module coverage.**
- **Tool.** As in C19 §10.16: a transient `uv run --with coverage` overlay with `coverage run --branch --source=src/dnd_ai`. The data file is outside the repository. No lockfile or environment change.
- **Revision.** Source at `2372c650`; the source is unchanged since. The tests are those of `a43376df`.
- **Selection.** 99 files:
  - every test file added or modified in `452aca8f..HEAD`;
  - the new scenario file;
  - every test file naming the changed command, query or domain modules (`item_operations`, `character_state`, `queries.inventory`, `queries.character`, `event_corrections`, `effect_classes`, `controller_operations`, `self_manageable`).
- **Run.** **1387 passed, 1 failed** in 28 min 53 s. The failure is recorded under "New failure" below.
- **Result.** The 23 changed `src/dnd_ai` modules together cover **2661 of 2772 statements (96%)** and **424 of 504 branches**. **639 of 650 statements the range added or changed are covered.**

| Module | Statements | Missed | Cover | Changed covered |
|---|---|---|---|---|
| `api/app.py` | 192 | 14 | 92% | 6/6 |
| `api/character_state.py` | 171 | 2 | 99% | 33/33 |
| `api/characters.py` | 351 | 6 | 97% | 5/5 |
| `api/controller_character_state.py` | 127 | 1 | 99% | 126/127 |
| `api/controller_items.py` | 95 | 3 | 94% | 92/95 |
| `api/r01_pending_routes.py` | 8 | 0 | 100% | 0/0 |
| `api/self_manageable_conditions.py` | 70 | 1 | 98% | 69/70 |
| `commands/_controller_operations.py` | 49 | 2 | 92% | 47/49 |
| `commands/character_state.py` | 179 | 5 | 97% | 33/36 |
| `commands/controller_character_state.py` | 38 | 0 | 100% | 38/38 |
| `commands/controller_items.py` | 58 | 0 | 100% | 58/58 |
| `commands/event_corrections.py` | 207 | 12 | 93% | 5/5 |
| `commands/item_operations.py` | 355 | 19 | 92% | 19/19 |
| `commands/self_manageable_conditions.py` | 38 | 0 | 100% | 38/38 |
| `domain/access.py` | 369 | 38 | 86% | 0/0 (removals only) |
| `domain/controller_operations.py` | 49 | 1 | 96% | 48/49 |
| `domain/effect_classes.py` | 13 | 0 | 100% | 0/0 |
| `domain/event_corrections.py` | 43 | 3 | 88% | 0/0 |
| `persistence/tables/__init__.py` | 18 | 0 | 100% | 0/0 |
| `persistence/tables/campaign.py` | 185 | 0 | 100% | 5/5 |
| `queries/character.py` | 67 | 1 | 97% | 2/2 |
| `queries/inventory.py` | 79 | 3 | 94% | 4/4 |
| `queries/self_manageable_conditions.py` | 11 | 0 | 100% | 11/11 |

Every module is at or above the >85% floor. Dispositions for the 11 uncovered changed statements:

- **Five keyed-replay `return idem.replay` lines.** They are in the temporary-HP, unequip, attune and end-attunement controller routes (`controller_character_state.py:250`, `controller_items.py:234, 276, 318`) and the designation-end route (`self_manageable_conditions.py:177`). Each route repeats the same two-line exit from the shared idempotency helper. Direct stored-body/no-new-write replay assertions exist for controller HP (X1/C12), resource (RS10), condition apply/remove (CD10), and equip (EQ12). The separate designation-write replay assertion (CD1) covers designation, not designation-end. The five listed route branches therefore remain individually unexercised; a sibling route does not execute them. X1 still meets the checkpoint's representative keyed-replay handoff case, but this is a route-level coverage limitation, not evidence that all nine controller intents' replay branches were independently exercised.
- **`_controller_operations.py:60` and `:123`.** `access is None` raises; branch 108→121 is the non-member path. The route dependency refuses a caller with no campaign access before the command runs. Defensive.
- **`commands/character_state.py:401`.** The out-of-range guard. The request schema answers 422 first (C18). Defensive.
- **`commands/character_state.py:503-504`.** The public convenience wrapper that opens its own transaction. The routes call `_set_temporary_hit_points_impl` inside the request transaction. Not on a route path.
- **`domain/controller_operations.py:113`.** The operation is not allow-listed. Every caller passes an allow-listed constant, and the structure tests pin this. Defensive.

Exclusions and limits:
- Migrations 165 and 166 run in `alembic` subprocesses outside the measured process. Their evidence is the migration test files (in the selection, passing) and CI's upgrade/downgrade/re-upgrade and `alembic check`.
- The portal is outside `--source`. Its evidence is the slices' vitest runs and CI's portal job; these are jsdom results, not browser or assistive-technology evidence.
- This is a targeted selection, not a full suite. Exact-head CI supplies the full suite.

**New failure (kept; triaged; corrected).**
- **Identity.** `tests/database/test_role_grants.py::test_managed_tables_covers_every_table_in_every_managed_schema`.
- **Error.** `AssertionError: tables present in a managed schema but missing from MANAGED_TABLES/EXCLUDED_TABLES in test_role_grants.py: [('campaign', 'campaign_self_manageable_conditions')]`, raised at `tests/database/test_role_grants.py:627`.
- **Cause (deterministic).**
  - Revision 166 (S02-T02, `c18eddf0`) created the table without registering it in the grant inventory.
  - No earlier bounded C20 selection ran this file, so neither the S02 review nor the S02 records caught it.
  - It reproduced alone at the unmodified file (hash `8c002c23…1a53b`): 1 failed.
  - It would have failed a CI shard.
- **Correction (test-only, `36f9c87b`).** The table is history: runtime roles hold SELECT/INSERT/UPDATE, DELETE and TRUNCATE are revoked, and the reporting role is denied. It therefore cannot meet `MANAGED_TABLES`' full-DML expectation and is listed in `EXCLUDED_TABLES`, following the `character_public_profiles` precedent. The reason text names where the narrower grants are asserted:
  - `test_self_manageable_conditions_migration.py` (runtime DELETE/TRUNCATE refused);
  - `test_reporting_role_boundary.py`'s deny-by-default check.

  No assertion was weakened, and no production or migration file changed. The file is CRLF and was edited byte-wise; the new hash is `07dcc42f…70b2ff`.
- **After the correction.** `test_role_grants.py`, `test_reporting_role_boundary.py` and `test_self_manageable_conditions_migration.py`: **46 passed**. The coverage selection was not rerun.

**Checks CI omits.** `.github/workflows/ci.yml` runs ruff format/check, `mypy src` and `mypy scripts/wait_for_ci.py`, and the portal tests, lint and build. Its postgres-verification job runs alembic upgrade head/current/downgrade base/upgrade, seed idempotency and **`alembic check`**. It also runs the Foundry tests and packaging, and the eight test shards. It does **not** run the documentation checker, `uv lock --check`, a PR-range `git diff --check` or coverage. Run locally:

| Check | Result |
|---|---|
| `uv run python scripts/check_documentation.py` | Clean, at the baseline and again on this records head |
| `uv lock --check` | Clean (54 packages) |
| `ruff format --check .` / `ruff check .` | Clean (1144 files) |
| `mypy src` / `mypy scripts/wait_for_ci.py` | Clean (330 files / 1 file) |
| `git diff --check 452aca8f..HEAD` (plain and `cr-at-eol`) | Clean, on the baseline range and again on this records head |
| Coverage | Above |

**Prior failures (carried forward, separate, not explained by these passes).**
- CD7 and RS5 (the T02 bounded run, unattributed);
- the portal `ControllerMechanicsSections` intermittent (1 of 1720; it passed 3 of 3 isolated reruns);
- M9 (`CampaignRevealAuthorityPage.write`);
- the original S02 portal result of 6,166 passed and 2 failed;
- `test_config` (dependent on this machine's `.env`);
- the Windows nested-session deadline timing test.

**Review gate (stop).** The checkpoint test correction `36f9c87b` changes a test inside the PR range after the slice reviews. Under the C19 precedent (§10.17, reviewed in §10.18), a checkpoint test correction gets independent review before PR readiness. The preparation task `a43376df` is new test-only coverage, offered for the same review.
- **Range for focused independent review.** `2372c650fb47bca022932acc71d2eb69d6bb2518..` this records commit. It contains `a43376df` (cross-slice scenario) and `36f9c87b` (role-grant registry).
- **Not claimed.** PR readiness. The C20 PR is not opened. Exact-head CI, owner acceptance and merge remain outstanding.
- **Retained gates.** Browser, accessibility, persona and final P15 acceptance keep their existing gates. No merge, auto-merge, activation (none required under A-2) or C21 work.
- **P16 boundary.** Routine accounting stays campaign-specific; shared material-history consistency is P16 work.

### 10.15 Focused independent review of checkpoint preparation (Codex, 2026-12-11)

**Reviewed range and repository state.** Baseline `2372c650fb47bca022932acc71d2eb69d6bb2518`; preparation `a43376df8845d248f9260e070e30bfd0e73baa47`; grant-list correction `36f9c87b4eda7b9305fc329f2db166e471c94d93`; records head reviewed `261aaa17fdbe0f935234e7253fd796cf48e5dc04`. The commits are in that ancestry order. At review start, `HEAD` was the records head on `phase15/completion`, equal to `origin/phase15/completion`, with a clean worktree. No later source changes were found in the reviewed range. The review covered the preparation scenario and grant correction; prior S01/S02/S03 slice reviews are carried forward with their recorded limits, not re-performed.

**Cross-slice acceptance verdict: PASS WITH VERIFICATION LIMITS.** Inspection of X1–X6, stale-refresh and binding cases against §5 found real HTTP requests through the actual application routes, real assignment rows/revocation, and request completion followed by reads through separate engine connections. The fixture pins campaign A through `Gate` and campaign B at creation to A's ruleset version; it asserts the GM template role has `canon.edit` and lacks `access.manage`, then designates through the real route. State/event/effect/attribution/receipt/item snapshots are campaign-filtered; campaign-wide event and receipt counts plus route reads expose stray B writes. X1 checks controller identity, `authorized_at_write`, campaign/targets, ordered audit command names, B isolation and a stored-body replay with stable A/B write footprints. X2/X3/X4 prove revocation, co-controller continuity and the capability deny with refusal body and footprint assertions. X5 derives nine codes from the allow-list, nine POST route pairs from OpenAPI and the manifest, and nine exercised request helpers; these are three matching inventories, not a claim that their counts are inherently interchangeable. The endpoint aliases are `/resources` for `adjust_character_resource`, `/hit-points` and `/temporary-hit-points` for their respective setters, condition apply/remove suffixes for two codes, and four item action suffixes for four codes. X5 also checks the canon.edit-only GM affordance and actual designation, identification-sensitive attunement, identical refusal bodies and no-write footprint. X6 and stale/binding checks cover ownership, lifecycle, maximum/death fields, direct possession, stale refresh and cross-campaign assignment refusal.

The scenario's queries do not compare each of the nine operation receipts individually, and X1's controller replay is the HP route. The changed-module record correctly names five replay branches not reached by the targeted run; the route-specific slice tests directly cover replay for HP, resource, condition apply/remove and equip, while temporary HP, unequip, attune, end-attunement and designation-end remain uncovered individually. This is a nonblocking coverage limitation for §5's representative replay handoff, not proof of per-route replay coverage. The scenario is ordinary request/commit evidence with follow-up connections; it is not a concurrency/race proof. No new mutation probe was warranted because the named positive/negative assertions and changed-line map resolved the material concerns without uncertainty requiring fault injection.

**Bounded verification, runs preserved separately.** I created a fresh task-owned PostgreSQL 18.4 cluster under `.tmp/c20-independent-review-20261211-utf8` and verified its live data directory, server version and UTF8 encoding; no configured development URL or pre-existing implementer cluster was used. First attempt on a separate task-owned cluster used SQL_ASCII and failed during pytest database setup/encoding diagnostics before scenario assertions (4 failures, 1 pass and 49 setup errors); this is retained as an environment/setup failure, not product evidence. One corrected bounded run on UTF8 PostgreSQL 18.4 selected the new scenario plus `test_role_grants.py`, `test_reporting_role_boundary.py` and `test_self_manageable_conditions_migration.py`: **54 passed** in 59.57 s, one existing Starlette deprecation warning. It includes the new scenario's eight cases and the affected grant/security/migration tests. No broad suite, portal run or mutation probe was run.

**Changed-module coverage verdict: ACCEPT WITH RECORDED LIMITATION.** The preparation record selects 99 files, identifies measured source revision `2372c650fb47bca022932acc71d2eb69d6bb2518` (unchanged by either test-only commit), names the 23 changed backend modules and per-module statement results, and records 96% aggregate module coverage (2661/2772), 424/504 branches and 639/650 changed statements. Each module meets the stated >85% floor. The 11 misses have individual dispositions: five route replay exits as described above; two defensive `access is None` branches; one command bounds guard already rejected by request validation; two convenience-wrapper statements not used by request routes; and one non-allow-listed defensive branch. Coverage run first failed deterministically at the registry inventory because revision 166's table was unlisted; its corrected affected tests passed in the separate bounded run. Adding the table name to the test-only exclusion list does not alter measured Python source or changed-line claims; no reason exists to rerun the 99-file coverage selection. Migrations and portal/jsdom results remain separate evidence classes; the recorded coverage does not claim to measure them. Prior CD7/RS5, portal/M9, `.env` configuration, timing and earlier S02 results remain at their prior dispositions and are not explained by this passing selection.

**EXCLUDED_TABLES correction verdict: CHANGES REQUIRED (test coverage).** Revision 166 documents an intentionally narrower grant: `app_read_write` and `integration_worker` retain SELECT/INSERT/UPDATE, DELETE/TRUNCATE are revoked, and `app_read_only` is denied. Excluding the table from the full-DML table list is semantically right for privilege expectations; the unmodified test's deterministic failure is a missing inventory entry, not evidence that the migration grants are wrong. However, the new `EXCLUDED_TABLES` item removes the table from *all* three `test_role_grants.py` inventories: ownership by `migration_owner`, positive grants to `app_read_write`, and forbidden writes to `app_read_only`. The named migration test proves app_read_write's permitted end update and refused DELETE/TRUNCATE, but its fixture inserts as the migration owner and it does not assert the role's SELECT/INSERT. It does not test `integration_worker` at all. `test_reporting_role_boundary.py`'s deny-by-default query does verify app_read_only has no SELECT on the table. Thus the explanatory comment and green count do not supply complete replacement grant evidence. Maintain schema/owner inventory membership and replace the blanket full-DML expectation with table-specific expected grants (or an equivalent explicit grant matrix); assert the permitted and prohibited privileges for both runtime roles and the reporting role. No production/migration defect is demonstrated, but the correction currently masks a future ownership/grant omission and does not preserve the managed-schema inventory's full purpose.

Finding G1 (score **6/10, Medium**): exposure 2 (a future revision creating this table can miss grants); impact 2 (the runtime feature can lose read/write access while migrations still succeed); triggerability 1 (requires a future grant/ownership regression); detection 1 (the current registry skips it silently); blast radius 0 (bounded table). Required before draft readiness: correct the test inventory/expectations so owner and exact role grants are checked without assuming full DML. This score concerns test detection; it is not a finding that revision 166's current grants are broken.

**Retained checks and disposition.** The preparation record's documentation checker, ruff format/check, mypy, lock check, Alembic check and baseline diff checks are carried forward; the bounded rerun above adds direct evidence for the new scenario and named grant/security tests. The measured source and prior slice reviews are not reopened. Checkpoint cross-slice acceptance has passed with the route-specific replay limit above. The registry correction is not accepted as complete, so eligibility to prepare/open the single C20 draft PR is **NO, pending G1 correction and independent review**. No PR was opened, no merge or activation occurred, and C21 was not started. Exact-final-head CI, owner acceptance and merge remain outstanding; no activation gate applies under A-2.

### 10.16 G1 correction record (Sonnet, 2026-12-11)

**State.** Baseline `901ea0a749d475668b3e72fa86eb60b6ecce8ba2` (the §10.15 review record) on `phase15/completion`. HEAD equalled origin, `261aaa17` was an ancestor, and the worktree was clean; no unrelated work was present. The correction is `8e5a3f7b3fcd66b995b4fa4acc35a0c4b6f377af`, followed by this records commit. Both are test- and records-only: no production grant, migration, source or portal file changed. G1's §10.15 **CHANGES REQUIRED** verdict and **6/10** grade stay as history.

**Authoritative matrix for `campaign.campaign_self_manageable_conditions`.** It is derived from the migrations and the role policy (DATABASE_CONVENTIONS §27.1), not read from a database:

| Role | Holds | Source |
|---|---|---|
| owner | `migration_owner` | ADR 0009; migrations `SET ROLE migration_owner` |
| `app_read_write` | exactly SELECT, INSERT, UPDATE; never DELETE or TRUNCATE. UPDATE is further limited by the history trigger to one ending of `ended_at`/`ended_by_user_id` | revision 001's campaign-schema defaults (S/I/U/D), minus revision 166's `REVOKE DELETE, TRUNCATE` |
| `integration_worker` | nothing | revision 001 gives it default table privileges only in schema `integration`; revision 083 gives it `USAGE` only on `integration`; revision 166's revoke from it is defensive |
| `app_read_only` | nothing | revision 115 deny-by-default; revision 166's `REVOKE ALL` |

§10.15 describes `integration_worker` as retaining SELECT/INSERT/UPDATE. The migrations and role policy grant it nothing on `campaign` tables, which agrees with the C02 precedent in `test_character_public_profile_schema.py` ("The integration worker holds no grants in the campaign schema at all"). The probe database's starting ACL also shows no `integration_worker` entry. This is recorded for the reviewer; no production-grant defect is indicated.

**Correction (`8e5a3f7b`), in `tests/database/test_role_grants.py`.**
- **Inventory restored.** The table is back in `MANAGED_TABLES` and its `EXCLUDED_TABLES` entry from `36f9c87b` is withdrawn. Three checks cover it again: ownership by `migration_owner`, the `app_read_only` write-privilege check, and the managed-schema completeness tripwire (no stale and no missing table).
- **Exception narrowed.** A new `TABLE_SPECIFIC_GRANTS` map holds the matrix above. `missing_grant_mismatches` skips only the tables listed there, so only the blanket full-DML expectation is replaced.
- **New test.** `test_tables_with_narrower_grants_hold_exactly_their_table_specific_privileges` compares each listed role's effective privileges with the exact expected set. It uses `has_table_privilege` over all eight PostgreSQL 18 table privileges (SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN), so grants through PUBLIC or role membership count. Both a missing and an excess privilege are reported. It also requires every table-specific entry to be in `MANAGED_TABLES`.

**Correction (`8e5a3f7b`), in `tests/database/test_self_manageable_conditions_migration.py`.** The behavioural cells are added to the existing runtime-role test, without duplicating cells it already proved:
- `app_read_write` inserts a designation and reads the table as itself. Its refused DELETE/TRUNCATE and its end-only UPDATE were already asserted and are kept.
- `integration_worker` and `app_read_only` are each refused SELECT, INSERT, UPDATE, DELETE and TRUNCATE (`permission denied`).

The existing assertion in `test_reporting_role_boundary.py` that `app_read_only` has no SELECT outside the allowlist still applies; it is not duplicated.

**Coverage of the matrix after the correction.**

| Cell | Grant-level assertion | Behaviour |
|---|---|---|
| owner = `migration_owner` | `test_every_managed_table_is_owned_by_migration_owner` (restored) | — |
| `app_read_write` S/I/U | exact matrix (new) | INSERT, SELECT (new); end-only UPDATE (existing) |
| `app_read_write` no D/T | exact matrix (new) | DELETE, TRUNCATE refused (existing) |
| `integration_worker` nothing | exact matrix (new) | S/I/U/D/T refused (new) |
| `app_read_only` nothing | exact matrix (new); write check (restored); deny-by-default SELECT (existing) | S/I/U/D/T refused (new) |
| completeness | tripwire (restored); table-specific entry ⊆ `MANAGED_TABLES` (new) | — |

**Verification.** The task-owned PostgreSQL 18.4 cluster on loopback port 55437 was used, with `SHOW data_directory` at the session scratchpad `pgtmp/pgdata`. **Encoding was checked before testing:** `server_encoding` UTF8, and `postgres`, `template0`, `template1` and `dnd_ai_tmp` are all UTF8. No development or owner database or server was used. `test_role_grants.py`, `test_reporting_role_boundary.py` and `test_self_manageable_conditions_migration.py` gave **47 passed**: the earlier 46 plus the new exact-matrix test, with the extended migration test passing.

Ruff format and check are clean (1144 files), the documentation checker is clean, and `git diff --check` is clean. No broad suite, no portal run, and no repeat of the 99-file coverage selection.

**Probes.** A standalone script ran against a fresh database on that cluster. It was provisioned with the repository's `_provision_database`, migrated to head and confirmed UTF8. The script judged each catalog mutation with `test_role_grants.py`'s own check functions, restored it, and confirmed the table's owner and ACL (compared as a sorted set) equalled the starting snapshot. All checks were clean again after each probe, and the database was dropped at the end. The test files' SHA-256 hashes were unchanged across the probes.

Two script errors came first. Both are kept, and neither touched a test file:
- A SQL bind error in the snapshot query failed before any mutation; the database was dropped.
- The second run's restore check correctly failed P1, because an ownership change to and back from `app_read_write` drops that role's own ACL entry. P1 and P10 now re-grant it.
- The order-sensitive snapshot was then made order-insensitive.

| Probe | Mutation | Caught by |
|---|---|---|
| P0 | none | nothing (clean baseline) |
| P1 | owner → `app_read_write` | ownership check (and the exact matrix) |
| P2 | revoke runtime INSERT | exact matrix only (the blanket check skips the table, as intended) |
| P3 | revoke runtime SELECT | exact matrix |
| P4 | grant runtime DELETE (excess) | exact matrix |
| P5 | grant `integration_worker` SELECT | exact matrix |
| P6 | grant `app_read_only` SELECT | exact matrix |
| P7 | grant `app_read_only` INSERT | exact matrix and the read-only write check |
| P8 | grant TRUNCATE to PUBLIC | exact matrix, for all three roles |
| P9 | table-specific entry removed from `MANAGED_TABLES` (in memory) | the new guard |
| P10 | the withdrawn exclusion (table out of `MANAGED_TABLES`) plus owner → `app_read_write` | **nothing**: G1's gap, reproduced |

**Carried forward, not reopened.** The §10.14/§10.15 cross-slice acceptance (PASS WITH VERIFICATION LIMITS) and the changed-module coverage record (accepted with its limitation, valid for measured source revision `2372c650`) stand. That includes the five individually uncovered replay exits (temporary HP, unequip, attune, end-attunement, designation end); this correction claims no coverage for them. Prior CD7/RS5, portal/M9, `.env` configuration, timing and earlier S02 results keep their dispositions.

**Status.** G1 is **corrected and ready for focused independent review**; it is not closed or passed.
- **Review range.** `901ea0a7..` this records commit.
- **Blocked until then.** Draft PR preparation. No PR is open.
- **Outstanding.** Exact-final-head CI, owner acceptance and merge. No activation applies under A-2, and C21 is not started.

### 10.17 Independent re-review of G1 and C20 draft readiness (Codex, 2026-12-11)

**Reviewed chain and checkout.** Baseline `901ea0a749d475668b3e72fa86eb60b6ecce8ba2`; correction `8e5a3f7b3fcd66b995b4fa4acc35a0c4b6f377af`; records head reviewed `445b90cbac4a0880a6bb218ef8fd2d83e038a66b`. These commits are in the stated ancestry order. At review start, `HEAD` was `445b90cb...` on `phase15/completion`, equal to `origin/phase15/completion`, with a clean worktree and no unrelated changes. The correction modifies only `tests/database/test_role_grants.py` and `tests/database/test_self_manageable_conditions_migration.py`; no production source or migration changed. The prior G1 CHANGES REQUIRED verdict and 6/10 grade remain history in §10.15.

**Authoritative role matrix.** Tracing ADR 0009, DATABASE_CONVENTIONS §27.1, and revisions 001, 083, 115 and 166 resolves §10.15's `integration_worker` statement in favor of the effective ACL and role scope now recorded in §10.16:

| Role | Effective table privileges on `campaign.campaign_self_manageable_conditions` | `campaign` schema USAGE | Basis |
|---|---|---|---|
| Owner | `migration_owner` owns the table | Owner | ADR 0009 and migration ownership via `SET ROLE migration_owner` |
| `app_read_write` | SELECT, INSERT, UPDATE | Yes | Revision 001 gives these defaults (and DELETE); revision 166 revokes DELETE and TRUNCATE. The history trigger permits only the one ending update of `ended_at` and `ended_by_user_id`. |
| `integration_worker` | None | No | Revision 001 grants its table defaults only in `integration`; revision 083 grants it USAGE only on `integration`. Revision 166's DELETE/TRUNCATE revokes are defensive and grant nothing on this campaign table. |
| `app_read_only` | None | Yes | Revision 115 revokes default and existing SELECT except its explicit allowlist; this table is not on it. Revision 166 also revokes all table privileges. |

Revision 001's broad per-schema `app_read_write`/`app_read_only` defaults do not apply to `integration_worker`. Schema USAGE is distinct from table ACL: the worker cannot name campaign objects because it has no campaign USAGE, even apart from its zero table privileges; `app_read_only` has campaign USAGE but no privilege on this table. The exact matrix uses `has_table_privilege` for all eight PostgreSQL 18 table privileges, which accounts for effective grants through PUBLIC or role membership. Triggers constrain permitted UPDATE behavior; they do not remove UPDATE privilege. The generic grant sentence in revision 166's docstring does not expand the role's effective ACL. §10.15's claim that the worker retained SELECT/INSERT/UPDATE was wrong; that earlier sentence remains unchanged as review history, and this paragraph records the correction from migration and live-catalog evidence. No production migration defect is found.

**G1 closure verdict: PASS.** The table is back in `MANAGED_TABLES`, so the owner test, managed-schema completeness tripwire and app_read_only write check include it. `TABLE_SPECIFIC_GRANTS` replaces only the incompatible blanket full-DML expectation. Its test checks exact effective privileges for all three listed roles across SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER and MAINTAIN; equality detects missing and excess privileges, including PUBLIC/inherited grants. The table-specific-entry guard fails if that table leaves managed accounting. Other inventory entries, default full-DML expectations and the read-only write assertion remain intact. The behavioral migration test uses valid migrated rows and SQL, proving app_read_write INSERT/SELECT as `SET LOCAL ROLE app_read_write`, the successful end-only UPDATE, refused DELETE/TRUNCATE, and refusal of SELECT/INSERT/UPDATE/DELETE/TRUNCATE for integration_worker and app_read_only. The worker's statements are refused at schema USAGE; the exact table matrix separately asserts no table ACL. For app_read_only, schema USAGE exists and the table-level denial is exercised. The trigger's forbidden-column and already-ended cases remain covered. No assertion was weakened.

**Bounded verification.** A new task-owned PostgreSQL 18.4 UTF8 cluster under `.tmp/c20-g1-rereview-20261211-utf8` was verified by server version, encoding and live data-directory path; no development or owner database was used. The bounded selection `test_role_grants.py`, `test_reporting_role_boundary.py`, `test_self_manageable_conditions_migration.py`, and `test_app_read_write_role.py` passed **61 tests**. No broad suite or source coverage rerun occurred.

The ten catalog probes P1–P10 and baseline P0 from §10.16 were inspected with both initial script failures: the first bind error occurred before mutation; the next owner-restoration assertion exposed ACL loss after owner change and back, leading to explicit re-grants and an order-insensitive snapshot. P10 reproduces the prior G1 gap; P1–P9 exercise the corrected checks. I independently repeated three discriminating probes on a separately migrated disposable database, using the same catalog-check functions: P1 changed owner to `app_read_write` and the owner test reported the wrong owner; P2 revoked app_read_write INSERT and exact-matrix checking reported it missing; P8 granted TRUNCATE to PUBLIC and exact-matrix checking reported the excess for all three roles. Each mutation ran in a transaction explicitly rolled back. The baseline owner and effective matrix matched afterward, the disposable database was dropped, and SHA-256 hashes of both test files were unchanged.

Two failures from this review's own probe setup are retained separately: an initial script invocation had no `DATABASE_URL` in that process and stopped before creating a database; its first mutation attempt then committed the temporary owner change, contaminating the next privilege probe. That disposable database was dropped and hashes were unchanged. The corrected explicit-rollback run passed all three probes and verified restoration. Neither failure changes the 61-test result or indicates a product defect.

**Corrected role-matrix documentation verdict: ACCEPT WITH CORRECTION RECORDED.** The effective matrix and the §10.15 discrepancy are now explicit here. Preserve §10.15's original statement as history; do not treat it as evidence for the grant expectation. The historical CD7/RS5, portal/M9, configuration and timing dispositions and the five uncovered replay branches remain unchanged.

**C20 draft PR preparation eligibility: YES.** G1 is closed and the existing cross-slice acceptance and changed-module coverage records carry forward with their stated limits. The next eligible action is preparation of the single C20 draft PR under §5. This review did not open it. Exact-final-head CI, owner acceptance and merge remain pending; no activation gate applies under A-2, and C21 has not started.

### 10.18 Draft PR and exact-head CI record (Sonnet, 2026-12-11)

**Starting state.** Baseline `a3e4def7381aa51832de5fe65b3ebd670cb90ed3` on `phase15/completion`. HEAD equalled origin and the worktree was clean. `origin/main` was `452aca8f0f23e611e90afcca4687bacd907cdb17` (the C19 merge), the merge base. No PR from the branch was open; the last was #89 (C19, merged).

**Range.** `452aca8f..a3e4def7` is 48 commits, every one C20 work or its records: the planning records (`ede20a75`, `79db89d6`, `5d4932dd`), S01, S02 and S03 with their corrections, checkpoint preparation (`a43376df`), the superseded registry entry (`36f9c87b`), the G1 correction (`8e5a3f7b`) and the review records. 114 files, +16,497/−156; production, migrations and portal account for 58 files. No unrelated work.

**Draft PR.** [PR #90](https://github.com/NemesisGhost/dnd_ai/pull/90), draft, `phase15/completion` into `main`. Its description covers the S01–S03 behavior, the authorization, revocation and isolation rules, migrations 165 and 166 with their refusing downgrades, the rules boundaries (damage does not consume temporary HP; zero HP triggers no lifecycle change), the P16 material-history boundary, the reviewed coverage and the limits below.

**Checks CI omits, on `a3e4def7`.**

| Check | Result |
|---|---|
| `uv run python scripts/check_documentation.py` | Clean |
| `uv lock --check` | Clean (54 packages) |
| `git diff --check 452aca8f..HEAD`, plain and with `core.whitespace=cr-at-eol` | Clean (exit 0 both) |
| `ruff format --check .` / `ruff check .` | Clean (1144 files) |
| `mypy src` | Clean (330 files) |

No local test suite or coverage was rerun: the reviewed evidence of §10.14–§10.17 carries forward at its measured revisions (cross-slice 8 passed and 33 with the scenario guards; coverage at source `2372c650`, unchanged since; grant selection 47 and 61 passed). The commits after those measurements are records and the G1 test-only correction that §10.17 reviewed.

**CI on the PR (event `pull_request`, testing GitHub's synthetic merge of the head into `main`).**

| Run | Attempt | Head | Base | Synthetic merge | Result |
|---|---|---|---|---|---|
| [48805424295](https://github.com/NemesisGhost/dnd_ai/actions/runs/48805424295) | 1 | `a3e4def7381aa51832de5fe65b3ebd670cb90ed3` | `452aca8f0f23e611e90afcca4687bacd907cdb17` | `c9f4609002f8a41e4034ec72d9710a2121a2fdf9` | **Success, 14 of 14 jobs** |

Jobs: Lint and Type Check; Migrations (PostgreSQL 18); Tests (PostgreSQL 18) shards 1–8; Portal tests, lint, and build; Foundry module tests and packaging; Application image and compose smoke test; Named volume survives container recreation. No failure and no rerun. The first local wait for this run found no run yet (it had not been queued); that was a lookup miss, not a CI result.

**Head change.** This records commit advances the PR head. It changes only this plan and the work register, so it needs its own exact-head run. That run's identity and result go in the PR description rather than a further commit, as in C19, so the head stops moving.

**Carried forward, unchanged.** The five individually unexercised keyed-replay exits (controller temporary HP, unequip, attune, end attunement, designation end) and the other coverage dispositions of §10.14. CD7/RS5, the portal `ControllerMechanicsSections` intermittent, M9, the S02 portal 2-failure run, `test_config` (local `.env`) and the Windows nested-session timing test keep their recorded dispositions; the green CI run does not explain them. jsdom results are not browser or assistive-technology evidence.

**New review obligations.** None: this task changed no code or test.

**Not done.** No owner acceptance recorded, draft status unchanged, no auto-merge, no merge, no activation (none applies under A-2), no C21 work. Browser, accessibility, persona and final P15 acceptance keep their gates. Remaining: exact-head CI on this records commit, owner checkpoint acceptance ([actor-b](work-register.md#actor-b)) and the owner's merge.

### 10.19 Merge verification and bookkeeping (Opus, 2026-12-11)

The owner reported that PR #90 was merged and that CI passed. Verified from GitHub and git at `phase15/completion`:

| Fact | Evidence |
|---|---|
| Merge | [PR #90](https://github.com/NemesisGhost/dnd_ai/pull/90) merged by the owner at 2026-12-11 18:04:25 UTC as `2ebfbfd8a40e4ce32fec5163946d21a5d6a326f9` into `main`. Parents: `452aca8f0f23e611e90afcca4687bacd907cdb17` (the C19 merge, the PR base) and `df4a0e9f52319cafe97370a248eacbd443d6cc73` (the PR head). |
| Merged equals the final head | The merge tree `50ab6620d8f568d8894505e739a4664809a2991e` equals the tree of PR head `df4a0e9f`. Between the last independently reviewed records head `445b90cbac4a0880a6bb218ef8fd2d83e038a66b` (§10.17) and `df4a0e9f` only this plan and the work register changed (the §10.17 and §10.18 records); no code, test, migration or portal file. |
| Pre-merge PR CI on the final head | Run [48809791055](https://github.com/NemesisGhost/dnd_ai/actions/runs/48809791055) (`pull_request`, attempt 1) on head `df4a0e9f…`, base `452aca8f…`, synthetic merge `c5737844332c4d55431c6439241147a9ce91fa85`: 14/14 jobs passed. This is the exact-head gate §10.18 left open; its record lives in the PR description. The earlier run `48805424295` on `a3e4def7` (14/14) stays recorded in §10.18. |
| Post-merge CI | Run [48843265368](https://github.com/NemesisGhost/dnd_ai/actions/runs/48843265368) (`push` to `main`, attempt 1) on merge `2ebfbfd8…`: 14/14 jobs passed (eight PostgreSQL 18 shards, migrations, lint and type, portal tests/lint/build, Foundry, image and compose smoke, named volume). The repository's only workflow is CI and it has no deployments, so the owner's "CI passed" is this run; nothing was deployed. |
| Integration | `phase15/completion` was fast-forwarded from `df4a0e9f…` to `2ebfbfd8…` and pushed; no rebase, reset or force. |

**Preserved.** Every PASS WITH VERIFICATION LIMITS verdict with its limits (S01 plan §10.11; §10.5, §10.13, §10.15, §10.17); the CHANGES REQUIRED reviews and their corrections (§10.3, §10.7, §10.9, §10.11, §10.15 G1); the changed-module coverage record (§10.14: 96% of 23 modules, 639/650 changed statements) and its dispositions, including the five individually unexercised keyed-replay exits (controller temporary HP, unequip, attune, end attunement, designation end); the earlier probe-script failures, CD7/RS5, the `ControllerMechanicsSections` intermittent, M9, the S02 portal two-failure run, `test_config` (local `.env`) and the Windows nested-session timing test. A green CI run explains none of them.

**Acceptance scope.** The merge establishes only what the register's rules give a merge: C20's three slices were independently reviewed, its cross-slice acceptance cases passed, and CI passed on the integration head. It is **not** [actor-b](work-register.md#actor-b) acceptance (which also needs [profile-authority](work-register.md#profile-authority) enabled and the owner's record of the shipped allow-list), [actor-s](work-register.md#actor-s) acceptance, P15 acceptance, or a browser, persona, accessibility or zoom result; jsdom results are not browser or assistive-technology evidence. It is not evidence that revisions 165 and 166 have run against any real database. Under A-2 no activation or recovery drill applies; the consolidated backup and restore check stays at Phase 17 ([restore](work-register.md#restore)). The routine allow-list shipped is the nine C20 codes (`adjust_hit_points`, `set_temporary_hit_points`, `adjust_character_resource`, `apply_character_condition`, `remove_character_condition`, `equip_item`, `unequip_item`, `attune_item`, `end_item_attunement`); the interim material-state limitation (ADR 0021 §4.11) stays recorded for P16.

**Downstream.** C20 merged meets its part of [actor-b](work-register.md#actor-b)'s prerequisites and of [p15-integration](work-register.md#p15-integration)'s list. [P15-C21](work-register.md#p15-c21) is planned as one checkpoint in its [checkpoint plan](p15-c21-knowledge-rediscovery-plan.md).
