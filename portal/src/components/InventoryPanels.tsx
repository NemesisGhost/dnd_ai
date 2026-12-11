import { useEffect, useRef, useState } from "react"
import type { ReactNode } from "react"
import { Link } from "react-router"
import { CONTROLLER_ITEM_OPERATIONS, sendControllerItemIntent } from "../api/controllerItems"
import type { ControllerItemOperation, ControllerItemResult } from "../api/controllerItems"
import type { ControllerOperation } from "../api/controllerHitPoints"
import { characterInventoryPath, partyInventoryPath } from "../api/items"
import { useSession } from "../context/SessionContext"
import { useAuthoringMutation } from "../hooks/useAuthoringMutation"
import type { RefreshOutcome } from "../hooks/useAuthoringMutation"
import { useAuthoringResource } from "../hooks/useAuthoringResource"
import { useConfirmedRefresh } from "../hooks/useConfirmedRefresh"
import { useKeptData } from "../hooks/useKeptData"
import { useWorldReturnState } from "../hooks/useWorldBackPath"
import type { CharacterInventoryItem, PartyInventory } from "../types/items"
import { useAnnounce } from "./authoring/announcer"
import { MutationStatusMessage } from "./authoring/feedback"
import "./authoring/authoring.css"
import { ReadClosedNotice, ReadFailedNotice } from "./authoring/ReadState"
import { CLOCK_REQUIRED, CONTROL_LOST, refusalNeedsRead } from "./characters/controllerInput"
import type { CharacterLive } from "./characters/ControllerHitPointsSection"
import { PanelFrame } from "./DetailPanel"
import { MembershipClockUnsetNotice } from "./MembershipClockUnsetNotice"

const itemPath = (campaignId: string, itemId: string): string =>
    `/app/${encodeURIComponent(campaignId)}/world/item/${encodeURIComponent(itemId)}`

interface Row {
    item_instance_id: string
    name: string
    display_name: string
    quantity: number
    // Absent (not null) on the inventory-only read (CP-6), which does not carry condition.
    condition_percentage?: number | null
    is_equipped: boolean
    is_destroyed: boolean
    is_attuned?: boolean
}

function ItemList<T extends Row>({
    campaignId,
    items,
    actions,
}: {
    campaignId: string
    items: T[]
    // The controller's buttons for a row, after its description (P15-C20-S03), or nothing.
    actions?: (item: T) => ReactNode
}) {
    // An item opened from here keeps the World browser state this page was opened with.
    const returnState = useWorldReturnState()
    if (items.length === 0) return <p>Nothing carried.</p>
    return (
        <ul className="record-list">
            {items.map((item) => (
                <li key={item.item_instance_id}>
                    <Link to={itemPath(campaignId, item.item_instance_id)} state={returnState}>
                        {item.name}
                    </Link>
                    {item.name !== item.display_name ? ` (${item.display_name})` : ""}
                    {item.quantity !== 1 ? `, ×${item.quantity}` : ""}
                    {item.condition_percentage !== null && item.condition_percentage !== undefined ? `, ${item.condition_percentage}% condition` : ""}
                    {item.is_equipped ? ", equipped" : ""}
                    {item.is_attuned === true ? ", attuned" : ""}
                    {item.is_destroyed ? ", destroyed" : ""}
                    {actions?.(item)}
                </li>
            ))}
        </ul>
    )
}

// What a character carries, from the inventory read the server allows this caller (the full
// character view). The read can end four ways and each reads differently:
//   loading      embedded: a status line. On a page that is complete without it: nothing yet.
//   empty        "Nothing carried."
//   refused      403/404. Embedded in a staged section: said plainly. Otherwise absent, because the
//                server only gives the inventory to the full view and everyone else is not meant
//                to see a panel for it. Anything loaded earlier is dropped.
//   failed       a network or server failure: said so, with a retry that only reads again. After a
//                controller's change the last good list stays, with its controls held (below).
//
// The controller's equipment and attunement controls (P15-C20-S03) appear only where the page also
// read the character and passes the operations that read lists (`controllerOperations`) and how to read
// it again (`characterLive`). The inventory-only route passes neither and offers nothing.
export function CharacterInventoryPanel({
    campaignId,
    characterId,
    embedded,
    controllerOperations,
    characterLive,
}: {
    campaignId: string
    characterId: string
    // A staged section already supplies the surface and the heading: render the content only.
    embedded?: boolean
    controllerOperations?: ReadonlySet<ControllerOperation>
    characterLive?: CharacterLive
}) {
    const { state, refetch } = useAuthoringResource<CharacterInventoryItem[]>(
        characterInventoryPath(campaignId, characterId),
    )
    const { data, stale } = useKeptData(state)
    if (data === null) {
        if (state.kind === "loading") {
            return embedded === true ? <p role="status">Loading inventory…</p> : null
        }
        if (state.kind === "denied" || state.kind === "unavailable") {
            return embedded === true ? <ReadClosedNotice what="inventory" denied={state.kind === "denied"} /> : null
        }
        if (state.kind === "error") return <ReadFailedNotice what="inventory" onRetry={() => void refetch()} />
        return null
    }
    const offered = CONTROLLER_ITEM_OPERATIONS.filter((op) => controllerOperations?.has(op) === true)
    return (
        <PanelFrame embedded={embedded} title="Inventory" headingId={`inventory-${characterId}`}>
            {offered.length > 0 && characterLive !== undefined ? (
                <ItemControls
                    key={`${campaignId}:${characterId}`}
                    campaignId={campaignId}
                    characterId={characterId}
                    items={data}
                    offered={new Set(offered)}
                    inventory={{ refetch, stale }}
                    live={characterLive}
                />
            ) : (
                <ItemList campaignId={campaignId} items={data} />
            )}
        </PanelFrame>
    )
}

