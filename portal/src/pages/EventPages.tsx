import { useCallback, useState } from "react"
import type { ReactNode } from "react"
import { Link, useNavigate, useParams } from "react-router"
import {
    correctEvent,
    correctionPreviewPath,
    eventPath,
    recordEvent,
    voidEvent,
} from "../api/eventAuthoring"
import { ConfirmDialog } from "../components/authoring/ConfirmDialog"
import { EventExplanation } from "../components/events/EventExplanation"
import { useAnnounce } from "../components/authoring/announcer"
import { SelectField, TextAreaField, TextField } from "../components/authoring/fields"
import {
    AuthoringForm,
    ErrorSummary,
    FormActions,
    MutationStatusMessage,
    StaleWriteNotice,
} from "../components/authoring/feedback"
import type { FieldError } from "../components/authoring/feedback"
import { WorldTimePicker } from "../components/authoring/WorldTimePicker"
import { TaskBreadcrumb } from "../components/navigation/TaskBreadcrumb"
import { StaleReadNotice } from "../components/StaleReadNotice"
import { combineRefetchOutcomes } from "../utils/refreshOutcome"
import { useSession } from "../context/SessionContext"
import { useAuthoringMutation } from "../hooks/useAuthoringMutation"
import { retryFailedReads, useAuthoringResource } from "../hooks/useAuthoringResource"
import type { RefetchOutcome } from "../hooks/useAuthoringResource"
import { useAnnounceWhenRead, useConfirmedRefresh } from "../hooks/useConfirmedRefresh"
import { useKept } from "../hooks/useKeptResource"
import { useCampaignCapability } from "../hooks/useCampaignCapability"
import { usePageArrival } from "../hooks/usePageArrival"
import { useUnsavedChangesGuard } from "../hooks/useUnsavedChangesGuard"
import { useOutcomeUnknown } from "../hooks/outcomeUnknown"
import { useBreadcrumbLabel } from "../navigation/BreadcrumbLabelContext"
import { useHasTaskOrigin, useTaskLinkState } from "../navigation/useTaskLinkState"
import type {
    CorrectionPreview,
    CorrectionReceipt,
    EventAuthoringView,
    EventEffectView,
    EventReceipt,
} from "../types/eventAuthoring"
import { ReadTerminal } from "../components/authoring/ReadState"
import "../components/authoring/authoring.css"

const base = (campaignId: string): string => `/app/${encodeURIComponent(campaignId)}`
const NAME_MAX = 500
const DETAILS_MAX = 4000

const TYPE_OPTIONS = [
    { value: "other", label: "Something that happened" },
    { value: "session_narrative", label: "A moment in a session" },
]

const COMPONENT_LABEL: Readonly<Record<string, string>> = {
    current_hit_points: "Hit points",
    character_build_id: "Active build",
    party_membership: "Party membership",
    quest_status_id: "Quest status",
    objective_status_id: "Objective status",
    knowledge_learned: "Who knows a claim",
    knowledge_public: "Public knowledge",
    party_discovered: "Party discovery",
    awareness_level: "Party awareness",
    belief_awareness_level: "Belief: how it is held",
    belief_confidence: "Belief: confidence",
    belief_interpretation: "Belief: what they think",
    belief_willing_to_share: "Belief: willing to share",
    current_world_time_id: "Campaign time",
    organization_status_id: "Operational status",
    condition_id: "Condition",
    item_state: "Item",
    "inventory_entries.location": "Where it is",
    item_ownership: "Owner",
    item_attuned: "Attuned to",
    item_attunement_ended: "Attunement ended",
    current_location_id: "Location",
}

const REASON_TEXT: Readonly<Record<string, string>> = {
    state_changed: "what it changed has changed since",
    unsupported_effect: "it changed something that cannot be reversed yet",
    effect_not_applied: "one of its effects was never applied",
}

const CODE_MESSAGE: Readonly<Record<string, string>> = {
    event_already_corrected: "This event has already been voided or corrected.",
    event_not_correctable: "A correction cannot be corrected.",
    correction_not_reversible:
        "This event cannot be corrected automatically: something it changed has changed since, or it changed something that cannot be reversed yet.",
    world_time_id_invalid: "That time is not available. Choose another.",
}

