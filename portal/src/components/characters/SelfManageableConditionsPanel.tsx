import { useEffect, useRef, useState } from "react"
import {
    designateSelfManageableCondition,
    endSelfManageableCondition,
    selfManageableConditionsPath,
} from "../../api/controllerMechanics"
import type { DesignationResult, SelfManageableCondition } from "../../api/controllerMechanics"
import { npcRuntimeOptionsPath } from "../../api/npcPortrayal"
import { useSession } from "../../context/SessionContext"
import { useAuthoringMutation } from "../../hooks/useAuthoringMutation"
import { useAuthoringResource } from "../../hooks/useAuthoringResource"
import { useConfirmedRefresh } from "../../hooks/useConfirmedRefresh"
import { useKept } from "../../hooks/useKeptResource"
import type { RuntimeOptions } from "../../types/npcPortrayal"
import { useAnnounce } from "../authoring/announcer"
import { SelectField } from "../authoring/fields"
import { MutationStatusMessage } from "../authoring/feedback"
import "../authoring/authoring.css"

type Command = { op: "designate" | "end"; conditionId: string; name: string }

// The campaign's GM designates which conditions a player who controls a character may apply and remove. Rendered
// only for a GM (campaign canon.edit, which the server decides again on every request) on its own page,
// `PlayerConditionsPage`. Ending a designation leaves any condition already applied in place. `headingId` names the
// page heading that labels the panel; without it the panel carries its own.
export function SelfManageableConditionsPanel({ campaignId, headingId }: { campaignId: string; headingId?: string }) {
    const { reload } = useSession()
    const announce = useAnnounce()
    const path = selfManageableConditionsPath(campaignId)
    const list = useAuthoringResource<SelfManageableCondition[]>(path)
    const options = useAuthoringResource<RuntimeOptions>(npcRuntimeOptionsPath(campaignId))
    const designated = useKept(list.state, path)
    const choices = useKept(options.state, npcRuntimeOptionsPath(campaignId))
    const stale = list.state.kind === "error" && designated !== null
    const [chosen, setChosen] = useState("")
    const [saved, setSaved] = useState<string | null>(null)
    const latest = useRef({ refetchList: list.refetch })
    const mounted = useRef(true)
    useEffect(() => {
        latest.current = { refetchList: list.refetch }
        mounted.current = true
        return () => {
            mounted.current = false
        }
    })

    const mutation = useAuthoringMutation<Command, DesignationResult>({
        scopeKey: `self-manageable:${campaignId}`,
        request: async (command, context) => {
            try {
                return command.op === "designate"
                    ? await designateSelfManageableCondition(campaignId, command.conditionId, context)
                    : await endSelfManageableCondition(campaignId, command.conditionId, context)
            } catch (cause) {
                // A refusal that may mean the right was lost (403, 404): read the list again, so a denied answer drops
                // what was shown instead of leaving it on screen.
                const status = (cause as { status?: unknown }).status
                if (status === 403 || status === 404) await latest.current.refetchList()
                throw cause
            }
        },
        onSuccess: async (result, command) => {
            const message = result.changed
                ? command.op === "designate"
                    ? `${command.name} is now self-manageable.`
                    : `${command.name} is no longer self-manageable.`
                : `${command.name} was already ${command.op === "designate" ? "designated" : "not designated"}.`
            setSaved(message)
            const outcome = await latest.current.refetchList()
            if (!mounted.current) return outcome
            if (command.op === "designate") setChosen("")
            if (outcome === "ok") announce(message)
            return outcome
        },
    })
    const refreshed = useConfirmedRefresh({
        status: mutation.status,
        reset: mutation.reset,
        what: "designated conditions",
        message: saved,
        read: list.refetch,
        pageStale: stale,
    })
    const error = mutation.status.kind === "error" ? mutation.status.error : null
    const busy = mutation.status.kind === "pending" || refreshed.held || stale

    const taken = new Set((designated ?? []).map((d) => d.condition_id))
    const addable = (choices?.conditions ?? []).filter((c) => !taken.has(c.value))
    const picked = addable.some((c) => c.value === chosen) ? chosen : ""

    return (
        <section aria-labelledby={headingId ?? "self-manageable-heading"} className="authoring-form" aria-busy={busy}>
            {headingId === undefined ? <h2 id="self-manageable-heading">Conditions players may manage</h2> : null}
            <p className="authoring-note">
                A player who controls a character can apply and remove these conditions on it. Stopping one leaves the
                conditions already applied.
            </p>
            {refreshed.notice}
            {error !== null ? (
                <MutationStatusMessage error={error} onRetry={mutation.retry} onCheckSession={reload} />
            ) : null}
            {list.state.kind === "loading" ? (
                <p role="status">Loading conditions…</p>
            ) : list.state.kind === "denied" || list.state.kind === "unavailable" ? (
                // Nothing kept: a denied or missing answer shows no designation and offers no change.
                <p role="alert">You do not have permission to manage which conditions players may manage.</p>
            ) : designated === null ? (
                <p role="alert">
                    The designated conditions could not be loaded.{" "}
                    <button type="button" className="authoring-button" onClick={() => void list.refetch()}>
                        Try again
                    </button>
                </p>
            ) : (
                <>
                    {stale ? (
                        <p role="alert">
                            The latest list could not be loaded, so changes are held.{" "}
                            <button type="button" className="authoring-button" onClick={() => void list.refetch()}>
                                Read again
                            </button>
                        </p>
                    ) : null}
                    {designated.length === 0 ? (
                        <p>No conditions are designated. Players cannot apply or remove conditions.</p>
                    ) : (
                        <ul className="world-detail__list">
                            {designated.map((d) => (
                                <li key={d.condition_id}>
                                    {d.name}{" "}
                                    <button
                                        type="button"
                                        className="authoring-button"
                                        disabled={busy}
                                        aria-label={`Stop ${d.name}`}
                                        onClick={() => mutation.submit({ op: "end", conditionId: d.condition_id, name: d.name })}
                                    >
                                        Stop
                                    </button>
                                </li>
                            ))}
                        </ul>
                    )}
                    {choices === null ? (
                        options.state.kind === "error" ? (
                            <p role="alert">
                                The conditions you can add could not be loaded.{" "}
                                <button type="button" className="authoring-button" onClick={() => void options.refetch()}>
                                    Try again
                                </button>
                            </p>
                        ) : null
                    ) : addable.length > 0 ? (
                        <form
                            noValidate
                            aria-label="Add a condition"
                            onSubmit={(event) => {
                                event.preventDefault()
                                const condition = addable.find((c) => c.value === picked)
                                if (busy || condition === undefined) return
                                mutation.submit({ op: "designate", conditionId: condition.value, name: condition.label })
                            }}
                        >
                            <SelectField
                                id="self-manageable-add"
                                label="Condition to add"
                                value={picked}
                                onChange={setChosen}
                                placeholder="Choose a condition"
                                options={addable.map((c) => ({ value: c.value, label: c.label }))}
                            />
                            <button type="submit" className="authoring-button" disabled={busy || picked === ""}>
                                Add
                            </button>
                        </form>
                    ) : null}
                </>
            )}
        </section>
    )
}