interface Command {
    itemId: string
    name: string
    op: ControllerItemOperation
    // The row's token as it was read when the button was pressed; a retry sends the same one.
    expected: string | null
}

const VERB: Readonly<Record<ControllerItemOperation, string>> = {
    equip_item: "Equip",
    unequip_item: "Unequip",
    attune_item: "Attune",
    end_item_attunement: "End attunement",
}

const DONE: Readonly<Record<ControllerItemOperation, (name: string) => string>> = {
    equip_item: (name) => `${name} equipped.`,
    unequip_item: (name) => `${name} unequipped.`,
    attune_item: (name) => `Attuned to ${name}.`,
    end_item_attunement: (name) => `Attunement to ${name} ended.`,
}

export const ITEM_CHANGED = "This item changed since you last looked. The inventory has been read again."
export const ITEM_NOT_CARRIED = "Your character no longer carries this item. The inventory has been read again."
export const ATTUNE_REFUSED = "Can't attune: at the limit or not attunable."
export const NOT_ATTUNED = "Your character is not attuned to this item."
export const VERSION_MISMATCH = "This item belongs to a different rules version than this campaign; ask your GM."
export const ITEM_DESTROYED = "This item is destroyed."

// The buttons a row offers: only listed codes, never for a destroyed item, Equip or Unequip by the row's state,
// Attune only when the read says the definition requires it (`true`; `null` means not revealed and offers nothing),
// End attunement only when attuned.
function rowOperations(item: CharacterInventoryItem, offered: ReadonlySet<ControllerItemOperation>): ControllerItemOperation[] {
    if (item.is_destroyed) return []
    const ops: ControllerItemOperation[] = []
    ops.push(item.is_equipped ? "unequip_item" : "equip_item")
    if (item.is_attuned === true) ops.push("end_item_attunement")
    else if (item.requires_attunement === true) ops.push("attune_item")
    return ops.filter((op) => offered.has(op))
}