const label = (component: string): string =>
    COMPONENT_LABEL[component] ?? component.replace(/_/g, " ")

const UNAVAILABLE_PLACE = "Unavailable place"

// A location change reads as place names; a missing earlier value is "no earlier location", and
// an id that does not resolve is never printed.
function locationChange(effect: EventEffectView): string {
    const from =
        effect.previous === null || effect.previous === undefined
            ? "No earlier location recorded"
            : (effect.previous_name ?? UNAVAILABLE_PLACE)
    const to = effect.new_name ?? UNAVAILABLE_PLACE
    return `${effect.target_name ? `${effect.target_name}: ` : ""}${from} to ${to}`
}

const show = (value: unknown): string =>
    value === null || value === undefined ? "none" : typeof value === "string" ? value : JSON.stringify(value)

const RECORD_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

// One side of a change in words: the server's name for an id-valued effect, else the value itself.
// An id the server could not name is described, never printed (portal reference §5.11).
function side(value: unknown, name: string | null | undefined): string {
    if (name !== null && name !== undefined) {
        return name
    }
    if (typeof value === "string" && RECORD_ID.test(value)) {
        return "an unavailable record"
    }
    // An object the server did not word may hold ids.
    return typeof value === "object" && value !== null ? "details not shown" : show(value)
}

// /app/:campaignId/events/new — record a narrative event (editors only).
export function RecordEventPage() {
    const { campaignId = "" } = useParams()
    const navigate = useNavigate()
    const { reload } = useSession()
    const canEdit = useCampaignCapability(campaignId, "canon.edit")
    const headingRef = usePageArrival(true)
    const [type, setType] = useState("other")
    const [name, setName] = useState("")
    const [details, setDetails] = useState("")
    const [timeId, setTimeId] = useState("")
    const [errors, setErrors] = useState<FieldError[]>([])
    const [attempt, setAttempt] = useState(0)
    const dirty = name !== "" || details !== "" || timeId !== ""
    const guard = useUnsavedChangesGuard(dirty)
    const unknownOutcome = useOutcomeUnknown(guard.blocked)
    const mutation = useAuthoringMutation<
        { type: string; name: string; details: string | null; timeId: string },
        EventReceipt
    >({
        scopeKey: `record-event:${campaignId}`,
        request: (body, ctx) =>
            recordEvent(
                campaignId,
                {
                    world_time_id: body.timeId,
                    event_type_code: body.type,
                    name: body.name,
                    details: body.details,
                },
                ctx,
            ),
        onSuccess: (receipt) => {
            guard.release()
            void navigate(`${base(campaignId)}/events/${encodeURIComponent(receipt.event_id)}`, {
                replace: true,
                state: { announce: "Event recorded" },
            })
        },
    })
    const error = mutation.status.kind === "error" ? mutation.status.error : null
    const message = error?.code ? (CODE_MESSAGE[error.code] ?? null) : null
    const errorFor = (id: string) => errors.find((e) => e.fieldId === id)?.message ?? null

    function submit() {
        const found: FieldError[] = []
        if (name.trim() === "") found.push({ fieldId: "event-name", message: "Enter what happened." })
        else if (name.trim().length > NAME_MAX)
            found.push({ fieldId: "event-name", message: `Must be ${NAME_MAX} characters or fewer.` })
        if (details.trim().length > DETAILS_MAX)
            found.push({ fieldId: "event-details", message: `Must be ${DETAILS_MAX} characters or fewer.` })
        if (timeId === "") found.push({ fieldId: "event-time", message: "Choose when it happened." })
        setErrors(found)
        setAttempt((n) => n + 1)
        if (found.length > 0) return
        mutation.submit({
            type,
            name: name.trim(),
            details: details.trim() === "" ? null : details.trim(),
            timeId,
        })
    }

    return (
        <section className="authoring-page" aria-labelledby="record-event-heading">
            <p className="authoring-page__breadcrumb">
                <Link to={base(campaignId)}>Campaign Home</Link>
            </p>
            <h1 id="record-event-heading" ref={headingRef} tabIndex={-1}>
                Record an event
            </h1>
            {!canEdit ? (
                <p role="alert">You do not have permission to record events in this campaign.</p>
            ) : (
                <>
                    <AuthoringForm label="Record an event" onSubmit={submit}>
                        <ErrorSummary errors={errors} attempt={attempt} />
                        {message !== null ? (
                            <p role="alert">{message}</p>
                        ) : error !== null ? (
                            <MutationStatusMessage error={error} onRetry={mutation.retry} onCheckSession={reload} />
                        ) : null}
                        <SelectField id="event-type" label="Kind" value={type} options={TYPE_OPTIONS} onChange={setType} />
                        <TextField
                            id="event-name"
                            label="What happened"
                            hint="Visible to everyone in the campaign."
                            value={name}
                            onChange={setName}
                            required
                            maxLength={NAME_MAX}
                            error={errorFor("event-name")}
                        />
                        <TextAreaField
                            id="event-details"
                            label="GM notes"
                            hint="Visible only to people who can edit canon."
                            value={details}
                            onChange={setDetails}
                            maxLength={DETAILS_MAX}
                            error={errorFor("event-details")}
                        />
                        <WorldTimePicker
                            campaignId={campaignId}
                            id="event-time"
                            label="When"
                            value={timeId}
                            onChange={setTimeId}
                            required
                            error={errorFor("event-time")}
                        />
                        <FormActions
                            pending={mutation.status.kind === "pending"}
                            saveLabel="Record event"
                            pendingLabel="Recording…"
                            onCancel={() => void navigate(base(campaignId))}
                        />
                    </AuthoringForm>
                    <ConfirmDialog
                        open={guard.blocked}
                        title="Discard this event?"
                        description={
unknownOutcome ? "You have entered details that may not have been saved." : "You have entered details that have not been saved."}
                        confirmLabel="Discard"
                        cancelLabel="Keep editing"
                        onConfirm={guard.discard}
                        onCancel={guard.stay}
                    />
                </>
            )}
        </section>
    )
}

