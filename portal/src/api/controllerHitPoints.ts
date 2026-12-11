import { apiRequest } from "./http"
import type { MutationRequestContext } from "../hooks/useAuthoringMutation"
import type { CharacterRead } from "../types/character"
import { isPublicTier } from "../types/character"

// The controller operations the server can offer on a character read (`controller_operations`). The portal
// acts only on a code the server listed, and only these: an unknown code offers nothing.
export type ControllerOperation =
    | "adjust_hit_points"
    | "set_temporary_hit_points"
    | "adjust_character_resource"
    | "apply_character_condition"
    | "remove_character_condition"
    | "equip_item"
    | "unequip_item"
    | "attune_item"
    | "end_item_attunement"

const KNOWN_OPERATIONS: ReadonlySet<string> = new Set<ControllerOperation>([
    "adjust_hit_points",
    "set_temporary_hit_points",
    "adjust_character_resource",
    "apply_character_condition",
    "remove_character_condition",
    "equip_item",
    "unequip_item",
    "attune_item",
    "end_item_attunement",
])

// The server's bounds, mirrored for input checks only (the server stays authoritative).
export const MAX_HIT_POINT_AMOUNT = 10000
export const MAX_TEMPORARY_HIT_POINTS = 10000

// The operations the read offers: none for the public tier, an older answer without the field, or a
// value that is not a list. Roles and relationships are never consulted.
export function controllerOperationsOf(character: CharacterRead): ReadonlySet<ControllerOperation> {
    if (isPublicTier(character)) return new Set()
    const listed: unknown = character.controller_operations
    if (!Array.isArray(listed)) return new Set()
    const offered = new Set<ControllerOperation>()
    for (const code of listed) {
        if (typeof code === "string" && KNOWN_OPERATIONS.has(code)) offered.add(code as ControllerOperation)
    }
    return offered
}

export interface ControllerHitPointsResult {
    event_id: string | null
    previous_hit_points: number
    new_hit_points: number
    changed: boolean
}

export interface ControllerTemporaryHitPointsResult {
    event_id: string | null
    previous_temporary_hit_points: number
    new_temporary_hit_points: number
    changed: boolean
}

const base = (campaignId: string, characterId: string) =>
    `/campaigns/${encodeURIComponent(campaignId)}/characters/${encodeURIComponent(characterId)}/controller`

export const controllerHitPointsPath = (campaignId: string, characterId: string) =>
    `${base(campaignId, characterId)}/hit-points`

export const controllerTemporaryHitPointsPath = (campaignId: string, characterId: string) =>
    `${base(campaignId, characterId)}/temporary-hit-points`

// A signed change: negative is damage, positive is healing. The body carries nothing else.
export function adjustControllerHitPoints(
    campaignId: string,
    characterId: string,
    delta: number,
    context: MutationRequestContext,
): Promise<ControllerHitPointsResult> {
    return apiRequest("POST", controllerHitPointsPath(campaignId, characterId), { body: { delta }, ...context })
}

// An exact value, with the value the caller last read (the server refuses a stale one).
export function setControllerTemporaryHitPoints(
    campaignId: string,
    characterId: string,
    temporaryHitPoints: number,
    expectedTemporaryHitPoints: number,
    context: MutationRequestContext,
): Promise<ControllerTemporaryHitPointsResult> {
    return apiRequest("POST", controllerTemporaryHitPointsPath(campaignId, characterId), {
        body: {
            temporary_hit_points: temporaryHitPoints,
            expected_temporary_hit_points: expectedTemporaryHitPoints,
        },
        ...context,
    })
}
