import { useEffect, useRef, useState } from "react"
import {
    MAX_HIT_POINT_AMOUNT,
    MAX_TEMPORARY_HIT_POINTS,
    adjustControllerHitPoints,
    controllerOperationsOf,
    setControllerTemporaryHitPoints,
} from "../../api/controllerHitPoints"
import type { ControllerHitPointsResult, ControllerTemporaryHitPointsResult } from "../../api/controllerHitPoints"
import { useSession } from "../../context/SessionContext"
import { useAuthoringMutation } from "../../hooks/useAuthoringMutation"
import type { RefetchOutcome } from "../../hooks/useAuthoringResource"
import { useConfirmedRefresh } from "../../hooks/useConfirmedRefresh"
import type { CharacterDetail } from "../../types/character"
import { useAnnounce } from "../authoring/announcer"
import { TextField } from "../authoring/fields"
import { MutationStatusMessage } from "../authoring/feedback"
import "../authoring/authoring.css"

// How the page the section sits on reads the character again, in place: the section changes the character,
// the page owns the read that shows it.
export interface CharacterLive {
    campaignId: string
    refetch: () => Promise<RefetchOutcome>
    // The page's latest read failed and it is showing the last one that loaded.
    stale: boolean
}

type Command = { op: "adjust"; delta: number } | { op: "temporary"; value: number; expected: number }
type Result = ControllerHitPointsResult | ControllerTemporaryHitPointsResult

const CODE_MESSAGE: Readonly<Record<string, string>> = {
    stale_write: "Temporary hit points changed since you last looked; the current value is shown.",
    character_state_not_initialized:
        "This character has no starting hit points in this campaign yet; ask your GM.",
    clock_required: "This campaign has no current time yet; ask your GM.",
}
const CONTROL_LOST = "You no longer control this character here."

const WHOLE_NUMBER = /^\d+$/

function whole(text: string, min: number, max: number): number | null {
    const trimmed = text.trim()
    if (!WHOLE_NUMBER.test(trimmed)) return null
    const value = Number(trimmed)
    return Number.isSafeInteger(value) && value >= min && value <= max ? value : null
}

// What the server actually did, in the server's numbers (a change the maximum or zero limited says so).
function resultMessage(command: Command, result: Result, maximum: number | null): string {
    if (command.op === "adjust") {
        const done = result as ControllerHitPointsResult
        const of = maximum === null ? "" : ` of ${maximum}`
        if (!done.changed) return `Hit points unchanged at ${done.new_hit_points}${of}.`
        const limited = done.new_hit_points !== done.previous_hit_points + command.delta
        const note = !limited
            ? ""
            : command.delta < 0
              ? " Hit points cannot go below 0."
              : " Hit points cannot go above the maximum."
        return `Hit points ${done.new_hit_points}${of}.${note}`
    }
    const done = result as ControllerTemporaryHitPointsResult
    return done.changed
        ? `Temporary hit points set to ${done.new_temporary_hit_points}.`
        : `Temporary hit points unchanged at ${done.new_temporary_hit_points}.`
}

interface Props {
    character: CharacterDetail
    live: CharacterLive
}

// The controller's own hit-point controls, inside the Current state panel. Each is offered only when the
// character read lists its operation; nothing is inferred from a role or a relationship, and an answer
// without the field offers nothing.
export function ControllerHitPointsSection(props: Props) {
    // Only its own two operations: another section's codes (resources, conditions) offer nothing here.
    const offered = controllerOperationsOf(props.character)
    if (!offered.has("adjust_hit_points") && !offered.has("set_temporary_hit_points")) return null
    return <Controls key={`${props.live.campaignId}:${props.character.character_id}`} {...props} />
}

