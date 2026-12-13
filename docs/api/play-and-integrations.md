# Campaign play and integrations

[HTTP catalog and common refusal/transaction rules](operations.md). The wire column names the JSON body and documented success response. A dash indicates no JSON request body. Check OpenAPI for path, header and query parameters. The gate column lists declared entry checks and known receipt stores. A handler can apply additional target and audience restrictions.

## Ai npc

[Handler and route-specific decisions](../../src/dnd_ai/api/ai_npc.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/ai/npc-conversation` | NpcConversationTurnRequest → 200 NpcConversationTurnResponse | character.interact |
| `POST /campaigns/{campaign_id}/ai/proposed-changes/{ai_proposed_change_id}/review` | ReviewProposedChangeRequest → 200 ReviewProposedChangeResponse | canon.edit |

## Ai synthesis

[Handler and route-specific decisions](../../src/dnd_ai/api/ai_synthesis.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/ai/synthesis` | CampaignSynthesisRequest → 200 CampaignSynthesisResponse | campaign.view |

## App

[Handler and route-specific decisions](../../src/dnd_ai/api/app.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /healthz` | — → 200 object | public probe |
| `GET /readyz` | — → 200 | public probe |

## Campaign clock

[Handler and route-specific decisions](../../src/dnd_ai/api/campaign_clock.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/clock` | — → 200 object | campaign.view |
| `POST /campaigns/{campaign_id}/clock/advance` | AdvanceClockRequest → 200 response | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/clock/cause-choices` | — → 200 object | canon.edit |
| `POST /campaigns/{campaign_id}/clock/correct` | CorrectClockRequest → 200 response | canon.edit · campaign receipt |

## Character builds

[Handler and route-specific decisions](../../src/dnd_ai/api/character_builds.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/authoring/character-build-options` | — → 200 object | canon.edit |
| `GET /campaigns/{campaign_id}/authoring/characters/{character_id}/builds` | — → 200 object | canon.edit |
| `POST /campaigns/{campaign_id}/authoring/characters/{character_id}/builds` | CreateBuildRequest → 201 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/authoring/characters/{character_id}/builds/{build_id}/activate` | ActivateBuildRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/authoring/characters/{character_id}/state/initialize` | InitializeStateRequest → 201 response | canon.edit · campaign receipt |

Activation refuses a build of another ruleset version than the route campaign's pin with 400 `build_ruleset_mismatch` and writes nothing. An unknown build, or one of another character, is 404 first. Since P15-C14-S01-T02 a build has a `build_scope` (`world_shared` or `campaign`; optional on create, listed per build), a `campaign` build is usable only through its origin campaign, where it activates into that campaign's state row (since P15-C17-S02-T02; elsewhere it is the unknown-build 404 and the former 409 `campaign_build_activation_requires_isolation` no longer exists), and creation follows the per-character authority of [ACCESS_CONTROL §3ac](ACCESS_CONTROL.md#3ac-character-builds-scope-and-authority-p15-c14-s01-t02).

## Character state

[Handler and route-specific decisions](../../src/dnd_ai/api/character_state.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/characters/{character_id}/conditions` | ApplyCharacterConditionRequest → 200 ApplyCharacterConditionResponse | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/conditions/{condition_id}/remove` | RemoveCharacterConditionRequest → 200 RemoveCharacterConditionResponse | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/hit-points` | AdjustHitPointsRequest → 200 AdjustHitPointsResponse | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/resources` | AdjustCharacterResourceRequest → 200 AdjustCharacterResourceResponse | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/temporary-hit-points` | SetTemporaryHitPointsRequest → 200 SetTemporaryHitPointsResponse | canon.edit (OIDC only, no Foundry scope) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/hit-points` | ControllerAdjustHitPointsRequest → 200 AdjustHitPointsResponse | campaign.view + controller-operation rule (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/temporary-hit-points` | ControllerSetTemporaryHitPointsRequest → 200 SetTemporaryHitPointsResponse | campaign.view + controller-operation rule (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/resources` | ControllerAdjustCharacterResourceRequest → 200 AdjustCharacterResourceResponse | campaign.view + controller-operation rule (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/conditions` | ControllerApplyCharacterConditionRequest → 200 ApplyCharacterConditionResponse | campaign.view + controller-operation rule + a current designation (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/conditions/{condition_id}/remove` | ControllerRemoveCharacterConditionRequest → 200 RemoveCharacterConditionResponse | campaign.view + controller-operation rule + a current designation (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/equip` | ControllerItemRequest → 200 ControllerItemResponse | campaign.view + controller-operation rule + direct possession (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/unequip` | ControllerItemRequest → 200 ControllerItemResponse | campaign.view + controller-operation rule + direct possession (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/attune` | ControllerItemRequest → 200 ControllerItemResponse | campaign.view + controller-operation rule + direct possession (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/end-attunement` | ControllerItemRequest → 200 ControllerItemResponse | campaign.view + controller-operation rule + direct possession (OIDC only) · campaign receipt |
| `GET /campaigns/{campaign_id}/self-manageable-conditions` | → 200 `[{condition_id, code, name}]` | campaign.view |
| `POST /campaigns/{campaign_id}/self-manageable-conditions` | DesignateSelfManageableConditionRequest → 200 SelfManageableConditionResponse | canon.edit (OIDC only) · campaign receipt |
| `POST /campaigns/{campaign_id}/self-manageable-conditions/{condition_id}/end` | EndSelfManageableConditionRequest → 200 SelfManageableConditionResponse | canon.edit (OIDC only) · campaign receipt |

Hit points are per campaign since P15-C17-S01-T02 ([plan §3.4](../delivery/p15-c17-character-core-cutover-plan.md#34-writes-lock-order-final-checks-keyed-replay-and-atomicity)). The route reads and writes the route campaign's `campaign.campaign_character_state` row only. A character with no row in this campaign is 409 `character_state_not_initialized` ("…in this campaign"), even when another campaign on the timeline has initialized it. Conditions are per campaign since P15-C18-S01-T01 and resources since P15-C18-S01-T02 (below).

Temporary hit points (P15-C20-S01-T01, [plan §3.3](../delivery/p15-c20-s01-hit-points-plan.md#33-the-intents)). `POST …/temporary-hit-points` sets the route campaign's value to exactly `temporary_hit_points` (`0..10000`; 0 clears). The body is `world_time_id`, `temporary_hit_points`, `expected_temporary_hit_points` (required, `0..10000`), optional `session_id` and `details`; an unknown field, an out-of-range number or a missing expected value is 422. The expected value is what the caller last read. It is compared under the state row's lock, and a mismatch is 409 `stale_write` with no current value in the body and nothing written. A current-hit-point change never makes a set stale. A character with no row in this campaign is 409 `character_state_not_initialized` and no row is created. A set to the value already held is a no-op: `changed` is `false`, and no event, effect or audit row is written. A change records an event of type `temporary_hit_points_set` and one `temporary_hit_points` effect (`campaign_mechanical`, so only this campaign discloses it), attributed to the route campaign and the caller, and one audit row. The response carries `event_id`, `previous_temporary_hit_points`, `new_temporary_hit_points` and `changed`. Current and maximum hit points are untouched, and nothing consumes temporary hit points when damage is taken. The route requires `canon.edit` and refuses a Foundry principal (no `allow_foundry_access`); the `hit-points` route keeps its Foundry scope and behavior. A GM can correct the event (void or correct) while the state row's last event is that event and the value is still the one it set.

Controller hit-point intents (P15-C20-S01-T02, [plan §3.3](../delivery/p15-c20-s01-hit-points-plan.md#33-the-intents)). `POST …/controller/hit-points` takes a signed `delta` and `POST …/controller/temporary-hit-points` an exact value with the required expected value; neither takes a world time, a maximum or another character, and an unknown field is 422. The caller must hold a live primary or co-controller assignment of the character; the rule, its lock order, the request clock (`409 clock_required` when the campaign has no clock, `409 stale_write` when it moved), the 403 `controller_operation_denied` and 404 non-disclosure, and the replay rule are in [access control](ACCESS_CONTROL.md#3ac-character-builds-scope-and-authority-p15-c14-s01-t02). The responses and the event, effect, attribution and audit shapes are those of the canonical routes above. The character read lists the usable codes in `controller_operations` (summary and full tiers; `[]` otherwise).

Conditions (`POST …/conditions` and `…/conditions/{condition_id}/remove`, and the full-tier `conditions` of the character view) read and write only the route campaign's `campaign.campaign_character_conditions` rows ([plan §3.3, §3.4](../delivery/p15-c18-conditions-resources-cutover-plan.md#33-authorization-ruleset-and-boundaries)). A condition applied in one campaign is absent in another campaign on the same timeline; removing a condition this campaign does not hold is `changed: false`. A condition of another ruleset version than the route campaign's pin is 400 `condition_ruleset_mismatch` (before any lock; nothing is written); an unknown condition id keeps 400 `validation_failed`. The legacy timeline condition rows are unread, and corrections of condition events are unchanged (`unsupported_effect`).

Resources (`POST …/resources` and the full-tier `resources` of the character view) read and write only the route campaign's `campaign.campaign_character_resources` rows ([plan §3.3, §3.4](../delivery/p15-c18-conditions-resources-cutover-plan.md#33-authorization-ruleset-and-boundaries)). An adjustment takes the row lock on that campaign's row, so adjustments in two campaigns on one timeline never wait on each other, and the amount, the bounds and the event are the campaign's own. A resource this campaign does not track is the non-disclosing 404 (`character_resource_not_tracked`), even when another campaign or a legacy row holds it: no route begins tracking (OD-C18-1 option (a)). Tracking is the internal administrative `track_character_resource` (development data and tests only; it writes no event and leaves `last_event_id` NULL, and refuses a definition of another ruleset version than the campaign's pin with 400 `resource_ruleset_mismatch` and a resource already tracked with 409 `character_resource_already_tracked`). The legacy timeline resource rows are unread, and corrections of resource events are unchanged (`unsupported_effect`).

Resource bounds and the controller resource intent (P15-C20-S02-T01, [plan §4.1.3](../delivery/p15-c20-controller-mechanics-plan.md#413-contracts)). A change that would leave the amount below 0 or above the maximum is refused with 400 `resource_out_of_bounds` (a fixed message with no amount) on **both** the canonical and the controller route, under the row lock and before anything is written; nothing is clamped, and the status is the 400 the table's CHECK gave before (`validation_failed`), so only the code is specific. `POST …/controller/resources` takes `resource_definition_id`, a signed `delta` in `-10000..10000` (negative spends, positive recovers, `0` is a no-op), and the optional `session_id` and `details`; an unknown field, a world time, a maximum or another character is 422. The caller must hold a live primary or co-controller assignment of the character (the rule, lock order, clock and non-disclosure are those of the controller hit-point intents above). A resource the campaign does not track for the character, an unknown definition id and another ruleset version's definition are the identical 404 `not_found`. The response is the canonical one (`event_id`, `previous_amount`, `new_amount`, `changed`); one event, effect, attribution and one audit row named `controller_adjust_character_resource` are written per change. The character read's `resources` rows carry `resource_definition_id`, and `controller_operations` lists `adjust_character_resource` for a controller.

Designated conditions (P15-C20-S02-T02, [plan §4.1.3](../delivery/p15-c20-controller-mechanics-plan.md#413-contracts); C20-R11, C20-R12). A campaign's GM (campaign `canon.edit`, OD-10) designates the conditions a controller may apply and remove: `POST …/self-manageable-conditions` (`condition_id`) designates and `POST …/self-manageable-conditions/{condition_id}/end` (an empty object) ends the designation; both answer `{condition_id, changed}`, are OIDC only, accept `Idempotency-Key`, record no event and write one audit row per change (`designate_self_manageable_condition`, `end_self_manageable_condition_designation`). An unknown condition is 400 `validation_failed`, another ruleset version's is 400 `condition_ruleset_mismatch`, an already designated or not designated condition is `changed: false`. A designation is history (revision 166): ending it keeps the row, and a later designation is a new row. `GET …/self-manageable-conditions` lists the campaign's current designations sorted by name (`condition_id`, `code`, `name`) for any campaign member; it names only rules reference data. `POST …/controller/conditions` (`condition_id`, optional `source_description`, `session_id`, `details`, each text at most 1,000 characters) and `POST …/controller/conditions/{condition_id}/remove` (optional `session_id` and `details`) take the controller scope of the hit-point intents, then read the campaign's current designation `FOR SHARE`: no current designation, an unknown id and another ruleset version's condition are all 403 `condition_not_self_manageable` (fixed text, no state). Designation governs both apply and remove, whoever applied the condition: a controller may remove a designated condition the GM applied, and may not remove an undesignated one even if they applied it while it was designated. Ending a designation leaves applied conditions in place; the GM keeps the canonical routes. The responses and the event, effect, attribution and audit shapes (`controller_apply_character_condition`, `controller_remove_character_condition`) are the canonical routes'. A stored receipt replays after the designation ended (it names only an event id and a flag and writes nothing); a new request is refused. The character read's `conditions` rows carry `condition_id`, and `controller_operations` lists `apply_character_condition` and `remove_character_condition` for a controller whether or not any condition is designated.

Controller equipment and attunement (P15-C20-S03-T02, [plan §4.2.3](../delivery/p15-c20-controller-mechanics-plan.md#423-contracts); C20-R13 to C20-R15). `POST …/controller/items/{item_instance_id}/equip`, `…/unequip`, `…/attune` and `…/end-attunement` act on an item the path character holds **directly** in the route campaign (its `campaign_inventory_entries.holder_entity_id`; an item in a carried container does not qualify). The body is `expected_last_event_id` (a required key; `null` when the campaign has no state for the item yet), an optional `session_id` and a `note` of at most 1,000 characters; a character, holder, container, location, ownership, quantity, world time or amount is 422. After the controller scope, the session check and the clock, a possession check runs before any item lock or other item refusal: an item held by another character, inside a container, at a location, unplaced, nonexistent, in another world or unpublished is the identical 404 `not_found`, whatever token was sent. The shared implementation of the canonical command then repeats the holder check under the item locks, before the token compare, so an item moved away meanwhile is the same 404 and never a `stale_write` or `item_destroyed`. Attuning also needs the character's `fully_identified` identification of the item on the campaign's timeline; otherwise it is 409 `attunement_not_allowed`, the same body as an item that needs no attunement. That check runs early without a lock and is repeated, authoritatively, after the item instance is locked (F-S03-1): a GM identification change locks the same row first, so a downgrade that commits before the attunement takes the lock is seen and refuses it, and one that starts later waits until the attunement commits. Then the canonical preconditions apply unchanged: `stale_write` (`campaign_item`), `item_destroyed`, `item_operation_invalid` (already equipped or unequipped, or an end at a time not after the start: the controller cannot choose a time), `attunement_not_allowed` (the three-item limit, not attunable, already attuned, or an open attunement that is not the path character's) and 400 `item_definition_version_mismatch` (ED-12). The response is a controller receipt, `event_id`, `item_instance_id`, `last_event_id` (the new token), `is_equipped`, `is_attuned`, never the GM item view. The event, effects and attribution are the canonical command's, at the campaign clock; one audit row per change on `campaign_item_state` named `controller_equip_item`, `controller_unequip_item`, `controller_attune_item` or `controller_end_item_attunement`. Ownership and its token are never read or written. The full-tier inventory rows (`GET …/characters/{character_id}/inventory`) carry `requires_attunement`: the definition's value to a caller who sees all properties, or once the holder has fully identified the item, otherwise `null`; the `inventory_only` rows do not carry it. `controller_operations` lists `equip_item`, `unequip_item`, `attune_item` and `end_item_attunement` for a controller.

## Characters

[Handler and route-specific decisions](../../src/dnd_ai/api/characters.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/characters/{character_id}` | — → 200 CharacterResponse or PublicCharacterResponse | campaign.view |
| `GET /campaigns/{campaign_id}/characters/{character_id}/inventory` | — → 200 InventoryItemResponse[] or RestrictedInventoryItemResponse[] | campaign.view |
| `GET /campaigns/{campaign_id}/characters/{character_id}/parties` | — → 200 CharacterPartiesResponse | campaign.view |
| `GET /campaigns/{campaign_id}/characters/{character_id}/relationships` | — → 200 CharacterRelationshipsResponse | campaign.view |
| `GET /campaigns/{campaign_id}/characters/{character_id}/sheet` | — → 200 CharacterSheetResponse | campaign.view |

## Dungeon

[Handler and route-specific decisions](../../src/dnd_ai/api/dungeon.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/dungeon-areas/{dungeon_area_id}` | — → 200 DungeonAreaResponse | campaign.view |

## Encounter preparation

[Handler and route-specific decisions](../../src/dnd_ai/api/encounter_preparation.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/authoring/encounters` | — → 200 object | canon.edit |
| `GET /campaigns/{campaign_id}/authoring/encounters/options` | — → 200 object | canon.edit |
| `GET /campaigns/{campaign_id}/authoring/encounters/{encounter_id}` | — → 200 response | canon.edit |
| `POST /campaigns/{campaign_id}/encounters/prepare` | PrepareRequest → 201 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/encounters/{encounter_id}/abort` | OperationRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/encounters/{encounter_id}/participants` | dnd_ai__api__encounter_preparation__AddParticipantRequest → 201 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/encounters/{encounter_id}/participants/{participant_id}/remove` | — → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/encounters/{encounter_id}/participants/{participant_id}/update` | UpdateParticipantRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/encounters/{encounter_id}/start` | OperationRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/encounters/{encounter_id}/update` | UpdateEncounterRequest → 200 response | canon.edit · campaign receipt |

## Encounters

[Handler and route-specific decisions](../../src/dnd_ai/api/encounters.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/encounters` | StartEncounterRequest → 201 EncounterResponse | canon.edit |
| `GET /campaigns/{campaign_id}/encounters/{encounter_id}` | — → 200 EncounterDetailResponse | campaign.view |
| `POST /campaigns/{campaign_id}/encounters/{encounter_id}/end` | EndEncounterRequest → 200 EndEncounterResponse | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/encounters/{encounter_id}/turns` | ResolveCombatTurnRequest → 201 ResolveCombatTurnResponse | canon.edit · campaign receipt |

Encounter damage (this route and the Foundry combat sync) writes the encounter campaign's `campaign_character_state` row and sets its `last_event_id` to the damage event (P15-C17-S01-T02, [plan §3.5](../delivery/p15-c17-character-core-cutover-plan.md#35-encounter-damage)). A target with no row in that campaign is untracked: the turn is recorded with `null` hit points and no event. The internal unscoped mode (no campaign assertion) refuses damage with 409 `encounter_campaign_required` before writing anything, the turn included; no route uses it.

## Event corrections

[Handler and route-specific decisions](../../src/dnd_ai/api/event_corrections.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/events/{event_id}` | — → 200 object | canon.edit |
| `POST /campaigns/{campaign_id}/events/{event_id}/correct` | CorrectEventRequest → 200 response | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/events/{event_id}/correction-preview` | — → 200 object | canon.edit |

The event view lists only the effects visible to the route campaign, and answers 404 for an event that is not ([ACCESS_CONTROL §3ae](ACCESS_CONTROL.md#3ae-origin-aware-event-visibility-p15-c16-s02-t02)). Since P15-C16-S02-T03 the preview, void and correct routes answer 404 for an event that is not fully visible to the route campaign, before any 409. Since P15-C22-S02-T27 the event view also reads an event a branch campaign inherits from an ancestor timeline (through the branch point; ACCESS_CONTROL §3ae, "Inherited events"). Its additive boolean `inherited` is `true` for such an event, which is read-only here: preview, void and correct keep answering 404 for it. `session_id` names only a session of the route campaign, so it is `null` for another campaign's session, an inherited event's included.
| `POST /campaigns/{campaign_id}/events/{event_id}/void` | VoidEventRequest → 200 response | canon.edit · campaign receipt |

## Events

[Handler and route-specific decisions](../../src/dnd_ai/api/events.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/events` | RecordEventRequest → 201 RecordEventResponse | canon.edit · campaign receipt |

## Foundry pairing

[Handler and route-specific decisions](../../src/dnd_ai/api/foundry_pairing.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `DELETE /campaigns/{campaign_id}/foundry/connections/{foundry_connection_id}` | — → 204 | access.manage |
| `GET /campaigns/{campaign_id}/foundry/devices` | — → 200 FoundryDeviceResponse[] | access.manage |
| `DELETE /campaigns/{campaign_id}/foundry/devices/{foundry_device_id}` | — → 204 | access.manage |
| `POST /campaigns/{campaign_id}/foundry/pairing-codes` | CreatePairingCodeRequest → 201 CreatePairingCodeResponse | campaign.view |
| `GET /foundry/devices` | — → 200 FoundryDeviceResponse[] | human user id |
| `DELETE /foundry/devices/{foundry_device_id}` | — → 204 | human user id |
| `POST /foundry/devices/{foundry_device_id}/rotate` | RotateFoundryDeviceRequest → 200 RotateFoundryDeviceResponse | human user id |
| `POST /foundry/pair` | ConsumeFoundryPairingCodeRequest → 201 ConsumeFoundryPairingCodeResponse | valid single-use pairing code, rate limited |
| `POST /foundry/token` | — → 200 FoundryTokenResponse | FoundryDevice credential, rate limited |

## Integration

[Handler and route-specific decisions](../../src/dnd_ai/api/integration.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/integration/external-systems` | RegisterExternalSystemRequest → 201 RegisterExternalSystemResponse | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/integration/external-systems/{external_system_id}/foundry-identities` | LinkFoundryIdentityRequest → 200 LinkFoundryIdentityResponse | access.manage |
| `POST /campaigns/{campaign_id}/integration/external-systems/{external_system_id}/identifiers` | MapExternalIdentifierRequest → 200 MapExternalIdentifierResponse | canon.edit |
| `GET /campaigns/{campaign_id}/integration/external-systems/{external_system_id}/sync-state` | — → 200 SyncStateResponse | campaign.view. An encounter target follows the member encounter-read rule for a person without `canon.edit` (404 before the encounter starts, the same answer as an unknown id); a paired adapter is limited by its `sync_status_read` scope instead (F-C22-009) |
| `POST /campaigns/{campaign_id}/integration/foundry/combat-sync` | ApplyFoundryCombatSyncRequest → 201 ApplyFoundryCombatSyncResponse | canon.edit |

## Interactions

[Handler and route-specific decisions](../../src/dnd_ai/api/interactions.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/checks/{check_request_id}/resolve` | ResolveCheckRequest → 201 ResolveCheckResponse | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/interactions` | PerformInteractionRequest → 201 PerformInteractionResponse | canon.edit · campaign receipt |

## Items

[Handler and route-specific decisions](../../src/dnd_ai/api/items.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/items/{item_instance_id}/identify` | IdentifyItemRequest → 200 IdentifyItemResponse | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/items/{item_instance_id}/transfer` | TransferItemPossessionRequest → 200 TransferItemPossessionResponse | canon.edit · campaign receipt |

## Knowledge

[Handler and route-specific decisions](../../src/dnd_ai/api/knowledge.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/knowledge` | — → 200 KnowledgeListResponse | campaign.view |
| `GET /campaigns/{campaign_id}/knowledge/{knowledge_item_id}` | — → 200 KnowledgeResponse | campaign.view |

## Knowledge runtime

[Handler and route-specific decisions](../../src/dnd_ai/api/knowledge_runtime.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/knowledge/knowers/{entity_knowledge_id}/belief` | BeliefRequest → 200 response | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/knowledge/{knowledge_item_id}/audience` | — → 200 object | canon.edit |
| `POST /campaigns/{campaign_id}/knowledge/{knowledge_item_id}/learn` | LearnRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/knowledge/{knowledge_item_id}/make-public` | PublicRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/knowledge/{knowledge_item_id}/reveal-to-party` | RevealRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/knowledge/{knowledge_item_id}/transfer` | TransferRequest → 200 response | canon.edit · campaign receipt |

## Movement

[Handler and route-specific decisions](../../src/dnd_ai/api/movement.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/characters/{character_id}/location` | EnterLocationRequest → 200 EnterLocationResponse | canon.edit · campaign receipt |

## Organization members

[Handler and route-specific decisions](../../src/dnd_ai/api/organization_members.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/organizations/{organization_id}/members` | — → 200 object | campaign.view |

## Parties

[Handler and route-specific decisions](../../src/dnd_ai/api/parties.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/parties` | — → 200 object | campaign.view |
| `POST /campaigns/{campaign_id}/parties` | PartyFields → 201 response | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/parties/{party_id}` | — → 200 object | campaign.view |
| `POST /campaigns/{campaign_id}/parties/{party_id}/archive` | ArchivePartyRequest → 200 response | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/parties/{party_id}/members` | — → 200 object | canon.edit |
| `POST /campaigns/{campaign_id}/parties/{party_id}/members` | AddMemberRequest → 201 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/parties/{party_id}/members/{party_membership_id}/end` | EndMembershipRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/parties/{party_id}/restore` | RestorePartyRequest → 200 response | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/parties/{party_id}/roster` | — → 200 object | campaign.view |
| `POST /campaigns/{campaign_id}/parties/{party_id}/update` | UpdatePartyRequest → 200 response | canon.edit · campaign receipt |

## Quest runtime

[Handler and route-specific decisions](../../src/dnd_ai/api/quest_runtime.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/quests/objectives/{quest_objective_id}/status` | ObjectiveStatusRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/quests/{quest_id}/abandon` | QuestActionRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/quests/{quest_id}/activate` | QuestActionRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/quests/{quest_id}/complete` | QuestActionRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/quests/{quest_id}/fail` | QuestActionRequest → 200 response | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/quests/{quest_id}/progress` | — → 200 object | canon.edit |
| `POST /campaigns/{campaign_id}/quests/{quest_id}/resume` | QuestActionRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/quests/{quest_id}/suspend` | QuestActionRequest → 200 response | canon.edit · campaign receipt |

## Quests

[Handler and route-specific decisions](../../src/dnd_ai/api/quests.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/quests` | — → 200 QuestListItemResponse[] | campaign.view |
| `POST /campaigns/{campaign_id}/quests/objectives/{quest_objective_id}/advance` | AdvanceObjectiveRequest → 200 AdvanceObjectiveResponse | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/quests/{quest_id}` | — → 200 QuestResponse | campaign.view |

## Reference corpus

[Handler and route-specific decisions](../../src/dnd_ai/api/reference_corpus.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `DELETE /campaigns/{campaign_id}/reference-corpus/grants/{reference_source_campaign_id}` | — → 204 | rules_source.manage |
| `POST /campaigns/{campaign_id}/reference-corpus/query` | RetrieveCitedPassagesRequest → 200 RetrieveCitedPassagesResponse | campaign.view |
| `POST /campaigns/{campaign_id}/reference-corpus/sources` | RegisterSourceDocumentRequest → 201 RegisterSourceDocumentResponse | rules_source.manage |
| `DELETE /campaigns/{campaign_id}/reference-corpus/sources/{source_document_id}` | — → 204 | rules_source.manage |
| `POST /campaigns/{campaign_id}/reference-corpus/sources/{source_document_id}/grant` | GrantSourceToCampaignRequest → 201 GrantSourceToCampaignResponse | rules_source.manage |
| `POST /campaigns/{campaign_id}/reference-corpus/sources/{source_document_id}/passages` | IngestReferencePassagesRequest → 201 IngestReferencePassagesResponse | rules_source.manage |

## Relationships

[Handler and route-specific decisions](../../src/dnd_ai/api/relationships.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/organizations/{organization_id}` | — → 200 OrganizationResponse | campaign.view |
| `POST /campaigns/{campaign_id}/organizations/{organization_id}/status` | UpdateOrganizationStatusRequest → 200 UpdateOrganizationStatusResponse | canon.edit · campaign receipt |
| `GET /campaigns/{campaign_id}/relationships/{relationship_id}` | — → 200 RelationshipResponse | campaign.view |
| `POST /campaigns/{campaign_id}/relationships/{relationship_id}/evolve` | EvolveRelationshipReactionRequest → 200 EvolveRelationshipReactionResponse | canon.edit · campaign receipt |

## Session authoring

[Handler and route-specific decisions](../../src/dnd_ai/api/session_authoring.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/sessions` | SessionFields → 201 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/sessions/{session_id}/archive` | ArchiveSessionRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/sessions/{session_id}/restore` | RestoreSessionRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/sessions/{session_id}/update` | UpdateSessionRequest → 200 response | canon.edit · campaign receipt |

## Session play

[Handler and route-specific decisions](../../src/dnd_ai/api/session_play.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `POST /campaigns/{campaign_id}/sessions/{session_id}/end` | EndSessionRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/sessions/{session_id}/log` | LogEntryRequest → 201 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/sessions/{session_id}/participants` | dnd_ai__api__session_play__AddParticipantRequest → 201 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/sessions/{session_id}/participants/{session_participant_id}/remove` | RemoveParticipantRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/sessions/{session_id}/start` | StartSessionRequest → 200 response | canon.edit · campaign receipt |

## Sessions

[Handler and route-specific decisions](../../src/dnd_ai/api/sessions.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/sessions` | — → 200 SessionListItemResponse[] | campaign.view |
| `GET /campaigns/{campaign_id}/sessions/{session_id}` | — → 200 SessionDetailResponse | campaign.view |

## Summary

[Handler and route-specific decisions](../../src/dnd_ai/api/summary.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/summary` | — → 200 CampaignSummaryResponse | campaign.view |

Recent events, like session activity, exclude events not visible to the campaign before the limit applies ([ACCESS_CONTROL §3ae](ACCESS_CONTROL.md#3ae-origin-aware-event-visibility-p15-c16-s02-t02)).

## Travel

[Handler and route-specific decisions](../../src/dnd_ai/api/travel.py)

| Method and API path | Request → success | Entry checks / receipt |
|---|---|---|
| `GET /campaigns/{campaign_id}/authoring/routes` | — → 200 object | canon.edit |
| `POST /campaigns/{campaign_id}/sessions/{session_id}/travel` | TravelRequest → 200 response | canon.edit · campaign receipt |
| `POST /campaigns/{campaign_id}/travel` | TravelRequest → 200 response | canon.edit · campaign receipt |
