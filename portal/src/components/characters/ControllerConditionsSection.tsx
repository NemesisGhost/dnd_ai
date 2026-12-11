import { useEffect, useRef, useState } from "react"
import { applyControllerCondition, removeControllerCondition, selfManageableConditionsPath } from "../../api/controllerMechanics"
import type { ControllerConditionResult, SelfManageableCondition } from "../../api/controllerMechanics"
import { controllerOperationsOf } from "../../api/controllerHitPoints"
import { useSession } from "../../context/SessionContext"
import { useAuthoringMutation } from "../../hooks/useAuthoringMutation"
import type { RefreshOutcome } from "../../hooks/useAuthoringMutation"
import { useAuthoringResource } from "../../hooks/useAuthoringResource"
import { useConfirmedRefresh } from "../../hooks/useConfirmedRefresh"
import { useKept } from "../../hooks/useKeptResource"
import type { CharacterDetail } from "../../types/character"
import { useAnnounce } from "../authoring/announcer"
import { SelectField } from "../authoring/fields"
import { MutationStatusMessage } from "../authoring/feedback"
import "../authoring/authoring.css"
import { CLOCK_REQUIRED, CONTROL_LOST, NOT_INITIALIZED, refusalNeedsRead } from "./controllerInput"
import type { CharacterLive } from "./ControllerHitPointsSection"

type Command = { op: "apply" | "remove"; conditionId: string; name: string }

const NOT_MANAGEABLE = "This condition is no longer self-manageable here."
const CODE_MESSAGE: Readonly<Record<string, string>> = {
    condition_not_self_manageable: NOT_MANAGEABLE,
    character_state_not_initialized: NOT_INITIALIZED,
    clock_required: CLOCK_REQUIRED,
}

interface Props {
    character: CharacterDetail
    live: CharacterLive
}

// The controller's own condition controls, inside the Current state panel. They are offered only for a code
// the character read lists, and only on a condition the campaign's designation list names: Remove on an applied
// designated condition, Apply from the designated conditions not applied. With no designation the section says
// nothing about conditions. The designation list is the server's; nothing is inferred from a role.
export function ControllerConditionsSection(props: Props) {
    const offered = controllerOperationsOf(props.character)
    if (!offered.has("apply_character_condition") && !offered.has("remove_character_condition")) return null
    return <Controls key={`${props.live.campaignId}:${props.character.character_id}`} {...props} />
}