function Controls({ character, live }: Props) {
    const offered = controllerOperationsOf(character)
    const { reload } = useSession()
    const announce = useAnnounce()
    const campaignId = live.campaignId
    const characterId = character.character_id
    const [amount, setAmount] = useState("")
    const [typed, setTyped] = useState<string | null>(null)
    const [problem, setProblem] = useState<{ field: "amount" | "temporary"; text: string } | null>(null)
    const [saved, setSaved] = useState<string | null>(null)
    // A refusal re-read that did not complete: the page may still show numbers that are no longer true, so
    // nothing more is sent until a read works. The only action offered is that read.
    const [needsRead, setNeedsRead] = useState(false)
    const latest = useRef({ character, live })
    const mounted = useRef(true)
    useEffect(() => {
        latest.current = { character, live }
        mounted.current = true
        return () => {
            mounted.current = false
        }
    })

    const mutation = useAuthoringMutation<Command, Result>({
        scopeKey: `controller-hp:${campaignId}:${characterId}`,
        request: async (command, context) => {
            try {
                return command.op === "adjust"
                    ? await adjustControllerHitPoints(campaignId, characterId, command.delta, context)
                    : await setControllerTemporaryHitPoints(
                          campaignId,
                          characterId,
                          command.value,
                          command.expected,
                          context,
                      )
            } catch (cause) {
                // A confirmed refusal that says what the page shows is out of date (a stale temporary
                // value, lost control): read the character again before anything else can be sent. The read
                // never sends a write, and a failed one only holds further changes.
                const status = (cause as { status?: unknown }).status
                const code = (cause as { code?: unknown }).code
                if (status === 403 || status === 404 || code === "stale_write") {
                    const outcome = await latest.current.live.refetch()
                    if (outcome === "failed" && mounted.current) setNeedsRead(true)
                }
                throw cause
            }
        },
        onSuccess: async (result, command) => {
            const message = resultMessage(command, result, latest.current.character.maximum_hit_points)
            setSaved(message)
            const outcome = await latest.current.live.refetch()
            if (!mounted.current) return outcome
            if (command.op === "adjust") setAmount("")
            else setTyped(null)
            if (outcome === "ok") announce(message)
            return outcome
        },
    })
    const refreshed = useConfirmedRefresh({
        status: mutation.status,
        reset: mutation.reset,
        what: "character information",
        message: saved,
        read: live.refetch,
        pageStale: live.stale,
    })
    const error = mutation.status.kind === "error" ? mutation.status.error : null
    const explained =
        error === null
            ? null
            : error.code !== null && CODE_MESSAGE[error.code] !== undefined
              ? CODE_MESSAGE[error.code]!
              : error.kind === "denied" || error.kind === "unavailable"
                ? CONTROL_LOST
                : null
    // A second change waits for the read that follows the first, so nothing is typed against old numbers.
    const busy = mutation.status.kind === "pending" || refreshed.held || live.stale || needsRead

    const submitAdjust = (sign: 1 | -1) => {
        const value = whole(amount, 1, MAX_HIT_POINT_AMOUNT)
        if (value === null) {
            setProblem({
                field: "amount",
                text: `Enter a whole number from 1 to ${MAX_HIT_POINT_AMOUNT}.`,
            })
            return
        }
        setProblem(null)
        mutation.submit({ op: "adjust", delta: sign * value })
    }

    const read = character.temporary_hit_points
    const shown = typed ?? (read === null ? "" : String(read))
    const submitTemporary = () => {
        const value = whole(shown, 0, MAX_TEMPORARY_HIT_POINTS)
        if (value === null) {
            setProblem({
                field: "temporary",
                text: `Enter a whole number from 0 to ${MAX_TEMPORARY_HIT_POINTS}.`,
            })
            return
        }
        if (read === null) {
            // Nothing was read to compare against, and the server never invents a starting value.
            setProblem({ field: "temporary", text: CODE_MESSAGE.character_state_not_initialized! })
            return
        }
        setProblem(null)
        mutation.submit({ op: "temporary", value, expected: read })
    }

    return (
        <div className="authoring-form" aria-busy={busy}>
            {refreshed.notice}
            {explained !== null ? (
                <p role="alert">{explained}</p>
            ) : error !== null ? (
                <MutationStatusMessage error={error} onRetry={mutation.retry} onCheckSession={reload} />
            ) : null}
            {needsRead || live.stale ? (
                <p role="alert">
                    The latest character information could not be loaded, so changes are held.{" "}
                    <button
                        type="button"
                        className="authoring-button"
                        onClick={() => {
                            void live.refetch().then((outcome) => {
                                if (outcome === "ok" && mounted.current) setNeedsRead(false)
                            })
                        }}
                    >
                        Read the character again
                    </button>
                </p>
            ) : null}

            {offered.has("adjust_hit_points") ? (
                <form
                    noValidate
                    aria-label="Change hit points"
                    onSubmit={(event) => {
                        // Enter is not Damage or Heal: neither is chosen for the person.
                        event.preventDefault()
                        setProblem({ field: "amount", text: "Choose Damage or Heal." })
                    }}
                >
                    <h3>Change hit points</h3>
                    <TextField
                        id="controller-hp-amount"
                        label="Amount"
                        value={amount}
                        onChange={setAmount}
                        inputMode="numeric"
                        hint="Damage removes hit points and Heal adds them, within 0 and the maximum."
                        error={problem?.field === "amount" ? problem.text : undefined}
                    />
                    <button type="button" className="authoring-button" disabled={busy} onClick={() => submitAdjust(-1)}>
                        Damage
                    </button>{" "}
                    <button type="button" className="authoring-button" disabled={busy} onClick={() => submitAdjust(1)}>
                        Heal
                    </button>
                    <p className="authoring-note">
                        Damage does not reduce temporary hit points automatically; set them separately.
                    </p>
                </form>
            ) : null}

            {offered.has("set_temporary_hit_points") ? (
                <form
                    noValidate
                    aria-label="Set temporary hit points"
                    onSubmit={(event) => {
                        event.preventDefault()
                        if (!busy) submitTemporary()
                    }}
                >
                    <h3>Temporary hit points</h3>
                    <TextField
                        id="controller-temporary-hp"
                        label="Temporary hit points"
                        value={shown}
                        onChange={setTyped}
                        inputMode="numeric"
                        hint="Enter 0 to clear them."
                        error={problem?.field === "temporary" ? problem.text : undefined}
                    />
                    <button type="submit" className="authoring-button" disabled={busy}>
                        Set temporary hit points
                    </button>
                </form>
            ) : null}
        </div>
    )
}
