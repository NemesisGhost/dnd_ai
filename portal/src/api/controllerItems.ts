import { apiRequest } from "./http"
import type { MutationRequestContext } from "../hooks/useAuthoringMutation"
import type { ControllerOperation } from "./controllerHitPoints"

// The controller's equipment and attunement intents (P15-C20-S03). The server decides possession, identification,
// the attunement limit and every right; the portal only offers what the character read lists.
export type ControllerItemOperation = Extract<
    ControllerOperation,
    "equip_item" | "unequip_item" | "attune_item" | "end_item_attunement"
>

export const CONTROLLER_ITEM_OPERATIONS: readonly ControllerItemOperation[] = [
    "equip_item",
    "unequip_item",
    "attune_item",
    "end_item_attunement",
]

const SEGMENT: Readonly<Record<ControllerItemOperation, string>> = {
    equip_item: "equip",
    unequip_item: "unequip",
    attune_item: "attune",
    end_item_attunement: "end-attunement",
}

export interface ControllerItemResult {
    event_id: string
    item_instance_id: string
    last_event_id: string | null
    is_equipped: boolean
    is_attuned: boolean
}

const enc = encodeURIComponent

export const controllerItemPath = (
    campaignId: string,
    characterId: string,
    itemInstanceId: string,
    operation: ControllerItemOperation,
) =>
    `/campaigns/${enc(campaignId)}/characters/${enc(characterId)}/controller/items/${enc(itemInstanceId)}/${SEGMENT[operation]}`

// The body is only the token the caller last read for the item (`null` when the item had no state yet); the
// character, the item and the operation are in the path, and nothing else is sent.
export function sendControllerItemIntent(
    campaignId: string,
    characterId: string,
    itemInstanceId: string,
    operation: ControllerItemOperation,
    expectedLastEventId: string | null,
    context: MutationRequestContext,
): Promise<ControllerItemResult> {
    return apiRequest("POST", controllerItemPath(campaignId, characterId, itemInstanceId, operation), {
        body: { expected_last_event_id: expectedLastEventId },
        ...context,
    })
}