function Controls({ character, live }: Props) {
    const offered = controllerOperationsOf(character)
    const { reload } = useSession()
    const announce = useAnnounce()
    const campaignId = live.campaignId
    const characterId = character.character_id
    const path = selfManageableConditionsPath(campaignId)
    const list = useAuthoringResource<SelfManageableCondition[]>(path)
    const designated = useKept(list.state, path)
    const listStale = list.state.kind === "error" && designated !== null
    const [chosen, setChosen] = useState("")
    const [saved, setSaved] = useState<string | null>(null)
    const [needsRead, setNeedsRead] = useState(false)
    const latest = useRef({ character, live, refetchList: list.refetch })
    const mounted = useRef(true)
    useEffect(() => {
        latest.current = { character, live, refetchList: list.refetch }
        mounted.current = true
        return () => {
            mounted.current = false
        }
    })

    // The list and the character, together: a change or a refusal can make either out of date.
    const readBoth = async (): Promise<RefreshOutcome> => {
        const [one, two] = await Promise.all([latest.current.refetchList(), latest.current.live.refetch()])
        return one === "failed" || two === "failed" ? "failed" : one === "superseded" || two === "superseded" ? "superseded" : "ok"
    }

    const mutation = useAuthoringMutation<Command, ControllerConditionResult>({
        scopeKey: `controller-condition:${campaignId}:${characterId}`,
        request: async (command, context) => {
            try {
                return command.op === "apply"
                    ? await applyControllerCondition(campaignId, characterId, command.conditionId, context)
                    : await removeControllerCondition(campaignId, characterId, command.conditionId, context)
            } catch (cause) {
                if (refusalNeedsRead(cause, ["condition_not_self_manageable"])) {
                    const outcome = await readBoth()
                    if (outcome === "failed" && mounted.current) setNeedsRead(true)
                }
                throw cause
            }
        },
        onSuccess: async (result, command) => {
            const message = result.changed
                ? command.op === "apply"
                    ? `${command.name} applied.`
                    : `${command.name} removed.`
                : command.op === "apply"
                  ? `${command.name} was already applied.`
                  : `${command.name} was already removed.`
            setSaved(message)
            const outcome = await readBoth()
            if (!mounted.current) return outcome
            if (command.op === "apply") setChosen("")
            if (outcome === "ok") announce(message)
            return outcome
        },
    })
    const refreshed = useConfirmedRefresh({
        status: mutation.status,
        reset: mutation.reset,
        what: "character information",
        message: saved,
        read: readBoth,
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
    const busy = mutation.status.kind === "pending" || refreshed.held || live.stale || needsRead || listStale

    const applied = new Set(
        (character.conditions ?? []).flatMap((c) => (typeof c.condition_id === "string" ? [c.condition_id] : [])),
    )
    const names = new Map((designated ?? []).map((d) => [d.condition_id, d.name]))
    const removable = offered.has("remove_character_condition")
        ? (character.conditions ?? []).flatMap((c) =>
              typeof c.condition_id === "string" && names.has(c.condition_id)
                  ? [{ id: c.condition_id, name: names.get(c.condition_id)! }]
                  : [],
          )
        : []
    const applicable = offered.has("apply_character_condition")
        ? (designated ?? []).filter((d) => !applied.has(d.condition_id))
        : []
    const picked = applicable.some((d) => d.condition_id === chosen) ? chosen : ""

    const unreadable = list.state.kind === "error" && designated === null
    if (!unreadable && removable.length === 0 && applicable.length === 0 && error === null) return null

    return (
        <div className="authoring-form" aria-busy={busy}>
            {refreshed.notice}
            {explained !== null ? (
                <p role="alert">{explained}</p>
            ) : error !== null ? (
                <MutationStatusMessage error={error} onRetry={mutation.retry} onCheckSession={reload} />
            ) : null}
            {unreadable ? (
                <p role="alert">
                    The conditions you may manage could not be loaded.{" "}
                    <button type="button" className="authoring-button" onClick={() => void list.refetch()}>
                        Try again
                    </button>
                </p>
            ) : null}
            {needsRead || live.stale || listStale ? (
                <p role="alert">
                    The latest information could not be loaded, so changes are held.{" "}
                    <button
                        type="button"
                        className="authoring-button"
                        onClick={() => {
                            void readBoth().then((outcome) => {
                                if (outcome === "ok" && mounted.current) setNeedsRead(false)
                            })
                        }}
                    >
                        Read again
                    </button>
                </p>
            ) : null}

            {removable.length > 0 ? (
                <div role="group" aria-label="Remove conditions">
                    <h3>Remove a condition</h3>
                    <ul className="world-detail__list">
                        {removable.map((condition) => (
                            <li key={condition.id}>
                                {condition.name}{" "}
                                <button
                                    type="button"
                                    className="authoring-button"
                                    disabled={busy}
                                    aria-label={`Remove ${condition.name}`}
                                    onClick={() => mutation.submit({ op: "remove", conditionId: condition.id, name: condition.name })}
                                >
                                    Remove
                                </button>
                            </li>
                        ))}
                    </ul>
                </div>
            ) : null}

            {applicable.length > 0 ? (
                <form
                    noValidate
                    aria-label="Apply a condition"
                    onSubmit={(event) => {
                        event.preventDefault()
                        const condition = applicable.find((d) => d.condition_id === picked)
                        if (busy || condition === undefined) return
                        mutation.submit({ op: "apply", conditionId: condition.condition_id, name: condition.name })
                    }}
                >
                    <h3>Apply a condition</h3>
                    <SelectField
                        id="controller-condition-apply"
                        label="Condition"
                        value={picked}
                        onChange={setChosen}
                        placeholder="Choose a condition"
                        options={applicable.map((d) => ({ value: d.condition_id, label: d.name }))}
                    />
                    <button type="submit" className="authoring-button" disabled={busy || picked === ""}>
                        Apply condition
                    </button>
                </form>
            ) : null}
        </div>
    )
}