// /app/:campaignId/events/:eventId — an event with its effects, and Void / Correct.
export function EventDetailPage() {
    const { campaignId = "", eventId = "" } = useParams()
    const canEdit = useCampaignCapability(campaignId, "canon.edit")
    const eventUrl = eventPath(campaignId, eventId)
    const event = useAuthoringResource<EventAuthoringView>(eventUrl)
    // The last event that loaded is kept through a failed re-read (after a void or a correction), so
    // the page that reports the save is not replaced by "does not exist".
    const data = useKept(event.state, eventUrl)
    // The check behind Void and Correct is read beside the event (both back the page). Once the event says it
    // was inherited from an ancestor timeline it is read-only here (P15-C22-S02-T28, F-C22-037): the check's
    // answer (the server refuses it) is ignored and it is not asked again.
    const inherited = data?.inherited === true
    const previewUrl = inherited ? null : correctionPreviewPath(campaignId, eventId)
    const preview = useAuthoringResource<CorrectionPreview>(previewUrl)
    const headingRef = usePageArrival(event.state.kind !== "loading")
    // An event opened from a task (a session's log or review, an event it relates to) shows that task's
    // trail. After a direct entry, or from Campaign Home's tools, there is no origin and the page keeps
    // its Campaign Home link.
    const hasOrigin = useHasTaskOrigin()
    // The event's name, from this page's own authorized read, for the trails of the pages opened from it
    // (a character, a party, its session). A refused or missing answer drops it.
    useBreadcrumbLabel({
        route: "events.detail",
        params: { campaignId, eventId },
        name: event.state.kind === "ready" ? event.state.data.name : undefined,
        denied: event.state.kind === "denied" || event.state.kind === "unavailable",
        authority: event.authority,
    })
    // The correction check keeps its last good answer the same way.
    const plan = useKept(preview.state, previewUrl ?? "inherited")
    const stale =
        (event.state.kind === "error" && data !== null) || (preview.state.kind === "error" && plan !== null)
    const eventRead = event.refetch
    const previewRead = preview.refetch
    // What a correction changes is read in two places (the event and what correcting it would do),
    // so the write is read back only when both were.
    const refetchBoth = useCallback(
        async () =>
            inherited
                ? eventRead()
                : combineRefetchOutcomes(await Promise.all([eventRead(), previewRead()])),
        [eventRead, previewRead, inherited],
    )
    // A voided or corrected event no longer offers the form that saved it, so the page announces a
    // change it could not read back once both reads have answered.
    const announceWhenRead = useAnnounceWhenRead(
        event.state.kind === "ready" &&
            !event.state.refreshing &&
            (inherited || (preview.state.kind === "ready" && !preview.state.refreshing)),
        [event.state, preview.state],
    )

    return (
        <section className="authoring-page" aria-labelledby="event-heading">
            {hasOrigin ? (
                <TaskBreadcrumb current={data?.name} />
            ) : (
                <p className="authoring-page__breadcrumb">
                    <Link to={base(campaignId)}>Campaign Home</Link>
                </p>
            )}
            <h1 id="event-heading" ref={headingRef} tabIndex={-1}>
                {data !== null ? data.name : "Event"}
            </h1>
            {!canEdit ? (
                <p role="alert">You do not have permission to view this event.</p>
            ) : event.state.kind === "loading" ? (
                <p role="status">Loading event…</p>
            ) : data === null ? (
                <ReadTerminal
                    // Both reads back the page: the least revealing closed answer wins, and a retry
                    // reads again whichever of them failed.
                    states={[event.state, preview.state]}
                    what="event"
                    onRetry={() => retryFailedReads(event, preview)}
                    back={{ to: base(campaignId), label: "Back to the campaign" }}
                />
            ) : (
                <>
                    {stale ? <StaleReadNotice what="event" onRetry={() => void refetchBoth()} /> : null}
                    <EventBody
                        campaignId={campaignId}
                        event={data}
                        plan={plan}
                        planProblem={
                            plan !== null || inherited ? null : preview.state.kind === "loading" ? (
                                <p role="status">Loading what correcting it would change…</p>
                            ) : (
                                // The event is readable without the check that backs its correction
                                // controls, so it stays; the missing check is said to be missing and,
                                // when it can be, retried, rather than the controls just vanishing.
                                <ReadTerminal
                                    states={[preview.state]}
                                    what="correction options for this event"
                                    onRetry={preview.refetch}
                                    pageTitle={false}
                                />
                            )
                        }
                        refetch={refetchBoth}
                        pageStale={stale}
                        onUnread={announceWhenRead}
                    />
                </>
            )}
        </section>
    )
}

