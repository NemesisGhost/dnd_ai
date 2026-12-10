import { useEffect, useRef, useState } from "react"
import { MAX_RESOURCE_AMOUNT, adjustControllerResource } from "../../api/controllerMechanics"
import type { ControllerResourceResult } from "../../api/controllerMechanics"
import { controllerOperationsOf } from "../../api/controllerHitPoints"
import { useSession } from "../../context/SessionContext"
import { useAuthoringMutation } from "../../hooks/useAuthoringMutation"
import { useConfirmedRefresh } from "../../hooks/useConfirmedRefresh"
import type { CharacterDetail } from "../../types/character"
import { humanizeCode } from "../../utils/humanize"
import { useAnnounce } from "../authoring/announcer"
import { TextField } from "../authoring/fields"
import { MutationStatusMessage } from "../authoring/feedback"
import "../authoring/authoring.css"
import { CLOCK_REQUIRED, CONTROL_LOST, NOT_INITIALIZED, refusalNeedsRead, whole } from "./controllerInput"
import type { CharacterLive } from "./ControllerHitPointsSection"

interface Command {
    resourceDefinitionId: string
    code: string
    delta: number
}

const CODE_MESSAGE: Readonly<Record<string, string>> = {
    character_state_not_initialized: NOT_INITIALIZED,
    clock_required: CLOCK_REQUIRED,
}

interface Props {
    character: CharacterDetail
    live: CharacterLive
}

// The controller's own resource controls, inside the Current state panel: Spend and Recover per resource the
// read lists with its definition id. Offered only when the character read lists `adjust_character_resource`;
// nothing is inferred from a role or a relationship, and an answer without the field offers nothing.
export function ControllerResourcesSection(props: Props) {
    if (!controllerOperationsOf(props.character).has("adjust_character_resource")) return null
    if (!(props.character.resources ?? []).some((r) => typeof r.resource_definition_id === "string")) return null
    return <Controls key={`${props.live.campaignId}:${props.character.character_id}`} {...props} />
}

function Controls({ character, live }: Props) {
    const { reload } = useSession()
    const announce = useAnnounce()
    const campaignId = live.campaignId
    const characterId = character.character_id
    const [amounts, setAmounts] = useState<Readonly<Record<string, string>>>({})
    const [problem, setProblem] = useState<{ id: string; text: string } | null>(null)
    const [saved, setSaved] = useState<string | null>(null)
    const [lastDelta, setLastDelta] = useState(0)
    // A refusal re-read that did not complete: nothing more is sent until a read works.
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

    const mutation = useAuthoringMutation<Command, ControllerResourceResult>({
        scopeKey: `controller-resource:${campaignId}:${characterId}`,
        request: async (command, context) => {
            try {
                return await adjustControllerResource(
                    campaignId,
                    characterId,
                    command.resourceDefinitionId,
                    command.delta,
                    context,
                )
            } catch (cause) {
                if (refusalNeedsRead(cause, ["resource_out_of_bounds"])) {
                    const outcome = await latest.current.live.refetch()
                    if (outcome === "failed" && mounted.current) setNeedsRead(true)
                }
                throw cause
            }
        },
        onSuccess: async (result, command) => {
            const row = latest.current.character.resources?.find(
                (r) => r.resource_definition_id === command.resourceDefinitionId,
            )
            const of = row === undefined ? "" : ` of ${row.maximum_amount}`
            const label = humanizeCode(command.code)
            const message = result.changed
                ? `${label} ${result.new_amount}${of}.`
                : `${label} unchanged at ${result.new_amount}${of}.`
            setSaved(message)
            const outcome = await latest.current.live.refetch()
            if (!mounted.current) return outcome
            setAmounts((all) => ({ ...all, [command.resourceDefinitionId]: "" }))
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
            : error.code === "resource_out_of_bounds"
              ? lastDelta < 0
                  ? "Not enough left."
                  : "Already at the maximum."
              : error.code !== null && CODE_MESSAGE[error.code] !== undefined
                ? CODE_MESSAGE[error.code]!
                : error.kind === "denied" || error.kind === "unavailable"
                  ? CONTROL_LOST
                  : null
    const busy = mutation.status.kind === "pending" || refreshed.held || live.stale || needsRead

    const submit = (id: string, code: string, sign: 1 | -1) => {
        const value = whole(amounts[id] ?? "", 1, MAX_RESOURCE_AMOUNT)
        if (value === null) {
            setProblem({ id, text: `Enter a whole number from 1 to ${MAX_RESOURCE_AMOUNT}.` })
            return
        }
        setProblem(null)
        setLastDelta(sign * value)
        mutation.submit({ resourceDefinitionId: id, code, delta: sign * value })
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
            {(character.resources ?? []).map((resource) => {
                const id = resource.resource_definition_id
                if (typeof id !== "string") return null
                const name = humanizeCode(resource.resource_code)
                return (
                    <form
                        key={id}
                        noValidate
                        aria-label={`Change ${name}`}
                        onSubmit={(event) => {
                            // Enter is not Spend or Recover: neither is chosen for the person.
                            event.preventDefault()
                            setProblem({ id, text: "Choose Spend or Recover." })
                        }}
                    >
                        <h3>{name}</h3>
                        <TextField
                            id={`controller-resource-${id}`}
                            label={`Amount of ${name}`}
                            value={amounts[id] ?? ""}
                            onChange={(text) => setAmounts((all) => ({ ...all, [id]: text }))}
                            inputMode="numeric"
                            hint="Spend uses some of it and Recover adds it back, within 0 and the maximum."
                            error={problem?.id === id ? problem.text : undefined}
                        />
                        <button
                            type="button"
                            className="authoring-button"
                            disabled={busy}
                            aria-label={`Spend ${name}`}
                            onClick={() => submit(id, resource.resource_code, -1)}
                        >
                            Spend
                        </button>{" "}
                        <button
                            type="button"
                            className="authoring-button"
                            disabled={busy}
                            aria-label={`Recover ${name}`}
                            onClick={() => submit(id, resource.resource_code, 1)}
                        >
                            Recover
                        </button>
                    </form>
                )
            })}
        </div>
    )
}