function ItemControls({
    campaignId,
    characterId,
    items,
    offered,
    inventory,
    live,
}: {
    campaignId: string
    characterId: string
    items: CharacterInventoryItem[]
    offered: ReadonlySet<ControllerItemOperation>
    // The panel's own read: a change re-reads the inventory, and `stale` is set while the latest read failed.
    inventory: { refetch: () => Promise<RefreshOutcome>; stale: boolean }
    live: CharacterLive
}) {
    const { reload } = useSession()
    const announce = useAnnounce()
    const [saved, setSaved] = useState<string | null>(null)
    const [last, setLast] = useState<Command | null>(null)
    // A refusal re-read that did not complete: nothing more is sent until a read works.
    const [needsRead, setNeedsRead] = useState(false)
    const latest = useRef({ inventory, live })
    const mounted = useRef(true)
    useEffect(() => {
        latest.current = { inventory, live }
        mounted.current = true
        return () => {
            mounted.current = false
        }
    })

    const mutation = useAuthoringMutation<Command, ControllerItemResult>({
        scopeKey: `controller-item:${campaignId}:${characterId}`,
        request: async (command, context) => {
            try {
                return await sendControllerItemIntent(
                    campaignId,
                    characterId,
                    command.itemId,
                    command.op,
                    command.expected,
                    context,
                )
            } catch (cause) {
                // A refusal that says the list is out of date reads it again (and, for lost possession or
                // control, the character too, so controls the server no longer offers go away).
                if (refusalNeedsRead(cause, ["stale_write"])) {
                    const status = (cause as { status?: unknown }).status
                    const reads = [latest.current.inventory.refetch()]
                    if (status === 403 || status === 404) reads.push(latest.current.live.refetch())
                    const outcomes = await Promise.all(reads)
                    if (outcomes.includes("failed") && mounted.current) setNeedsRead(true)
                }
                throw cause
            }
        },
        onSuccess: async (_result, command) => {
            const message = DONE[command.op](command.name)
            setSaved(message)
            const outcome = await latest.current.inventory.refetch()
            if (!mounted.current) return outcome
            if (outcome === "ok") announce(message)
            return outcome
        },
    })
    const refreshed = useConfirmedRefresh({
        status: mutation.status,
        reset: mutation.reset,
        what: "inventory",
        message: saved,
        read: inventory.refetch,
        pageStale: inventory.stale,
    })
    const error = mutation.status.kind === "error" ? mutation.status.error : null
    const explained =
        error === null
            ? null
            : error.code === "stale_write"
              ? ITEM_CHANGED
              : error.status === 404
                ? ITEM_NOT_CARRIED
                : error.status === 403
                  ? CONTROL_LOST
                  : error.code === "attunement_not_allowed"
                    ? last?.op === "end_item_attunement"
                        ? NOT_ATTUNED
                        : ATTUNE_REFUSED
                    : error.code === "item_definition_version_mismatch"
                      ? VERSION_MISMATCH
                      : error.code === "item_destroyed"
                        ? ITEM_DESTROYED
                        : error.code === "clock_required"
                          ? CLOCK_REQUIRED
                          : null
    const busy = mutation.status.kind === "pending" || refreshed.held || inventory.stale || live.stale || needsRead

    const submit = (item: CharacterInventoryItem, op: ControllerItemOperation) => {
        const command: Command = { itemId: item.item_instance_id, name: item.name, op, expected: item.last_event_id ?? null }
        setLast(command)
        mutation.submit(command)
    }

    return (
        <div className="authoring-form" aria-busy={busy}>
            {refreshed.notice}
            {explained !== null ? (
                <p role="alert">{explained}</p>
            ) : error !== null ? (
                <MutationStatusMessage error={error} onRetry={mutation.retry} onCheckSession={reload} />
            ) : null}
            {needsRead || inventory.stale ? (
                <p role="alert">
                    The latest inventory could not be loaded, so changes are held.{" "}
                    <button
                        type="button"
                        className="authoring-button"
                        onClick={() => {
                            void Promise.all([inventory.refetch(), live.refetch()]).then((outcomes) => {
                                if (outcomes.every((outcome) => outcome === "ok") && mounted.current) setNeedsRead(false)
                            })
                        }}
                    >
                        Read the inventory again
                    </button>
                </p>
            ) : null}
            <ItemList
                campaignId={campaignId}
                items={items}
                actions={(item) => {
                    const ops = rowOperations(item, offered)
                    if (ops.length === 0) return null
                    return (
                        <span className="record-list__actions">
                            {ops.map((op) => (
                                <span key={op}>
                                    {" "}
                                    <button
                                        type="button"
                                        className="authoring-button"
                                        disabled={busy}
                                        aria-label={`${VERB[op]} ${item.name}`}
                                        onClick={() => submit(item, op)}
                                    >
                                        {VERB[op]}
                                    </button>
                                </span>
                            ))}
                        </span>
                    )
                }}
            />
        </div>
    )
}

// The items each current member of a party carries (editors only; the read is refused to anyone
// else and the panel is then absent). A failed read says so and can be retried.
export function PartyInventoryPanel({
    campaignId,
    partyId,
}: {
    campaignId: string
    partyId: string
}) {
    const { state, refetch } = useAuthoringResource<PartyInventory>(partyInventoryPath(campaignId, partyId))
    if (state.kind !== "ready") {
        return state.kind === "error" ? (
            <ReadFailedNotice what="party inventory" onRetry={() => void refetch()} />
        ) : null
    }
    return (
        <section aria-labelledby="party-inventory-heading">
            <h2 id="party-inventory-heading">Party inventory</h2>
            {state.data.clock_unset === true ? (
                <MembershipClockUnsetNotice campaignId={campaignId} />
            ) : state.data.members.length === 0 ? (
                <p>No current members.</p>
            ) : null}
            {state.data.members.map((member) => (
                <div key={member.character_id}>
                    <h3>{member.character_name}</h3>
                    <ItemList campaignId={campaignId} items={member.items} />
                </div>
            ))}
        </section>
    )
}