function EventBody({
    campaignId,
    event,
    plan,
    planProblem,
    refetch,
    pageStale,
    onUnread,
}: {
    campaignId: string
    event: EventAuthoringView
    plan: CorrectionPreview | null
    // What stands in for the correction controls while the check behind them is not read.
    planProblem: ReactNode
    refetch: () => Promise<RefetchOutcome>
    pageStale: boolean
    onUnread: (message: string) => void
}) {
    const link = (id: string) => `${base(campaignId)}/events/${encodeURIComponent(id)}`
    // Every link of the page is a step of the task the event was opened in.
    const taskState = useTaskLinkState({ requireOrigin: true })
    const blocked = plan !== null ? plan.effects.filter((e) => !e.reversible) : []
    return (
        <>
            <p>
                Status: <strong>{event.status}</strong> · When: {event.world_time} · Kind:{" "}
                {event.event_type_code.replace(/_/g, " ")}
            </p>
            {event.explanation ? (
                <EventExplanation
                    explanation={event.explanation}
                    density="detail"
                    campaignId={campaignId}
                    eventHref={link}
                    linkState={taskState}
                />
            ) : null}
            {event.details !== null ? <p className="authoring-note">GM notes: {event.details}</p> : null}
            {event.session_id !== null ? (
                <p>
                    Part of <Link to={`${base(campaignId)}/sessions/${encodeURIComponent(event.session_id)}`} state={taskState}>
                        its session
                    </Link>.
                </p>
            ) : null}
            {event.corrects_event_id !== null ? (
                <p>
                    Relates to <Link to={link(event.corrects_event_id)} state={taskState}>
                        an earlier event
                    </Link>.
                </p>
            ) : null}
            {event.participants.length > 0 ? (
                <p>Involved: {event.participants.map((p) => p.name).join(", ")}</p>
            ) : null}

            <section aria-labelledby="effects-heading">
                <h2 id="effects-heading">What it changed</h2>
                {event.effects.length === 0 ? (
                    <p>Nothing: this event only records what happened.</p>
                ) : (
                    <ul className="record-list">
                        {event.effects.map((effect, index) => (
                            <li key={index}>
                                {effect.component === "current_location_id"
                                    ? `${label(effect.component)}: ${locationChange(effect)}`
                                    : `${label(effect.component)}: ${side(effect.previous, effect.previous_name)} to ${side(effect.new, effect.new_name)}`}
                                {plan !== null && plan.effects[index] !== undefined
                                    ? plan.effects[index]!.reversible
                                        ? " (can be reversed)"
                                        : " (cannot be reversed)"
                                    : ""}
                            </li>
                        ))}
                    </ul>
                )}
            </section>

            {event.correction !== null ? (
                <section aria-labelledby="correction-heading">
                    <h2 id="correction-heading">Correction</h2>
                    <p>
                        This event was {event.correction.kind === "void" ? "voided" : "corrected"}: {event.correction.reason}
                    </p>
                    <p>
                        <Link to={link(event.correction.correcting_event_id)} state={taskState}>
                            The correcting event
                        </Link>
                        {event.correction.replacement_event_id !== null ? (
                            <>
                                {" · "}
                                <Link to={link(event.correction.replacement_event_id)} state={taskState}>
                                    The replacement
                                </Link>
                            </>
                        ) : null}
                    </p>
                </section>
            ) : null}
            {event.inherited === true ? (
                <p className="authoring-note">
                    Recorded before this timeline branched. It can be corrected only where it was recorded.
                </p>
            ) : event.correction !== null ? null : plan !== null && plan.is_correction ? (
                <p className="authoring-note">This event is a correction and cannot itself be corrected.</p>
            ) : event.status === "recorded" ? (
                plan === null ? (
                    planProblem
                ) : (
                    <Corrections
                        campaignId={campaignId}
                        event={event}
                        canCorrect={plan.can_correct}
                        blockedReasons={blocked.map((e) => e.reason)}
                        refetch={refetch}
                        pageStale={pageStale}
                        onUnread={onUnread}
                    />
                )
            ) : null}
        </>
    )
}

