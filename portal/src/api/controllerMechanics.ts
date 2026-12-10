import { apiRequest } from "./http"
import type { MutationRequestContext } from "../hooks/useAuthoringMutation"

// The controller's resource and condition changes (P15-C20-S02) and the campaign's designation of the conditions
// a controller may manage. The server is authoritative for every bound and every right; these mirror its limits
// for input checks only.
export const MAX_RESOURCE_AMOUNT = 10000

export interface ControllerResourceResult {
    event_id: string | null
    previous_amount: number
    new_amount: number
    changed: boolean
}

export interface ControllerConditionResult {
    event_id: string | null
    changed: boolean
}

export interface SelfManageableCondition {
    condition_id: string
    code: string
    name: string
}

export interface DesignationResult {
    condition_id: string
    changed: boolean
}

const enc = encodeURIComponent

const base = (campaignId: string, characterId: string) =>
    `/campaigns/${enc(campaignId)}/characters/${enc(characterId)}/controller`

export const controllerResourcesPath = (campaignId: string, characterId: string) =>
    `${base(campaignId, characterId)}/resources`

export const controllerConditionsPath = (campaignId: string, characterId: string) =>
    `${base(campaignId, characterId)}/conditions`

export const controllerConditionRemovePath = (campaignId: string, characterId: string, conditionId: string) =>
    `${base(campaignId, characterId)}/conditions/${enc(conditionId)}/remove`

export const selfManageableConditionsPath = (campaignId: string) =>
    `/campaigns/${enc(campaignId)}/self-manageable-conditions`

export const selfManageableConditionEndPath = (campaignId: string, conditionId: string) =>
    `${selfManageableConditionsPath(campaignId)}/${enc(conditionId)}/end`

// A signed change: negative spends, positive recovers. The body carries nothing else.
export function adjustControllerResource(
    campaignId: string,
    characterId: string,
    resourceDefinitionId: string,
    delta: number,
    context: MutationRequestContext,
): Promise<ControllerResourceResult> {
    return apiRequest("POST", controllerResourcesPath(campaignId, characterId), {
        body: { resource_definition_id: resourceDefinitionId, delta },
        ...context,
    })
}

export function applyControllerCondition(
    campaignId: string,
    characterId: string,
    conditionId: string,
    context: MutationRequestContext,
): Promise<ControllerConditionResult> {
    return apiRequest("POST", controllerConditionsPath(campaignId, characterId), {
        body: { condition_id: conditionId },
        ...context,
    })
}

export function removeControllerCondition(
    campaignId: string,
    characterId: string,
    conditionId: string,
    context: MutationRequestContext,
): Promise<ControllerConditionResult> {
    return apiRequest("POST", controllerConditionRemovePath(campaignId, characterId, conditionId), {
        body: {},
        ...context,
    })
}

export function designateSelfManageableCondition(
    campaignId: string,
    conditionId: string,
    context: MutationRequestContext,
): Promise<DesignationResult> {
    return apiRequest("POST", selfManageableConditionsPath(campaignId), {
        body: { condition_id: conditionId },
        ...context,
    })
}

export function endSelfManageableCondition(
    campaignId: string,
    conditionId: string,
    context: MutationRequestContext,
): Promise<DesignationResult> {
    return apiRequest("POST", selfManageableConditionEndPath(campaignId, conditionId), {
        body: {},
        ...context,
    })
}