function Corrections({
    campaignId,
    event,
    canCorrect,
    blockedReasons,
    refetch,
    pageStale,
    onUnread,
}: {
    campaignId: string
    event: EventAuthoringView
    canCorrect: boolean
    blockedReasons: (string | null)[]
    refetch: () => Promise<RefetchOutcome>
    // The page's latest read failed: what it shows (and offers) is from before the save.
    pageStale: boolean
    onUnread: (message: string) => void
}) {
    const { reload } = useSession()
    const announce = useAnnounce()
    const [dialog, setDialog] = useState<"void" | "correct" | null>(null)
    const [reason, setReason] = useState("")
    const [reasonError, setReasonError] = useState<string | null>(null)
    const [name, setName] = useState(event.name)
    const [details, setDetails] = useState(event.details ?? "")
    const [timeId, setTimeId] = useState("")
    const [nameError, setNameError] = useState<string | null>(null)
    const [saved, setSaved] = useState<string | null>(null)
    const mutation = useAuthoringMutation<"void" | "correct", CorrectionReceipt>({
        scopeKey: `correct-event:${event.event_id}`,
        request: (action, ctx) =>
            action === "void"
                ? voidEvent(campaignId, event.event_id, { reason: reason.trim() }, ctx)
                : correctEvent(
                      campaignId,
                      event.event_id,
                      {
                          reason: reason.trim(),
                          replacement: {
                              event_type_code: event.event_type_code === "session_narrative" ? "session_narrative" : "other",
                              name: name.trim(),
                              details: details.trim() === "" ? null : details.trim(),
                              world_time_id: timeId === "" ? null : timeId,
                          },
                      },
                      ctx,
                  ),
        onSuccess: async () => {
            const done = dialog === "void" ? "Event voided" : "Event corrected"
            setSaved(done)
            setDialog(null)
            setReason("")
            const outcome = await refetch()
            if (outcome === "ok") announce(done)
            else onUnread(done)
            return outcome
        },
    })
    const refreshed = useConfirmedRefresh({
        status: mutation.status,
        reset: mutation.reset,
        what: "event",
        message: saved,
        read: refetch,
        pageStale,
        quietRecovery: true,
    })
    // The page still shows the event as recorded, so voiding or correcting it again waits for the read.
    const writesHeld = refreshed.held || pageStale
    const error = mutation.status.kind === "error" ? mutation.status.error : null
    const message = error?.code ? (CODE_MESSAGE[error.code] ?? null) : null
    const reasons = [...new Set(blockedReasons.filter((r): r is string => r !== null))]

    function confirm() {
        if (reason.trim() === "") {
            setReasonError("Enter a reason.")
            return
        }
        if (dialog === "correct" && (name.trim() === "" || name.trim().length > NAME_MAX)) {
            setNameError("Enter what really happened, up to 500 characters.")
            return
        }
        if (dialog !== null) mutation.submit(dialog)
    }

    return (
        <section aria-labelledby="corrections-heading">
            <h2 id="corrections-heading">Correct this event</h2>
            {refreshed.notice}
            {canCorrect ? (
                <p>
                    Voiding or correcting keeps this event in the history and reverses what it changed.
                </p>
            ) : (
                <p className="authoring-note">
                    This event cannot be corrected automatically
                    {reasons.length > 0
                        ? `: ${reasons.map((r) => REASON_TEXT[r] ?? r).join("; ")}`
                        : ""}
                    .
                </p>
            )}
            <p className="authoring-actions">
                <button
                    type="button"
                    className="authoring-button"
                    disabled={!canCorrect || writesHeld}
                    onClick={() => {
                        mutation.reset()
                        setDialog("void")
                    }}
                >
                    Void event
                </button>
                <button
                    type="button"
                    className="authoring-button"
                    disabled={!canCorrect || writesHeld}
                    onClick={() => {
                        mutation.reset()
                        setDialog("correct")
                    }}
                >
                    Correct event
                </button>
            </p>
            <ConfirmDialog
                open={dialog !== null}
                title={dialog === "correct" ? "Correct this event?" : "Void this event?"}
                description={
                    dialog === "correct"
                        ? "What it changed is reversed and the event you enter below takes its place. The original stays in the history."
                        : "What it changed is reversed and the event is marked as voided. It stays in the history."
                }
                confirmLabel={dialog === "correct" ? "Correct event" : "Void event"}
                pending={mutation.status.kind === "pending"}
                reason={{
                    label: "Reason",
                    required: true,
                    value: reason,
                    onChange: (value) => {
                        setReason(value)
                        setReasonError(null)
                    },
                    error: reasonError,
                }}
                error={
                    error?.kind === "stale" ? (
                        <StaleWriteNotice
                            onLoadLatest={() => {
                                mutation.reset()
                                setDialog(null)
                                void refetch()
                            }}
                        />
                    ) : message !== null ? (
                        <p role="alert">{message}</p>
                    ) : error !== null ? (
                        <MutationStatusMessage error={error} onRetry={mutation.retry} onCheckSession={reload} />
                    ) : null
                }
                onConfirm={confirm}
                onCancel={() => {
                    setDialog(null)
                    setReason("")
                    setReasonError(null)
                    setNameError(null)
                    mutation.reset()
                }}
            >
                {dialog === "correct" ? (
                    <>
                        <TextField
                            id="replacement-name"
                            label="What really happened"
                            value={name}
                            onChange={(value) => {
                                setName(value)
                                setNameError(null)
                            }}
                            required
                            maxLength={NAME_MAX}
                            error={nameError}
                        />
                        <TextAreaField
                            id="replacement-details"
                            label="GM notes"
                            value={details}
                            onChange={setDetails}
                            maxLength={DETAILS_MAX}
                        />
                        <WorldTimePicker
                            campaignId={campaignId}
                            id="replacement-time"
                            label="When"
                            hint="Leave empty to keep the original time."
                            value={timeId}
                            onChange={setTimeId}
                        />
                    </>
                ) : null}
            </ConfirmDialog>
        </section>
    )
}
